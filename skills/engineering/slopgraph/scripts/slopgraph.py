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
from collections import Counter, defaultdict, namedtuple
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
# Fixed heuristics (the ones a repo might reasonably tune live in DEFAULT_CONFIG).
MAX_COMMIT_FILES = 12     # a bigger commit (rename, reformat) says little about which files belong together
MAX_SHARED_SHINGLE = 60   # a token shingle in more functions than this is boilerplate, not evidence of copying
MAX_WRAPPER_CHAIN = 6     # stop following a wrapper chain after this many hops
HOTSPOT_MIN_LOC = 80      # smaller files are not worth a hotspot lead
SWALLOW_MIN = 5           # fewer swallowed errors than this in a file is noise
NEW_FN_MAX_CC = 15        # a new function more complex than this is flagged in diffs
CC_JUMP = 5               # an existing function gaining this much complexity is flagged
FAN_OUT_JUMP = 3          # a file gaining this many dependencies is flagged


# ------------------------------------------------------------------ utils

def read_json(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def write_json(path, data):
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, indent=1, default=list)


def load_config(repo):
    cfg = dict(DEFAULT_CONFIG)
    p = os.path.join(repo, '.slopgraph', 'config.json')
    if os.path.exists(p):
        cfg.update(read_json(p))
    return cfg


def load_accepted(repo):
    p = os.path.join(repo, '.slopgraph', 'accepted.json')
    return read_json(p) if os.path.exists(p) else []


def git(repo, *args):
    """Run a git command; return its stdout, or None if git is missing or the command failed."""
    try:
        r = subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None
    except FileNotFoundError:
        return None


def is_silencer(name):
    return name in SILENCERS or name.startswith('unused')


def silencer_count(allow):
    return sum(n for name, n in allow.items() if is_silencer(name))


def swallow_count(counts):
    return sum(counts.get(k, 0) for k in SWALLOW_KEYS)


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
        if 2 <= len(fs) <= MAX_COMMIT_FILES:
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


class ModuleGraph:
    """Dependencies between source files, and between the subsystems they form."""

    def __init__(self, files, src, ir_edges):
        self.edges, self.edge_lines = {}, {}
        for e in ir_edges:
            if e['src'] in src and e['dst'] in src:
                self.edges[(e['src'], e['dst'])] = e['refs']
                self.edge_lines[(e['src'], e['dst'])] = e.get('lines') or []
        self.fan_in, self.fan_out = Counter(), Counter()
        for (u, v) in self.edges:
            self.fan_out[u] += 1
            self.fan_in[v] += 1
        self.mod = {p: files[p]['module'] for p in src}
        # cycle edges ignore parent->child (a parent re-exporting its children is containment, not coupling)
        self.cyc_edges = {(u, v): w for (u, v), w in self.edges.items()
                          if not is_ancestor(self.mod[u], self.mod[v]) and self.mod[u] != self.mod[v]}
        adj = defaultdict(set)
        for (u, v) in self.cyc_edges:
            adj[u].add(v)
        self.file_sccs = tarjan(sorted(src), adj)

        self.sub_of = {p: subsystem(self.mod[p]) for p in src}
        self.sub_edges = Counter()
        for (u, v), w in self.edges.items():
            su, sv = self.sub_of[u], self.sub_of[v]
            if su != sv and not is_ancestor(su, sv):
                self.sub_edges[(su, sv)] += w
        self.sub_nodes = sorted(set(self.sub_of.values()))
        sadj = defaultdict(set)
        for (u, v) in self.sub_edges:
            sadj[u].add(v)
        self.sub_sccs = tarjan(self.sub_nodes, sadj)
        self.sub_loc = Counter()
        for p in src:
            self.sub_loc[self.sub_of[p]] += files[p]['loc']
        self.sub_in, self.sub_out = Counter(), Counter()
        for (u, v) in self.sub_edges:
            self.sub_out[u] += 1
            self.sub_in[v] += 1


