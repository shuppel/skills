"""Reads one database out of the code, then asks whether that kind of database is locked."""

import re
from pathlib import Path

import app
from rules import read_rules, read_tree
from sql import Schema
from words import VERBS, finding, joined

ANYONE, SIGNED_IN = "anyone", "signed in"
SERVER_ONLY = {"service_role", "postgres", "supabase_admin"}

TITLES = {"supabase": "Supabase", "postgres": "Postgres", "mysql": "MySQL", "sqlite": "SQLite",
          "mongodb": "MongoDB", "firebase": "Firebase", "sqlserver": "SQL Server",
          "dynamodb": "DynamoDB", "redis": "Redis", "convex": "Convex", "pocketbase": "PocketBase"}
SQL_TYPES = ["supabase", "postgres", "mysql", "sqlite", "sqlserver"]

MANIFESTS = ["*package.json", "*Cargo.toml", "*requirements*.txt", "*pyproject.toml", "*go.mod",
             "*Gemfile", "*composer.json", "*pom.xml", "*build.gradle*", "*.csproj",
             "*.prisma", "*drizzle*.config.*"]
SIGNS = {
    "supabase": r"@supabase/[\w-]+|\bsupabase\b",
    "postgres": r"\"(?:pg|postgres|@neondatabase/serverless|@vercel/postgres)\"|psycopg\w*|asyncpg|tokio-postgres"
                r"|provider\s*=\s*\"postgresql\"|dialect:\s*['\"]postgresql|image:\s*['\"]?postgres|jackc/pgx|lib/pq|org\.postgresql|Npgsql"
                r"|features\s*=\s*\[[^\]]*\"postgres\"",
    "mysql": r"\"mysql2?\"|pymysql|mysqlclient|provider\s*=\s*\"mysql\"|dialect:\s*['\"]mysql"
             r"|image:\s*['\"]?(?:mysql|mariadb)|go-sql-driver|mysql-connector",
    "sqlite": r"better-sqlite3|\"sqlite3?\"|rusqlite|aiosqlite|@libsql/client|provider\s*=\s*\"sqlite\""
              r"|dialect:\s*['\"](?:sqlite|turso)|go-sqlite3|expo-sqlite",
    "mongodb": r"\"mongo(?:db|ose)\"|pymongo|motor\b|provider\s*=\s*\"mongodb\"|image:\s*['\"]?mongo\b|mongo-driver",
    "firebase": r"\"firebase(?:-admin)?\"|firebase[-_]admin",
    "sqlserver": r"\"mssql\"|pyodbc|provider\s*=\s*\"sqlserver\"|mssql/server",
    "dynamodb": r"client-dynamodb|dynamodb",
    "redis": r"\"(?:redis|ioredis|@upstash/redis)\"|^redis\b|image:\s*['\"]?redis",
    "convex": r"\"convex\"",
    "pocketbase": r"\"pocketbase\"",
}
OWN_FILES = {"supabase": ["supabase/config.toml", "*/supabase/config.toml"],
             "firebase": ["*firestore.rules", "*storage.rules", "*database.rules.json"],
             "sqlite": ["*wrangler.toml"], "convex": ["convex/schema.ts", "*/convex/schema.ts"]}


def detect(repo, compose=False):
    """Database types with the line that gives each one away.

    A compose file starts databases for others, so it only counts when nothing else names one.
    """
    found = {}
    for kind, patterns in OWN_FILES.items():
        for path in repo.matching(*patterns):
            if kind != "sqlite" or "d1_databases" in repo.read(path):
                found.setdefault(kind, repo.spot(path, 0))

    for path in repo.matching(*MANIFESTS, *(["*compose*.y*ml"] if compose else [])):
        for kind, sign in SIGNS.items():
            match = re.search(sign, repo.read(path), re.M)
            if match:
                found.setdefault(kind, repo.spot(path, match.start()))

    for path in repo.code():
        match = re.search(r"^\s*(?:import|from)\s+sqlite3\b|require\(['\"]node:sqlite|from ['\"]node:sqlite",
                          repo.read(path), re.M)
        if match:
            found.setdefault("sqlite", repo.spot(path, match.start()))

    if "supabase" in found:
        found.pop("postgres", None)
    return found


