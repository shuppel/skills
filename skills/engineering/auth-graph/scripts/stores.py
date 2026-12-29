"""Tells a repo's databases apart, and links each app to the ones its code proves it uses."""

import fnmatch
import posixpath
import re

from databases import SQL_TYPES, TITLES, detect
from words import finding, joined
from workspace import folder_of, inside

PROVIDERS = {"postgresql": "postgres", "postgres": "postgres", "cockroachdb": "postgres", "mysql": "mysql",
             "sqlite": "sqlite", "turso": "sqlite", "mongodb": "mongodb", "sqlserver": "sqlserver"}
DIALECTS = [("postgres", r"row\s+level\s+security|\bjsonb\b|\btimestamptz\b|\bbigserial\b|\bserial\b|gen_random_uuid|language\s+plpgsql"),
            ("mysql", r"\bauto_increment\b|\bengine\s*=|`\w+`\s*\("),
            ("sqlite", r"\bautoincrement\b|^\s*pragma\b|without\s+rowid")]
IMAGES = {"postgres": r"postgres|postgis/\S+|pgvector/\S+", "mysql": r"mysql|mariadb", "mongodb": r"mongo", "redis": r"redis"}
NOT_SCHEMA = re.compile(r"(?:^|[./_-])(?:down|rollback|seeds?)\.sql$")


class Store:
    def __init__(self, kind, home, spot, folder=None, name=""):
        self.kind, self.home, self.spot, self.name = kind, home, spot, name
        self.folders = [folder] if folder else []
        self.sql, self.embedded, self.links = [], False, {}
        self.id = ""

    @property
    def title(self):
        return TITLES.get(self.kind, self.kind)