class Facts:
    """What the lead detectors read: the IR, per-file metrics, the module graph and git history."""

    def __init__(self, ir, cfg, src, churn, pairs):
        self.ir, self.cfg, self.src, self.churn, self.pairs = ir, cfg, src, churn, pairs
        self.files = {f['path']: f for f in ir['files']}
        self.fns = ir['fns']
        self.src_fns = [fn for fn in self.fns if not fn['is_test']]
        self.by_file = defaultdict(list)
        for fn in self.src_fns:
            self.by_file[fn['file']].append(fn)
        for p in src:
            info = self.files[p]
            fns = self.by_file.get(p, [])
            info['n_fns'] = len(fns)
            info['sum_cc'] = sum(fn['cc'] - 1 for fn in fns)
            info['max_cc'] = max((fn['cc'] for fn in fns), default=0)
            info['max_len'] = max((fn['len'] for fn in fns), default=0)
            swallowed = Counter()
            for fn in fns:
                swallowed.update(fn['swallow'])
            info['swallow'] = dict(swallowed)
            info['churn'] = churn.get(p, 0) if churn is not None else None

        self.graph = ModuleGraph(self.files, src, ir['edges'])
        for p in src:
            self.files[p]['fan_in'] = self.graph.fan_in.get(p, 0)
            self.files[p]['fan_out'] = self.graph.fan_out.get(p, 0)

        # same (file, owner, name) defined more than once = cfg/feature variants of one function
        self.variants = Counter((fn['file'], fn['owner'], fn['name']) for fn in self.src_fns)


def make_lead(kind, key, title, where, evidence, defense, question, score):
    return dict(id=lead_id(kind, key), kind=kind, tier=KIND_TIER[kind], key=key, title=title,
                where=where, evidence=evidence, defense=defense, question=question, score=round(score, 4))


def cite(p, line=1, end=None):
    return dict(file=p, line=line, end=end)


def leaf(module):
    return module.split('::')[-1]


def cycle_leads(facts):
    """CYC: subsystem cycles."""
    graph = facts.graph
    for comp in graph.sub_sccs:
        back, order, inner = feedback_edges(comp, graph.sub_edges)
        pos = {n: i for i, n in enumerate(order)}
        floor = len(order) * 2 // 3
        # A foundation (bottom third of the layering) reaching up is the suspicious kind of back edge;
        # edges into the top layer are often the framework's intended plug-in direction.
        found = [(u, v, w) for u, v, w in back if pos[u] >= floor]
        rest = [(u, v, w) for u, v, w in back if pos[u] < floor]
        where = []
        for (u, v, _) in (found + rest)[:4]:
            fe = sorted(((a, b, n) for (a, b), n in graph.edges.items()
                         if graph.sub_of[a] == u and graph.sub_of[b] == v), key=lambda x: x[2])
            if fe:
                a, b, n = fe[0]
                ln = graph.edge_lines.get((a, b)) or [1]
                where.append(dict(file=a, line=max(1, ln[0] - 1), end=ln[-1] + 1, note='%s -> %s (%d refs)' % (short(a), short(b), n)))
        total = sum(inner.values())
        cut = sum(w for _, _, w in back)
        evidence = '%d subsystems, %d cross refs. Layering (top->bottom): %s. Back edges: %d (%d refs). Foundations reaching up: %s. Other cheapest: %s' % (
            len(comp), total, ' > '.join(leaf(c) for c in order), len(back), cut,
            ', '.join('%s->%s (%d)' % (leaf(u), leaf(v), w) for u, v, w in found[:5]) or 'none',
            ', '.join('%s->%s (%d)' % (leaf(u), leaf(v), w) for u, v, w in rest[:3]) or 'none')
        top_in = sum(w for u, v, w in back if pos[v] == 0)
        defense = ('%d of %d back-edge refs point into %s (the top layer): consistent with a plug-in/driver design' % (
            top_in, cut, leaf(order[0]))) if len(order) >= 4 and cut and top_in * 2 >= cut else None
        yield make_lead('CYC', '|'.join(comp), 'Subsystem cycle: ' + ', '.join(leaf(c) for c in comp),
                        where, evidence, defense,
                        'Do the foundation modules really need to reach up (move that code up, or move the shared type down), and are the other back edges intended?',
                        len(comp) * 10 + total / 100.0)


def file_cycle_leads(facts):
    """SCC: file cycles."""
    graph = facts.graph
    for comp in graph.file_sccs:
        back, order, inner = feedback_edges(comp, graph.cyc_edges)
        same_dir = len(set(os.path.dirname(c) for c in comp)) == 1
        sibling_only = len(set(graph.mod[c].rsplit('::', 1)[0] for c in comp)) == 1
        defense = []
        if sibling_only:
            defense.append('all members are siblings in one module (tight but local)')
        if back and all(w <= 2 for _, _, w in back):
            defense.append('every back edge is 1-2 refs (likely type imports; cheap to untangle)')
        where = []
        for u, v, w in back[:3]:
            ln = graph.edge_lines.get((u, v)) or [1]
            where.append(dict(file=u, line=max(1, ln[0] - 1), end=ln[-1] + 1, note='%s -> %s (%d refs)' % (short(u), short(v), w)))
        yield make_lead('SCC', '|'.join(comp), 'File cycle (%d files)%s' % (len(comp), ' in ' + os.path.dirname(comp[0]) if same_dir else ''),
                        where,
                        '%d files, %d edges; breaks with %d back edges (%d refs), cheapest: %s' % (
                            len(comp), len(inner), len(back), sum(w for _, _, w in back),
                            ', '.join('%s->%s (%d)' % (short(u), short(v), w) for u, v, w in back[:3])),
                        '; '.join(defense) or None,
                        'Which back edge is a real upward dependency, and where should that code live instead?',
                        len(comp) + len(inner) / 10.0 + (0 if sibling_only else 5))