class Database:
    """One database: its kind, what the code says is in it, and who the code lets in."""

    def __init__(self, store, repo):
        self.repo, self.kind, self.spot, self.title = repo, store.kind, store.spot, store.title
        self.id, self.store = store.id, store
        self.schema = Schema(repo, "public" if self.kind in ("supabase", "postgres") else "")
        self.allows, self.functions, self.app_tables = [], {}, {}

        for path in store.sql:
            self.schema.load(path)
        if store.embedded:
            for path in repo.code():
                self.schema.load(path)
        if self.kind == "firebase":
            self._read_firebase()
        if self.kind == "mongodb":
            self._find_collections()

        self.bodies = {**self.functions, **{n: f["body"] for (n, _), f in self.schema.functions.items()}}

    def _read_firebase(self):
        for path in self.repo.matching("*.rules"):
            allows, functions = read_rules(self.repo, path)
            prefix = "files" if "storage" in path else ""
            self.allows += [{**a, "on": prefix + a["on"]} for a in allows]
            self.functions.update(functions)
        for path in self.repo.matching("*database.rules.json"):
            self.allows += [{**a, "on": "tree" + a["on"]} for a in read_tree(self.repo, path)]

    def _find_collections(self):
        shape = re.compile(r"(?:\bmongoose\.model|\bmodel|\.collection)\s*(?:<[^>]*>)?\(\s*['\"](\w+)['\"]")
        for path in self.repo.code():
            for match in shape.finditer(self.repo.read(path)):
                self.app_tables.setdefault(match[1], self.repo.spot(path, match.start()))

    @property
    def tables(self):
        return {**self.app_tables, **{n: t["spot"] for n, t in self.schema.tables.items()}}

    @property
    def in_app(self):
        """True when the database cannot tell users apart, so only app code guards the rows."""
        return self.kind in ("sqlite", "mysql", "mongodb") or (
            self.kind == "postgres" and not any(t["rls"] for t in self.schema.tables.values()))

    def served(self, name):
        """Whether Supabase's public API can reach this schema."""
        for path in self.repo.matching("*supabase/config.toml"):
            listed = re.search(r"^\[api\][^\[]*?^schemas\s*=\s*\[([^\]]*)\]", self.repo.read(path), re.M | re.S)
            if listed:
                return self.schema.schema_of(name) in re.findall(r"['\"](\w+)['\"]", listed[1])
        return self.schema.schema_of(name) == "public"

    def spelled_out(self, condition):
        """A condition together with the bodies of the functions it calls, three calls deep."""
        text, seen = condition or "", set()
        for _ in range(3):
            called = {n for n in self.bodies if n not in seen
                      and re.search(rf"\b{re.escape(n.split('.')[-1])}\s*\(", text)}
            seen |= called
            text += "".join("\n" + self.bodies[n] for n in sorted(called))
        return text

    def gates(self):
        """Policies and rules as gates: who they name, what they allow, and on which table."""
        gates = []
        for (table, name), policy in self.schema.policies.items():
            condition = policy["using"] if policy["using"] is not None else policy["check"]
            wider = " ".join(filter(None, [policy["using"], policy["check"]]))
            named = [r for r, _ in app.roles_tested(self.spelled_out(wider), allowing=True)]
            either = not named or re.search(r"\bor\b", wider, re.I)
            gates.append({
                "id": f"{table}: {name}", "label": name, "kind": "policy", "on": table,
                "verbs": policy["verbs"], "spot": policy["spot"], "permissive": policy["permissive"],
                "condition": condition, "check": policy["check"], "to": policy["to"],
                "who": sorted(set(named + (policy["to"] if either else []))),
                "every_row": policy["permissive"] and condition is not None and always(condition),
                "whole_table": always(condition) or only_signed_in(condition)})

        for allow in self.allows:
            if allow["condition"].strip() == "false":
                continue
            named = [r for r, _ in app.roles_tested(self.spelled_out(allow["condition"]), allowing=True)]
            open_to_all = always(allow["condition"])
            who = [ANYONE] if open_to_all else named or [
                SIGNED_IN if "auth" in self.spelled_out(allow["condition"]) else ANYONE]
            gates.append({
                "id": f"{allow['on']}: {' '.join(allow['verbs'])} if {allow['condition']}", "label": allow["condition"], "kind": "rule",
                "on": allow["on"], "verbs": allow["verbs"], "spot": allow["spot"], "permissive": True,
                "condition": allow["condition"], "check": None, "to": who, "who": sorted(set(who)),
                "every_row": open_to_all, "whole_table": open_to_all or only_signed_in(allow["condition"])})
        return gates


def bare(condition):
    text = re.sub(r"\s+", " ", condition or "").strip().lower()
    while text.startswith("(") and text.endswith(")") and text[1:-1].count("(") == text[1:-1].count(")") \
            and ")" not in text[1:-1].split("(")[0]:
        text = text[1:-1].strip()
    return text


def always(condition):
    return bare(condition) in {"true", "1=1", "1 = 1"}


