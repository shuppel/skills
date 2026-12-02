#!/usr/bin/env python3
"""slopgraph: a small structural map of a repo that tells an LLM where to look.

Tier 1 (this script) is deterministic and cheap: it parses the code, builds a
module graph plus a thin function layer, scores everything against the repo's
own distribution, and writes leads. Tier 2 (the LLM, guided by SKILL.md) reads
only the cited lines and tries to refute each lead before reporting it.

Commands:
  init   [REPO]                     full scan + baseline snapshot (+ config/suppression files)
  scan   [REPO]                     full scan, writes .slopgraph/map.md and graph.json
  diff   [REPO] --base-ref REF      compare HEAD against REF (or --baseline FILE); CI mode
  show   LEAD_ID [--repo REPO]      print the code a lead points at
  accept LEAD_ID --reason TEXT      record a refuted lead so it stops resurfacing

Stdlib only (Python 3.11+ for tomllib).
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from bisect import bisect_right
from collections import Counter, defaultdict
from itertools import combinations

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lang_rust  # noqa: E402

VERSION = '0.1.0'
ADAPTERS = [lang_rust]
DEFAULT_CONFIG = {
    "exclude": [r"(^|/)target/", r"(^|/)vendor/", r"(^|/)third_party/", r"(^|/)\.slopgraph/"],
    "aux_crates": [],
    "rust_test_cfgs": ["test", "loom", "fuzzing", "bench", "docsrs", "doc"],
    "churn_months": 12,
    "dup_min_tokens": 40,
    "dup_threshold": 0.85,
    "per_kind": 5,
    "cochange_min": 6,
    "allow_min": 3,
    "fail_on": ["new-cycle", "new-dup"],
}
# Order used for the "Start here" list: most structural / most clearly slop first.
KIND_PRIORITY = ['CYC', 'DUP', 'SCC', 'WRP', 'HOT', 'DEAD', 'TRT', 'SWL', 'CHG', 'HUB', 'CPX', 'ALW', 'ORPH']
KIND_TIER = {'CYC': 'spaghetti', 'SCC': 'spaghetti', 'HUB': 'spaghetti', 'HOT': 'spaghetti', 'CPX': 'spaghetti',
             'CHG': 'spaghetti', 'DUP': 'slop', 'WRP': 'slop', 'TRT': 'slop', 'DEAD': 'slop', 'ORPH': 'slop',
             'SWL': 'slop', 'ALW': 'slop'}
# The strongest generic counter-argument for each lead kind. The LLM must beat this before reporting.
KIND_DEFENSE = {
    'CYC': 'Runtime-style crates often have mutual dependencies by design; back edges may be re-exports or type-only imports.',
    'SCC': 'Sibling files that share private types often import each other; that is local tangling, not architecture rot.',
    'HUB': 'mod.rs facades and prelude-style modules naturally have high fan-in; high fan-out on top of that is the smell.',
    'HOT': 'High churn can mean active feature work rather than rot; check the commit messages.',
    'CPX': 'State machines and poll loops are legitimately branchy; check whether branches are distinct states or copy-paste.',
    'CHG': 'Two sides of one feature (unix/windows variants, encoder/decoder) co-change for good reason.',
    'DUP': 'Per-type impls are sometimes duplicated on purpose to avoid generic bloat or keep APIs independent.',
    'WRP': 'A thin layer can exist for API stability (pub facade over private impl), feature gating, or a planned seam.',
    'TRT': 'A single-impl trait can be a deliberate seam for tests, a sealed extension point, or a public API for users.',
    'DEAD': 'Name counting misses use via macros, FFI, build scripts, and downstream crates using a public API.',
    'ORPH': 'The file could be pulled in by build.rs, a macro, or a #[path] the parser did not see.',
    'SWL': 'unwrap()/expect() on invariants that truly cannot fail is fine when each one is justified.',
    'ALW': 'Heavily feature-gated code often needs allow(dead_code) for some cfg combinations.',
}
SILENCERS = ('dead_code', 'unused', 'unused_imports', 'unused_variables', 'unused_mut', 'unused_must_use',
             'unreachable_code', 'unused_assignments')
PLATFORM = re.compile(r'(^|[/_.])(unix|windows|wasi|wasm|linux|macos|apple|bsd|android|ios|emscripten|mocked|loom|stub|native|fallback|sys|imp)([/_.]|$)')
SWALLOW_KEYS = ('unwrap', 'expect', 'let_underscore', 'ok_discard', 'stub')


# ------------------------------------------------------------------ utils

def load_config(repo):
    cfg = dict(DEFAULT_CONFIG)
    p = os.path.join(repo, '.slopgraph', 'config.json')
    if os.path.exists(p):
        with open(p) as fh:
            cfg.update(json.load(fh))
    return cfg


def load_accepted(repo):
    p = os.path.join(repo, '.slopgraph', 'accepted.json')
    if os.path.exists(p):
        with open(p) as fh:
            return json.load(fh)
    return []


def git(repo, *args, check=False):
    try:
        r = subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True, check=check)
        return r.stdout if r.returncode == 0 else None
    except FileNotFoundError:
        return None


def pct_rank(d):
    """value -> fraction of population <= value (0..1)."""
    if not d:
        return {}
    vals = sorted(d.values())
    n = len(vals)
    return {k: bisect_right(vals, v) / n for k, v in d.items()}


def lead_id(prefix, key):
    return '%s-%s' % (prefix, hashlib.sha1(key.encode()).hexdigest()[:5])


def tarjan(nodes, adj):
    """Iterative Tarjan SCC. Returns list of SCCs (lists), only those of size >= 2."""
    index, low, on, stack, out = {}, {}, set(), [], []
    counter = [0]
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(sorted(adj.get(root, ()))))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(adj.get(w, ())))))
                    advanced = True
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    out.append(sorted(comp))
    return out


def is_ancestor(a, b):
    """module path a is a strict ancestor of module path b."""
    return b.startswith(a + '::')


def subsystem(module):
    parts = module.split('::')
    return '::'.join(parts[:2])


# ------------------------------------------------------------------ scan

def git_history(repo, months, src_files):
    out = git(repo, 'log', '--since=%d.months.ago' % months, '--no-renames', '--format=@@%H', '--name-only')
    if out is None:
        return None, None, 0
    churn, pairs, commits = Counter(), Counter(), 0
    cur = []

    def flush(files):
        fs = sorted(set(f for f in files if f in src_files))
        churn.update(fs)
        if 2 <= len(fs) <= 12:
            pairs.update(combinations(fs, 2))

    for line in out.splitlines():
        if line.startswith('@@'):
            if cur:
                flush(cur)
            commits += 1
            cur = []
        elif line.strip():
            cur.append(line.strip())
    if cur:
        flush(cur)
    return churn, pairs, commits


def feedback_edges(members, edges):
    """Layer one strongly connected component and return the edges that point back up.

    Uses the weighted Eades-Lin-Smyth greedy ordering: peel sinks (foundations) to the bottom,
    sources to the top, otherwise promote the node with the largest out-minus-in weight. Edges
    that go from a lower layer to a higher one are the feedback set: removing them makes the
    component acyclic. Returns (back_edges sorted cheapest first, order top->bottom, inner edges).
    """
    nodes = set(members)
    inner = {(u, v): w for (u, v), w in edges.items() if u in nodes and v in nodes}
    out, inn = defaultdict(dict), defaultdict(dict)
    for (u, v), w in inner.items():
        out[u][v] = w
        inn[v][u] = w
    alive, s1, s2 = set(nodes), [], []

    def drop(n):
        alive.discard(n)
        for v in list(out[n]):
            inn[v].pop(n, None)
        for u in list(inn[n]):
            out[u].pop(n, None)

    while alive:
        changed = True
        while changed:
            changed = False
            for n in sorted(alive):
                if n in alive and not out[n]:
                    s2.insert(0, n)
                    drop(n)
                    changed = True
            for n in sorted(alive):
                if n in alive and not inn[n]:
                    s1.append(n)
                    drop(n)
                    changed = True
        if alive:
            n = max(sorted(alive), key=lambda x: sum(out[x].values()) - sum(inn[x].values()))
            s1.append(n)
            drop(n)
    order = s1 + s2
    pos = {n: i for i, n in enumerate(order)}
    back = sorted(((u, v, w) for (u, v), w in inner.items() if pos[u] > pos[v]), key=lambda x: (x[2], x[0], x[1]))
    return back, order, inner


def short(p, n=2):
    return '/'.join(p.split('/')[-n:])


def scan(repo, cfg, accepted=None, with_git=True):
    repo = os.path.abspath(repo)
    adapter = next((a for a in ADAPTERS if a.detect(repo)), None)
    if adapter is None:
        sys.exit('slopgraph: no supported language found in %s (supported: Rust; TypeScript/Python adapters planned)' % repo)
    ir = adapter.build(repo, cfg)
    files = {f['path']: f for f in ir['files']}
    src = {p for p, f in files.items() if not f['is_test']}
    fns = [f for f in ir['fns']]
    src_fns = [f for f in fns if not f['is_test']]

    head = (git(repo, 'rev-parse', '--short', 'HEAD') or '').strip() or 'worktree'
    churn = pairs = None
    commits = 0
    if with_git:
        churn, pairs, commits = git_history(repo, cfg['churn_months'], src)

    # ---- per-file metrics
    by_file = defaultdict(list)
    for f in src_fns:
        by_file[f['file']].append(f)
    for p in src:
        fl = by_file.get(p, [])
        f = files[p]
        f['n_fns'] = len(fl)
        f['sum_cc'] = sum(x['cc'] - 1 for x in fl)
        f['max_cc'] = max((x['cc'] for x in fl), default=0)
        f['max_len'] = max((x['len'] for x in fl), default=0)
        sw = Counter()
        for x in fl:
            sw.update(x['swallow'])
        f['swallow'] = dict(sw)
        f['churn'] = churn.get(p, 0) if churn is not None else None

    # ---- module graph (src only)
    edges, edge_lines = {}, {}
    for e in ir['edges']:
        if e['src'] in src and e['dst'] in src:
            edges[(e['src'], e['dst'])] = e['refs']
            edge_lines[(e['src'], e['dst'])] = e.get('lines') or []
    fan_in, fan_out = Counter(), Counter()
    for (u, v) in edges:
        fan_out[u] += 1
        fan_in[v] += 1
    for p in src:
        files[p]['fan_in'] = fan_in.get(p, 0)
        files[p]['fan_out'] = fan_out.get(p, 0)
    mod = {p: files[p]['module'] for p in src}
    # cycle edges ignore parent->child (a parent re-exporting its children is containment, not coupling)
    cyc_edges = {(u, v): w for (u, v), w in edges.items() if not is_ancestor(mod[u], mod[v]) and mod[u] != mod[v]}
    adj = defaultdict(set)
    for (u, v) in cyc_edges:
        adj[u].add(v)
    file_sccs = tarjan(sorted(src), adj)

    # subsystem level
    sub_of = {p: subsystem(mod[p]) for p in src}
    sub_edges = Counter()
    for (u, v), w in edges.items():
        su, sv = sub_of[u], sub_of[v]
        if su != sv and not is_ancestor(su, sv):
            sub_edges[(su, sv)] += w
    sub_nodes = sorted(set(sub_of.values()))
    sadj = defaultdict(set)
    for (u, v) in sub_edges:
        sadj[u].add(v)
    sub_sccs = tarjan(sub_nodes, sadj)
    sub_loc = Counter()
    for p in src:
        sub_loc[sub_of[p]] += files[p]['loc']
    sub_in, sub_out = Counter(), Counter()
    for (u, v) in sub_edges:
        sub_out[u] += 1
        sub_in[v] += 1

    leads = []

    def add_lead(kind, key, title, where, evidence, defense, question, score):
        leads.append(dict(id=lead_id(kind, key), kind=kind, tier=KIND_TIER[kind], key=key, title=title,
                          where=where, evidence=evidence, defense=defense, question=question, score=round(score, 4)))

    def floc(p, line=1, end=None):
        return dict(file=p, line=line, end=end)

    # CYC: subsystem cycles
    for comp in sub_sccs:
        back, order, inner = feedback_edges(comp, sub_edges)
        pos = {n: i for i, n in enumerate(order)}
        floor = len(order) * 2 // 3
        # A foundation (bottom third of the layering) reaching up is the suspicious kind of back edge;
        # edges into the top layer are often the framework's intended plug-in direction.
        found = [(u, v, w) for u, v, w in back if pos[u] >= floor]
        rest = [(u, v, w) for u, v, w in back if pos[u] < floor]
        where = []
        for (u, v, w) in (found + rest)[:4]:
            fe = sorted(((a, b, n) for (a, b), n in edges.items() if sub_of[a] == u and sub_of[b] == v), key=lambda x: x[2])
            for a, b, n in fe[:1]:
                ln = edge_lines.get((a, b)) or [1]
                where.append(dict(file=a, line=max(1, ln[0] - 1), end=ln[-1] + 1, note='%s -> %s (%d refs)' % (short(a), short(b), n)))
        total = sum(inner.values())
        cut = sum(w for _, _, w in back)
        nm = lambda x: x.split('::')[-1]
        evidence = '%d subsystems, %d cross refs. Layering (top->bottom): %s. Back edges: %d (%d refs). Foundations reaching up: %s. Other cheapest: %s' % (
            len(comp), total, ' > '.join(nm(c) for c in order), len(back), cut,
            ', '.join('%s->%s (%d)' % (nm(u), nm(v), w) for u, v, w in found[:5]) or 'none',
            ', '.join('%s->%s (%d)' % (nm(u), nm(v), w) for u, v, w in rest[:3]) or 'none')
        top_in = sum(w for u, v, w in back if pos[v] == 0)
        defense = ('%d of %d back-edge refs point into %s (the top layer): consistent with a plug-in/driver design' % (
            top_in, cut, nm(order[0]))) if len(order) >= 4 and cut and top_in * 2 >= cut else None
        add_lead('CYC', '|'.join(comp), 'Subsystem cycle: ' + ', '.join(nm(c) for c in comp),
                 where, evidence, defense,
                 'Do the foundation modules really need to reach up (move that code up, or move the shared type down), and are the other back edges intended?',
                 len(comp) * 10 + total / 100.0)

    # SCC: file cycles
    for comp in file_sccs:
        back, order, inner = feedback_edges(comp, cyc_edges)
        same_dir = len(set(os.path.dirname(c) for c in comp)) == 1
        sibling_only = len(set(mod[c].rsplit('::', 1)[0] for c in comp)) == 1
        defense = []
        if sibling_only:
            defense.append('all members are siblings in one module (tight but local)')
        if back and all(w <= 2 for _, _, w in back):
            defense.append('every back edge is 1-2 refs (likely type imports; cheap to untangle)')
        where = []
        for u, v, w in back[:3]:
            ln = edge_lines.get((u, v)) or [1]
            where.append(dict(file=u, line=max(1, ln[0] - 1), end=ln[-1] + 1, note='%s -> %s (%d refs)' % (short(u), short(v), w)))
        add_lead('SCC', '|'.join(comp), 'File cycle (%d files)%s' % (len(comp), ' in ' + os.path.dirname(comp[0]) if same_dir else ''),
                 where,
                 '%d files, %d edges; breaks with %d back edges (%d refs), cheapest: %s' % (
                     len(comp), len(inner), len(back), sum(w for _, _, w in back),
                     ', '.join('%s->%s (%d)' % (short(u), short(v), w) for u, v, w in back[:3])),
                 '; '.join(defense) or None,
                 'Which back edge is a real upward dependency, and where should that code live instead?',
                 len(comp) + len(inner) / 10.0 + (0 if sibling_only else 5))

    # HUB / HOT
    p_in = pct_rank({p: files[p]['fan_in'] for p in src})
    p_out = pct_rank({p: files[p]['fan_out'] for p in src})
    p_loc = pct_rank({p: files[p]['loc'] for p in src})
    p_cc = pct_rank({p: files[p]['sum_cc'] for p in src})
    p_fan = pct_rank({p: files[p]['fan_in'] + files[p]['fan_out'] for p in src})
    p_ch = pct_rank({p: files[p]['churn'] for p in src}) if churn is not None else None
    for p in src:
        f = files[p]
        f['pct'] = dict(loc=round(p_loc[p], 2), cc=round(p_cc[p], 2), fan=round(p_fan[p], 2),
                        churn=round(p_ch[p], 2) if p_ch else None)
        if p_in[p] >= 0.9 and p_out[p] >= 0.9 and p_loc[p] >= 0.75 and f['fan_in'] >= 5 and f['fan_out'] >= 5:
            add_lead('HUB', p, 'God-module candidate: ' + p, [floc(p)],
                     'fan-in %d (p%d), fan-out %d (p%d), %d LOC' % (f['fan_in'], p_in[p] * 100, f['fan_out'], p_out[p] * 100, f['loc']),
                     None,
                     'Does this file do several jobs that could be split along its dependency clusters?',
                     p_in[p] * p_out[p] * p_loc[p])
        base = (p_cc[p] + p_fan[p] + p_loc[p]) / 3
        score = base * (p_ch[p] if p_ch else 1.0)
        f['hotspot'] = round(score, 4)
    hot = sorted(src, key=lambda p: -files[p]['hotspot'])
    for p in hot[:max(cfg['per_kind'] * 2, 10)]:
        f = files[p]
        if f['loc'] < 80:
            continue
        top_fn = max(by_file.get(p, []), key=lambda x: x['cc'], default=None)
        ev = '%d LOC, churn %s, fan %d in/%d out, sum cc %d' % (
            f['loc'], ('%d commits (p%d)' % (f['churn'], p_ch[p] * 100)) if p_ch else 'n/a', f['fan_in'], f['fan_out'], f['sum_cc'])
        where = [floc(p)]
        if top_fn:
            ev += '; worst fn %s cc %d, %d lines' % (top_fn['name'], top_fn['cc'], top_fn['len'])
            where = [floc(p, top_fn['line'], top_fn['end'])]
        add_lead('HOT', p, 'Hotspot: ' + p, where, ev,
                 None,
                 'Is change here getting harder (long branchy fns, many collaborators), or is it just busy?', f['hotspot'])

    # CPX: complex functions
    cc_vals = sorted(f['cc'] for f in src_fns)
    p95 = cc_vals[int(len(cc_vals) * 0.95)] if cc_vals else 0
    cpx = [f for f in src_fns if f['cc'] >= max(p95, 10)]
    for f in cpx:
        boost = 1 + files[f['file']]['hotspot']
        add_lead('CPX', f['id'], 'Complex fn: %s' % f['id'].split('/')[-1], [floc(f['file'], f['line'], f['end'])],
                 'cc %d (repo p95 = %d), %d lines, nesting %d' % (f['cc'], p95, f['len'], f['depth']),
                 None,
                 'Can this be split into named steps, or is the branching essential state-machine logic?',
                 f['cc'] * boost)

    # CHG: hidden coupling (co-change without a static edge)
    if pairs:
        for (a, b), n in pairs.items():
            if n < cfg['cochange_min']:
                continue
            ratio = n / max(1, min(churn[a], churn[b]))
            if ratio < 0.5 or (a, b) in edges or (b, a) in edges:
                continue
            add_lead('CHG', a + '|' + b, 'Hidden coupling: %s + %s' % (short(a, 3), short(b, 3)),
                     [floc(a), floc(b)],
                     'changed together in %d commits (%.0f%% of the less-churned file), no direct import' % (n, ratio * 100),
                     None,
                     'Is there a shared concept here that should be one module or one interface?', n * ratio)

    # DUP: near-duplicate clusters
    clusters = find_dups(src_fns, cfg)
    fn_index = {f['id']: f for f in src_fns}
    for c in clusters:
        mem = c['members']
        ms = [fn_index[m] for m in mem]
        names = set(m['name'] for m in ms)
        traits = set(m['trait'] for m in ms)
        mfiles = sorted(set(m['file'] for m in ms))
        defense = []
        if len(names) == 1 and len(traits) == 1 and None not in traits:
            defense.append('every member implements %s::%s for a different type (trait boilerplate; a macro or default method may fit)' % (next(iter(traits)), next(iter(names))))
        if len(names) == 1 and len(set(m['owner'] for m in ms)) == 1 and len(mfiles) > 1 and all(PLATFORM.search(f) for f in mfiles):
            defense.append('same fn in platform-specific files: likely per-target alternatives')
        if len(set(m['file'].split('/')[0] for m in ms)) > 1:
            defense.append('members span crates; sharing may need a new dependency')
        co = 0
        if pairs:
            for a, b in combinations(mfiles, 2):
                co = max(co, pairs.get((a, b), 0))
        c['defense'] = defense
        add_lead('DUP', '|'.join(mem), 'Near-duplicate x%d: %s' % (len(ms), ', '.join(sorted(names))[:80]),
                 [floc(m['file'], m['line'], m['end']) for m in ms[:4]],
                 '%d fns, similarity %.0f%%%s, %d tokens each (avg)%s' % (
                     len(ms), c['sim'] * 100, ' (identical after renaming locals)' if c['exact'] else '',
                     sum(m['ntok'] for m in ms) // len(ms),
                     ('; member files changed together in %d commits (fixes already land twice)' % co) if co >= 2 else ''),
                 '; '.join(defense) or None,
                 'Is this the same logic written twice (extract it), or do the differences matter?',
                 c['score'] * (1 + min(co, 10) / 5.0))

    # same (file, owner, name) defined more than once = cfg/feature variants of one function
    variants = Counter((f['file'], f['owner'], f['name']) for f in src_fns)

    # WRP: wrappers and wrapper chains
    wr = {f['id']: f for f in src_fns if f['wrapper']}
    wr_kinds = Counter(f['wrapper']['kind'] for f in wr.values())
    by_name = defaultdict(list)
    for f in wr.values():
        by_name[f['name']].append(f)
    name_count = Counter(f['name'] for f in src_fns)
    chains = []
    for f in wr.values():
        chain, cur, seen = [f], f, {f['id']}
        while True:
            nxt = [g for g in by_name.get(cur['wrapper']['callee'], []) if g['id'] not in seen]
            if len(nxt) != 1 or name_count[cur['wrapper']['callee']] != 1:
                break
            cur = nxt[0]
            chain.append(cur)
            seen.add(cur['id'])
            if len(chain) > 6:
                break
        if len(chain) >= 2:
            chains.append(chain)
    chained = set()
    for ch in sorted(chains, key=lambda c: -len(c)):
        if ch[0]['id'] in chained:
            continue
        chained.update(x['id'] for x in ch)
        add_lead('WRP', ch[0]['id'], 'Wrapper chain (%d hops): %s' % (len(ch), ' -> '.join(x['name'] for x in ch) + ' -> ' + ch[-1]['wrapper']['callee']),
                 [floc(x['file'], x['line'], x['end']) for x in ch[:4]],
                 'each hop only forwards the same arguments',
                 None,
                 'Does any hop add a contract (visibility, feature gate, docs, type change), or can callers call the end directly?',
                 10 + len(ch))
    for f in wr.values():
        w = f['wrapper']
        if f['id'] in chained or w['kind'] not in ('alias', 'self_alias'):
            continue
        defense = []
        if f['vis'] == 'pub':
            defense.append('public API alias (renames or narrows a deeper API)')
        if any('inline' in a for a in f['attrs']):
            defense.append('#[inline] suggests a deliberate thin shim')
        if any(a.startswith('cfg') for a in f['attrs']):
            defense.append('cfg-gated shim')
        nv = variants[(f['file'], f['owner'], f['name'])]
        if nv > 1:
            defense.append('%d same-name variants in this file: likely a feature-gated seam (real impl vs stub)' % nv)
        add_lead('WRP', f['id'], 'Pass-through: %s -> %s%s' % (f['name'], w['receiver'], w['callee']),
                 [floc(f['file'], f['line'], f['end'])],
                 '%s forwards all %d params unchanged to %s%s' % (f['name'], w['nargs'], w['receiver'], w['callee']),
                 '; '.join(defense) or None,
                 'Does this layer earn its keep, or should callers use the target directly?',
                 (2 if f['vis'] != 'pub' else 1) + (0.5 if not defense else 0))

    # TRT: single-impl / zero-impl traits
    tdefs = defaultdict(list)
    for t in ir['traits']:
        if not t['is_test']:
            tdefs[t['name']].append(t)
    impls = defaultdict(lambda: Counter())
    for im in ir['impls']:
        k = 'blanket' if im['blanket'] else ('test' if im['is_test'] else 'src')
        impls[im['trait']][k] += 1
    impl_types = defaultdict(list)
    for im in ir['impls']:
        if not im['is_test'] and not im['blanket']:
            impl_types[im['trait']].append(im)
    idc = Counter(ir['ident_counts'])
    local_types = set(i['name'] for i in ir['items'] if i['kind'] in ('struct', 'enum', 'union', 'type'))
    for name, defs in tdefs.items():
        if len(defs) != 1:
            continue  # ambiguous name (e.g. several private `Sealed` traits)
        t = defs[0]
        c = impls.get(name, Counter())
        if c['blanket']:
            continue
        uses = idc.get(name, 0) - 1 - c['src'] - c['test']
        crate_lib = files[t['file']]['kind'] == 'lib'
        if c['src'] == 1:
            im = impl_types[name][0]
            defense = []
            if im['type'] and im['type'] not in local_types:
                defense.append('extension trait on a type not defined in this repo (%s): Rust forbids inherent impls on foreign types' % im['type'])
            if t['vis'] == 'pub' and crate_lib:
                defense.append('public trait in a library: downstream crates may implement it')
            if c['test']:
                defense.append('%d test impl(s): a test seam' % c['test'])
            add_lead('TRT', t['file'] + '::' + name, 'Single-impl trait: %s (only %s)' % (name, im['type']),
                     [floc(t['file'], t['line']), floc(im['file'], im['line'])],
                     '1 non-test impl, %d test impls, ~%d other mentions' % (c['test'], max(uses, 0)),
                     '; '.join(defense) or None,
                     'Is this abstraction used polymorphically anywhere, or is it ceremony around one type?',
                     3 - (1 if defense else 0))
        elif c['src'] == 0 and c['test'] == 0 and uses <= 0:
            add_lead('DEAD', t['file'] + '::trait::' + name, 'Unimplemented trait: ' + name, [floc(t['file'], t['line'])],
                     'no impls and no other mentions in the workspace',
                     'public trait in a library: may be for downstream users' if (t['vis'] == 'pub' and crate_lib) else None,
                     'Is anything meant to implement this, or is it leftover scaffolding?', 3)

    # DEAD: unreferenced items
    doc = Counter(ir['doc_ident_counts'])
    defs = Counter(f['name'] for f in fns) + Counter(i['name'] for i in ir['items']) + Counter(t['name'] for t in ir['traits'])
    skip_attrs = ('no_mangle', 'export_name', 'proc_macro', 'test', 'bench', 'ctor', 'wasm_bindgen', 'link_section', 'used')
    cands = []
    for f in src_fns:
        if f['trait'] or f['in_trait_def'] or f['name'] in ('main', 'new', 'drop', 'default', 'fmt'):
            continue
        if any(a.split(' ')[0] in skip_attrs or a.startswith('proc_macro') for a in f['attrs']):
            continue
        cands.append(('fn', f['name'], f['file'], f['line'], f['end'], f['vis'], f['attrs']))
    for it in ir['items']:
        if it['is_test']:
            continue
        if any(a.split(' ')[0] in skip_attrs for a in it['attrs']):
            continue
        cands.append((it['kind'], it['name'], it['file'], it['line'], None, it['vis'], it['attrs']))
    for kind, name, p, line, end, vis, attrs in cands:
        if p not in src:
            continue
        refs = idc.get(name, 0) + doc.get(name, 0) - defs.get(name, 0)
        if refs > 0:
            continue
        lib = files[p]['kind'] == 'lib'
        public = vis == 'pub'
        allowed = any('dead_code' in a for a in attrs)
        file_sil = sorted(k for k in files[p].get('allow_file', {}) if k in SILENCERS or k.startswith('unused'))
        notes = []
        if allowed:
            notes.append('#[allow(dead_code)] sits on the item itself')
        elif file_sil and not public:
            notes.append('the file silences %s, so rustc stays quiet' % ', '.join('allow(%s)' % k for k in file_sil))
        defense = []
        if public and lib:
            defense.append('public item in a library crate: may be external API (though no docs/tests/examples mention it)')
        if kind == 'fn' and variants[(p, None, name)] > 1:
            defense.append('several cfg variants of this fn exist; it may be used only in some feature combinations')
        add_lead('DEAD', '%s::%s::%s' % (p, kind, name), 'Unreferenced %s: %s' % (kind, name), [floc(p, line, end)],
                 '%s %s `%s` has no other mention anywhere in the workspace (code, tests, docs)%s' % (
                     vis or 'private', kind, name, ('; ' + '; '.join(notes)) if notes else ''),
                 '; '.join(defense) or None,
                 'Is this dead, or reached by a path the name count cannot see (macro, FFI, reflection, external user)?',
                 (2 if not public else 1) + (1 if allowed or (file_sil and not public) else 0))
    for p in sorted(files):
        f = files[p]
        if f['kind'] == 'orphan' and not f['is_test']:
            add_lead('ORPH', p, 'Orphan file: ' + p, [floc(p)],
                     'not reachable from any crate root via mod/include; it may never be compiled',
                     None,
                     'Is this file compiled at all? If not, delete it or wire it in.', 2)

    # SWL: error swallowing / panics density
    sw_total = {p: sum(files[p]['swallow'].get(k, 0) for k in SWALLOW_KEYS) for p in src}
    sw_density = {p: sw_total[p] * 1000.0 / max(files[p]['loc'], 1) for p in src}
    p_sw = pct_rank(sw_density)
    for p in sorted(src, key=lambda p: -sw_total[p] * p_sw[p])[:cfg['per_kind'] * 2]:
        if sw_total[p] < 5:
            continue
        s = files[p]['swallow']
        top = sorted(by_file.get(p, []), key=lambda f: -sum(f['swallow'].get(k, 0) for k in SWALLOW_KEYS))[:2]
        lock = s.get('lock_unwrap', 0)
        defense = []
        if lock and lock * 2 >= s.get('unwrap', 0):
            defense.append('%d of %d unwraps are on lock()/read()/write() (poison convention)' % (lock, s.get('unwrap', 0)))
        add_lead('SWL', p, 'Error swallowing / panics: ' + p, [floc(p, f['line'], f['end']) for f in top],
                 ', '.join('%s %d' % (k, s[k]) for k in SWALLOW_KEYS + ('lock_unwrap',) if s.get(k)) +
                 ' (%.1f per kLOC, p%d)' % (sw_density[p], p_sw[p] * 100),
                 '; '.join(defense) or None,
                 'Which of these can actually fail at runtime, and what should happen when they do?',
                 sw_total[p] * p_sw[p])

    # ALW: lint silencers
    for p in src:
        a = files[p]['allow']
        n = sum(v for k, v in a.items() if k in SILENCERS or k.startswith('unused'))
        if n >= cfg['allow_min']:
            add_lead('ALW', p, 'Lint silencers: ' + p, [floc(p)],
                     ', '.join('allow(%s) x%d' % (k, v) for k, v in sorted(a.items()) if k in SILENCERS or k.startswith('unused')),
                     None,
                     'Is each silencer covering a real cfg combination, or hiding code nobody uses?', n)

    # suppressions
    acc_keys = {a['key'] for a in (accepted or []) if 'key' in a}
    suppressed = [l for l in leads if l['key'] in acc_keys]
    leads = [l for l in leads if l['key'] not in acc_keys]
    leads.sort(key=lambda l: (KIND_PRIORITY.index(l['kind']), -l['score'], l['id']))

    health = dict(
        subsystem_cycles=len(sub_sccs), file_cycles=len(file_sccs),
        largest_file_cycle=max((len(c) for c in file_sccs), default=0),
        god_modules=sum(1 for l in leads if l['kind'] == 'HUB'),
        hidden_couplings=sum(1 for l in leads if l['kind'] == 'CHG'),
        complex_fns=len(cpx),
        dup_clusters=len(clusters), dup_fns=sum(len(c['members']) for c in clusters),
        wrappers=sum(wr_kinds[k] for k in ('alias', 'self_alias')), wrapper_chains=len([1 for l in leads if l['kind'] == 'WRP' and 'chain' in l['title']]),
        trait_delegations=wr_kinds['trait_delegate'], field_delegations=wr_kinds['field_delegate'],
        single_impl_traits=sum(1 for l in leads if l['kind'] == 'TRT'),
        unreferenced=sum(1 for l in leads if l['kind'] == 'DEAD'),
        orphan_files=sum(1 for l in leads if l['kind'] == 'ORPH'),
        swallow_per_kloc=round(sum(sw_total.values()) * 1000.0 / max(1, sum(files[p]['loc'] for p in src)), 2),
        silencers=sum(sum(v for k, v in files[p]['allow'].items() if k in SILENCERS or k.startswith('unused')) for p in src),
    )
    summary = dict(
        language=ir['language'], files=len(files), src_files=len(src), loc=sum(files[p]['loc'] for p in src),
        fns=len(fns), src_fns=len(src_fns), crates=ir['crates'], churn_months=cfg['churn_months'] if churn is not None else None,
        commits_in_window=commits, suppressed=len(suppressed),
    )
    return dict(
        meta=dict(tool='slopgraph', version=VERSION, repo=os.path.basename(repo), head=head,
                  generated=datetime.date.today().isoformat()),
        summary=summary, health=health,
        crate_edges=ir['crate_edges'],
        files=[files[p] for p in sorted(files)],
        edges=[dict(src=u, dst=v, refs=w, lines=edge_lines.get((u, v), [])) for (u, v), w in sorted(edges.items())],
        cycle_edges=[[u, v] for (u, v) in sorted(cyc_edges)],
        subsystems=[dict(name=s, loc=sub_loc[s], fan_in=sub_in[s], fan_out=sub_out[s]) for s in sub_nodes],
        subsystem_edges=[dict(src=u, dst=v, refs=w) for (u, v), w in sorted(sub_edges.items())],
        subsystem_cycles=sub_sccs, file_cycles=file_sccs,
        dup_clusters=clusters,
        fns=[{k: f[k] for k in ('id', 'file', 'name', 'owner', 'trait', 'vis', 'line', 'end', 'len', 'cc', 'depth',
                                 'ntok', 'fp', 'wrapper', 'swallow', 'is_test')} for f in fns if not f['is_test']],
        leads=leads, suppressed=[l['id'] for l in suppressed],
    )


def find_dups(src_fns, cfg):
    minimum, thr = cfg['dup_min_tokens'], cfg['dup_threshold']
    cand = [f for f in src_fns if f['ntok'] >= minimum]
    post = defaultdict(list)
    for i, f in enumerate(cand):
        for s in f['shingles']:
            post[s].append(i)
    shared = defaultdict(Counter)
    for s, lst in post.items():
        if len(lst) < 2 or len(lst) > 60:
            continue
        for a, b in combinations(lst, 2):
            shared[a][b] += 1
    parent = list(range(len(cand)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    pair_sim = {}
    for a, cnt in shared.items():
        A = cand[a]['shingles']
        for b, n in cnt.items():
            B = cand[b]['shingles']
            if n < 0.5 * min(len(A), len(B)):
                continue
            fa, fb = cand[a], cand[b]
            if fa['file'] == fb['file'] and fa['name'] == fb['name']:
                continue  # cfg variants of one fn
            j = len(A & B) / max(1, len(A | B))
            if j >= thr:
                pair_sim[(a, b)] = j
                parent[find(a)] = find(b)
    members = defaultdict(set)
    for (a, b) in pair_sim:
        members[find(a)].update((a, b))
    out = []
    for root, ms in members.items():
        ms = sorted(ms, key=lambda i: cand[i]['id'])
        sims = [s for (a, b), s in pair_sim.items() if a in ms and b in ms]
        sim = sum(sims) / len(sims)
        exact = len(set(cand[i]['fp'] for i in ms)) == 1
        score = sum(cand[i]['ntok'] for i in ms) * sim / 100.0
        names = set(cand[i]['name'] for i in ms)
        traits = set(cand[i]['trait'] for i in ms)
        if len(names) == 1 and len(traits) == 1 and None not in traits:
            score *= 0.3
        mf = set(cand[i]['file'] for i in ms)
        if len(names) == 1 and len(set(cand[i]['owner'] for i in ms)) == 1 and all(PLATFORM.search(f) for f in mf):
            score *= 0.3
        out.append(dict(members=[cand[i]['id'] for i in ms], sim=round(sim, 3), exact=exact, score=round(score, 3)))
    out.sort(key=lambda c: (-c['score'], c['members'][0]))
    return out


# ------------------------------------------------------------------ rendering

def render_map(g, baseline=None, per_kind=5):
    s, h = g['summary'], g['health']
    out = []
    out.append('# slopgraph map: %s @ %s (%s)' % (g['meta']['repo'], g['meta']['head'], g['meta']['generated']))
    crates = [c['name'] for c in s['crates'] if not c['aux']]
    aux = [c['name'] for c in s['crates'] if c['aux']]
    out.append('%s | %d src files, %s LOC, %d src fns | crates: %s%s' % (
        s['language'], s['src_files'], format(s['loc'], ','), s['src_fns'], ', '.join(crates),
        (' (+%d test/aux: %s)' % (len(aux), ', '.join(aux))) if aux else ''))
    out.append('Scale: every score is a percentile within this repo%s. Churn window: %s.%s' % (
        '; deltas are vs baseline ' + baseline['meta']['head'] if baseline else '',
        ('%d months, %d commits' % (s['churn_months'], s['commits_in_window'])) if s['churn_months'] else 'no git history',
        (' %d leads suppressed via accepted.json.' % s['suppressed']) if s['suppressed'] else ''))
    out.append('')
    out.append('## Health')

    def hv(k):
        v = h[k]
        if baseline and k in baseline['health'] and baseline['health'][k] != v:
            return '%s (was %s)' % (v, baseline['health'][k])
        return str(v)
    out.append('- spaghetti: subsystem cycles %s, file cycles %s (largest %s), god modules %s, hidden couplings %s, complex fns %s' % (
        hv('subsystem_cycles'), hv('file_cycles'), hv('largest_file_cycle'), hv('god_modules'), hv('hidden_couplings'), hv('complex_fns')))
    out.append('- slop: dup clusters %s (%s fns), pass-through wrappers %s (chains %s), single-impl traits %s, unreferenced %s, orphan files %s, swallow/panic per kLOC %s, lint silencers %s' % (
        hv('dup_clusters'), hv('dup_fns'), hv('wrappers'), hv('wrapper_chains'), hv('single_impl_traits'), hv('unreferenced'),
        hv('orphan_files'), hv('swallow_per_kloc'), hv('silencers')))
    out.append('- context (not leads): %d trait-impl delegations, %d field delegations (newtype forwarding)' % (
        h['trait_delegations'], h['field_delegations']))
    out.append('')
    if g['crate_edges']:
        out.append('## L1 crates')
        ce = defaultdict(list)
        for e in g['crate_edges']:
            if not e['dev']:
                ce[e['src']].append(e['dst'])
        aux_set = set(aux)
        lines = ['%s -> %s' % (k, ', '.join(sorted(v))) for k, v in sorted(ce.items()) if k not in aux_set]
        out.append('; '.join(lines) if lines else '(no internal crate deps)')
        out.append('')
    out.append('## L2 subsystems (top by size; in/out = distinct subsystem deps)')
    subs = sorted(g['subsystems'], key=lambda x: -x['loc'])[:12]
    out.append(', '.join('%s %s LOC in%d/out%d' % (x['name'], format(x['loc'], ','), x['fan_in'], x['fan_out']) for x in subs))
    if g['subsystem_cycles']:
        for comp in g['subsystem_cycles']:
            out.append('- cycle: ' + ' <-> '.join(comp))
    else:
        out.append('- no subsystem cycles')
    out.append('')
    leads = g['leads']
    by_kind = defaultdict(list)
    for l in leads:
        by_kind[l['kind']].append(l)
    out.append('## Start here')
    picks = []
    for k in KIND_PRIORITY:
        if by_kind.get(k):
            picks.append(by_kind[k][0])
        if len(picks) >= 6:
            break
    for l in picks:
        out.append('- %s %s' % (l['id'], l['title']))
    out.append('')
    out.append('## Leads (run `slopgraph.py show <ID>` to print only the cited code)')
    for tier in ('spaghetti', 'slop'):
        out.append('### ' + tier.capitalize())
        for k in KIND_PRIORITY:
            if KIND_TIER[k] != tier or not by_kind.get(k):
                continue
            ls = by_kind[k]
            out.append('%s (%d) | standing defense: %s' % (k, len(ls), KIND_DEFENSE[k]))
            for l in ls[:per_kind]:
                loc = l['where'][0] if l['where'] else None
                locs = ('%s:%s' % (loc['file'], loc['line'])) if loc else ''
                if len(l['where']) > 1:
                    locs += ' (+%d)' % (len(l['where']) - 1)
                out.append('- **%s** %s | %s | %s' % (l['id'], l['title'], locs, l['evidence']))
                if l['defense']:
                    out.append('  - specific defense: ' + l['defense'])
            if len(ls) > per_kind:
                out.append('  - +%d more %s leads in graph.json' % (len(ls) - per_kind, k))
    return '\n'.join(out) + '\n'


# ------------------------------------------------------------------ diff

def diff(base, head, changed=None):
    def inside(p):
        return changed is None or p in changed

    findings = []

    def add(kind, blocking, text, where=None):
        findings.append(dict(kind=kind, blocking=blocking, text=text, where=where or []))

    # cycles
    def scc_index(sccs):
        idx = {}
        for n, c in enumerate(sccs):
            for m in c:
                idx[m] = n
        return idx
    b_edges = set(map(tuple, base['cycle_edges']))
    h_idx, b_idx = scc_index(head['file_cycles']), scc_index(base['file_cycles'])
    new_by_comp = defaultdict(list)
    for u, v in map(tuple, head['cycle_edges']):
        if (u, v) in b_edges or u not in h_idx or h_idx.get(u) != h_idx.get(v):
            continue
        new_by_comp[h_idx[u]].append((u, v))
    for n, new_edges in sorted(new_by_comp.items()):
        comp = head['file_cycles'][n]
        es = ', '.join('%s -> %s' % (u, v) for u, v in new_edges[:4])
        if all(m in b_idx for m in comp) and len(set(b_idx[m] for m in comp)) == 1:
            add('cycle-tangle', False, '%d new edge(s) inside an existing %d-file cycle: %s' % (len(new_edges), len(comp), es),
                sorted(set(u for u, _ in new_edges)))
        else:
            add('new-cycle', True, '%d-file cycle %s: %s' % (
                len(comp), 'formed' if not any(m in b_idx for m in comp) else 'grew',
                es + (' (+%d more edges)' % (len(new_edges) - 4) if len(new_edges) > 4 else '')),
                sorted(set(u for u, _ in new_edges)))
    b_sub = set('|'.join(c) for c in base['subsystem_cycles'])
    for comp in head['subsystem_cycles']:
        if '|'.join(comp) not in b_sub:
            add('new-cycle', True, 'subsystem cycle changed or appeared: ' + ' <-> '.join(comp))
    # dups
    b_dup = set(m for c in base['dup_clusters'] for m in c['members'])
    for c in head['dup_clusters']:
        new = [m for m in c['members'] if m not in b_dup]
        if new and any(inside(m.split('::')[0]) for m in new):
            add('new-dup', True, '%s now duplicates %s (%.0f%% similar)' % (
                ', '.join(new), ', '.join(m for m in c['members'] if m not in new)[:200] or 'each other', c['sim'] * 100),
                [m.split('::')[0] for m in new])
    # function-level
    bf = {f['id']: f for f in base['fns']}
    for f in head['fns']:
        if not inside(f['file']):
            continue
        o = bf.get(f['id'])
        w = f['wrapper']
        if w and w['kind'] in ('alias', 'self_alias') and not (o and o['wrapper']):
            add('new-wrapper', False, '%s:%d `%s` only forwards to %s%s' % (f['file'], f['line'], f['name'], w['receiver'], w['callee']), [f['file']])
        sw_new = sum(f['swallow'].get(k, 0) for k in SWALLOW_KEYS)
        sw_old = sum(o['swallow'].get(k, 0) for k in SWALLOW_KEYS) if o else 0
        if sw_new > sw_old:
            add('more-swallowing', False, '%s:%d `%s` %+d unwrap/expect/let _/stub (%d total)' % (
                f['file'], f['line'], f['name'], sw_new - sw_old, sw_new), [f['file']])
        if o and f['cc'] >= o['cc'] + 5:
            add('complexity-up', False, '%s:%d `%s` cc %d -> %d' % (f['file'], f['line'], f['name'], o['cc'], f['cc']), [f['file']])
        elif not o and f['cc'] >= 15:
            add('complexity-up', False, '%s:%d new fn `%s` has cc %d' % (f['file'], f['line'], f['name'], f['cc']), [f['file']])
    # file-level
    bfile = {f['path']: f for f in base['files']}
    for f in head['files']:
        if f['is_test'] or not inside(f['path']):
            continue
        o = bfile.get(f['path'])
        if o and not o['is_test'] and f.get('fan_out', 0) >= o.get('fan_out', 0) + 3:
            add('coupling-up', False, '%s fan-out %d -> %d' % (f['path'], o['fan_out'], f['fan_out']), [f['path']])
        ns = sum(v for k, v in f['allow'].items() if k in SILENCERS or k.startswith('unused'))
        os_ = sum(v for k, v in (o or {}).get('allow', {}).items() if k in SILENCERS or k.startswith('unused'))
        if ns > os_:
            add('new-silencer', False, '%s +%d allow(dead_code/unused*)' % (f['path'], ns - os_), [f['path']])
    # lead-level novelties (traits, dead, orphans)
    b_keys = set(l['key'] for l in base['leads'])
    for l in head['leads']:
        if l['kind'] in ('TRT', 'DEAD', 'ORPH') and l['key'] not in b_keys and any(inside(w['file']) for w in l['where']):
            add({'TRT': 'new-single-impl-trait', 'DEAD': 'new-unreferenced', 'ORPH': 'new-orphan'}[l['kind']], False,
                '%s %s' % (l['id'], l['title']), [w['file'] for w in l['where']])
    git_only = ('hidden_couplings',) if not base['summary'].get('churn_months') or not head['summary'].get('churn_months') else ()
    hd = {k: (base['health'].get(k), v) for k, v in head['health'].items()
          if base['health'].get(k) != v and k not in git_only}
    touched = sorted(set(l['id'] for l in head['leads'] if any(inside(w['file']) for w in l['where'])))
    return dict(base=base['meta']['head'], head=head['meta']['head'], changed=sorted(changed) if changed is not None else None,
                findings=findings, health_delta=hd, leads_touching_change=touched)


def render_delta(d, fail_on):
    blocking = [f for f in d['findings'] if f['kind'] in fail_on]
    advisory = [f for f in d['findings'] if f['kind'] not in fail_on]
    out = ['## slopgraph diff: %s -> %s%s' % (d['base'], d['head'], (' (%d files changed)' % len(d['changed'])) if d['changed'] is not None else '')]
    out.append('**Verdict: %s**' % ('%d blocking, %d advisory' % (len(blocking), len(advisory)) if blocking else
                                    'no blocking regressions, %d advisory' % len(advisory)))
    if d['health_delta']:
        out.append('Health: ' + ', '.join('%s %s -> %s' % (k, a, b) for k, (a, b) in sorted(d['health_delta'].items())))
    for title, items in (('Blocking', blocking), ('Advisory', advisory)):
        if not items:
            continue
        out.append('### ' + title)
        by = defaultdict(list)
        for f in items:
            by[f['kind']].append(f)
        for k in sorted(by):
            for f in by[k][:15]:
                out.append('- %s: %s' % (k, f['text']))
            if len(by[k]) > 15:
                out.append('- %s: +%d more' % (k, len(by[k]) - 15))
    if d['leads_touching_change']:
        out.append('### Leads in changed files (for the LLM pass: `slopgraph.py show <ID>`)')
        out.append(', '.join(d['leads_touching_change'][:30]))
    return '\n'.join(out) + '\n'


# ------------------------------------------------------------------ commands

def outdir(repo, out=None):
    d = out or os.path.join(repo, '.slopgraph')
    os.makedirs(d, exist_ok=True)
    return d


def write_json(path, data):
    with open(path, 'w') as fh:
        json.dump(data, fh, indent=1, sort_keys=False, default=list)


def cmd_scan(args, init=False):
    repo = os.path.abspath(args.repo)
    cfg = load_config(repo)
    g = scan(repo, cfg, load_accepted(repo))
    d = outdir(repo, args.out)
    baseline = None
    bpath = os.path.join(d, 'baseline.json')
    if not init and os.path.exists(bpath):
        with open(bpath) as fh:
            baseline = json.load(fh)
    write_json(os.path.join(d, 'graph.json'), g)
    m = render_map(g, baseline, cfg['per_kind'])
    with open(os.path.join(d, 'map.md'), 'w') as fh:
        fh.write(m)
    if init:
        write_json(bpath, g)
        cpath = os.path.join(d, 'config.json')
        if not os.path.exists(cpath):
            write_json(cpath, DEFAULT_CONFIG)
        apath = os.path.join(d, 'accepted.json')
        if not os.path.exists(apath):
            write_json(apath, [])
    sys.stdout.write(m)
    sys.stderr.write('\nwrote %s/{map.md,graph.json%s} (%d bytes map)\n' % (d, ',baseline.json,config.json,accepted.json' if init else '', len(m)))


def cmd_diff(args):
    repo = os.path.abspath(args.repo)
    cfg = load_config(repo)
    accepted = load_accepted(repo)
    head = scan(repo, cfg, accepted)
    changed = None
    if args.base_ref:
        mb = (git(repo, 'merge-base', args.base_ref, 'HEAD') or '').strip() or args.base_ref
        names = git(repo, 'diff', '--name-only', mb)
        changed = set(n for n in (names or '').splitlines() if n)
        untracked = git(repo, 'ls-files', '--others', '--exclude-standard')
        changed |= set(n for n in (untracked or '').splitlines() if n)
        changed = set(n for n in changed if not n.startswith('.slopgraph/'))
        tmp = tempfile.mkdtemp(prefix='slopgraph-base-')
        wt = os.path.join(tmp, 'wt')
        try:
            if git(repo, 'worktree', 'add', '--detach', '-q', wt, mb) is None:
                sys.exit('slopgraph: could not check out %s (is the history fetched? use fetch-depth: 0 in CI)' % args.base_ref)
            base = scan(wt, cfg, accepted, with_git=False)
            base['meta']['head'] = mb[:9]
        finally:
            git(repo, 'worktree', 'remove', '--force', wt)
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        bpath = args.baseline or os.path.join(repo, '.slopgraph', 'baseline.json')
        if not os.path.exists(bpath):
            sys.exit('slopgraph: no baseline; run `init` first or pass --base-ref')
        with open(bpath) as fh:
            base = json.load(fh)
        names = git(repo, 'diff', '--name-only', base['meta']['head'])
        if names is not None:
            untracked = git(repo, 'ls-files', '--others', '--exclude-standard') or ''
            changed = set(n for n in (names + '\n' + untracked).splitlines() if n and not n.startswith('.slopgraph/'))
    d = diff(base, head, changed)
    fail_on = args.fail_on.split(',') if args.fail_on else cfg['fail_on']
    md = render_delta(d, fail_on)
    od = outdir(repo, args.out)
    write_json(os.path.join(od, 'delta.json'), d)
    write_json(os.path.join(od, 'graph.json'), head)
    with open(os.path.join(od, 'delta.md'), 'w') as fh:
        fh.write(md)
    sys.stdout.write(md)
    if any(f['kind'] in fail_on for f in d['findings']):
        sys.exit(1)


def cmd_show(args):
    repo = os.path.abspath(args.repo)
    gp = args.graph or os.path.join(repo, '.slopgraph', 'graph.json')
    with open(gp) as fh:
        g = json.load(fh)
    lead = next((l for l in g['leads'] if l['id'] == args.lead_id), None)
    if not lead:
        sys.exit('slopgraph: lead %s not found in %s' % (args.lead_id, gp))
    print('%s %s\nevidence: %s' % (lead['id'], lead['title'], lead['evidence']))
    print('standing defense: ' + KIND_DEFENSE[lead['kind']])
    if lead['defense']:
        print('specific defense: ' + lead['defense'])
    print('question: ' + lead['question'])
    for w in lead['where']:
        path = os.path.join(repo, w['file'])
        try:
            with open(path, encoding='utf-8', errors='replace') as fh:
                lines = fh.read().splitlines()
        except OSError:
            print('\n--- %s (unreadable)' % w['file'])
            continue
        start = max(1, (w.get('line') or 1) - 2)
        end = w.get('end') or min(len(lines), (w.get('line') or 1) + 25)
        cap = start + args.max_lines - 1
        print('\n--- %s:%d-%d %s' % (w['file'], start, end, w.get('note') or ''))
        for n in range(start, min(end, cap) + 1):
            if n <= len(lines):
                print('%5d  %s' % (n, lines[n - 1]))
        if end > cap:
            print('       ... %d more lines (raise --max-lines to see them)' % (end - cap))


def cmd_accept(args):
    repo = os.path.abspath(args.repo)
    gp = os.path.join(repo, '.slopgraph', 'graph.json')
    with open(gp) as fh:
        g = json.load(fh)
    lead = next((l for l in g['leads'] if l['id'] == args.lead_id), None)
    if not lead:
        sys.exit('slopgraph: lead %s not found' % args.lead_id)
    acc = load_accepted(repo)
    acc.append(dict(id=lead['id'], key=lead['key'], kind=lead['kind'], title=lead['title'], reason=args.reason,
                    date=datetime.date.today().isoformat()))
    write_json(os.path.join(outdir(repo), 'accepted.json'), acc)
    print('accepted %s: %s' % (lead['id'], args.reason))


def main():
    if sys.version_info < (3, 11):
        sys.exit('slopgraph needs Python 3.11+ (for tomllib); found %d.%d' % sys.version_info[:2])
    if hasattr(signal, 'SIGPIPE'):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # quiet when piped into head
    ap = argparse.ArgumentParser(prog='slopgraph', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('init', 'scan'):
        p = sub.add_parser(name)
        p.add_argument('repo', nargs='?', default='.')
        p.add_argument('--out')
    p = sub.add_parser('diff')
    p.add_argument('repo', nargs='?', default='.')
    p.add_argument('--base-ref')
    p.add_argument('--baseline')
    p.add_argument('--fail-on', help='comma list, e.g. new-cycle,new-dup (default from config)')
    p.add_argument('--out')
    p = sub.add_parser('show')
    p.add_argument('lead_id')
    p.add_argument('--repo', default='.')
    p.add_argument('--graph')
    p.add_argument('--max-lines', type=int, default=80)
    p = sub.add_parser('accept')
    p.add_argument('lead_id')
    p.add_argument('--reason', required=True)
    p.add_argument('--repo', default='.')
    a = ap.parse_args()
    if a.cmd in ('init', 'scan'):
        cmd_scan(a, init=a.cmd == 'init')
    elif a.cmd == 'diff':
        cmd_diff(a)
    elif a.cmd == 'show':
        cmd_show(a)
    elif a.cmd == 'accept':
        cmd_accept(a)


if __name__ == '__main__':
    main()