Ranks = namedtuple('Ranks', 'fan_in fan_out loc churn')


def rank_files(facts):
    """Percentile-rank each source file within the repo and record its rank and hotspot score."""
    files, src, churn = facts.files, facts.src, facts.churn
    p_in = pct_rank({p: files[p]['fan_in'] for p in src})
    p_out = pct_rank({p: files[p]['fan_out'] for p in src})
    p_loc = pct_rank({p: files[p]['loc'] for p in src})
    p_cc = pct_rank({p: files[p]['sum_cc'] for p in src})
    p_fan = pct_rank({p: files[p]['fan_in'] + files[p]['fan_out'] for p in src})
    p_ch = pct_rank({p: files[p]['churn'] for p in src}) if churn is not None else None
    for p in src:
        info = files[p]
        info['pct'] = dict(loc=round(p_loc[p], 2), cc=round(p_cc[p], 2), fan=round(p_fan[p], 2),
                           churn=round(p_ch[p], 2) if p_ch else None)
        base = (p_cc[p] + p_fan[p] + p_loc[p]) / 3
        info['hotspot'] = round(base * (p_ch[p] if p_ch else 1.0), 4)
    return Ranks(p_in, p_out, p_loc, p_ch)


def hub_leads(facts, ranks):
    """HUB: god-module candidates."""
    files = facts.files
    for p in facts.src:
        info = files[p]
        if ranks.fan_in[p] >= 0.9 and ranks.fan_out[p] >= 0.9 and ranks.loc[p] >= 0.75 and info['fan_in'] >= 5 and info['fan_out'] >= 5:
            yield make_lead('HUB', p, 'God-module candidate: ' + p, [cite(p)],
                            'fan-in %d (p%d), fan-out %d (p%d), %d LOC' % (
                                info['fan_in'], ranks.fan_in[p] * 100, info['fan_out'], ranks.fan_out[p] * 100, info['loc']),
                            None,
                            'Does this file do several jobs that could be split along its dependency clusters?',
                            ranks.fan_in[p] * ranks.fan_out[p] * ranks.loc[p])


def hotspot_leads(facts, ranks):
    """HOT: large, branchy, well-connected files that also churn."""
    files, by_file = facts.files, facts.by_file
    hot = sorted(facts.src, key=lambda p: -files[p]['hotspot'])
    for p in hot[:max(facts.cfg['per_kind'] * 2, 10)]:
        info = files[p]
        if info['loc'] < HOTSPOT_MIN_LOC:
            continue
        top_fn = max(by_file.get(p, []), key=lambda fn: fn['cc'], default=None)
        ev = '%d LOC, churn %s, fan %d in/%d out, sum cc %d' % (
            info['loc'], ('%d commits (p%d)' % (info['churn'], ranks.churn[p] * 100)) if ranks.churn else 'n/a',
            info['fan_in'], info['fan_out'], info['sum_cc'])
        where = [cite(p)]
        if top_fn:
            ev += '; worst fn %s cc %d, %d lines' % (top_fn['name'], top_fn['cc'], top_fn['len'])
            where = [cite(p, top_fn['line'], top_fn['end'])]
        yield make_lead('HOT', p, 'Hotspot: ' + p, where, ev,
                        None,
                        'Is change here getting harder (long branchy fns, many collaborators), or is it just busy?', info['hotspot'])


def complex_functions(src_fns):
    """The functions at or above the repo's 95th-percentile complexity (and at least 10), and that percentile."""
    cc_vals = sorted(fn['cc'] for fn in src_fns)
    p95 = cc_vals[int(len(cc_vals) * 0.95)] if cc_vals else 0
    return [fn for fn in src_fns if fn['cc'] >= max(p95, 10)], p95


def complexity_leads(facts, cpx, p95):
    """CPX: complex functions."""
    for fn in cpx:
        boost = 1 + facts.files[fn['file']]['hotspot']
        yield make_lead('CPX', fn['id'], 'Complex fn: %s' % fn['id'].split('/')[-1], [cite(fn['file'], fn['line'], fn['end'])],
                        'cc %d (repo p95 = %d), %d lines, nesting %d' % (fn['cc'], p95, fn['len'], fn['depth']),
                        None,
                        'Can this be split into named steps, or is the branching essential state-machine logic?',
                        fn['cc'] * boost)


