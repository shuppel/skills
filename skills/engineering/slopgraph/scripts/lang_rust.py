"""Rust adapter for slopgraph: zero-dependency lexer + structural parser.

Produces the language-neutral IR consumed by slopgraph.py (see
references/ir.md). It is deliberately approximate: it reads tokens and
brace structure, not types. Anything it cannot resolve it drops, so the
graph errs toward missing edges rather than inventing them.
"""
import hashlib
import os
import re
import subprocess
import zlib
from bisect import bisect_right
from collections import Counter

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

KEYWORDS = set("""as async await break const continue crate dyn else enum extern false fn for if
impl in let loop match mod move mut pub ref return self Self static struct super trait true type
unsafe use where while union macro_rules yield""".split())

_TOK = re.compile(r'''
  (?P<ws>\s+)
| (?P<lc>//[^\n]*)
| (?P<bc>/\*)
| (?P<raw>(?:b|c)?r(?P<h>\#*)")
| (?P<str>(?:b|c)?"(?:\\.|[^"\\])*")
| (?P<chr>b?'(?:\\(?:x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]{1,8}\}|[^\n])|[^'\\\n])')
| (?P<life>'[A-Za-z_][A-Za-z0-9_]*)
| (?P<num>(?:0x[0-9a-fA-F_]+|0o[0-7_]+|0b[01_]+|\d[\d_]*(?:\.(?![.A-Za-z_])[\d_]*)?(?:[eE][+-]?[\d_]+)?)(?:[iuf](?:8|16|32|64|128|size))?)
| (?P<id>r\#[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*)
| (?P<p>::|->|=>|\.\.=|\.\.\.|\.\.|==|!=|<=|>=|&&|\|\||[-+*/%^&|]=|<<=|>>=|.)
''', re.X | re.S)

_IDENT_IN_DOC = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
BRANCH_TOKENS = {'if', 'while', 'for', 'loop', '&&', '||', '=>'}
NOT_WRAPPER_CALLEES = {'default', 'from', 'try_from', 'into', 'try_into', 'as_ref', 'as_mut', 'borrow',
                       'borrow_mut', 'clone', 'to_owned', 'deref', 'deref_mut'}
NOT_MODULE_FIRST = {'Self', 'Some', 'None', 'Ok', 'Err', 'Box', 'Vec', 'String', 'Option', 'Result'}


def lex(text):
    """Return parallel lists (texts, kinds, lines) and a Counter of identifiers seen in doc comments.

    kinds: i=ident/keyword, p=punct, s=string, c=char, n=number, l=lifetime
    """
    T, K, P = [], [], []
    docs = Counter()
    pos, n = 0, len(text)
    m_at = _TOK.match
    while pos < n:
        m = m_at(text, pos)
        if m is None:  # should not happen ('.' catches all) but stay safe
            pos += 1
            continue
        g = m.lastgroup
        if g == 'ws':
            pos = m.end()
            continue
        if g == 'lc':
            s = m.group()
            if (s.startswith('///') and not s.startswith('////')) or s.startswith('//!'):
                docs.update(_IDENT_IN_DOC.findall(s))
            pos = m.end()
            continue
        if g == 'bc':
            depth, j = 1, pos + 2
            while j < n and depth:
                if text.startswith('/*', j):
                    depth += 1
                    j += 2
                elif text.startswith('*/', j):
                    depth -= 1
                    j += 2
                else:
                    j += 1
            s = text[pos:j]
            if (s.startswith('/**') and not s.startswith('/***') and s != '/**/') or s.startswith('/*!'):
                docs.update(_IDENT_IN_DOC.findall(s))
            pos = j
            continue
        if g == 'raw':
            close = '"' + m.group('h')
            j = text.find(close, m.end())
            j = n if j < 0 else j + len(close)
            T.append('"raw"'); K.append('s'); P.append(pos)
            pos = j
            continue
        kind = {'str': 's', 'chr': 'c', 'life': 'l', 'num': 'n', 'id': 'i', 'p': 'p'}[g]
        s = m.group()
        if kind == 'i' and s.startswith('r#'):
            s = s[2:]
        T.append(s); K.append(kind); P.append(pos)
        pos = m.end()
    nl = [i for i, ch in enumerate(text) if ch == '\n']
    L = [bisect_right(nl, p) + 1 for p in P]
    return T, K, L, docs


def match_brackets(T, K):
    pairs = {'(': ')', '[': ']', '{': '}'}
    closers = {')': '(', ']': '[', '}': '{'}
    mate, stack = {}, []
    for i, t in enumerate(T):
        if K[i] != 'p':
            continue
        if t in pairs:
            stack.append(i)
        elif t in closers:
            want = closers[t]
            while stack and T[stack[-1]] != want:
                stack.pop()
            if stack:
                o = stack.pop()
                mate[o] = i
                mate[i] = o
    return mate


_CFG_TOK = re.compile(r'"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z0-9_:]*|[(),=]')


