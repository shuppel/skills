#!/usr/bin/env python3
"""Shows who can reach what in each app of a codebase, and whether each database is locked.

Every role, gate and route has to point at a line that is really in the repo.
Anything that can't is reported and left out of the picture.
"""

import argparse
import fnmatch
import json
import re
import sys
from collections import Counter
from pathlib import Path

import app
from databases import ANYONE, CHECKS, SIGNED_IN, Database
from sources import Repo
from stores import Stores
from words import LEVELS, WHO, finding, use
from workspace import Slice, Workspace

FACTS = "authgraph.json"
PAGE = Path(__file__).resolve().parent.parent / "assets" / "page.html"
EVERYONE = {ANYONE, SIGNED_IN}
WORST_FIRST = ["open", "unread", "look"]


def simple(text):
    """A name without case, punctuation or plural, so `users` matches `prisma.user`."""
    return re.sub(r"[^a-z0-9]", "", text.lower()).rstrip("s")


def place(spot):
    return f"{spot['path']}:{spot['line']}"


class Graph:
    """Roles, gates and routes belong to a folder; tables and policies belong to a database.

    Two services can each have an `admin`, or a `users` table, and they stay two things.
    """

    def __init__(self, root):
        file = Path(root) / FACTS
        self.facts = json.loads(file.read_text("utf-8")) if file.exists() else {}
        self.repo = Repo(root, self.facts.get("skip", []))
        self.problems = []
        self.ws = Workspace(self.repo, {a["name"]: a["path"] for a in self.facts.get("apps", [])})
        self.stores = Stores(self.repo, self.ws, self.facts.get("databases"), self.prove)
        self.databases = [Database(store, self._part_of(store)) for store in self.stores.stores]
        self.found_routes = app.routes(self.repo)

        self.who, self.gates, self.routes = {}, {}, []
        self._read_roles()
        self._read_gates()
        self._read_routes()
        self._add_database_people()
        self.apps = self._shown_apps()
        self.reports = [*self._report_project(), *map(self._report_app, self.apps), *map(self._report_database, self.databases)]
        self._settle()

    def _part_of(self, store):
        """The files that say anything about one database: its own, and those of the apps using it."""
        folders = {store.home, "."} if store.home not in self.ws.apps() else {store.home}
        for folder in store.links:
            folders |= {folder, *(p for p in self.ws.uses(folder))}
        alone = len(self.ws.folders) == 1
        return Slice(self.repo, lambda path: alone or self.ws.owner(path) in folders
                     or (store.kind == "mongodb" and "compose" in path))

    # Reading authgraph.json, one proof at a time

    def prove(self, what, entry, *must_say):
        spot = self.repo.prove(entry.get("at", ""), entry.get("quote"))
        if not spot:
            self.problems.append(f"{what}: {entry.get('at') or 'no file given'} does not say "
                                 f"\"{entry.get('quote') or ''}\"")
            return None

        silent = [word for word in must_say if word.lower() not in entry["quote"].lower()]
        if silent:
            self.problems.append(f"{what}: the quoted code never names {', '.join(silent)}")
            return None
        return spot

    def _in_reach(self, folder):
        """Where a name used in this folder may be defined: here, in what it uses, then at the root."""
        return [folder, *self.ws.uses(folder), "."]

    def _find(self, kept, folder, name):
        return next((kept[scope, name] for scope in self._in_reach(folder) if (scope, name) in kept), None)

    def _person(self, scope, name, kind, spot):
        return self.who.setdefault((scope, name), {
            "key": f"who:{scope}:{name}", "id": name, "scope": scope, "kind": kind, "spot": spot, "inherits": []})

    def _read_roles(self):
        listed = []
        for role in self.facts.get("roles", []):
            spot = self.prove(f"role {role['id']}", role, role["id"])
            if spot:
                listed.append((role, self._person(self.ws.owner(spot["path"]), role["id"], "role", spot)))

        for role, person in listed:
            for link in role.get("inherits", []):
                spot = self.prove(f"role {role['id']} inherits {link['role']}", link, role["id"], link["role"])
                parent = self._find(self.who, person["scope"], link["role"])
                if spot and parent:
                    person["inherits"].append({"to": parent["key"], "spot": spot})

    def _read_gates(self):
        for gate in self.facts.get("gates", []):
            names = [r for r in gate.get("allows", []) if r not in EVERYONE]
            spot = self.prove(f"gate {gate['id']}", gate, *names)
            if not spot:
                continue

            folder = self.ws.owner(spot["path"])
            missing = [r for r in names if not self._find(self.who, folder, r)]
            if missing:
                self.problems.append(f"gate {gate['id']}: allows {', '.join(missing)}, which is not a proven role")
                continue
            who = [self._find(self.who, folder, r) or self._person(folder, r, "level", spot)
                   for r in gate.get("allows") or [SIGNED_IN]]
            self.gates[folder, gate["id"]] = {
                "key": f"gate:{folder}:{gate['id']}", "id": gate["id"], "scope": folder, "spot": spot,
                "who": [w["key"] for w in who], "condition": gate.get("condition", "")}

    def _read_routes(self):
        for entry in self.facts.get("routes", []):
            what = f"route {entry['id']}"
            spot = self.prove(what, entry)
            if not spot:
                continue
            folder = self.ws.owner(spot["path"])
            gates = [self._gate_on(what, folder, entry, gate) for gate in entry.get("gates", [])]
            touches = [self._touched(what, folder, touch) for touch in entry.get("touches", [])]
            self._add_route(folder, entry["id"], spot, gates=[g for g in gates if g], touches=[t for t in touches if t],
                            covers=entry.get("covers", []), read="gates" in entry and all(gates))

        keys = Counter(r["key"] for r in self.routes)
        self.problems += [f"route {key.split(':', 2)[2]}: listed twice" for key, count in keys.items() if count > 1]
        busy = Counter(place(spot) for _, spot in self.found_routes)
        listed = list(self.routes)
        for name, spot in self.found_routes:
            if not any(self._covers(route, name, spot, busy[place(spot)] == 1) for route in listed):
                self._add_route(self.ws.owner(spot["path"]), name, spot)

    def _add_route(self, folder, name, spot, gates=(), touches=(), covers=(), read=False):
        self.routes.append({"key": f"route:{folder}:{name}", "id": name, "scope": folder, "spot": spot, "gates": list(gates),
                            "touches": list(touches), "covers": covers, "read": read})

    def _gate_on(self, what, folder, entry, gate):
        name = gate if isinstance(gate, str) else gate["gate"]
        proof = entry if isinstance(gate, str) else gate
        spot = self.prove(f"{what} behind {name}", proof)
        known = self._find(self.gates, folder, name)
        if not known:
            self.problems.append(f"{what}: {name} is not a proven gate that this app can use")
            return None

        same_file = spot and spot["path"] == known["spot"]["path"] and proof is not entry
        if spot and name.lower() not in proof["quote"].lower() and not same_file:
            self.problems.append(f"{what}: the quoted code never names {name}")
            return None
        return {"gate": known, "spot": spot} if spot else None

    def _touched(self, what, folder, touch):
        name = touch["table"]
        spot = self.prove(f"{what} touches {name}", touch)
        homes = [db for db in self.databases if name in db.tables and folder in db.store.links
                 and touch.get("db", db.id) == db.id]
        if spot and not homes:
            self.problems.append(f"{what}: no table {name} is created in a database this app uses")
        elif spot and len(homes) > 1:
            self.problems.append(f"{what}: {name} is in {' and '.join(db.id for db in homes)}, so say which with \"db\"")
        elif spot and simple(name.split(".")[-1]) not in simple(touch["quote"]):
            self.problems.append(f"{what}: the quoted code never names {name}")
        elif spot:
            return {"table": f"table:{homes[0].id}:{name}", "spot": spot}
        return None

    def _covers(self, route, name, spot, alone):
        address = name.split(" ")[1] if " " in name else name
        same_line = place(route["spot"]) == place(spot) and (alone or address in route["id"].split(" "))
        return same_line or any(
            fnmatch.fnmatch(name, c) or spot["path"].startswith(c) for c in route["covers"])

    def _add_database_people(self):
        """People named by policies and grants. An app's own role is reused when only one can be meant."""
        for db in self.databases:
            users = list(db.store.links)
            home = users[0] if len(users) == 1 else f"db {db.id}"

            def person(name, kind, spot):
                if kind != "login":
                    same = {p["key"]: p for u in users for p in [self._find(self.who, u, name)] if p}
                    if len(same) == 1:
                        return next(iter(same.values()))
                return self._person(home, name, kind, spot)

            for name, role in db.schema.roles.items():
                made = person(name, "login", role["spot"])
                made["inherits"] += [{"to": person(parent, "login", spot)["key"], "spot": spot}
                                     for parent, spot in role["member_of"]]
            db.gate_list = db.gates()
            for gate in db.gate_list:
                gate["key"] = f"gate:db {db.id}:{gate['id']}"
                gate["keys"] = [person(n, "level" if n in EVERYONE else "login" if n in gate["to"] else "role",
                                       gate["spot"])["key"] for n in gate["who"]]
            for grant in db.schema.grants:
                if grant["kind"] == "table":
                    grant["key"] = person(grant["to"], "login", grant["spot"])["key"]

        for route in self.routes:
            if route["read"] and not route["gates"]:
                self._person(route["scope"], ANYONE, "level", route["spot"])

    def _shown_apps(self):
        """Folders worth a card: the ones with routes, gates or a database, plus any that others import."""
        busy = {r["scope"] for r in self.routes} | {f for s in self.stores.stores for f in s.links}
        shown = [f for f in self.ws.folders if f in busy]
        return shown or ["."]

    # Checking

    def _report_project(self):
        flags = [f for where, owner, f in self.stores.flags if where == "app" and owner not in self.apps]
        found = [self._about("project", f) for f in flags]
        return [{"key": "project", "title": "Whole project", "kind": "app", "checks": [
            self._check("project", "Every database is accounted for", len(found), found)]}] if found else []

    def _report_app(self, folder):
        routes = [r for r in self.routes if r["scope"] == folder]
        several = len(self.apps) > 1
        ungated = [{**self._about(r["key"], finding("route-service" if several else "route", r["id"], "open", r["spot"], use=use(r["id"]))), "check": "route"}
                   for r in routes if r["read"] and not r["gates"]]
        unread = [self._about(r["key"], finding("unread", r["id"], "unread", r["spot"], f"Add its gates to {FACTS}.", use=use(r["id"])))
                  for r in routes if not r["read"]]

        # Shared code is reported once, under the first app that uses it.
        reach = [folder, *(p for p in self.ws.uses(folder) if self._users_of(p)[0] == folder)]
        used = {g["gate"]["key"] for r in self.routes for g in r["gates"]}
        gates = [g for g in self.gates.values() if g["scope"] in reach]
        idle_gates = [self._about(g["key"], finding("unused-gate", g["id"], "look", g["spot"])) for g in gates if g["key"] not in used]

        asked = {k for g in self.gates.values() for k in g["who"]} | {k for db in self.databases for g in db.gate_list for k in g["keys"]}
        asked |= {link["to"] for p in self.who.values() for link in p["inherits"]}
        roles = [p for p in self.who.values() if p["kind"] == "role" and p["scope"] in reach]
        idle_roles = [self._about(p["key"], finding("unused-role", p["id"], "look", p["spot"])) for p in roles if p["key"] not in asked]

        name = self.ws.names[folder]
        flags = [self._about(f"app:{folder}", f) for where, owner, f in self.stores.flags if where == "app" and owner == folder]
        checks = [
            self._check(name, "Every way in has been read", len(routes), unread),
            self._check(name, "Every way in checks who is asking", len(routes) - len(unread), ungated),
            self._check(name, "Every check is used", len(gates), idle_gates),
            self._check(name, "Every role opens something", len(roles), idle_roles)]
        checks = checks[:1] + [c for c in checks[1:] if c["looked"]]
        if flags:
            checks.append(self._check(name, "Its databases are known", len(flags), flags))
        return {"key": f"app:{folder}", "title": name, "kind": "app", "checks": checks + self._by_hand(name, folder, None)}

    def _report_database(self, db):
        checks = []
        for title, run in CHECKS.get(db.kind, []):
            looked, found = run(db)
            checks.append(self._check(db.id, title, looked, [self._about(self._place_in(db, f["on"]), f) for f in found]))
        if db.in_app and db.tables:
            reached = {t["table"] for r in self.routes for t in r["touches"]}
            checks.append(self._check(db.id, "Every table is traced to the app", len(db.tables), [
                self._about(f"table:{db.id}:{name}", finding("untraced", name, "look", spot, f"Add touches in {FACTS}."))
                for name, spot in db.tables.items() if f"table:{db.id}:{name}" not in reached]))
        shared = [self._about(f"db:{db.id}", f) for where, owner, f in self.stores.flags if where == "store" and owner == db.id]
        if len(db.store.links) > 1:
            checks.append(self._check(db.id, "One app uses it", len(db.store.links), shared))

        by_hand = self._by_hand(db.id, None, db)
        if db.kind not in CHECKS and not by_hand:
            checks.append(self._check(db.id, "Checked by a person", 1, [self._about(f"db:{db.id}", finding(
                "by-hand", db.title, "look", db.spot, "See references/databases.md."))]))
        return {"key": f"db:{db.id}", "title": db.id, "kind": db.title, "checks": checks + by_hand}

    def _place_in(self, db, name):
        gate = next((g for g in db.gate_list if g["id"] == name), None)
        return gate["key"] if gate else f"table:{db.id}:{name}" if name in db.tables else f"db:{db.id}"

    def _about(self, key, found):
        return {**found, "about": key}

    def _by_hand(self, owner, folder, db):
        """Findings a person wrote down, each still tied to a quote."""
        checks = []
        for entry in self.facts.get("findings", []):
            spot = self.repo.prove(entry.get("at", ""), entry.get("quote"))
            if db is None:
                mine = "db" not in entry and spot and self.ws.owner(spot["path"]) == folder
            else:
                mine = entry.get("db") in (db.id, db.kind)
            if not mine:
                continue
            if not spot:
                self.prove(f"finding {entry['title']}", entry)
                continue
            found = [] if entry.get("level") == "locked" else [{
                "check": "by-hand", "on": entry["title"], "level": entry.get("level", "look"), "title": entry["title"],
                "risk": entry.get("risk", ""), "fix": entry.get("fix", ""), "code": entry.get("code", ""), "spot": spot,
                "about": f"db:{db.id}" if db else f"app:{folder}"}]
            checks.append(self._check(owner, entry["title"], 1, found))
        return checks

    def _check(self, owner, name, looked, found):
        accepted = {a["finding"]: a.get("why", "") for a in self.facts.get("accepted", [])}
        repeats = Counter()
        for item in found:
            key = f"{owner}/{item['check']}: {item['on']}"
            repeats[key] += 1
            item["key"] = key if repeats[key] == 1 else f"{key} #{repeats[key]}"
            item["accepted"] = accepted.get(item["key"])
        live = [f["level"] for f in found if f["accepted"] is None]
        looked = max(looked, len(found))
        state = next((s for s in WORST_FIRST if s in live), "locked" if looked else "nothing")
        return {"name": name, "looked": looked, "state": state, "findings": found}

    @property
    def findings(self):
        return [f for report in self.reports for check in report["checks"] for f in check["findings"]]

    def _settle(self):
        keys = {f["key"] for f in self.findings}
        for entry in self.facts.get("accepted", []):
            if entry["finding"] not in keys:
                self.problems.append(f"accepted \"{entry['finding']}\" is no longer found, so delete its entry")
            elif not entry.get("why"):
                self.problems.append(f"accepted \"{entry['finding']}\" needs a why")
        for entry in self.facts.get("findings", []):
            if not self.repo.prove(entry.get("at", ""), entry.get("quote")) and "db" not in entry:
                self.prove(f"finding {entry['title']}", entry)
            if "db" in entry and entry["db"] not in {x for db in self.databases for x in (db.id, db.kind)}:
                self.problems.append(f"finding {entry['title']}: there is no database called {entry['db']}")

    # Drawing

    def drawing(self):
        """Nodes, lines and the access table, ready for the page."""
        self.nodes, self.lines, self.access = [], [], []
        self.states = {}
        for item in self.findings:
            level = item["level"] if item["accepted"] is None else "accepted"
            self.states.setdefault(item["about"], set()).add(level)

        for db in self.databases:
            for gate in db.gate_list:
                self.states.setdefault(f"table:{db.id}:{gate['on']}", set()).update(self.states.get(gate["key"], set()))

        for person in self.who.values():
            self._node(person["key"], "who", person["id"], person["scope"], person["spot"], kind=person["kind"],
                       note=self._who_note(person))
            for link in person["inherits"]:
                self._line(person["key"], link["to"], "inherits", link["spot"])
        for gate in self.gates.values():
            self._node(gate["key"], "gate", gate["id"], gate["scope"], gate["spot"], kind="check", note=gate["condition"])
            for who in gate["who"]:
                self._line(who, gate["key"], "allows", gate["spot"])
        for route in self.routes:
            self._draw_route(route)
        for db in self.databases:
            self._draw_database(db)
        return {"nodes": self.nodes, "lines": self.lines, "access": self.access,
                "apps": self._app_cards(), "databases": self._database_cards()}

    def _who_note(self, person):
        if person["id"] == "public":
            db = next((d for d in self.databases if any(person["id"] in g["to"] for g in d.gate_list)), None)
            return "everyone, signed in or not" if db and db.kind == "supabase" else "every login to this database"
        return WHO.get(person["id"], "")

    def _users_of(self, scope):
        """The apps a part of the graph belongs to."""
        if scope.startswith("db "):
            store = next(s for s in self.stores.stores if s.id == scope[3:])
            return [f for f in self.apps if f in store.links]
        return [f for f in self.apps if f == scope or scope in self.ws.uses(f)] or ([scope] if scope in self.apps else [])

    def _node(self, key, column, label, scope, *spots, state="", **more):
        levels = self.states.get(key, set()) | ({state} if state else set())
        fallback = "" if column == "who" else "locked"
        self.nodes.append({"key": key, "column": column, "label": label, "scope": scope, "apps": self._users_of(scope),
                           "state": next((s for s in [*WORST_FIRST, "accepted"] if s in levels), fallback),
                           "spots": list(spots), **more})

    def _line(self, start, end, kind, spot):
        self.lines.append({"from": start, "to": end, "kind": kind, "spot": spot})

    def _draw_route(self, route):
        self._node(route["key"], "route", route["id"], route["scope"], route["spot"], kind="way in")
        for gate in route["gates"]:
            self._line(gate["gate"]["key"], route["key"], "allows", gate["spot"])
        for touch in route["touches"]:
            self._line(route["key"], touch["table"], "touches", touch["spot"])
        if route["read"]:
            if not route["gates"]:
                self._line(f"who:{route['scope']}:{ANYONE}", route["key"], "open", route["spot"])
            self.access.append({"key": route["key"], "cells": {w: {"use": "all"} for w in self._who_enters(route)}})

    def _who_enters(self, route):
        """With several gates in a row, the ones that name real roles decide."""
        levels = {p["key"] for p in self.who.values() if p["kind"] == "level"}
        groups = [self._with_heirs(g["gate"]["who"]) for g in route["gates"]]
        strict = [who for who in groups if not who <= levels] or groups
        return sorted(set.intersection(*strict)) if strict else [f"who:{route['scope']}:{ANYONE}"]

    def _with_heirs(self, keys):
        """These roles, plus every role that takes on their powers."""
        reached = set(keys)
        while True:
            heirs = {p["key"] for p in self.who.values() if any(i["to"] in reached for i in p["inherits"])}
            if heirs <= reached:
                return reached
            reached |= heirs

    def _draw_database(self, db):
        scope = f"db {db.id}"
        reached = {t["table"] for r in self.routes for t in r["touches"]}
        places = dict(db.tables)
        for gate in db.gate_list:
            places.setdefault(gate["on"], gate["spot"])

        for name, spot in places.items():
            key = f"table:{db.id}:{name}"
            table = db.schema.tables.get(name)
            off = table is not None and not table["rls"]
            spots = [spot] + ([table["rls_spot"]] if table and table["rls_spot"] else [])
            self._node(key, "table", name, scope, *spots, kind=db.id,
                       state="unread" if db.in_app and key not in reached else "")

            cells = {}
            for gate in (g for g in db.gate_list if g["on"] == name):
                self._node(gate["key"], "gate", gate["label"], scope, gate["spot"], kind=gate["kind"], off=off,
                           limits=not gate["permissive"], verbs=gate["verbs"], note=gate["condition"] or "",
                           state="open" if off else "")
                for who in gate["keys"]:
                    self._line(who, gate["key"], "allows", gate["spot"])
                self._line(gate["key"], key, "off" if off else "allows", gate["spot"])
                if gate["permissive"] and not off:
                    for who in self._with_heirs(gate["keys"]):
                        row = cells.setdefault(who, {})
                        for verb in gate["verbs"]:
                            row[verb] = "all" if gate["whole_table"] else row.get(verb, "some")

            for grant in db.schema.grants:
                if grant["kind"] == "table" and grant["on"] == name and off:
                    self._line(grant["key"], key, "open" if db.kind == "supabase" else "allows", grant["spot"])
                    for who in self._with_heirs([grant["key"]]):
                        cells.setdefault(who, {}).update({v: "all" for v in grant["verbs"]})
            if cells:
                self.access.append({"key": key, "cells": cells})

    def _tally(self, key):
        report = next(r for r in self.reports if r["key"] == key)
        live = Counter(f["level"] for c in report["checks"] for f in c["findings"] if f["accepted"] is None)
        return {**{level: live[level] for level in WORST_FIRST}, "checked": any(c["looked"] for c in report["checks"])}

    def _app_cards(self):
        return [{"key": f"app:{f}", "folder": f, "label": self.ws.names[f], "tally": self._tally(f"app:{f}"),
                 "routes": sum(r["scope"] == f for r in self.routes),
                 "uses": [{"label": self.ws.names[p], "spot": s} for p, s in self.ws.uses(f).items()]} for f in self.apps]

    def _database_cards(self):
        return [{"key": f"db:{db.id}", "id": db.id, "label": db.id, "kind": db.title, "spot": db.spot,
                 "tally": self._tally(f"db:{db.id}"), "tables": len(db.tables), "inApp": db.in_app and bool(db.tables),
                 "links": [{"app": f, **link} for f, link in db.store.links.items() if f in self.apps]}
                for db in self.databases]