def cochange_leads(facts):
    """CHG: hidden coupling (co-change without a static edge)."""
    if not facts.pairs:
        return
    edges, churn = facts.graph.edges, facts.churn
    for (a, b), n in facts.pairs.items():
        if n < facts.cfg['cochange_min']:
            continue
        ratio = n / max(1, min(churn[a], churn[b]))
        if ratio < 0.5 or (a, b) in edges or (b, a) in edges:
            continue
        yield make_lead('CHG', a + '|' + b, 'Hidden coupling: %s + %s' % (short(a, 3), short(b, 3)),
                        [cite(a), cite(b)],
                        'changed together in %d commits (%.0f%% of the less-churned file), no direct import' % (n, ratio * 100),
                        None,
                        'Is there a shared concept here that should be one module or one interface?', n * ratio)


def duplicate_leads(facts, clusters):
    """DUP: near-duplicate clusters."""
    fn_index = {fn['id']: fn for fn in facts.src_fns}
    for c in clusters:
        mem = c['members']
        ms = [fn_index[m] for m in mem]
        names = set(m['name'] for m in ms)
        traits = set(m['trait'] for m in ms)
        mfiles = sorted(set(m['file'] for m in ms))
        defense = []
        if len(names) == 1 and len(traits) == 1 and None not in traits:
            defense.append('every member implements %s::%s for a different type (trait boilerplate; a macro or default method may fit)' % (next(iter(traits)), next(iter(names))))
        if len(names) == 1 and len(set(m['owner'] for m in ms)) == 1 and len(mfiles) > 1 and all(PLATFORM.search(path) for path in mfiles):
            defense.append('same fn in platform-specific files: likely per-target alternatives')
        if len(set(m['file'].split('/')[0] for m in ms)) > 1:
            defense.append('members span crates; sharing may need a new dependency')
        co = 0
        if facts.pairs:
            for a, b in combinations(mfiles, 2):
                co = max(co, facts.pairs.get((a, b), 0))
        c['defense'] = defense
        yield make_lead('DUP', '|'.join(mem), 'Near-duplicate x%d: %s' % (len(ms), ', '.join(sorted(names))[:80]),
                        [cite(m['file'], m['line'], m['end']) for m in ms[:4]],
                        '%d fns, similarity %.0f%%%s, %d tokens each (avg)%s' % (
                            len(ms), c['sim'] * 100, ' (identical after renaming locals)' if c['exact'] else '',
                            sum(m['ntok'] for m in ms) // len(ms),
                            ('; member files changed together in %d commits (fixes already land twice)' % co) if co >= 2 else ''),
                        '; '.join(defense) or None,
                        'Is this the same logic written twice (extract it), or do the differences matter?',
                        c['score'] * (1 + min(co, 10) / 5.0))


def wrapper_leads(facts, wr):
    """WRP: wrapper chains, then single pass-through wrappers."""
    by_name = defaultdict(list)
    for fn in wr.values():
        by_name[fn['name']].append(fn)
    name_count = Counter(fn['name'] for fn in facts.src_fns)
    chains = []
    for fn in wr.values():
        chain, cur, seen = [fn], fn, {fn['id']}
        while True:
            nxt = [g for g in by_name.get(cur['wrapper']['callee'], []) if g['id'] not in seen]
            if len(nxt) != 1 or name_count[cur['wrapper']['callee']] != 1:
                break
            cur = nxt[0]
            chain.append(cur)
            seen.add(cur['id'])
            if len(chain) > MAX_WRAPPER_CHAIN:
                break
        if len(chain) >= 2:
            chains.append(chain)
    chained = set()
    for ch in sorted(chains, key=lambda c: -len(c)):
        if ch[0]['id'] in chained:
            continue
        chained.update(x['id'] for x in ch)
        yield make_lead('WRP', ch[0]['id'], 'Wrapper chain (%d hops): %s' % (len(ch), ' -> '.join(x['name'] for x in ch) + ' -> ' + ch[-1]['wrapper']['callee']),
                        [cite(x['file'], x['line'], x['end']) for x in ch[:4]],
                        'each hop only forwards the same arguments',
                        None,
                        'Does any hop add a contract (visibility, feature gate, docs, type change), or can callers call the end directly?',
                        10 + len(ch))
    for fn in wr.values():
        w = fn['wrapper']
        if fn['id'] in chained or w['kind'] not in ('alias', 'self_alias'):
            continue
        defense = []
        if fn['vis'] == 'pub':
            defense.append('public API alias (renames or narrows a deeper API)')
        if any('inline' in a for a in fn['attrs']):
            defense.append('#[inline] suggests a deliberate thin shim')
        if any(a.startswith('cfg') for a in fn['attrs']):
            defense.append('cfg-gated shim')
        nv = facts.variants[(fn['file'], fn['owner'], fn['name'])]
        if nv > 1:
            defense.append('%d same-name variants in this file: likely a feature-gated seam (real impl vs stub)' % nv)
        yield make_lead('WRP', fn['id'], 'Pass-through: %s -> %s%s' % (fn['name'], w['receiver'], w['callee']),
                        [cite(fn['file'], fn['line'], fn['end'])],
                        '%s forwards all %d params unchanged to %s%s' % (fn['name'], w['nargs'], w['receiver'], w['callee']),
                        '; '.join(defense) or None,
                        'Does this layer earn its keep, or should callers use the target directly?',
                        (2 if fn['vis'] != 'pub' else 1) + (0.5 if not defense else 0))


