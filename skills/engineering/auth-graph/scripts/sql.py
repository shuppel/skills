"""Replays a repo's SQL in order, to learn which locks are left on at the end."""

import re

NAME = r'(?:(?:"[^"]+"|`[^`]+`|\[[^\]]+\]|[\w$]+)\s*\.\s*)?(?:"[^"]+"|`[^`]+`|\[[^\]]+\]|[\w$]+)'
WORD = r'(?:"[^"]+"|[\w$]+)'
SKIPPABLE = re.compile(
    r"(?P<comment>--[^\n]*|/\*.*?\*/)|'(?:[^']|'')*'|\"[^\"]*\"|\$(?P<tag>\w*)\$.*?\$(?P=tag)\$|(?P<end>;)",
    re.S)
DOWN = re.compile(r"^--\s*(?:\+goose Down|migrate:down|\+migrate Down).*", re.M | re.S)
EMBEDDED = re.compile(
    rf"\b(?:create\s+(?:virtual\s+)?table\s+(?:if\s+not\s+exists\s+)?{NAME}\s*(?:\(|using\b)"
    rf"|alter\s+table\s+{NAME}\s+(?:rename|enable|force|disable)\b"
    rf"|drop\s+table\s+(?:if\s+exists\s+)?{NAME}\s*[;\"'`]"
    rf"|(?:create|drop)\s+policy\s+(?:if\s+exists\s+)?{WORD}\s+on\s)", re.I)
VERBS = ["select", "insert", "update", "delete"]


def statements(text):
    """Yields (offset, statement) with comments blanked out and quoted semicolons left alone."""
    text = DOWN.sub("", text)
    pieces, start, last = [], 0, 0
    for token in SKIPPABLE.finditer(text):
        if token["comment"]:
            pieces.append(text[last:token.start()] + re.sub(r"[^\n]", " ", token[0]))
            last = token.end()
        elif token["end"]:
            pieces.append(text[last:token.start()])
            yield from _trimmed(start, "".join(pieces))
            pieces, start, last = [], token.end(), token.end()
    pieces.append(text[last:])
    yield from _trimmed(start, "".join(pieces))


def _trimmed(start, statement):
    body = statement.strip()
    if body:
        yield start + len(statement) - len(statement.lstrip()), body


def embedded(text):
    """Yields (offset, statement) for SQL written inside another language's strings."""
    for match in EMBEDDED.finditer(text):
        rest = text[match.start():]
        end = re.search(r';|"""|`\s*[,;)]|"\s*[,;)]|"#|\'\'\'', rest)
        yield match.start(), rest[:end.start()] if end else rest[:2000]


def inside_parens(text, start):
    """The text between the bracket at or after `start` and its partner."""
    opened = text.find("(", start)
    if opened < 0:
        return ""

    depth = 0
    for token in re.finditer(r"'(?:[^']|'')*'|\"[^\"]*\"|[()]", text[opened:]):
        depth += {"(": 1, ")": -1}.get(token[0], 0)
        if depth == 0:
            return text[opened + 1:opened + token.start()].strip()
    return text[opened + 1:].strip()


def split_list(text):
    """Splits on commas that are outside brackets and quotes."""
    parts, depth, last = [], 0, 0
    for token in re.finditer(r"'(?:[^']|'')*'|\"[^\"]*\"|[(),]", text):
        depth += {"(": 1, ")": -1}.get(token[0], 0)
        if token[0] == "," and depth == 0:
            parts.append(text[last:token.start()].strip())
            last = token.end()
    return [p for p in parts + [text[last:].strip()] if p]


