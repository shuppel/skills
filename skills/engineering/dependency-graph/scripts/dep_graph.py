#!/usr/bin/env python3
"""Layered dependency graph of a codebase, and a gate that keeps it untangled.

    dep_graph.py init            draft depgraph.json from today's imports
    dep_graph.py render          write the interactive page
    dep_graph.py check           fail on any tangle depgraph.json doesn't list
    dep_graph.py show MODULE     what a module needs and what breaks with it
    dep_graph.py baseline        rewrite the known tangles from today's code

Layers read top to bottom, and code may only reach down or sideways. A tangle is
an import that climbs to a higher layer, or one that closes a loop.
"""
import argparse
import base64
import html
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from fnmatch import fnmatchcase
from pathlib import Path

from imports import CODE, MANIFESTS, PYTHON, RUST, SCRIPT, read_imports, summary

ASSETS = Path(__file__).resolve().parent.parent / "assets"
CONFIG = "depgraph.json"
TESTS = re.compile(r"(^|/)(tests?|__tests__|benches|examples|node_modules|target|dist)/|(^|/)(test_[^/]*|conftest)\.py$|[._](test|spec)\.\w+$|\.d\.ts$")


# ------------------------------------------------------------------ graph

def loops(nodes, needs):
    """Groups of nodes that reach each other (Tarjan, without recursion)."""
    order, low, stack, on_stack, found = {}, {}, [], set(), []
    for root in nodes:
        if root in order:
            continue
        work = [(root, iter(sorted(needs[root])))]
        order[root] = low[root] = len(order)
        stack.append(root)
        on_stack.add(root)
        while work:
            node, rest = work[-1]
            for target in rest:
                if target not in order:
                    order[target] = low[target] = len(order)
                    stack.append(target)
                    on_stack.add(target)
                    work.append((target, iter(sorted(needs[target]))))
                    break
                if target in on_stack:
                    low[node] = min(low[node], order[target])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[node])
                if low[node] == order[node]:
                    at = stack.index(node)
                    group, stack[at:] = stack[at:], []
                    on_stack.difference_update(group)
                    if len(group) > 1:
                        found.append(sorted(group))
    return found


def reach(start, step):
    """Everything reachable from start, start itself left out."""
    seen, queue = {start}, [start]
    while queue:
        for target in step[queue.pop()] - seen:
            seen.add(target)
            queue.append(target)
    return seen - {start}


def adjacency(pairs):
    step = defaultdict(set)
    for a, b in pairs:
        step[a].add(b)
    return step


# ------------------------------------------------------------------- repo

def source_files(repo):
    listed = subprocess.run(["git", "-C", str(repo), "ls-files", "-co", "--exclude-standard"],
                            capture_output=True, text=True, check=True).stdout.splitlines()
    return sorted(f for f in listed if (repo / f).is_file() and not TESTS.search(f)
                  and (f.endswith(CODE) or f.rpartition("/")[2] in MANIFESTS))


def label_of(module):
    """server/src/ai/provider.rs → server/ai/provider; a folder keeps its name."""
    parts = [p for p in re.sub(r"\.\w+$", "", module).strip("/").split("/") if p != "src"]
    if len(parts) > 1 and parts[-1] in ("mod", "lib", "index", "__init__"):
        parts.pop()
    return "/".join(parts)


def matches(file, pattern):
    """Only * and ? are wild: Next.js names files `[slug]`."""
    return fnmatchcase(file, pattern.replace("[", "[[]"))


def place(file, layers):
    """The layer that claims a file, and its module: the file, or the folder a pattern ending in / names."""
    for i, layer in enumerate(layers):
        for pattern in layer["files"]:
            if pattern.endswith("/") and file.startswith(pattern):
                return i, pattern
            if matches(file, pattern):
                return i, file
    return None, file