def trait_leads(facts):
    """TRT: single-impl traits; DEAD: traits nothing implements."""
    ir, files = facts.ir, facts.files
    tdefs = defaultdict(list)
    for t in ir['traits']:
        if not t['is_test']:
            tdefs[t['name']].append(t)
    impls = defaultdict(Counter)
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
            yield make_lead('TRT', t['file'] + '::' + name, 'Single-impl trait: %s (only %s)' % (name, im['type']),
                            [cite(t['file'], t['line']), cite(im['file'], im['line'])],
                            '1 non-test impl, %d test impls, ~%d other mentions' % (c['test'], max(uses, 0)),
                            '; '.join(defense) or None,
                            'Is this abstraction used polymorphically anywhere, or is it ceremony around one type?',
                            3 - (1 if defense else 0))
        elif c['src'] == 0 and c['test'] == 0 and uses <= 0:
            yield make_lead('DEAD', t['file'] + '::trait::' + name, 'Unimplemented trait: ' + name, [cite(t['file'], t['line'])],
                            'no impls and no other mentions in the workspace',
                            'public trait in a library: may be for downstream users' if (t['vis'] == 'pub' and crate_lib) else None,
                            'Is anything meant to implement this, or is it leftover scaffolding?', 3)


def unreferenced_leads(facts):
    """DEAD: functions and items whose name appears nowhere else in the workspace."""
    ir, files, src = facts.ir, facts.files, facts.src
    idc = Counter(ir['ident_counts'])
    doc = Counter(ir['doc_ident_counts'])
    defs = Counter(fn['name'] for fn in facts.fns) + Counter(i['name'] for i in ir['items']) + Counter(t['name'] for t in ir['traits'])
    skip_attrs = ('no_mangle', 'export_name', 'proc_macro', 'test', 'bench', 'ctor', 'wasm_bindgen', 'link_section', 'used')
    cands = []
    for fn in facts.src_fns:
        if fn['trait'] or fn['in_trait_def'] or fn['name'] in ('main', 'new', 'drop', 'default', 'fmt'):
            continue
        if any(a.split(' ')[0] in skip_attrs or a.startswith('proc_macro') for a in fn['attrs']):
            continue
        cands.append(('fn', fn['name'], fn['file'], fn['line'], fn['end'], fn['vis'], fn['attrs']))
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
        file_sil = sorted(k for k in files[p].get('allow_file', {}) if is_silencer(k))
        notes = []
        if allowed:
            notes.append('#[allow(dead_code)] sits on the item itself')
        elif file_sil and not public:
            notes.append('the file silences %s, so rustc stays quiet' % ', '.join('allow(%s)' % k for k in file_sil))
        defense = []
        if public and lib:
            defense.append('public item in a library crate: may be external API (though no docs/tests/examples mention it)')
        if kind == 'fn' and facts.variants[(p, None, name)] > 1:
            defense.append('several cfg variants of this fn exist; it may be used only in some feature combinations')
        yield make_lead('DEAD', '%s::%s::%s' % (p, kind, name), 'Unreferenced %s: %s' % (kind, name), [cite(p, line, end)],
                        '%s %s `%s` has no other mention anywhere in the workspace (code, tests, docs)%s' % (
                            vis or 'private', kind, name, ('; ' + '; '.join(notes)) if notes else ''),
                        '; '.join(defense) or None,
                        'Is this dead, or reached by a path the name count cannot see (macro, FFI, reflection, external user)?',
                        (2 if not public else 1) + (1 if allowed or (file_sil and not public) else 0))