# Commands

def scan(graph, options):
    print("Apps")
    for folder in graph.apps:
        used = [f"{graph.ws.names[p]} ({place(s)})" for p, s in graph.ws.uses(folder).items()]
        print(f"  {graph.ws.names[folder]:<20} {folder}" + (f"   uses {', '.join(used)}" if used else ""))

    print("\nDatabases")
    for db in graph.databases:
        print(f"  {db.id:<20} {db.title}, {place(db.spot)}, {len(db.tables)} tables, {len(db.gate_list)} policies or rules")
        for folder, link in db.store.links.items():
            print(f"      {'used by' if link['sure'] else 'probably used by'} {graph.ws.names[folder]}  {place(link['spot'])}")
        if not db.store.links:
            print("      no app here uses it")
    if not graph.databases:
        print("  none found")

    print("\nRole-like words (read each one; chat messages have roles too)")
    known = {p["id"] for p in graph.who.values()}
    for name, spots in sorted(app.role_words(graph.repo).items()):
        print(f" {' ' if name in known else '?'}{name:<20} {', '.join(map(place, spots[:4]))}{' …' if len(spots) > 4 else ''}")

    print("\nGuard-like words")
    for name, spots in sorted(app.guards(graph.repo).items(), key=lambda pair: -len(pair[1])):
        print(f"  {name:<28} {len(spots):>3}  {', '.join(map(place, spots[:3]))}{' …' if len(spots) > 3 else ''}")

    print("\nRoutes")
    for route in graph.routes:
        print(f" {' ' if route['read'] else '?'}{graph.ws.names[route['scope']]:<16} {route['id']:<44} {place(route['spot'])}")
    return 0