def only_signed_in(condition):
    text = re.sub(r"\(\s*select\s+([\w.]+\(\))\s*(?:as\s+\w+\s*)?\)", r"\1", bare(condition))
    return bool(re.fullmatch(
        r"auth\.uid\(\) is not null|auth\.role\(\) = 'authenticated'(?:::text)?"
        r"|request\.auth\s*!=\s*null|request\.auth\.uid\s*!=\s*null|auth\s*!=\s*null|auth\.uid\s*!=\s*null", text))


def readable(name):
    """A table's name, or a Firebase path without its placeholders."""
    if "/" not in name:
        return name
    return " › ".join(p for p in re.sub(r"^tree/", "/", name).split("/") if p and p[0] not in "{$") or "your whole database"


def people(db, gate):
    """The people a wide rule lets in, as a reader would name them."""
    names = set(gate["to"])
    if gate["every_row"] and names & {"public", "anon", ANYONE}:
        return "Every login to this database" if db.kind == "postgres" else "Anyone on the internet"
    if names <= {"public", "anon", "authenticated", SIGNED_IN, ANYONE}:
        return "Anyone who signs up"
    return "The role " + joined(gate["to"])


# Each check returns how many things it looked at and what it found.

def row_security(db):
    found, looked = [], 0
    ruled = [t for t, _ in db.schema.policies]
    some_locked = any(t["rls"] for t in db.schema.tables.values())
    if db.kind != "supabase" and not some_locked and not ruled:
        return 0, []  # Leaves the locking to the app, which is checked by tracing its tables.
    for name, table in db.schema.tables.items():
        if db.kind == "supabase" and not db.served(name):
            continue
        looked += 1
        if table["rls"]:
            continue

        check = "row-ignored" if name in ruled else "row-off" if db.kind == "supabase" else "row-partial"
        if check == "row-partial" and not some_locked:
            continue
        found.append(finding(check, name, "look" if check == "row-partial" else "open",
                             table["rls_spot"] or table["spot"], f"alter table {name} enable row level security;"))
    return looked, found


def wide_policies(db):
    found, gates = [], [g for g in db.gates() if g["permissive"]]
    for gate in gates:
        if set(gate["to"]) <= SERVER_ONLY:
            continue
        reads, writes = "select" in gate["verbs"], set(gate["verbs"]) - {"select"}

        if gate["whole_table"]:
            # The key says what is wide, so accepting a public read never covers a later public write.
            check = "wide-" + "-".join(filter(None, ["read" if reads else "", "change" if writes else ""]))
            who = people(db, gate)
            strangers = " Unless you approve every account, that includes strangers." if who == "Anyone who signs up" else ""
            narrow = who.startswith("The role") or (who == "Anyone who signs up" and not writes)
            found.append(finding(check, gate["id"], "look" if narrow else "open", gate["spot"],
                                 f"{gate['label']}: {gate['condition']}", who=who, table=readable(gate["on"]), strangers=strangers))
        elif gate["check"] and always(gate["check"]) and "update" in gate["verbs"]:
            found.append(finding("given-away", gate["id"], "look", gate["spot"],
                                 f"with check ({gate['condition']})", table=readable(gate["on"])))
    return len(gates), found


def editable_claims(db):
    gates = db.gates()
    return len(gates), [
        finding("editable-claim", g["id"], "open", g["spot"], "Read the role from app_metadata, not user_metadata.", table=readable(g["on"]))
        for g in gates if re.search(r"\buser_metadata\b|raw_user_meta_data", db.spelled_out(f"{g['condition']} {g['check']}"))]


def owner_functions(db):
    found = []
    definers = {k: f for k, f in db.schema.functions.items() if f["definer"]}
    closed = {"public", "anon"} if db.kind == "supabase" else {"public"}
    for (name, _), function in definers.items():
        if not function["path"]:
            found.append(finding("function-path", name, "look", function["spot"],
                                 "Add set search_path = '' and write full names inside."))
        reachable = db.kind != "supabase" or db.served(name)
        if reachable and not function["trigger"] and not closed <= function["revoked"]:
            asks = re.search(r"auth\.(?:uid|jwt|role)\(\)|current_setting\(", function["body"])
            found.append(finding(
                "function-open", name, "look", function["spot"],
                f"revoke execute on function {name} from {', '.join(sorted(closed))}; "
                "then grant it back to the roles that need it, including any whose policies call it.",
                who="Anyone on the internet" if db.kind == "supabase" else "Every login to this database",
                checked="It does look at who is asking, so confirm that is enough." if asks
                else "It never looks at who is asking."))
    return len(definers), found