def orphan_leads(facts):
    """ORPH: files no crate root reaches."""
    for p in sorted(facts.files):
        info = facts.files[p]
        if info['kind'] == 'orphan' and not info['is_test']:
            yield make_lead('ORPH', p, 'Orphan file: ' + p, [cite(p)],
                            'not reachable from any crate root via mod/include; it may never be compiled',
                            None,
                            'Is this file compiled at all? If not, delete it or wire it in.', 2)


def swallow_leads(facts, swallowed):
    """SWL: error swallowing and panics, by count and by density."""
    files, by_file = facts.files, facts.by_file
    density = {p: swallowed[p] * 1000.0 / max(files[p]['loc'], 1) for p in facts.src}
    p_sw = pct_rank(density)
    for p in sorted(facts.src, key=lambda p: -swallowed[p] * p_sw[p])[:facts.cfg['per_kind'] * 2]:
        if swallowed[p] < SWALLOW_MIN:
            continue
        s = files[p]['swallow']
        top = sorted(by_file.get(p, []), key=lambda fn: -swallow_count(fn['swallow']))[:2]
        lock = s.get('lock_unwrap', 0)
        defense = []
        if lock and lock * 2 >= s.get('unwrap', 0):
            defense.append('%d of %d unwraps are on lock()/read()/write() (poison convention)' % (lock, s.get('unwrap', 0)))
        yield make_lead('SWL', p, 'Error swallowing / panics: ' + p, [cite(p, fn['line'], fn['end']) for fn in top],
                        ', '.join('%s %d' % (k, s[k]) for k in SWALLOW_KEYS + ('lock_unwrap',) if s.get(k)) +
                        ' (%.1f per kLOC, p%d)' % (density[p], p_sw[p] * 100),
                        '; '.join(defense) or None,
                        'Which of these can actually fail at runtime, and what should happen when they do?',
                        swallowed[p] * p_sw[p])


def silencer_leads(facts):
    """ALW: lint silencers."""
    for p in facts.src:
        allow = facts.files[p]['allow']
        n = silencer_count(allow)
        if n >= facts.cfg['allow_min']:
            yield make_lead('ALW', p, 'Lint silencers: ' + p, [cite(p)],
                            ', '.join('allow(%s) x%d' % (k, v) for k, v in sorted(allow.items()) if is_silencer(k)),
                            None,
                            'Is each silencer covering a real cfg combination, or hiding code nobody uses?', n)