def _cfg_eval(toks, i, test_cfgs):
    """Three-valued evaluation of a cfg predicate with every test cfg assumed OFF.

    Returns (value, next_index); value is False (item cannot exist outside tests),
    True, or None (depends on features/targets we do not know).
    """
    if i >= len(toks):
        return None, i
    t = toks[i]
    if t in ('all', 'any', 'not') and i + 1 < len(toks) and toks[i + 1] == '(':
        vals, j = [], i + 2
        while j < len(toks) and toks[j] != ')':
            v, j = _cfg_eval(toks, j, test_cfgs)
            vals.append(v)
            if j < len(toks) and toks[j] == ',':
                j += 1
        j += 1
        if t == 'not':
            v = vals[0] if vals else None
            return (None if v is None else not v), j
        if t == 'all':
            return (False if False in vals else True if all(v is True for v in vals) else None), j
        return (True if True in vals else False if vals and all(v is False for v in vals) else None), j
    if i + 2 < len(toks) and toks[i + 1] == '=':
        return None, i + 3
    return (False if t in test_cfgs else None), i + 1


def attr_is_test(a, test_cfgs):
    """True when the attribute marks a test fn or gates the item to test-only builds."""
    s = a.replace(' ', '')
    if s in ('test', 'bench') or s.endswith('::test'):
        return True
    if not s.startswith('cfg('):  # cfg_attr(...) only toggles other attributes
        return False
    toks = _CFG_TOK.findall(s[4:-1])
    v, _ = _cfg_eval(toks, 0, test_cfgs)
    return v is False