def views(db):
    found, looked = [], 0
    for name, view in db.schema.views.items():
        if db.kind == "supabase" and not db.served(name):
            continue
        looked += 1
        if view["stored"]:
            found.append(finding("stored-view", name, "look", view["spot"], f"revoke select on {name} from anon, authenticated;"
                                 if db.kind == "supabase" else ""))
        elif not view["invoker"]:
            found.append(finding("view", name, "open" if db.kind == "supabase" else "look", view["spot"],
                                 f"alter view {name} set (security_invoker = on);"))
    return looked, found


def grants_to_everyone(db):
    tables = [g for g in db.schema.grants if g["kind"] == "table"]
    return len(tables), [
        finding("grant-to-public", g["on"], "open", g["spot"], f"revoke all on {g['on']} from public;",
                does=joined([VERBS[v] for v in g["verbs"]])) for g in tables if g["to"] == "public" and g["verbs"]]


def strong_roles(db):
    return len(db.schema.roles), [
        finding("strong-role", name, "look", role["spot"], f"Has {joined(sorted(role['powers']))}.")
        for name, role in db.schema.roles.items() if role["powers"] and name not in SERVER_ONLY]


def owner_skips(db):
    locked = {n: t for n, t in db.schema.tables.items() if t["rls"]}
    loose = [n for n, t in locked.items() if not t["force"]]
    if not loose:
        return len(locked), []
    return len(locked), [finding("owner-skips", "this database", "look", locked[loose[0]]["rls_spot"],
                                 f"alter table {loose[0]} force row level security;")]


def session_settings(db):
    """Policies that read a setting are only as good as the code that sets it."""
    used = {}
    for gate in db.gates():
        for name in re.findall(r"current_setting\(\s*'([\w.]+)'", db.spelled_out(f"{gate['condition']} {gate['check']}")):
            if not name.startswith("request."):
                used.setdefault(name, gate["spot"])

    code = "\n".join(db.repo.read(p) for p in db.repo.code())
    found = []
    for name, spot in used.items():
        setter = re.search(rf"set_config\(\s*['\"]{re.escape(name)}['\"][^)]*|\bset\s+(?:local\s+|session\s+)?{re.escape(name)}\b", code, re.I)
        if not setter:
            found.append(finding("identity-missing", name, "look", spot, "Use set local in the same transaction as each query."))
        elif not re.search(r"\blocal\b|\btrue\b", setter[0], re.I):
            found.append(finding("identity-shared", name, "open", spot, "Use set local, or set_config(..., true), inside the transaction."))
    return len(used), found


def buckets(db):
    return len(db.schema.buckets), [
        finding("public-files", name, "look", b["spot"], "Set public to false and hand out signed URLs.")
        for name, b in db.schema.buckets.items() if b["public"]]


def service_key(db):
    """The service key skips every policy, so it must never reach a browser."""
    found, looked = [], 0
    for path in db.repo.paths:
        text = db.repo.read(path)
        for match in re.finditer(r"\w*SERVICE_ROLE\w*|sb_secret_\w{8,}", text):
            looked += 1
            saved = match[0].startswith("sb_secret_")
            shipped = re.match(r"(?:NEXT_PUBLIC|VITE|EXPO_PUBLIC|REACT_APP|PUBLIC|NUXT_PUBLIC)_", match[0]) \
                or re.match(r"\s*['\"]use client['\"]", text)
            if saved or shipped:
                found.append(finding("master-key-saved" if saved else "master-key-public", path, "open",
                                     db.repo.spot(path, match.start()), "" if saved else f"Remove {match[0]} from browser code."))
    return looked, found


def unseen_tables(db):
    used = app.client_tables(db.repo)
    known = {n.split(".")[-1] for n in [*db.schema.tables, *db.schema.views]}
    return len(used), [finding("unseen-table", name, "look", spot, "supabase db pull")
                       for name, spot in used.items() if name not in known]


def edge_functions(db):
    found, looked = [], 0
    for path in db.repo.matching("*supabase/config.toml"):
        for match in re.finditer(r"^\[functions\.([\w-]+)\]([^\[]*)", db.repo.read(path), re.M):
            looked += 1
            if re.search(r"^\s*verify_jwt\s*=\s*false", match[2], re.M):
                found.append(finding("open-function", match[1], "look", db.repo.spot(path, match.start()),
                                     "verify_jwt is false. Verify the webhook signature or the token inside."))
    return looked, found


def unreadable_sql(db):
    return len(db.schema.tables), [finding("unreadable-rules", s["path"], "look", s) for s in db.schema.unreadable]