def scan(repo, cfg, accepted=None, with_git=True):
    repo = os.path.abspath(repo)
    adapter = next((a for a in ADAPTERS if a.detect(repo)), None)
    if adapter is None:
        sys.exit('slopgraph: no supported language found in %s (supported: Rust; TypeScript/Python adapters planned)' % repo)
    ir = adapter.build(repo, cfg)
    src = {f['path'] for f in ir['files'] if not f['is_test']}

    head = (git(repo, 'rev-parse', '--short', 'HEAD') or '').strip() or 'worktree'
    churn = pairs = None
    commits = 0
    if with_git:
        churn, pairs, commits = git_history(repo, cfg['churn_months'], src)

    facts = Facts(ir, cfg, src, churn, pairs)
    files, graph = facts.files, facts.graph

    ranks = rank_files(facts)
    cpx, p95 = complex_functions(facts.src_fns)
    clusters = find_dups(facts.src_fns, cfg)
    wr = {fn['id']: fn for fn in facts.src_fns if fn['wrapper']}
    wr_kinds = Counter(fn['wrapper']['kind'] for fn in wr.values())
    swallowed = {p: swallow_count(files[p]['swallow']) for p in src}

    leads = [
        *cycle_leads(facts),
        *file_cycle_leads(facts),
        *hub_leads(facts, ranks),
        *hotspot_leads(facts, ranks),
        *complexity_leads(facts, cpx, p95),
        *cochange_leads(facts),
        *duplicate_leads(facts, clusters),
        *wrapper_leads(facts, wr),
        *trait_leads(facts),
        *unreferenced_leads(facts),
        *orphan_leads(facts),
        *swallow_leads(facts, swallowed),
        *silencer_leads(facts),
    ]

    acc_keys = {a['key'] for a in (accepted or []) if 'key' in a}
    suppressed = [lead for lead in leads if lead['key'] in acc_keys]
    leads = [lead for lead in leads if lead['key'] not in acc_keys]
    leads.sort(key=lambda lead: (KIND_PRIORITY.index(lead['kind']), -lead['score'], lead['id']))

    health = dict(
        subsystem_cycles=len(graph.sub_sccs), file_cycles=len(graph.file_sccs),
        largest_file_cycle=max((len(c) for c in graph.file_sccs), default=0),
        god_modules=sum(1 for lead in leads if lead['kind'] == 'HUB'),
        hidden_couplings=sum(1 for lead in leads if lead['kind'] == 'CHG'),
        complex_fns=len(cpx),
        dup_clusters=len(clusters), dup_fns=sum(len(c['members']) for c in clusters),
        wrappers=sum(wr_kinds[k] for k in ('alias', 'self_alias')), wrapper_chains=len([1 for lead in leads if lead['kind'] == 'WRP' and 'chain' in lead['title']]),
        trait_delegations=wr_kinds['trait_delegate'], field_delegations=wr_kinds['field_delegate'],
        single_impl_traits=sum(1 for lead in leads if lead['kind'] == 'TRT'),
        unreferenced=sum(1 for lead in leads if lead['kind'] == 'DEAD'),
        orphan_files=sum(1 for lead in leads if lead['kind'] == 'ORPH'),
        swallow_per_kloc=round(sum(swallowed.values()) * 1000.0 / max(1, sum(files[p]['loc'] for p in src)), 2),
        silencers=sum(silencer_count(files[p]['allow']) for p in src),
    )
    summary = dict(
        language=ir['language'], files=len(files), src_files=len(src), loc=sum(files[p]['loc'] for p in src),
        fns=len(facts.fns), src_fns=len(facts.src_fns), crates=ir['crates'], churn_months=cfg['churn_months'] if churn is not None else None,
        commits_in_window=commits, suppressed=len(suppressed),
    )
    return dict(
        meta=dict(tool='slopgraph', version=VERSION, repo=os.path.basename(repo), head=head,
                  generated=datetime.date.today().isoformat()),
        summary=summary, health=health,
        crate_edges=ir['crate_edges'],
        files=[files[p] for p in sorted(files)],
        edges=[dict(src=u, dst=v, refs=w, lines=graph.edge_lines.get((u, v), [])) for (u, v), w in sorted(graph.edges.items())],
        cycle_edges=[[u, v] for (u, v) in sorted(graph.cyc_edges)],
        subsystems=[dict(name=s, loc=graph.sub_loc[s], fan_in=graph.sub_in[s], fan_out=graph.sub_out[s]) for s in graph.sub_nodes],
        subsystem_edges=[dict(src=u, dst=v, refs=w) for (u, v), w in sorted(graph.sub_edges.items())],
        subsystem_cycles=graph.sub_sccs, file_cycles=graph.file_sccs,
        dup_clusters=clusters,
        fns=[{k: fn[k] for k in ('id', 'file', 'name', 'owner', 'trait', 'vis', 'line', 'end', 'len', 'cc', 'depth',
                                  'ntok', 'fp', 'wrapper', 'swallow', 'is_test')} for fn in facts.fns if not fn['is_test']],
        leads=leads, suppressed=[lead['id'] for lead in suppressed],
    )