class RustFile:
    def __init__(self, rel, text, test_cfgs):
        self.rel = rel
        self.test_cfgs = test_cfgs
        self.T, self.K, self.L, self.doc_idents = lex(text)
        self.mate = match_brackets(self.T, self.K)
        self.loc = len(set(self.L))
        self.fns, self.mod_decls, self.uses, self.traits, self.impls, self.items = [], [], [], [], [], []
        self.inline_mods = []    # (open, close, suffix, in_test)
        self.use_ranges = []     # (start, end)
        self.includes = []
        self.allow = Counter()
        self.allow_file = Counter()  # inner #![allow(...)] attributes: silence a whole file/module
        self.file_test = False
        self.ident_counts = Counter(t for t, k in zip(self.T, self.K) if k == 'i' and t not in KEYWORDS)
        self.parse_items(0, len(self.T), dict(suffix=(), in_test=False, owner=None, trait=None, in_trait_def=False))

    # ---------- helpers
    def _skip_to(self, i, end, stops):
        """Advance to the first token in `stops` at bracket depth 0; returns its index (or end)."""
        T, K, mate = self.T, self.K, self.mate
        while i < end:
            t = T[i]
            if K[i] == 'p':
                if t in stops:
                    return i
                if t in '([{' and i in mate:
                    i = mate[i] + 1
                    continue
            i += 1
        return end

    def _note_attr(self, a, inner=False):
        for grp in re.findall(r'allow \( (.*?) \)(?: \)|$| ,)', a):
            for name in re.findall(r'[A-Za-z_][A-Za-z0-9_:]*', grp.replace(' ', '')):
                self.allow[name] += 1
                if inner:
                    self.allow_file[name] += 1

    # ---------- items
    def parse_items(self, i, end, ctx):
        T, K, mate = self.T, self.K, self.mate
        attrs = []
        while i < end:
            t = T[i]
            if t == '#' and K[i] == 'p' and i + 1 < end:
                j, inner = i + 1, False
                if T[j] == '!' and j + 1 < end and T[j + 1] == '[':
                    inner, j = True, j + 1
                if T[j] == '[' and j in mate:
                    close = mate[j]
                    a = ' '.join(T[j + 1:close])
                    self._note_attr(a, inner)
                    if inner:
                        if attr_is_test(a, self.test_cfgs):
                            ctx = dict(ctx, in_test=True)
                            if not ctx['suffix'] and ctx['owner'] is None:
                                self.file_test = True
                    else:
                        attrs.append(a)
                    i = close + 1
                    continue
            vis = None
            if t == 'pub' and K[i] == 'i':
                vis = 'pub'
                i += 1
                if i < end and T[i] == '(' and i in mate:
                    vis = 'pub(' + ''.join(T[i + 1:mate[i]]) + ')'
                    i = mate[i] + 1
                if i >= end:
                    break
                t = T[i]
            quals = set()
            while i < end and K[i] == 'i' and T[i] in ('default', 'async', 'unsafe', 'extern', 'const', 'safe', 'auto'):
                if T[i] == 'const' and not (i + 1 < end and T[i + 1] in ('fn', 'unsafe', 'async', 'extern')):
                    break
                if T[i] in ('default', 'auto', 'safe') and not (i + 1 < end and T[i + 1] in ('fn', 'unsafe', 'async', 'trait', 'impl', 'extern', 'const')):
                    break
                if T[i] == 'extern':
                    j = i + 1
                    if j < end and T[j] == 'crate':
                        break
                    if j < end and K[j] == 's':
                        j += 1
                    if j < end and T[j] == '{' and j in mate:
                        i = mate[j] + 1
                        quals = None
                        break
                    quals.add('extern')
                    i = j
                    continue
                quals.add(T[i])
                i += 1
            if quals is None:
                attrs = []
                continue
            if i >= end:
                break
            t = T[i]
            in_test = ctx['in_test'] or any(attr_is_test(a, self.test_cfgs) for a in attrs)
            if K[i] != 'i' and t not in (';', '{'):
                i += 1
                attrs = []
                continue
            if t == 'fn':
                i = self._fn(i, end, ctx, attrs, vis, quals, in_test)
            elif t == 'mod' and i + 2 < end and K[i + 1] == 'i':
                name = T[i + 1]
                if T[i + 2] == ';':
                    path_attr = None
                    for a in attrs:
                        m = re.match(r'path = "(.*)"', a)
                        if m:
                            path_attr = m.group(1)
                    self.mod_decls.append(dict(name=name, suffix=ctx['suffix'], in_test=in_test,
                                               path_attr=path_attr, line=self.L[i], vis=vis))
                    i += 3
                elif T[i + 2] == '{' and (i + 2) in mate:
                    o, c = i + 2, mate[i + 2]
                    sub = dict(ctx, suffix=ctx['suffix'] + (name,), in_test=in_test)
                    self.inline_mods.append((o, c, sub['suffix'], in_test))
                    self.parse_items(o + 1, c, sub)
                    i = c + 1
                else:
                    i += 1
            elif t == 'use':
                j = self._skip_to(i + 1, end, {';'})
                self.uses.append((self.parse_use(i + 1, j), i, ctx['suffix'], in_test, vis))
                self.use_ranges.append((i, j))
                i = j + 1
            elif t == 'impl':
                i = self._impl(i, end, ctx, in_test)
            elif t == 'trait' and i + 1 < end and K[i + 1] == 'i':
                name = T[i + 1]
                j = self._skip_to(i + 2, end, {'{', ';'})
                self.traits.append(dict(name=name, line=self.L[i], vis=vis, in_test=in_test))
                if j < end and T[j] == '{' and j in mate:
                    self.parse_items(j + 1, mate[j], dict(ctx, owner=name, trait=None, in_trait_def=True, in_test=in_test))
                    i = mate[j] + 1
                else:
                    i = j + 1
            elif t in ('struct', 'enum', 'union') and i + 1 < end and K[i + 1] == 'i' and T[i + 1] not in KEYWORDS:
                self.items.append(dict(kind=t, name=T[i + 1], line=self.L[i], vis=vis, in_test=in_test,
                                       attrs=attrs, owner=None))
                j = i + 2
                while j < end:
                    if T[j] in ('(', '[') and j in mate:
                        j = mate[j] + 1
                        continue
                    if T[j] == '{' and j in mate:
                        j = mate[j]
                        break
                    if T[j] == ';':
                        break
                    j += 1
                i = j + 1
            elif t in ('type', 'const', 'static') and i + 1 < end:
                j = i + 1
                if j < end and T[j] == 'mut':
                    j += 1
                if K[j] == 'i' and T[j] != '_' and not ctx['trait'] and not ctx['in_trait_def']:
                    self.items.append(dict(kind=t, name=T[j], line=self.L[i], vis=vis, in_test=in_test,
                                           attrs=attrs, owner=ctx['owner']))
                i = self._skip_to(j, end, {';'}) + 1
            elif t == 'macro_rules' and i + 2 < end and T[i + 1] == '!':
                self.items.append(dict(kind='macro', name=T[i + 2], line=self.L[i], vis=vis, in_test=in_test,
                                       attrs=attrs, owner=None))
                j = i + 3
                if j < end and T[j] in ('{', '(', '[') and j in mate:
                    j = mate[j] + 1
                if j < end and T[j] == ';':
                    j += 1
                i = j
            elif t == 'extern' and i + 1 < end and T[i + 1] == 'crate':
                i = self._skip_to(i, end, {';'}) + 1
            elif K[i] == 'i' and i + 1 < end and (T[i + 1] == '!' or T[i + 1] == '::'):
                # item-level macro invocation, possibly path-qualified: foo! { ... } / a::b!(...);
                j = i
                while j + 2 < end and T[j + 1] == '::' and K[j + 2] == 'i':
                    j += 2
                if j + 1 < end and T[j + 1] == '!':
                    mac = T[j]
                    k = j + 2
                    if k < end and T[k] in ('{', '(', '[') and k in mate:
                        if T[k] == '{':
                            self.parse_items(k + 1, mate[k], dict(ctx, in_test=in_test))
                        elif mac == 'include' and k + 1 < end and self.K[k + 1] == 's':
                            pass
                        if mac == 'include':
                            m = re.search(r'"(.*?)"', ' '.join(T[k:mate[k]]))
                            if m:
                                self.includes.append(m.group(1))
                        k = mate[k] + 1
                        if k < end and T[k] == ';':
                            k += 1
                    i = k
                else:
                    i = j + 1
            elif t == '{' and i in mate:
                i = mate[i] + 1
            else:
                i += 1
            attrs = []

    def parse_use(self, a, b):
        T, K, mate = self.T, self.K, self.mate
        out = []

        def tree(i, prefix):
            path = list(prefix)
            while i < b:
                t = T[i]
                if t == '::':
                    i += 1
                    continue
                if t == '{' and i in mate:
                    close = min(mate[i], b)
                    j = i + 1
                    while j < close:
                        nj = tree(j, path)
                        j = nj if nj > j else j + 1
                        while j < close and T[j] == ',':
                            j += 1
                    return close + 1
                if t == '*':
                    if path:
                        out.append(path)
                    return i + 1
                if K[i] == 'i':
                    if t == 'self' and prefix and len(path) == len(prefix):
                        out.append(path)
                        i += 1
                    else:
                        path = path + [t]
                        i += 1
                    if i < b and T[i] == 'as':
                        i += 2
                    if i >= b or T[i] != '::':
                        if not (t == 'self' and prefix and len(path) == len(prefix)):
                            out.append(path)
                        return i
                    continue
                return i + 1
            if path and len(path) > len(prefix):
                out.append(path)
            return i

        tree(a, [])
        return out

    def _impl(self, i, end, ctx, in_test):
        T, K, mate = self.T, self.K, self.mate
        j = i + 1
        generics = set()
        if j < end and T[j] == '<':
            depth = 0
            while j < end:
                if T[j] == '<':
                    depth += 1
                elif T[j] == '>':
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                elif depth == 1 and K[j] == 'i' and T[j - 1] in ('<', ','):
                    generics.add(T[j])
                j += 1
        hdr_start = j
        body = self._skip_to(j, end, {'{', ';'})
        hdr = list(range(hdr_start, body))
        depth, for_at, where_at = 0, None, None
        for k in hdr:
            if T[k] == '<':
                depth += 1
            elif T[k] == '>':
                depth -= 1
            elif depth == 0 and T[k] == 'for' and not (k + 1 < body and T[k + 1] == '<') and for_at is None:
                for_at = k
            elif depth == 0 and T[k] == 'where' and where_at is None:
                where_at = k
        stop = where_at if where_at is not None else body

        def last_name(rng):
            d, name = 0, None
            for k in rng:
                if T[k] == '<':
                    d += 1
                elif T[k] == '>':
                    d -= 1
                elif d == 0 and K[k] == 'i' and T[k] not in ('dyn', 'mut', 'impl', 'for', 'unsafe', 'const'):
                    name = T[k]
            return name

        def first_type(rng):
            d = 0
            for k in rng:
                if T[k] == '<':
                    d += 1
                elif T[k] == '>':
                    d -= 1
                elif d == 0 and K[k] == 'i' and T[k] not in ('dyn', 'mut', 'impl', 'unsafe', 'const'):
                    # take the last segment of a path a::b::C
                    m = k
                    while m + 2 < len(T) and T[m + 1] == '::' and K[m + 2] == 'i':
                        m += 2
                    return T[m]
            return None

        if for_at is not None:
            trait = last_name(range(hdr_start, for_at))
            ty_rng = range(for_at + 1, stop)
            ty = first_type(ty_rng)
            ty_toks = [T[k] for k in ty_rng if T[k] not in ('&', 'mut') and K[k] != 'l']
            blanket = bool(ty_toks) and len(ty_toks) == 1 and ty_toks[0] in generics
        else:
            trait = None
            ty = first_type(range(hdr_start, stop))
            blanket = False
        negative = for_at is not None and hdr_start < len(T) and T[hdr_start] == '!'
        if trait and not negative:
            self.impls.append(dict(trait=trait, type=ty, line=self.L[i], in_test=in_test, blanket=blanket))
        if body < end and T[body] == '{' and body in mate:
            self.parse_items(body + 1, mate[body], dict(ctx, owner=ty, trait=trait, in_trait_def=False, in_test=in_test))
            return mate[body] + 1
        return body + 1

    def _fn(self, i, end, ctx, attrs, vis, quals, in_test):
        T, K, mate = self.T, self.K, self.mate
        if i + 1 >= end or K[i + 1] != 'i':
            return i + 1
        name = T[i + 1]
        j, angle, params_open, body_open = i + 2, 0, None, None
        while j < end:
            tj = T[j]
            if tj == '<':
                angle += 1
            elif tj == '>':
                angle -= 1
            elif tj in ('(', '[') and j in mate:
                if tj == '(' and params_open is None and angle <= 0:
                    params_open = j
                j = mate[j] + 1
                continue
            elif tj == '{':
                body_open = j
                break
            elif tj == ';':
                break
            j += 1
        if body_open is None or body_open not in mate:
            return j + 1
        close = mate[body_open]
        params, has_self = self._params(params_open)
        self.fns.append(dict(
            name=name, owner=ctx['owner'], trait=ctx['trait'], in_trait_def=ctx['in_trait_def'],
            vis=vis, attrs=list(attrs), quals=sorted(quals), in_test=in_test, suffix=ctx['suffix'],
            line=self.L[i], end=self.L[close], open=body_open, close=close,
            params=params, has_self=has_self,
        ))
        return close + 1

    def _params(self, o):
        T, K, mate = self.T, self.K, self.mate
        if o is None or o not in mate:
            return [], False
        c = mate[o]
        chunks, cur, angle, j = [], [], 0, o + 1
        while j < c:
            t = T[j]
            if t in ('(', '[', '{') and j in mate:
                cur.extend(range(j, mate[j] + 1))
                j = mate[j] + 1
                continue
            if t == '<':
                angle += 1
            elif t == '>':
                angle -= 1
            if t == ',' and angle <= 0:
                chunks.append(cur)
                cur = []
            else:
                cur.append(j)
            j += 1
        if cur:
            chunks.append(cur)
        names, has_self = [], False
        for ch in chunks:
            toks = [T[k] for k in ch]
            colon = next((n for n, t in enumerate(toks) if t == ':'), None)
            pat = toks[:colon] if colon is not None else toks
            if 'self' in pat:
                has_self = True
                continue
            for k, t in zip(ch[:len(pat)], pat):
                if K[k] == 'i' and t not in KEYWORDS and t != '_':
                    names.append(t)
        return names, has_self

    # ---------- per-function facts
    def fn_facts(self, f):
        T, K = self.T, self.K
        a, b = f['open'] + 1, f['close']
        body = range(a, b)
        cc, depth, maxd = 1, 0, 0
        sw = Counter()
        for k in body:
            t = T[k]
            if K[k] == 'p':
                if t == '{':
                    depth += 1
                    maxd = max(maxd, depth)
                elif t == '}':
                    depth -= 1
                elif t in BRANCH_TOKENS:
                    cc += 1
                elif t == '.' and k + 3 < b and T[k + 2] == '(':
                    m = T[k + 1]
                    if m == 'unwrap' and T[k + 3] == ')':
                        sw['unwrap'] += 1
                        if k >= 3 and T[k - 1] == ')' and T[k - 2] == '(' and T[k - 3] in ('lock', 'read', 'write'):
                            sw['lock_unwrap'] += 1
                    elif m == 'expect':
                        sw['expect'] += 1
                    elif m == 'clone' and T[k + 3] == ')':
                        sw['clone'] += 1
                    elif m == 'ok' and T[k + 3] == ')' and k + 4 < b and T[k + 4] == ';':
                        sw['ok_discard'] += 1
            elif K[k] == 'i':
                if t in BRANCH_TOKENS:
                    cc += 1
                elif t == 'let' and k + 2 < b and T[k + 1] == '_' and T[k + 2] == '=':
                    sw['let_underscore'] += 1
                elif t in ('todo', 'unimplemented') and k + 1 < b and T[k + 1] == '!':
                    sw['stub'] += 1
        # Type-2 clone normalisation: lowercase identifiers in value position (bindings, params,
        # match-arm captures, closure args) are renamed positionally; method/field/path/macro
        # names and calls keep their spelling so different APIs never collide.
        norm, ren = [], {}
        for k in body:
            t, kk = T[k], K[k]
            if (kk == 'i' and t not in KEYWORDS and (t[0].islower() or t[0] == '_')
                    and T[k - 1] not in ('.', '::')
                    and (k + 1 >= b or T[k + 1] not in ('::', '!', '('))):
                t = ren.setdefault(t, '$%d' % len(ren))
            elif kk in ('s', 'c'):
                t = 'S'
            elif kk == 'n':
                t = 'N'
            elif kk == 'l':
                t = "'"
            norm.append(t)
        sh = set()
        for k in range(len(norm) - 4):
            sh.add(zlib.crc32('\x00'.join(norm[k:k + 5]).encode()))
        fp = hashlib.sha1('\x00'.join(norm).encode()).hexdigest()[:16]
        return dict(cc=cc, depth=maxd, ntok=len(norm), swallow=dict(sw), shingles=sh, fp=fp,
                    wrapper=self._wrapper(f, a, b))

    def _wrapper(self, f, a, b):
        """Detect a body that only forwards its parameters to one other call."""
        T, K = self.T, self.K
        toks = list(range(a, b))
        if toks and T[toks[-1]] == ';':
            toks = toks[:-1]
        if not toks or len(toks) > 40:
            return None
        if T[toks[0]] == 'return':
            toks = toks[1:]
        # strip suffixes: ?, .await, .into()
        changed = True
        while changed and toks:
            changed = False
            if T[toks[-1]] == '?':
                toks, changed = toks[:-1], True
            elif len(toks) >= 2 and T[toks[-2]] == '.' and T[toks[-1]] == 'await':
                toks, changed = toks[:-2], True
            elif len(toks) >= 4 and [T[k] for k in toks[-4:]] == ['.', 'into', '(', ')']:
                toks, changed = toks[:-4], True
        if len(toks) < 3 or T[toks[-1]] != ')':
            return None
        close = toks[-1]
        o = self.mate.get(close)
        if o is None or o <= toks[0]:
            return None
        callee = [k for k in toks if k < o]
        # the callee must be a plain path or method chain: a::b::c / self.x.y / Self::z
        if not callee or K[callee[-1]] != 'i' or any(
                not (T[k] in ('.', '::') or (K[k] == 'i' and (T[k] not in KEYWORDS or T[k] in ('self', 'Self', 'crate', 'super'))))
                for k in callee):
            return None
        last = T[callee[-1]]
        if last[0].isupper() or last in NOT_WRAPPER_CALLEES:
            return None  # tuple-struct/variant constructors and std conversion idioms are not layers
        # args: each must be a bare param (optionally & / &mut / *)
        args, cur = [], []
        for k in range(o + 1, close):
            if T[k] == ',':
                args.append(cur)
                cur = []
            else:
                cur.append(T[k])
        if cur:
            args.append(cur)
        names = []
        for arg in args:
            core = [t for t in arg if t not in ('&', 'mut', '*')]
            if len(core) != 1:
                return None
            names.append(core[0])
        params = set(f['params'])
        if set(names) - params or params - set(names) or len(names) != len(set(names)):
            return None
        recv = [T[k] for k in callee[:-1]]
        kind = 'alias'
        if f['trait']:
            kind = 'trait_delegate'
        elif recv[:2] == ['self', '.'] and len(recv) > 2:
            kind = 'field_delegate'
        elif recv[:1] == ['self']:
            kind = 'self_alias'
        return dict(callee=T[callee[-1]], receiver=''.join(recv), kind=kind, nargs=len(names))

    # ---------- references
    def path_refs(self):
        """Yield (segments, token_index) for qualified paths outside `use` statements."""
        T, K = self.T, self.K
        ur = self.use_ranges
        n = len(T)
        ui = 0
        i = 0
        while i < n - 2:
            while ui < len(ur) and ur[ui][1] < i:
                ui += 1
            if ui < len(ur) and ur[ui][0] <= i <= ur[ui][1]:
                i = ur[ui][1] + 1
                continue
            if K[i] == 'i' and T[i + 1] == '::' and (i == 0 or T[i - 1] != '::') and K[i + 2] == 'i':
                segs = [T[i]]
                j = i
                while j + 2 < n and T[j + 1] == '::' and K[j + 2] == 'i':
                    segs.append(T[j + 2])
                    j += 2
                yield segs, i
                i = j + 1
                continue
            i += 1

    def scope_at(self, k):
        """Innermost inline-module suffix and test flag for token k."""
        best, test = (), False
        for o, c, suf, t in self.inline_mods:
            if o < k < c and len(suf) >= len(best):
                best, test = suf, t
        return best, test