class Stores:
    def __init__(self, repo, workspace, listed, prove):
        self.repo, self.ws = repo, workspace
        self.stores, self.flags = [], []
        self.clients = {f: detect(workspace.files(f)) for f in workspace.folders}
        if not any(self.clients.values()):
            self.clients["."] = detect(workspace.files("."), compose=True)

        if listed is None:
            self._find()
        else:
            self._take(listed, prove)
        self._name_them()
        self._flag_sharing()

    # Found by reading

    def _find(self):
        self._from_config()
        self._place_sql()
        self._link_clients()
        self._merge_by_address()
        self._hand_down()
        self._count_started()
        self._choose_embedded()

    def _add(self, kind, home, spot, folder=None, name=""):
        store = Store(kind, home, spot, folder, name)
        self.stores.append(store)
        return store

    def homed(self, folder, kind=None):
        return [s for s in self.stores if s.home == folder and kind in (None, s.kind)]

    def _from_config(self):
        """Tools that write down which database their folder is for."""
        repo, owner = self.repo, self.ws.owner
        projects = {}
        for path in repo.paths:
            match = re.match(r"(?:(.*)/)?supabase/(?:config\.toml|migrations/[^/]+\.sql)$", path)
            if match:
                projects.setdefault(match[1] or ".", path)
        for base, path in projects.items():
            self._add("supabase", owner(path), repo.spot(path, 0), posixpath.normpath(f"{base}/supabase"))

        for path in repo.matching("*.prisma"):
            text = repo.read(path)
            block = re.search(r"\bdatasource\s+\w+\s*\{[^}]*\}", text)
            kind = block and re.search(r'provider\s*=\s*"(\w+)"', block[0])
            if kind and kind[1] in PROVIDERS:
                variable = re.search(r'env\("(\w+)"\)', block[0])
                self._configured(PROVIDERS[kind[1]], path, block.start(), folder_of(path),
                                 self._name_from(variable and variable[1]))

        for path in repo.matching("*drizzle*.config.*"):
            text = repo.read(path)
            kind = re.search(r"dialect:\s*['\"](\w+)", text)
            out = re.search(r"\bout:\s*['\"]([^'\"]+)", text)
            if kind and kind[1] in PROVIDERS:
                variable = re.search(r"process\.env\.(\w+)", text)
                folder = posixpath.normpath(posixpath.join(folder_of(path), out[1] if out else "drizzle"))
                self._configured(PROVIDERS[kind[1]], path, kind.start(), folder, self._name_from(variable and variable[1]))

        for path in repo.matching("*wrangler.toml"):
            for block in re.finditer(r"^\[\[d1_databases\]\](?:\n(?!\[).*)*", repo.read(path), re.M):
                name = re.search(r'database_name\s*=\s*"([^"]+)"', block[0])
                folder = re.search(r'migrations_dir\s*=\s*"([^"]+)"', block[0])
                self._configured("sqlite", path, block.start(), posixpath.normpath(
                    f"{folder_of(path)}/{folder[1] if folder else 'migrations'}"), name[1] if name else "")

        for path in repo.matching("*.rules", "*database.rules.json"):
            if not self.homed(owner(path), "firebase"):
                self._add("firebase", owner(path), repo.spot(path, 0), folder_of(path))

    def _configured(self, kind, path, offset, folder, name):
        home = self.ws.owner(path)
        hosted = self.homed(home, "supabase") if kind == "postgres" else []
        if hosted and len(hosted) == 1:
            hosted[0].folders.append(folder)
        else:
            self._add(kind, home, self.repo.spot(path, offset), folder, name)

    def _name_from(self, variable):
        name = re.sub(r"_?(?:DATABASE|DB|POSTGRES|PG|MYSQL|MONGO(?:DB)?)?_?(?:URL|URI)$", "", variable or "")
        return name.lower().replace("_", "-")

    def _place_sql(self):
        for path in self.repo.matching("*.sql"):
            if NOT_SCHEMA.search(path):
                continue
            holders = [(f, s) for s in self.stores for f in s.folders if inside(path, f)]
            if holders:
                max(holders, key=lambda pair: len(pair[0]))[1].sql.append(path)
                continue

            home = self.ws.owner(path)
            known = [k for k in self.clients[home] if k in SQL_TYPES]
            kind = self._kind_of(self.repo.read(path), known, home)
            if kind is None:
                self.flags.append(("app", home, finding("unplaced-sql", path, "look", self.repo.spot(path, 0))))
                continue
            store = next(iter(self.homed(home, kind)), None) or self._add(
                kind, home, self.clients[home].get(kind) or self.repo.spot(path, 0))
            store.sql.append(path)

    def _kind_of(self, text, known, home):
        written = [kind for kind, sign in DIALECTS if re.search(sign, text, re.I | re.M)]
        for kind in written:
            if kind == "postgres" and "supabase" in known:
                return "supabase"
            if not known or kind in known:
                return kind
        if known:
            hosted = [s.kind for s in self.homed(home) if s.kind in known]
            return (hosted or known)[0]
        anywhere = {k for found in self.clients.values() for k in found if k in SQL_TYPES}
        return anywhere.pop() if len(anywhere) == 1 else None

    def _link_clients(self):
        waiting = [(f, kind, spot) for f, kinds in self.clients.items() for kind, spot in kinds.items()]
        addressed = {(c["folder"], c["kind"]) for c in self.ws.connections}
        for folder, kind, spot in sorted(waiting, key=lambda w: w[0] not in self.ws.shared()):
            own = self.homed(folder, kind)
            if own:
                # A folder that only holds settings or SQL is where a database lives, not an app that uses it.
                if len(self.ws.folders) == 1 or self.ws.files(folder).code():
                    for store in own:
                        store.links[folder] = {"spot": spot, "sure": True}
                continue

            through = [(s, how) for f, how in self.ws.uses(folder).items() for s in self.homed(f, kind)]
            if through:
                for store, how in through:
                    store.links[folder] = {"spot": how, "sure": True}
                continue

            # One hosted project, or one set of SQL at the root, is almost surely the one meant.
            # An app that writes down its own address needs no guess.
            hosted = kind in ("supabase", "firebase", "convex")
            likely = [] if (folder, kind) in addressed else [
                s for s in self.stores if s.kind == kind and (hosted or s.home == ".")]
            if len(likely) == 1:
                likely[0].links[folder] = {"spot": spot, "sure": False}
            elif likely:
                self.flags.append(("app", folder, finding("unclear-database", self.ws.names[folder], "look", spot,
                                                          kind=TITLES.get(kind, kind))))
            else:
                self._add(kind, folder, spot).links[folder] = {"spot": spot, "sure": True}

        for store in self.stores:
            if store.home not in store.links and self.ws.files(store.home).code():
                store.links[store.home] = {"spot": store.spot, "sure": True}

    def _merge_by_address(self):
        """Two folders given the same address are using the same database. A guess never merges anything."""
        first = {}
        for link in self.ws.connections:
            linked = [s for s in self.stores if s.kind == link["kind"] and s.links.get(link["folder"], {}).get("sure")]
            if len(linked) != 1:
                continue
            store, key = linked[0], (link["kind"], link["address"])
            store.name = store.name or link["name"]
            other = first.setdefault(key, store)
            if other is store:
                store.links[link["folder"]] = {"spot": link["spot"], "sure": True}
                continue

            keep, drop = (store, other) if store.sql and not other.sql else (other, store)
            keep.sql += drop.sql
            keep.folders += drop.folders
            keep.links.update(drop.links)
            keep.links[link["folder"]] = {"spot": link["spot"], "sure": True}
            self.stores.remove(drop)
            first = {k: keep if s is drop else s for k, s in first.items()}

    def _hand_down(self):
        """An app that uses a shared package uses that package's databases."""
        apps = self.ws.apps()
        for store in self.stores:
            for folder in apps:
                for package, spot in self.ws.uses(folder).items():
                    if package in store.links:
                        store.links.setdefault(folder, {"spot": spot, "sure": store.links[package]["sure"]})
            store.links = {f: link for f, link in store.links.items() if f in apps}

    def _count_started(self):
        for path in self.repo.matching("*compose*.y*ml"):
            for kind, image in IMAGES.items():
                started = list(re.finditer(rf"image:\s*['\"]?(?:{image})(?::|\s|['\"]|$)", self.repo.read(path), re.M))
                seen = [s for s in self.stores if s.kind == kind] or [
                    s for s in self.stores if kind == "postgres" and s.kind == "supabase"]
                if len(started) > max(1, len(seen)):
                    self.flags.append(("app", self.ws.owner(path), finding(
                        "uncounted-databases", path, "look", self.repo.spot(path, started[0].start()),
                        started=len(started), seen=len(seen), kind=TITLES[kind])))

    def _choose_embedded(self):
        """SQL written inside code belongs to one database of its folder; SQLite is the usual one."""
        for folder in {s.home for s in self.stores}:
            homed = [s for s in self.homed(folder) if s.kind in SQL_TYPES]
            if homed:
                min(homed, key=lambda s: (s.kind != "sqlite", bool(s.sql))).embedded = True

    # Listed by hand

    def _take(self, listed, prove):
        for entry in listed:
            name, kind = entry.get("name", entry["type"]), entry["type"]
            links = {}
            by_name = {n: f for f, n in self.ws.names.items()}
            for link in entry.get("apps", []):
                folder = by_name.get(link["app"], link["app"])
                spot = prove(f"{link['app']} uses {name}", link)
                if spot and folder in self.ws.folders:
                    links[folder] = {"spot": spot, "sure": True}
            if not entry.get("apps"):
                links = {f: {"spot": kinds[kind], "sure": True} for f, kinds in self.clients.items() if kind in kinds}

            sql = [p for p in self.repo.matching("*.sql")
                   if any(fnmatch.fnmatch(p, pattern) for pattern in entry.get("sql", [])) and not NOT_SCHEMA.search(p)]
            if not links and not sql:
                prove(f"database {name}", {"at": "", "quote": ""})
                continue
            home = self.ws.owner(sql[0]) if sql else next(iter(links))
            spot = next((link["spot"] for link in links.values()), None) or self.repo.spot(sql[0], 0)
            store = self._add(kind, home, spot, name=name)
            store.sql, store.links = sql, links
            store.embedded = not sql
        self._hand_down()

    # Shared by both

    def _name_them(self):
        def plain(store):
            return store.name or (self.ws.names[store.home] if store.home != "." else store.title)

        for ways in (plain, lambda s: f"{plain(s)} {s.title}" if plain(s) != s.title else plain(s),
                     lambda s: f"{plain(s)} ({(s.folders or [s.home])[0]})"):
            unnamed = [s for s in self.stores if not s.id]
            wanted = [ways(s) for s in unnamed]
            for store, name in zip(unnamed, wanted):
                if wanted.count(name) == 1 and all(name != s.id for s in self.stores):
                    store.id = name
        for index, store in enumerate(s for s in self.stores if not s.id):
            store.id = f"{store.title} {index + 1}"

    def _flag_sharing(self):
        for store in self.stores:
            if len(store.links) > 1:
                names = [self.ws.names[f] for f in store.links]
                self.flags.append(("store", store.id, finding(
                    "shared-database", store.id, "look", next(iter(store.links.values()))["spot"], apps=joined(names))))