def find_dups(src_fns, cfg):
    minimum, thr = cfg['dup_min_tokens'], cfg['dup_threshold']
    cand = [f for f in src_fns if f['ntok'] >= minimum]
    post = defaultdict(list)
    for i, f in enumerate(cand):
        for s in f['shingles']:
            post[s].append(i)
    shared = defaultdict(Counter)
    for lst in post.values():
        if len(lst) < 2 or len(lst) > MAX_SHARED_SHINGLE:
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
    for ms in members.values():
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
    for lead in leads:
        by_kind[lead['kind']].append(lead)
    out.append('## Start here')
    picks = []
    for k in KIND_PRIORITY:
        if by_kind.get(k):
            picks.append(by_kind[k][0])
        if len(picks) >= 6:
            break
    for lead in picks:
        out.append('- %s %s' % (lead['id'], lead['title']))
    out.append('')
    out.append('## Leads (run `slopgraph.py show <ID>` to print only the cited code)')
    for tier in ('spaghetti', 'slop'):
        out.append('### ' + tier.capitalize())
        for k in KIND_PRIORITY:
            if KIND_TIER[k] != tier or not by_kind.get(k):
                continue
            ls = by_kind[k]
            out.append('%s (%d) | standing defense: %s' % (k, len(ls), KIND_DEFENSE[k]))
            for lead in ls[:per_kind]:
                loc = lead['where'][0] if lead['where'] else None
                locs = ('%s:%s' % (loc['file'], loc['line'])) if loc else ''
                if len(lead['where']) > 1:
                    locs += ' (+%d)' % (len(lead['where']) - 1)
                out.append('- **%s** %s | %s | %s' % (lead['id'], lead['title'], locs, lead['evidence']))
                if lead['defense']:
                    out.append('  - specific defense: ' + lead['defense'])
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
        sw_new = swallow_count(f['swallow'])
        sw_old = swallow_count(o['swallow']) if o else 0
        if sw_new > sw_old:
            add('more-swallowing', False, '%s:%d `%s` %+d unwrap/expect/let _/stub (%d total)' % (
                f['file'], f['line'], f['name'], sw_new - sw_old, sw_new), [f['file']])
        if o and f['cc'] >= o['cc'] + CC_JUMP:
            add('complexity-up', False, '%s:%d `%s` cc %d -> %d' % (f['file'], f['line'], f['name'], o['cc'], f['cc']), [f['file']])
        elif not o and f['cc'] >= NEW_FN_MAX_CC:
            add('complexity-up', False, '%s:%d new fn `%s` has cc %d' % (f['file'], f['line'], f['name'], f['cc']), [f['file']])
    # file-level
    bfile = {f['path']: f for f in base['files']}
    for f in head['files']:
        if f['is_test'] or not inside(f['path']):
            continue
        o = bfile.get(f['path'])
        if o and not o['is_test'] and f.get('fan_out', 0) >= o.get('fan_out', 0) + FAN_OUT_JUMP:
            add('coupling-up', False, '%s fan-out %d -> %d' % (f['path'], o['fan_out'], f['fan_out']), [f['path']])
        ns = silencer_count(f['allow'])
        os_ = silencer_count((o or {}).get('allow', {}))
        if ns > os_:
            add('new-silencer', False, '%s +%d allow(dead_code/unused*)' % (f['path'], ns - os_), [f['path']])
    # lead-level novelties (traits, dead, orphans)
    b_keys = set(lead['key'] for lead in base['leads'])
    for lead in head['leads']:
        if lead['kind'] in ('TRT', 'DEAD', 'ORPH') and lead['key'] not in b_keys and any(inside(w['file']) for w in lead['where']):
            add({'TRT': 'new-single-impl-trait', 'DEAD': 'new-unreferenced', 'ORPH': 'new-orphan'}[lead['kind']], False,
                '%s %s' % (lead['id'], lead['title']), [w['file'] for w in lead['where']])
    git_only = ('hidden_couplings',) if not base['summary'].get('churn_months') or not head['summary'].get('churn_months') else ()
    hd = {k: (base['health'].get(k), v) for k, v in head['health'].items()
          if base['health'].get(k) != v and k not in git_only}
    touched = sorted(set(lead['id'] for lead in head['leads'] if any(inside(w['file']) for w in lead['where'])))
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


def write_text(path, text):
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def changed_files(repo, ref):
    """Paths that differ from ref plus untracked ones (ours excluded); None when git cannot compare."""
    names = git(repo, 'diff', '--name-only', ref)
    if names is None:
        return None
    untracked = git(repo, 'ls-files', '--others', '--exclude-standard') or ''
    return {n for n in (names + '\n' + untracked).splitlines() if n and not n.startswith('.slopgraph/')}


def find_lead(graph, lead_id):
    return next((lead for lead in graph['leads'] if lead['id'] == lead_id), None)


def cmd_scan(args, init=False):
    repo = os.path.abspath(args.repo)
    cfg = load_config(repo)
    g = scan(repo, cfg, load_accepted(repo))
    d = outdir(repo, args.out)
    baseline = None
    bpath = os.path.join(d, 'baseline.json')
    if not init and os.path.exists(bpath):
        baseline = read_json(bpath)
    write_json(os.path.join(d, 'graph.json'), g)
    m = render_map(g, baseline, cfg['per_kind'])
    write_text(os.path.join(d, 'map.md'), m)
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
        changed = changed_files(repo, mb)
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
        base = read_json(bpath)
        changed = changed_files(repo, base['meta']['head'])
    d = diff(base, head, changed)
    fail_on = args.fail_on.split(',') if args.fail_on else cfg['fail_on']
    md = render_delta(d, fail_on)
    od = outdir(repo, args.out)
    write_json(os.path.join(od, 'delta.json'), d)
    write_json(os.path.join(od, 'graph.json'), head)
    write_text(os.path.join(od, 'delta.md'), md)
    sys.stdout.write(md)
    if any(f['kind'] in fail_on for f in d['findings']):
        sys.exit(1)


def cmd_show(args):
    repo = os.path.abspath(args.repo)
    gp = args.graph or os.path.join(repo, '.slopgraph', 'graph.json')
    lead = find_lead(read_json(gp), args.lead_id)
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
    lead = find_lead(read_json(gp), args.lead_id)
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