# ---------------------------------------------------------------- workspace

AUX_CRATE = re.compile(r'(^|[-_])(tests?|bench(es)?|examples?|stress[-_]?test|fuzz|xtask)($|[-_])')
TEST_PATH = re.compile(r'(^|/)(tests|benches|examples|fuzz|testing)/')


def _git_files(repo):
    try:
        out = subprocess.run(['git', '-C', repo, 'ls-files', '-z', '--', '*.rs', '*Cargo.toml'],
                             capture_output=True, check=True).stdout.decode()
        files = [f for f in out.split('\0') if f]
        if files:
            return files
    except Exception:
        pass
    found = []
    for root, dirs, fs in os.walk(repo):
        dirs[:] = [d for d in dirs if d not in ('.git', 'target', 'node_modules', '.slopgraph')]
        for f in fs:
            if f.endswith('.rs') or f == 'Cargo.toml':
                found.append(os.path.relpath(os.path.join(root, f), repo))
    return found


def detect(repo):
    return os.path.exists(os.path.join(repo, 'Cargo.toml'))


def build(repo, config):
    test_cfgs = config.get('rust_test_cfgs', ['test', 'loom', 'fuzzing', 'bench', 'docsrs', 'doc'])
    exclude = [re.compile(p) for p in config.get('exclude', [])]
    all_files = [f.replace(os.sep, '/') for f in _git_files(repo)]
    all_files = [f for f in all_files if not any(p.search(f) for p in exclude)]
    rs_files = sorted(f for f in all_files if f.endswith('.rs'))
    rs_set = set(rs_files)

    # crates
    crates = {}
    for f in all_files:
        if not f.endswith('Cargo.toml') or tomllib is None:
            continue
        try:
            with open(os.path.join(repo, f), 'rb') as fh:
                data = tomllib.load(fh)
        except Exception:
            continue
        pkg = data.get('package')
        if not pkg or 'name' not in pkg:
            continue
        d = os.path.dirname(f)
        name = pkg['name']
        deps = {}
        for sect, dev in (('dependencies', False), ('dev-dependencies', True), ('build-dependencies', True)):
            for dn, spec in (data.get(sect) or {}).items():
                real = spec.get('package', dn) if isinstance(spec, dict) else dn
                deps[real] = deps.get(real, True) and dev
        for tsect in ('target',):
            for _, tdata in (data.get(tsect) or {}).items():
                for sect, dev in (('dependencies', False), ('dev-dependencies', True)):
                    for dn, spec in (tdata.get(sect) or {}).items():
                        real = spec.get('package', dn) if isinstance(spec, dict) else dn
                        deps[real] = deps.get(real, True) and dev
        roots = []
        lib = (data.get('lib') or {}).get('path') or 'src/lib.rs'
        if _norm(d, lib) in rs_set:
            roots.append((_norm(d, lib), 'lib', False))
        has_lib = bool(roots)
        for b in data.get('bin') or []:
            if b.get('path'):
                roots.append((_norm(d, b['path']), 'bin', False))
        if _norm(d, 'src/main.rs') in rs_set and not any(r[0] == _norm(d, 'src/main.rs') for r in roots):
            roots.append((_norm(d, 'src/main.rs'), 'bin', False))
        for kind, sub in (('bin', 'src/bin'), ('test', 'tests'), ('bench', 'benches'), ('example', 'examples')):
            for t in ((data.get(kind) or []) if kind != 'bin' else []):
                if t.get('path'):
                    roots.append((_norm(d, t['path']), kind, True))
            prefix = _norm(d, sub) + '/'
            for f2 in rs_files:
                if f2.startswith(prefix):
                    rest = f2[len(prefix):]
                    if '/' not in rest or rest.endswith('/main.rs') and rest.count('/') == 1:
                        if not any(r[0] == f2 for r in roots):
                            roots.append((f2, kind, kind != 'bin'))
        if _norm(d, 'build.rs') in rs_set:
            roots.append((_norm(d, 'build.rs'), 'build', True))
        crates[name] = dict(name=name, ident=name.replace('-', '_'), dir=d, deps=deps, roots=roots,
                            has_lib=has_lib, aux=bool(AUX_CRATE.search(name)) or any(
                                p.search(name) for p in [re.compile(x) for x in config.get('aux_crates', [])]))

    ws_idents = {c['ident']: c['name'] for c in crates.values()}

    def crate_of(f):
        best = None
        for c in crates.values():
            d = c['dir']
            if d == '' or f.startswith(d + '/'):
                if best is None or len(d) > len(best['dir']):
                    best = c
        return best

    # parse
    parsed = {}
    for f in rs_files:
        try:
            with open(os.path.join(repo, f), encoding='utf-8', errors='replace') as fh:
                text = fh.read()
        except OSError:
            continue
        parsed[f] = RustFile(f, text, test_cfgs)

    # module tree
    modpath, kind_of, test_of = {}, {}, {}
    known = {}  # 'a::b' -> file
    queue = []
    for c in crates.values():
        for (f, kind, is_test) in c['roots']:
            if f not in parsed or f in modpath:
                continue
            if kind == 'lib':
                mp = (c['ident'],)
            elif kind == 'bin' and not c['has_lib'] and f.endswith('src/main.rs'):
                mp = (c['ident'],)
            else:
                stem = os.path.splitext(os.path.basename(f))[0]
                if stem == 'main':
                    stem = os.path.basename(os.path.dirname(f))
                mp = (c['ident'], '<%s:%s>' % (kind, stem))
            modpath[f], kind_of[f], test_of[f] = mp, kind, is_test or c['aux']
            queue.append((f, True))
    while queue:
        f, is_root = queue.pop()
        pf = parsed[f]
        mp = modpath[f]
        base = os.path.dirname(f) if is_root else os.path.join(os.path.dirname(f), os.path.splitext(os.path.basename(f))[0])
        for (o, c, suf, t) in pf.inline_mods:
            known.setdefault('::'.join(mp + suf), f)
        for inc in pf.includes:
            g = os.path.normpath(os.path.join(os.path.dirname(f), inc)).replace(os.sep, '/')
            if g in parsed and g not in modpath:
                modpath[g], kind_of[g], test_of[g] = mp, kind_of[f], test_of[f]
        for d in pf.mod_decls:
            child_mp = mp + tuple(d['suffix']) + (d['name'],)
            if d['path_attr']:
                cands = [os.path.normpath(os.path.join(os.path.dirname(f), *d['suffix'], d['path_attr']))]
                child_root = True
            else:
                bd = os.path.join(base, *d['suffix'])
                cands = [os.path.join(bd, d['name'] + '.rs'), os.path.join(bd, d['name'], 'mod.rs')]
                child_root = None
            for cand in cands:
                cand = cand.replace(os.sep, '/')
                if cand in parsed:
                    if cand not in modpath:
                        modpath[cand] = child_mp
                        kind_of[cand] = kind_of[f]
                        test_of[cand] = test_of[f] or d['in_test'] or parsed[cand].file_test
                        queue.append((cand, child_root if child_root is not None else cand.endswith('/mod.rs')))
                    known.setdefault('::'.join(child_mp), cand)
                    break
    for f, mp in modpath.items():
        known.setdefault('::'.join(mp), f)
    # orphans: .rs files never reached via mod/include
    for f in parsed:
        if f in modpath:
            continue
        c = crate_of(f)
        ident = c['ident'] if c else '_'
        rel = f[len(c['dir']) + 1:] if c and c['dir'] else f
        segs = [s for s in re.sub(r'(^src/|\.rs$|/mod\.rs$)', '', rel).split('/') if s]
        modpath[f] = (ident,) + tuple(segs)
        kind_of[f] = 'orphan'
        test_of[f] = bool(TEST_PATH.search(f)) or (c is not None and c['aux'])
    for f in parsed:
        if TEST_PATH.search(f) or parsed[f].file_test:
            test_of[f] = True

    # resolution
    def resolve(segs, cur_mp, cur_crate):
        if not segs:
            return None
        s0 = segs[0]
        if s0 == 'crate':
            base, rest = (cur_crate,), segs[1:]
        elif s0 == 'self':
            base, rest = cur_mp, segs[1:]
        elif s0 == 'super':
            base, rest = cur_mp, segs
            while rest and rest[0] == 'super':
                base, rest = base[:-1], rest[1:]
            if not base:
                return None
        elif s0 in ws_idents and s0 != cur_crate:
            base, rest = (s0,), segs[1:]
        elif s0 not in NOT_MODULE_FIRST and '::'.join(cur_mp + (s0,)) in known:
            base, rest = cur_mp, segs
        elif s0 == cur_crate:
            base, rest = (cur_crate,), segs[1:]
        else:
            return None
        full = tuple(base) + tuple(rest)
        for n in range(len(full), 0, -1):
            key = '::'.join(full[:n])
            if key in known:
                return key, tuple(full[n:])
        return None

    # `pub use child::Item` re-exports: a reference to facade::Item really lands in the child file.
    # Following them keeps mod.rs facades from soaking up every edge and hiding cycles behind them.
    reexports = {}
    for f, pf in parsed.items():
        c = crate_of(f)
        cid = c['ident'] if c else modpath[f][0]
        for paths, k, suf, t, vis in pf.uses:
            if not vis:
                continue
            for segs in paths:
                r = resolve(segs, modpath[f] + tuple(suf), cid)
                if r and len(r[1]) == 1:
                    reexports.setdefault('::'.join(modpath[f] + tuple(suf)), {})[r[1][0]] = r[0]

    def follow(tgt, extra):
        for _ in range(4):
            if not extra:
                break
            nxt = reexports.get(tgt, {}).get(extra[0])
            if not nxt or nxt == tgt:
                break
            tgt = nxt
        return tgt

    refs = Counter()
    ref_lines = {}
    ext = {}
    files_out, fns_out, traits_out, impls_out, items_out = [], [], [], [], []
    ident_counts, doc_counts = Counter(), Counter()
    for f, pf in parsed.items():
        mp = modpath[f]
        c = crate_of(f)
        cid = c['ident'] if c else mp[0]
        ftest = test_of[f]
        ident_counts.update(pf.ident_counts)
        doc_counts.update(pf.doc_idents)
        aliases = {}
        ext_c = Counter()

        def add(segs, scope_suffix, scope_test, line, is_use=False):
            cur = mp + tuple(scope_suffix)
            r = resolve(segs, cur, cid)
            if r is None and segs[0] in aliases:
                base = aliases[segs[0]].split('::')
                r = resolve(['crate'] + base[1:] + list(segs[1:]), (base[0],), base[0]) if base[0] == cid else None
                r = r or (aliases[segs[0]], tuple(segs[1:]))
            if r is None:
                s0 = segs[0]
                if c and (s0 in c['deps'] or s0.replace('_', '-') in c['deps'] or s0 in ('std', 'core', 'alloc')):
                    ext_c[s0] += 1
                return None
            tgt, extra = r
            if is_use and not extra:
                aliases[segs[-1]] = tgt
            tgt = follow(tgt, extra)
            if ftest or scope_test:
                return tgt
            dst = known.get(tgt)
            if dst and dst != f:
                refs[(f, dst)] += 1
                ln = ref_lines.setdefault((f, dst), [])
                if len(ln) < 3 and line not in ln:
                    ln.append(line)
            return tgt

        for paths, k, suf, t, _vis in pf.uses:
            for segs in paths:
                add(segs, suf, t, pf.L[k], is_use=True)
        for segs, k in pf.path_refs():
            suf, t = pf.scope_at(k) if pf.inline_mods else ((), False)
            add(segs, suf, t, pf.L[k])
        ext[f] = dict(ext_c)

        files_out.append(dict(path=f, lang='rust', module='::'.join(mp), crate=cid, kind=kind_of[f],
                              is_test=ftest, loc=pf.loc, allow=dict(pf.allow), allow_file=dict(pf.allow_file)))
        seen = Counter()
        for fn in pf.fns:
            facts = pf.fn_facts(fn)
            owner = fn['owner'] or ''
            base_id = '%s::%s%s' % (f, owner + '::' if owner else '', fn['name'])
            seen[base_id] += 1
            fid = base_id if seen[base_id] == 1 else '%s#%d' % (base_id, seen[base_id])
            is_test = ftest or fn['in_test'] or any(attr_is_test(a, test_cfgs) for a in fn['attrs'])
            fns_out.append(dict(
                id=fid, file=f, name=fn['name'], owner=fn['owner'], trait=fn['trait'],
                in_trait_def=fn['in_trait_def'], vis=fn['vis'], line=fn['line'], end=fn['end'],
                len=fn['end'] - fn['line'] + 1, params=len(fn['params']), has_self=fn['has_self'],
                is_test=is_test, attrs=[a for a in fn['attrs'] if not a.startswith('doc')][:6],
                module='::'.join(mp + tuple(fn['suffix'])), **facts))
        for t in pf.traits:
            traits_out.append(dict(name=t['name'], file=f, line=t['line'], vis=t['vis'],
                                   is_test=ftest or t['in_test']))
        for im in pf.impls:
            impls_out.append(dict(trait=im['trait'], type=im['type'], file=f, line=im['line'],
                                  is_test=ftest or im['in_test'], blanket=im['blanket']))
        for it in pf.items:
            items_out.append(dict(kind=it['kind'], name=it['name'], file=f, line=it['line'], vis=it['vis'],
                                  is_test=ftest or it['in_test'], owner=it['owner'],
                                  attrs=[a for a in it['attrs'] if not a.startswith('doc')][:6]))

    crate_edges = []
    for c in crates.values():
        for dep, dev in c['deps'].items():
            if dep in crates:
                crate_edges.append(dict(src=c['ident'], dst=crates[dep]['ident'], dev=dev))
    return dict(
        language='rust',
        crates=[dict(name=c['ident'], dir=c['dir'], aux=c['aux']) for c in crates.values()],
        crate_edges=crate_edges,
        files=files_out,
        edges=[dict(src=s, dst=d, refs=n, lines=ref_lines.get((s, d), [])) for (s, d), n in refs.items()],
        ext_refs=ext,
        fns=fns_out, traits=traits_out, impls=impls_out, items=items_out,
        ident_counts=ident_counts, doc_ident_counts=doc_counts,
    )


def _norm(d, p):
    return os.path.normpath(os.path.join(d, p) if d else p).replace(os.sep, '/')