def draft(graph, options):
    target = graph.repo.root / FACTS
    if target.exists():
        print(f"{FACTS} is already here. Run check to see what it is missing.")
        return 1
    routes = [{"id": r["id"], "at": place(r["spot"]),
               "quote": graph.repo.read(r["spot"]["path"]).splitlines()[r["spot"]["line"] - 1].strip()}
              for r in graph.routes]
    facts = {"name": graph.repo.root.name, "skip": [], "roles": [], "gates": [], "routes": routes, "accepted": []}
    target.write_text(json.dumps(facts, indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(f"Wrote {FACTS} with {len(routes)} routes to read. Roles and gates are yours to add.")
    return 0


def check(graph, options):
    if options.json:
        print(json.dumps({"problems": graph.problems, "reports": graph.reports}, indent=2, ensure_ascii=False))
    else:
        _print_reports(graph)
    live = {f["level"] for f in graph.findings if f["accepted"] is None}
    return 1 if graph.problems or live & {"open", "unread"} else 0


def _print_reports(graph):
    marks = {"locked": "✓", "open": "✗", "look": "!", "unread": "?", "nothing": "·"}
    for report in graph.reports:
        print(f"\n{report['title']}" + ("" if report["kind"] in ("app", report["title"]) else f" ({report['kind']})"))
        for item in report["checks"]:
            print(f"  {marks[item['state']]} {item['name']}  ({item['looked'] or 'nothing here'}{' looked at' if item['looked'] else ''})")
            for found in item["findings"]:
                level = "accepted" if found["accepted"] is not None else found["level"]
                print(f"\n      {LEVELS[level]}: {found['title']}\n        {found['risk']}")
                print(f"        {'Accepted: ' + found['accepted'] if level == 'accepted' else 'What to do: ' + found['fix']}")
                print(f"        [{found['key']}]  {place(found['spot'])}" + (f"\n        {found['code']}" if found["code"] else ""))

    if graph.problems:
        print(f"\nNot proven, so left out ({FACTS})")
        for problem in graph.problems:
            print(f"  ✗ {problem}")
    unlisted = sorted(set(app.role_words(graph.repo)) - {p["id"] for p in graph.who.values()})
    if unlisted:
        print(f"\nRole-like words nobody has placed: {', '.join(unlisted)}")


def show(graph, options):
    drawing = graph.drawing()
    nodes = {n["key"]: n for n in drawing["nodes"]}
    picked = [n for n in nodes.values() if n["label"].lower() == options.name.lower()] or [
        n for n in nodes.values() if options.name.lower() in n["label"].lower()]
    if not picked:
        print(f"Nothing in the code is called {options.name}.")
        return 1

    for node in picked:
        print(f"\n{node['label']}  ({node['column']}, {node['scope']})  {', '.join(place(s) for s in node['spots'])}")
        for line in drawing["lines"]:
            if node["key"] in (line["from"], line["to"]):
                into = line["to"] == node["key"]
                other = nodes[line["from" if into else "to"]]
                print(f"  {'←' if into else '→'} {line['kind']:<8} {other['label']}  {' '.join(other.get('verbs', []))}  {place(line['spot'])}")
    return 0


def render(graph, options):
    data = {"name": graph.facts.get("name") or graph.repo.root.name, "problems": graph.problems,
            "reports": graph.reports, **graph.drawing()}
    safe = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028")
    Path(options.output).write_text(PAGE.read_text("utf-8").replace("__DATA__", safe), "utf-8")
    print(f"Wrote {options.output}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", default=".")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("scan", help="list what to read").set_defaults(run=scan)
    commands.add_parser("init", help=f"draft {FACTS}").set_defaults(run=draft)
    checking = commands.add_parser("check", help="exit 1 when something is open, unread or unproven")
    checking.add_argument("--json", action="store_true")
    checking.set_defaults(run=check)
    showing = commands.add_parser("show", help="one role, gate, route or table")
    showing.add_argument("name")
    showing.set_defaults(run=show)
    drawing = commands.add_parser("render", help="write the page")
    drawing.add_argument("-o", "--output", default="authgraph.html")
    drawing.set_defaults(run=render)

    options = parser.parse_args()
    if not Path(options.repo).is_dir():
        parser.error(f"{options.repo} is not a folder")
    try:
        graph = Graph(options.repo)
    except (json.JSONDecodeError, KeyError) as error:
        sys.exit(f"{FACTS} can't be read: {error!r}")
    sys.exit(options.run(graph, options))


if __name__ == "__main__":
    main()