class Schema:
    """What the database looks like after every statement has run."""

    def __init__(self, repo, home="public"):
        self.repo, self.home = repo, home
        self.tables, self.policies, self.functions, self.views = {}, {}, {}, {}
        self.roles, self.buckets = {}, {}
        self.grants, self.defaults = [], []
        self.unreadable, self.passwords = [], []

    def name(self, raw):
        parts = [p[1:-1] if p[0] in '"`[' else p.lower()
                 for p in re.findall(r'"[^"]+"|`[^`]+`|\[[^\]]+\]|[\w$]+', raw)]
        if not parts:
            return raw.strip()
        if len(parts) > 1 and parts[-2] != self.home:
            return ".".join(parts[-2:])
        return parts[-1]

    def load(self, path):
        text = self.repo.read(path)
        found = statements(text) if path.endswith(".sql") else embedded(text)
        for offset, statement in found:
            self.apply(statement, self.repo.spot(path, offset, statement))

    def apply(self, statement, spot):
        if re.search(r"\b(?:password|identified\s+by)\s+'[^']+'", statement, re.I):
            self.passwords.append(spot)
        for pattern, action in RULES:
            match = pattern.match(statement)
            if match:
                action(self, match, statement, spot)
                return

    # Tables

    def create_table(self, match, statement, spot):
        name = self.name(match["name"])
        if name in self.tables:
            return
        self.tables[name] = {"spot": spot, "rls": False, "force": False, "rls_spot": None}
        self.apply_default_grants(name)

    def apply_default_grants(self, name):
        for grant in self.defaults:
            if grant["kind"] == "tables" and self.schema_of(name) in grant["schemas"]:
                self.grants.append({**grant, "on": name, "kind": "table"})

    def drop_table(self, match, statement, spot):
        for raw in split_list(re.sub(r"\s+(?:cascade|restrict)\s*$", "", match["names"], flags=re.I)):
            self.forget_table(self.name(raw))

    def forget_table(self, name):
        self.tables.pop(name, None)
        self.policies = {k: p for k, p in self.policies.items() if k[0] != name}
        self.grants = [g for g in self.grants if g["on"] != name]

    def alter_table(self, match, statement, spot):
        name, rest = self.name(match["name"]), match["rest"]
        table = self.tables.get(name)
        switches = re.findall(r"\b(enable|disable|no\s+force|force)\s+row\s+level\s+security", rest, re.I)
        renamed = re.match(rf"rename\s+to\s+({WORD}|`[^`]+`)", rest, re.I)

        if switches:
            # A table made in the dashboard can still be locked here, so note it as known.
            table = table or self.tables.setdefault(
                name, {"spot": spot, "rls": False, "force": False, "rls_spot": None})
            for switch in map(str.lower, switches):
                table["force" if "force" in switch else "rls"] = switch in ("enable", "force")
            table["rls_spot"] = spot
        elif renamed and table:
            schema = name.rpartition(".")[0]
            self.rename_table(name, self.name(f"{schema}.{renamed[1]}" if schema else renamed[1]))

    def rename_table(self, old, new):
        self.tables[new] = self.tables.pop(old)
        self.policies = {(new if t == old else t, p): v for (t, p), v in self.policies.items()}
        for grant in self.grants:
            if grant["on"] == old:
                grant["on"] = new

    def schema_of(self, name):
        return name.rpartition(".")[0] or self.home

    # Policies

    def create_policy(self, match, statement, spot):
        policy = {"spot": spot, "verbs": VERBS, "to": ["public"], "using": None, "check": None,
                  "permissive": not re.match(r"\s*as\s+restrictive", match["rest"], re.I)}
        command = re.search(r"^\s*(?:as\s+\w+\s+)?for\s+(all|select|insert|update|delete)\b",
                            match["rest"], re.I)
        if command and command[1].lower() != "all":
            policy["verbs"] = [command[1].lower()]
        self.shape_policy(policy, match["rest"])
        self.policies[self.name(match["table"]), match["policy"].strip('"')] = policy

    def alter_policy(self, match, statement, spot):
        key = self.name(match["table"]), match["policy"].strip('"')
        renamed = re.match(rf"\s*rename\s+to\s+({WORD})", match["rest"], re.I)
        if key not in self.policies:
            return
        if renamed:
            self.policies[key[0], renamed[1].strip('"')] = self.policies.pop(key)
        else:
            self.shape_policy(self.policies[key], match["rest"])
            self.policies[key]["spot"] = spot

    def shape_policy(self, policy, rest):
        using = re.search(r"\busing\s*\(", rest, re.I)
        check = re.search(r"\bwith\s+check\s*\(", rest, re.I)
        clauses = min([m.start() for m in (using, check) if m] or [len(rest)])
        to = re.search(r"(?:^|\s)to\s+(.+)$", rest[:clauses].strip(), re.I | re.S)
        if to:
            policy["to"] = [self.name(r) for r in split_list(to[1])]
        if using:
            policy["using"] = inside_parens(rest, using.end() - 1)
        if check:
            policy["check"] = inside_parens(rest, check.end() - 1)

    def drop_policy(self, match, statement, spot):
        self.policies.pop((self.name(match["table"]), match["policy"].strip('"')), None)

    # Roles and grants

    def create_role(self, match, statement, spot):
        name = self.name(match["name"])
        role = self.roles.setdefault(name, {"spot": spot, "powers": set(), "member_of": []})
        for power in ("superuser", "bypassrls"):
            if re.search(rf"\bno{power}\b", match["rest"], re.I):
                role["powers"].discard(power)
            elif re.search(rf"\b{power}\b", match["rest"], re.I):
                role["powers"].add(power)

    def drop_role(self, match, statement, spot):
        for raw in split_list(match["names"]):
            self.roles.pop(self.name(raw), None)

    def grant_role(self, match, statement, spot):
        for member in split_list(re.sub(r"\s+with\s+.*$", "", match["to"], flags=re.I | re.S)):
            role = self.roles.setdefault(
                self.name(member), {"spot": spot, "powers": set(), "member_of": []})
            role["member_of"] += [(self.name(r), spot) for r in split_list(match["roles"])]

    def grant(self, match, statement, spot):
        entry = self.grant_terms(match)
        for kind, name in self.targets(match["on"]):
            for role in entry["to"]:
                self.grants.append({"on": name, "kind": kind, "to": role, "verbs": entry["verbs"],
                                    "spot": spot, "raw": match["on"]})

    def revoke(self, match, statement, spot):
        entry = self.grant_terms(match)
        for kind, name in self.targets(match["on"]):
            kept = []
            for grant in self.grants:
                if (grant["on"], grant["kind"]) == (name, kind) and grant["to"] in entry["to"]:
                    grant = {**grant, "verbs": [v for v in grant["verbs"] if v not in entry["verbs"]]}
                if grant["verbs"]:
                    kept.append(grant)
            self.grants = kept
            if kind == "function" and "execute" in entry["verbs"]:
                self.functions[name]["revoked"] |= set(entry["to"])

    def grant_terms(self, match):
        privileges = match["what"].lower()
        everything = re.match(r"\s*all\b", privileges)
        verbs = [v for v in VERBS + ["execute"] if everything or re.search(rf"\b{v}\b", privileges)]
        people = re.sub(r"\s+(?:with\s+grant\s+option|cascade|restrict|granted\s+by.*)\s*$", "",
                        match["to"], flags=re.I | re.S)
        return {"verbs": verbs, "to": [self.role_name(r) for r in split_list(people)]}

    def role_name(self, raw):
        host = re.match(r"\s*['`\"]([^'`\"]*)['`\"]\s*@\s*['`\"]([^'`\"]*)['`\"]", raw)
        return f"{host[1]}@{host[2]}" if host else self.name(re.sub(r"^group\s+", "", raw, flags=re.I))

    def targets(self, on):
        bulk = re.match(r"all\s+(tables|functions|routines)\s+in\s+schema\s+(.+)", on, re.I | re.S)
        if bulk:
            schemas = [self.name(s) for s in split_list(bulk[2])]
            kind, known = (("table", [*self.tables, *self.views]) if bulk[1].lower() == "tables"
                           else ("function", self.functions))
            return [(kind, n) for n in known
                    if self.schema_of(n[0] if kind == "function" else n) in schemas]

        if re.match(r"(?:function|routine)\s", on, re.I):
            wanted = [self.signature(f) for f in split_list(re.sub(r"^\w+\s+", "", on))]
            return [("function", known) for known in self.functions
                    if any(known[0] == n and count in (None, known[1]) for n, count in wanted)]

        if re.match(r"(?:schema|sequence|database|type|language|all\s+sequences|foreign|large)\s", on, re.I):
            return []
        return [("table", self.name(t)) for t in split_list(re.sub(r"^table\s+", "", on, flags=re.I))]

    def default_privileges(self, match, statement, spot):
        inner = re.match(r"(?:grant|revoke)\s+(?P<what>.+?)\s+on\s+(?P<on>\w+)\s+(?:to|from)\s+(?P<to>.+)$",
                         match["rest"], re.I | re.S)
        schemas = re.search(rf"in\s+schema\s+({WORD}(?:\s*,\s*{WORD})*)", match["scope"], re.I)
        if not inner:
            return

        terms = self.grant_terms(inner)
        named = [self.name(s) for s in split_list(schemas[1])] if schemas else [self.home]
        kind = inner["on"].lower()
        if match["rest"].lower().startswith("revoke"):
            self.defaults = [d for d in self.defaults if not (
                d["kind"] == kind and d["to"] in terms["to"] and set(d["schemas"]) <= set(named)
                and set(d["verbs"]) <= set(terms["verbs"]))]
        else:
            self.defaults += [{"kind": kind, "schemas": named, "to": r, "verbs": terms["verbs"],
                               "spot": spot, "raw": ""} for r in terms["to"]]

    # Functions and views

    def signature(self, raw):
        name = self.name(re.match(NAME, raw.strip())[0])
        return name, len(split_list(inside_parens(raw, 0))) if "(" in raw else None

    def create_function(self, match, statement, spot):
        name = self.name(match["name"])
        arguments = inside_parens(statement, match.end("name"))
        after = statement[match.end("name") + len(arguments):]
        header = re.sub(r"\$(\w*)\$.*?\$\1\$", " ", after, flags=re.S)
        body = re.search(r"\$(\w*)\$(.*?)\$\1\$", after, re.S)
        key = name, len(split_list(arguments))
        self.functions[key] = {
            "spot": spot,
            "definer": bool(re.search(r"\bsecurity\s+definer\b", header, re.I)),
            "path": bool(re.search(r"\bset\s+search_path\b", header, re.I)),
            "trigger": bool(re.search(r"\breturns\s+(?:event_)?trigger\b", header, re.I)),
            "body": body[2] if body else header,
            "revoked": self.functions.get(key, {}).get("revoked", set()),
        }

    def alter_function(self, match, statement, spot):
        name, count = self.signature(statement[match.start("name"):])
        for key, function in self.functions.items():
            if key[0] == name and count in (None, key[1]):
                if re.search(r"\bset\s+search_path\b", statement, re.I):
                    function["path"] = True
                rights = re.search(r"\bsecurity\s+(definer|invoker)\b", statement, re.I)
                if rights:
                    function["definer"] = rights[1].lower() == "definer"

    def drop_function(self, match, statement, spot):
        name, count = self.signature(match["rest"])
        for key in [k for k in self.functions if k[0] == name and count in (None, k[1])]:
            del self.functions[key]

    def create_view(self, match, statement, spot):
        header = re.split(r"\bas\b", statement[match.end():], maxsplit=1, flags=re.I)[0]
        name = self.name(match["name"])
        if name not in self.views:
            self.apply_default_grants(name)
        self.views[name] = {
            "spot": spot, "invoker": self.invoker(header), "stored": bool(match["stored"])}

    def alter_view(self, match, statement, spot):
        view = self.views.get(self.name(match["name"]))
        if view and "security_invoker" in statement.lower():
            view["invoker"] = self.invoker(statement)

    def invoker(self, text):
        option = re.search(r"\bsecurity_invoker\b(?:\s*=\s*'?(\w+))?", text, re.I)
        return bool(option) and (option[1] or "true").lower() in ("true", "on", "1", "yes")

    def drop_view(self, match, statement, spot):
        for raw in split_list(re.sub(r"\s+(?:cascade|restrict)\s*$", "", match["names"], flags=re.I)):
            name = self.name(raw)
            self.views.pop(name, None)
            self.grants = [g for g in self.grants if g["on"] != name]

    # The rest

    def add_bucket(self, match, statement, spot):
        columns = [self.name(c) for c in split_list(inside_parens(statement, match.end() - 1))]
        values = statement[match.end() + len(inside_parens(statement, match.end() - 1)):]
        for row in re.finditer(r"\((?:'(?:[^']|'')*'|[^()'])*\)", values.partition(" on conflict")[0]):
            cells = dict(zip(columns, split_list(row[0][1:-1])))
            bucket = cells.get("id", "?").strip("'")
            self.buckets[bucket] = {"spot": spot, "public": cells.get("public", "").lower() == "true"}

    def run_block(self, match, statement, spot):
        body = re.search(r"\$(\w*)\$(.*)\$\1\$", statement, re.S)
        if not body:
            return
        if re.search(r"\bexecute\b", body[2], re.I) and re.search(
                r"row\s+level|policy|grant|revoke", body[2], re.I):
            self.unreadable.append(spot)
        for offset, inner in statements(body[2]):
            inner = re.sub(r"^.*?\b(?:begin|then|loop|else)\s+(?=create|alter|drop|grant|revoke)", "",
                           inner, flags=re.I | re.S)
            line = spot["line"] + statement[:body.start(2) + offset].count("\n")
            self.apply(inner, {**spot, "line": line, "text": inner[:900]})