def written_passwords(db):
    return len(db.schema.roles), [finding("password", s["path"], "open", s) for s in db.schema.passwords]


def mysql_logins(db):
    found, seen = [], 0
    for path in db.store.sql:
        for match in re.finditer(r"\bgrant\s+(.+?)\s+on\s+(\S+)\s+to\s+([^;]+)", db.repo.read(path), re.I | re.S):
            seen += 1
            spot = db.repo.spot(path, match.start(), match[0])
            who = re.sub(r"['\"`]", "", match[3].split()[0].partition("@")[0])
            if re.match(r"all\b", match[1], re.I) and match[2].replace("`", "") == "*.*":
                found.append(finding("login-everything", who, "open", spot, "Grant only select, insert, update and delete on its own database."))
            elif re.search(r"@\s*['\"`]%['\"`]", match[3]):
                found.append(finding("login-anywhere", who, "look", spot, "Replace '%' with the app's host."))
    return seen, found


def sqlite_files(db):
    files = [p for p in db.repo.every_path if Path(p).suffix in {".db", ".sqlite", ".sqlite3", ".db3"}]
    found = []
    for path in files:
        served = re.search(r"(?:^|/)(?:public|static|www|assets)/", path)
        found.append(finding("file-public" if served else "file-saved", path, "open" if served else "look",
                             {"path": path, "line": 1, "text": path}, "git rm --cached, add it to .gitignore, then clear it from history."))
    return len(files), found


def mongo_login(db):
    found, looked = [], 0
    for path in db.repo.matching("*compose*.y*ml", "*mongod*.conf", "*mongod*.y*ml", "*Dockerfile"):
        text = db.repo.read(path)
        image = re.search(r"image:\s*['\"]?mongo\b|^FROM\s+mongo\b", text, re.M)
        off = re.search(r"--noauth|authorization:\s*['\"]?disabled", text)
        looked += bool(image or off or "mongod" in path)
        if off or (image and "MONGO_INITDB_ROOT_USERNAME" not in text and "--auth" not in text):
            found.append(finding("no-login", path, "open", db.repo.spot(path, (off or image).start()),
                                 "Set MONGO_INITDB_ROOT_USERNAME and MONGO_INITDB_ROOT_PASSWORD."))
    return looked, found


def rules_present(db):
    paths = db.repo.matching("*.rules", "*database.rules.json")
    return max(1, len(paths)), [] if paths else [finding("no-rules", "Firebase", "look", db.spot, "firebase init")]


def catch_all_rules(db):
    return len(db.allows), [
        finding("catch-all", g["id"], "open" if g["every_row"] else "look", g["spot"], "Delete it and allow each collection by name.")
        for g in db.gates() if re.fullmatch(r"(?:files)?(?:/b/\{\w+\}/o)?/\{\w+=\*\*\}|tree/", g["on"])]


def dated_rules(db):
    return len(db.allows), [finding("test-mode", g["id"], "open", g["spot"], g["condition"])
                            for g in db.gates() if re.search(r"request\.time\s*<|\bnow\s*<", g["condition"])]


def tables_visible(db):
    count = len(db.tables)
    return max(1, count), [] if count else [finding("hidden-tables", db.id, "look", db.spot)]


VISIBLE = ("Its tables are in the code", tables_visible)
ROWS = ("Every table has its lock on", row_security)
WIDE = ("No rule lets everyone in", wide_policies)
SHARED = [("Saved views follow the locks", views), ("Powerful functions are limited", owner_functions),
          ("No passwords in the code", written_passwords), ("Every rule could be read", unreadable_sql)]
CHECKS = {
    "supabase": [VISIBLE, ROWS, WIDE, ("Rules don't trust what users can edit", editable_claims),
                 ("The master key stays on the server", service_key), ("Every table the app uses can be seen", unseen_tables),
                 ("Uploaded files are private", buckets), ("Background functions check the caller", edge_functions), *SHARED],
    "postgres": [VISIBLE, ROWS, WIDE, *SHARED, ("Nothing is open to every login", grants_to_everyone),
                 ("The app can't skip the locks", owner_skips), ("No login is above the locks", strong_roles),
                 ("The database knows who is asking", session_settings)],
    "mysql": [VISIBLE, ("Logins are limited", mysql_logins), ("No passwords in the code", written_passwords)],
    "sqlite": [VISIBLE, ("The database file is out of reach", sqlite_files)],
    "mongodb": [VISIBLE, ("It asks for a password", mongo_login)],
    "firebase": [("Its rules are in the code", rules_present), WIDE,
                 ("No rule covers everything", catch_all_rules), ("Not left in test mode", dated_rules)],
}