def build(spec, files, imports, read):
    """One graph of the config: its modules, its lines, and which of them are tangles."""
    layers = spec["layers"]
    ours = [f for f in files if any(f.startswith(root) for root in spec["roots"])
            and f.endswith(CODE) and not any(matches(f, skip) for skip in spec.get("skip", []))]
    placed = {f: place(f, layers) for f in ours}

    modules = {}
    for file, (layer, module) in placed.items():
        entry = modules.setdefault(module, {"id": module, "label": label_of(module), "layer": layer, "files": [], "lines": 0, "says": {}})
        entry["files"].append(file)
        entry["lines"] += read(file).count("\n")
        entry["says"][file] = summary(file, read(file))

    first = {m["label"].split("/")[0] for m in modules.values() if "/" in m["label"]}
    if len(first) == 1 and all("/" in m["label"] for m in modules.values()):
        for module in modules.values():
            module["label"] = module["label"].partition("/")[2]

    seen_at = defaultdict(list)
    for file, target, line, types_only in imports:
        if file in placed and target in placed and placed[file][1] != placed[target][1]:
            seen_at[placed[file][1], placed[target][1]].append((f"{file}:{line}", types_only))

    def climbs(a, b):
        above, below = modules[a]["layer"], modules[b]["layer"]
        return above is not None and below is not None and below < above

    down = [pair for pair in seen_at if not climbs(*pair)]
    group = {m: i for i, members in enumerate(loops(sorted(modules), adjacency(down))) for m in members}
    kinds = {(a, b): "climbs" if climbs(a, b) else "loop" if a in group and group[a] == group.get(b) else "clean"
             for a, b in seen_at}

    # A clean line is implied when a longer clean path already joins its ends.
    clean = adjacency(pair for pair, kind in kinds.items() if kind == "clean")
    below = {m: reach(m, clean) for m in modules}
    implied = {(a, b) for a in modules for b in clean[a] if any(b in below[other] for other in clean[a] - {b})}

    edges = [{"from": a, "to": b, "kind": kinds[a, b], "implied": (a, b) in implied,
              "types": all(types for _, types in at), "at": sorted({where for where, _ in at}, key=line_key)}
             for (a, b), at in sorted(seen_at.items())]
    return {"name": spec["name"], "layers": [{k: layer.get(k, "") for k in ("name", "note")} for layer in layers],
            "modules": [{**m, "summary": says(m)} for m in modules.values()], "edges": edges, "known": spec.get("known", []),
            "loops": loops(sorted(modules), adjacency(seen_at))}


def line_key(where):
    file, _, line = where.rpartition(":")
    return file, int(line)


def says(module):
    """A module's summary: its only file's, or the one its folder's entry file gives."""
    entry = [f for f in module["files"] if re.search(r"/(mod|lib|index|__init__)\.\w+$", f)]
    return module["says"][entry[0]] if entry else next(iter(module["says"].values())) if len(module["files"]) == 1 else ""


def pair_text(edge):
    return f'{edge["from"]} -> {edge["to"]}'


def tangles(graph):
    return [e for e in graph["edges"] if e["kind"] != "clean"]


# --------------------------------------------------------------- commands

class Project:
    def __init__(self, repo):
        self.repo = repo
        self.files = source_files(repo)
        self._text = {}
        self.imports = list(read_imports(self.files, self.read))

    def read(self, file):
        if file not in self._text:
            self._text[file] = (self.repo / file).read_text(encoding="utf-8", errors="replace")
        return self._text[file]

    def config(self):
        path = self.repo / CONFIG
        if not path.exists():
            sys.exit(f"no {CONFIG} here; run init to draft one")
        return json.loads(path.read_text(encoding="utf-8"))

    def save(self, config):
        (self.repo / CONFIG).write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def graphs(self, config):
        return [build(spec, self.files, self.imports, self.read) for spec in config["graphs"]]


def draft(name, files, imports):
    """Layers from the imports alone: each file sits one above the deepest thing it needs."""
    needs = adjacency((a, b) for a, b, *_ in imports if a in files and b in files)
    group = {f: (f,) for f in files}
    for members in loops(files, needs):
        group.update(dict.fromkeys(members, tuple(members)))

    height = {}

    def climb(members):
        if members not in height:
            height[members] = 0
            under = {group[t] for f in members for t in needs[f]} - {members}
            height[members] = max((climb(u) + 1 for u in under), default=0)
        return height[members]

    rows = defaultdict(list)
    for file in files:
        rows[climb(group[file])].append(file)
    return {"name": name, "roots": sorted({f.split("/")[0] + "/" if "/" in f else f for f in files}),
            "layers": [{"name": f"layer {h}", "note": "", "files": rows[h]} for h in sorted(rows, reverse=True)],
            "known": []}


def init(project, args):
    if (project.repo / CONFIG).exists():
        sys.exit(f"{CONFIG} already exists; edit it instead")
    languages = {"rust": RUST, "scripts": SCRIPT, "python": PYTHON}
    config = {"name": project.repo.name, "graphs": []}
    for name, ends in languages.items():
        files = [f for f in project.files if f.endswith(ends)]
        if files:
            config["graphs"].append(draft(name, files, project.imports))
    if not config["graphs"]:
        sys.exit("no Rust, TypeScript, JavaScript or Python files found")
    project.save(config)
    baseline(project, args)