def _rule(pattern, action):
    return re.compile(pattern, re.I | re.S), action


RULES = [
    _rule(rf"create\s+(?:unlogged\s+|virtual\s+)?table\s+(?:if\s+not\s+exists\s+)?(?P<name>{NAME})", Schema.create_table),
    _rule(r"drop\s+table\s+(?:if\s+exists\s+)?(?P<names>.+)", Schema.drop_table),
    _rule(rf"alter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?(?P<name>{NAME})\s+(?P<rest>.+)", Schema.alter_table),
    _rule(rf"create\s+policy\s+(?P<policy>{WORD})\s+on\s+(?P<table>{NAME})(?P<rest>.*)", Schema.create_policy),
    _rule(rf"alter\s+policy\s+(?P<policy>{WORD})\s+on\s+(?P<table>{NAME})(?P<rest>.*)", Schema.alter_policy),
    _rule(rf"drop\s+policy\s+(?:if\s+exists\s+)?(?P<policy>{WORD})\s+on\s+(?P<table>{NAME})", Schema.drop_policy),
    _rule(rf"(?:create|alter)\s+(?:role|user)\s+(?:if\s+not\s+exists\s+)?(?P<name>{WORD})(?P<rest>.*)", Schema.create_role),
    _rule(r"drop\s+(?:role|user)\s+(?:if\s+exists\s+)?(?P<names>.+)", Schema.drop_role),
    _rule(r"alter\s+default\s+privileges\s*(?P<scope>.*?)\s*(?P<rest>\b(?:grant|revoke)\b.+)", Schema.default_privileges),
    _rule(r"grant\s+(?P<what>.+?)\s+on\s+(?P<on>.+?)\s+to\s+(?P<to>.+)", Schema.grant),
    _rule(r"revoke\s+(?:grant\s+option\s+for\s+)?(?P<what>.+?)\s+on\s+(?P<on>.+?)\s+from\s+(?P<to>.+)", Schema.revoke),
    _rule(r"grant\s+(?P<roles>.+?)\s+to\s+(?P<to>.+)", Schema.grant_role),
    _rule(rf"create\s+(?:or\s+replace\s+)?(?:function|procedure)\s+(?P<name>{NAME})", Schema.create_function),
    _rule(rf"alter\s+(?:function|procedure)\s+(?P<name>{NAME})", Schema.alter_function),
    _rule(r"drop\s+(?:function|procedure)\s+(?:if\s+exists\s+)?(?P<rest>.+)", Schema.drop_function),
    _rule(rf"create\s+(?:or\s+replace\s+)?(?P<stored>materialized\s+)?view\s+(?:if\s+not\s+exists\s+)?(?P<name>{NAME})", Schema.create_view),
    _rule(rf"alter\s+view\s+(?:if\s+exists\s+)?(?P<name>{NAME})", Schema.alter_view),
    _rule(r"drop\s+(?:materialized\s+)?view\s+(?:if\s+exists\s+)?(?P<names>.+)", Schema.drop_view),
    _rule(r"insert\s+into\s+\"?storage\"?\.\"?buckets\"?\s*\(", Schema.add_bucket),
    _rule(r"do\s", Schema.run_block),
]