def baseline(project, _):
    config = project.config()
    for spec, graph in zip(config["graphs"], project.graphs(config)):
        spec["known"] = [pair_text(e) for e in tangles(graph)]
        print(f'{graph["name"]}: {len(spec["known"])} known tangles')
    project.save(config)


def check(project, _):
    failed = False
    for graph in project.graphs(project.config()):
        today, known = {pair_text(e): e for e in tangles(graph)}, set(graph["known"])
        homeless = [m["id"] for m in graph["modules"] if m["layer"] is None]
        fresh, fixed = [e for pair, e in today.items() if pair not in known], sorted(known - set(today))

        for edge in fresh:
            why = "climbs to a higher layer" if edge["kind"] == "climbs" else "closes a loop"
            print(f'{graph["name"]}: new tangle, {pair_text(edge)} {why}\n  {", ".join(edge["at"][:3])}')
        for module in homeless:
            print(f'{graph["name"]}: {module} has no layer; add it to {CONFIG}')
        for pair in fixed:
            print(f'{graph["name"]}: {pair} is untangled; delete it from "known" so it stays that way')

        silent = [f for m in graph["modules"] for f, said in m["says"].items() if not said]
        if silent:
            print(f'{graph["name"]}: {len(silent)} files don\'t say what they do, such as {", ".join(silent[:3])}')

        failed |= bool(fresh or homeless or fixed)
        print(f'{graph["name"]}: {len(graph["modules"])} modules, {len(graph["edges"])} lines, '
              f'{len(today)} tangles, {len(fresh)} new')
    sys.exit(1 if failed else 0)


def show(project, args):
    graphs = project.graphs(project.config())
    hits = [(g, m) for g in graphs for m in g["modules"]
            if args.module in (m["id"], *m["files"]) or f'/{m["label"]}'.endswith(f"/{args.module}")]
    if not hits:
        sys.exit(f"no module called {args.module}")
    for graph, module in hits:
        mine, label = module["id"], {m["id"]: m["label"] for m in graph["modules"]}
        layer = graph["layers"][module["layer"]]["name"] if module["layer"] is not None else "no layer"
        users = reach(mine, adjacency((e["to"], e["from"]) for e in graph["edges"]))
        print(f'{module["label"]} · {graph["name"]} · {layer} · {module["lines"]} lines')
        if said := says(module):
            print(said)
        for title, near, far in (("needs", "from", "to"), ("needed by", "to", "from")):
            print(f"{title}:")
            for edge in (e for e in graph["edges"] if e[near] == mine):
                flag = "" if edge["kind"] == "clean" else f'  [{edge["kind"]}]'
                print(f'  {label[edge[far]]}{flag}  {edge["at"][0]}')
        print(f"a change here can reach {len(users)} modules")


def render(project, args):
    config = project.config()
    graphs = project.graphs(config)
    data = json.dumps({"name": config["name"], "graphs": graphs}, ensure_ascii=False).replace("<", "\\u003c")
    fill = {"NAME": html.escape(config["name"]), "GRAPH": data,
            "FONT": base64.b64encode((ASSETS / "Shupp.otf").read_bytes()).decode()}
    page = re.sub(r"__(NAME|GRAPH|FONT)__", lambda m: fill[m[1]], (ASSETS / "page.html").read_text(encoding="utf-8"))
    out = args.out or project.repo / "depgraph.html"
    out.write_text(page, encoding="utf-8")
    for graph in graphs:
        kinds = Counter(e["kind"] for e in graph["edges"])
        print(f'{graph["name"]}: {len(graph["modules"])} modules, {len(graph["edges"])} lines, '
              f'{kinds["climbs"]} climb, {kinds["loop"]} in loops')
    print(f"wrote {out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=Path("."), help="repository root (default: here)")
    commands = parser.add_subparsers(dest="command", required=True)
    for run in (init, render, check, show, baseline):
        command = commands.add_parser(run.__name__)
        command.set_defaults(run=run)
        if run is render:
            command.add_argument("-o", "--out", type=Path)
        if run is show:
            command.add_argument("module")
    args = parser.parse_args()
    args.run(Project(args.repo.resolve()), args)


if __name__ == "__main__":
    main()
