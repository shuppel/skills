#!/usr/bin/env python3
"""Turn a folder of PRDs into one self-contained HTML program graph.

usage: prd_graph.py PATH [-o OUT.html] [--json OUT.json] [--check]

PATH is a folder with one markdown file per PRD (plus an optional program.md),
or a single PRD file. The page shows the PRDs as nodes and the dependencies
between them as edges, and each PRD opens into its own requirements graph.

Standard library only (Python 3.8+). Exits 2 and writes nothing when the PRDs
have errors (duplicate IDs, unknown references, dependency cycles).
"""

import argparse
import html
import json
import re
import sys
import textwrap
from collections import Counter, namedtuple
from pathlib import Path

ID = r"[A-Z]{1,5}-?\d+(?:\.\d+)*"
SLUG = r"[a-z0-9][a-z0-9_-]*"
BULLET = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
ITEM_ID = re.compile(rf"^(?:\*\*({ID})\*\*[:.)\-]?|({ID}):)\s*(.*)$", re.S)
RELATION = re.compile(r"[_*(\[]*\s*\b(depends on|affects)\s*:\s*(.+?)\s*[_*)\]]*\s*$", re.I | re.M)
META = re.compile(r"^\s*(?:[-*]\s+)?\**\s*(area|status|depends on)\s*:\s*\**\s*(.+?)\s*$", re.I)
MODAL = re.compile(r"\b(shall|should)\b", re.I)
RESERVED = "program"
MAX_REQ_CHARS = 240

# A reference such as `core`, `core/FR-1.1` or `FR-1.1`, read by classify().
Ref = namedtuple("Ref", "kind prd req")


# ---------------------------------------------------------------- parsing

def split_tokens(body):
    parts = re.split(r"\s*[,;]\s*|\s+and\s+", body)
    return [t for t in (p.strip(" .`*_") for p in parts) if t]


def classify(token):
    """Read a reference: 'x' is prd/ID, 'local' an ID in the same PRD, 'prd' a PRD slug.

    The kind is None when the token is none of these.
    """
    cross = re.fullmatch(rf"({SLUG})/({ID})", token)
    if cross:
        return Ref("x", cross.group(1), cross.group(2))
    if re.fullmatch(ID, token):
        return Ref("local", None, token)
    if re.fullmatch(SLUG, token):
        return Ref("prd", token, None)
    return Ref(None, None, None)


def section_of(heading):
    name = heading.strip().rstrip(":").lower()
    if name.startswith("problem"):
        return "problem"
    if name.startswith("summary"):
        return "summary"
    if name.startswith(("requirement", "functional")):
        return "requirements"
    if name.endswith("questions") or name == "question":
        return "questions"
    return None


def parse_item(raw, default_id):
    """Split one bullet into id, statement and relation clauses."""
    match = ITEM_ID.match(raw.strip())
    if match:
        item_id, rest = (match.group(1) or match.group(2)), match.group(3)
    else:
        item_id, rest = None, raw
    clauses = []

    def take(found):
        clauses.append((found.group(1).lower(), split_tokens(found.group(2))))
        return ""

    rest = RELATION.sub(take, rest)
    return {
        "id": item_id or default_id,
        "auto_id": item_id is None,
        "text": " ".join(rest.split()),
        "clauses": clauses,
    }


def add_part(doc, name, part_id=None):
    part = {"id": part_id or f"P{len(doc['parts']) + 1}", "name": name, "reqs": []}
    doc["parts"].append(part)
    return part


def parse_prd(source):
    doc = {"title": None, "meta": {}, "problem": "", "summary": "", "parts": [], "questions": []}
    warnings = []
    section, part, current, base = None, None, None, None
    raw = {"problem": [], "summary": []}
    items = []  # (kind, part, [lines])

    for line in source.splitlines():
        if re.match(r"^#\s+\S", line) and doc["title"] is None:
            doc["title"] = line[1:].strip()
            continue
        if section is None and doc["title"] is not None:
            meta = META.match(line)
            if meta:
                key = meta.group(1).lower()
                doc["meta"][key] = split_tokens(meta.group(2)) if key == "depends on" else meta.group(2)
                continue
        heading = re.match(r"^##\s+(.*)$", line)
        if heading:
            section = section_of(heading.group(1))
            part, current, base = None, None, None
            if section is None:
                warnings.append(f"ignored section: {heading.group(1).strip()}")
            continue
        heading = re.match(r"^###\s+(.*)$", line)
        if heading and section == "requirements":
            name = heading.group(1).strip()
            explicit = re.match(r"^P(\d+)\s*[:.\-–]\s*(.+)$", name)
            if explicit:
                part = add_part(doc, explicit.group(2), f"P{explicit.group(1)}")
            else:
                part = add_part(doc, name)
            current, base = None, None
            continue

        if section in ("problem", "summary"):
            raw[section].append(line.rstrip())
        elif section in ("requirements", "questions"):
            bullet = BULLET.match(line)
            if bullet:
                indent = len(bullet.group(1).expandtabs(4))
                base = indent if base is None else base
                if indent <= base:
                    if section == "requirements" and part is None:
                        part = add_part(doc, "Requirements")
                    current = [bullet.group(3)]
                    items.append((section, part, current))
                else:
                    current.append(bullet.group(3))
            elif line.strip() and current is not None:
                current.append(line.strip())

    for key in ("problem", "summary"):
        doc[key] = re.sub(r"\n{3,}", "\n\n", "\n".join(raw[key]).strip())

    for kind, owner, lines in items:
        text = "\n".join(lines)
        if kind == "requirements":
            default = f"FR-{doc['parts'].index(owner) + 1}.{len(owner['reqs']) + 1}"
            owner["reqs"].append(parse_item(text, default))
        else:
            doc["questions"].append(parse_item(text, f"Q{len(doc['questions']) + 1}"))

    if doc["title"] is None:
        warnings.append("no '# Title' line")
    return doc, warnings


# --------------------------------------------------- one PRD's own graph

class PrdBuilder:
    """Builds one PRD's graph, its links to other PRDs, and the errors and warnings found on the way.

    index maps every PRD ID to the set of its requirement IDs.
    """

    def __init__(self, prd_id, doc, index):
        self.prd_id, self.doc, self.index = prd_id, doc, index
        self.nodes, self.edges, self.links = [], [], []
        self.errors, self.warnings = [], []
        self.seen = {}

    def build(self):
        """Return ({nodes, edges}, links, errors, warnings)."""
        self.add_nodes()
        self.link_requirements()
        self.link_questions()
        for key, label in (("problem", "Problem statement"), ("summary", "Summary")):
            if not self.doc[key]:
                self.warnings.append(f"{label} is empty")
        if not self.doc["parts"]:
            self.warnings.append("no requirements yet")
        self.errors.extend(find_cycles(self.edges))
        unique = []
        for edge in self.edges:
            if edge not in unique:
                unique.append(edge)
        return {"nodes": self.nodes, "edges": unique}, self.links, self.errors, self.warnings

    def kind_of(self, node_id):
        return self.seen.get(node_id, {}).get("kind")

    def add(self, node):
        if node["id"] in self.seen:
            self.errors.append(f"duplicate ID {node['id']}")
            return
        node["ext"] = {"needs": [], "needed_by": []}
        self.seen[node["id"]] = node
        self.nodes.append(node)

    def add_nodes(self):
        self.add({"id": "PRD", "kind": "root", "name": self.doc["title"], "text": self.doc["title"]})
        for part in self.doc["parts"]:
            self.add({"id": part["id"], "kind": "part", "name": part["name"], "text": part["name"]})
            self.edges.append({"from": "PRD", "to": part["id"], "kind": "contains"})
            if not part["reqs"]:
                self.warnings.append(f"{part['id']} ({part['name']}) has no requirements")
            for req in part["reqs"]:
                self.add({"id": req["id"], "kind": "req", "part": part["id"], "text": req["text"],
                          "priority": self.priority_of(req)})
                self.edges.append({"from": part["id"], "to": req["id"], "kind": "contains"})
        for question in self.doc["questions"]:
            self.add({"id": question["id"], "kind": "question", "text": question["text"]})

    def priority_of(self, req):
        """Warn about the wording and numbering of a requirement; return 'shall', 'should' or None."""
        modal = {m.lower() for m in MODAL.findall(req["text"])}
        if not modal:
            self.warnings.append(f"{req['id']} has neither shall nor should")
        elif len(modal) == 2:
            self.warnings.append(f"{req['id']} mixes shall and should; split it")
        if len(req["text"]) > MAX_REQ_CHARS:
            self.warnings.append(f"{req['id']} is long; it may hold several requirements")
        if req["auto_id"]:
            self.warnings.append(f"requirement without an ID was numbered {req['id']}")
        return "shall" if "shall" in modal else "should" if modal else None

    def link_requirements(self):
        for part in self.doc["parts"]:
            for req in part["reqs"]:
                for word, tokens in req["clauses"]:
                    if word != "depends on":
                        self.warnings.append(f"{req['id']}: 'Affects:' belongs on open questions and was ignored")
                        continue
                    for token in tokens:
                        self.link_requirement(req["id"], token)

    def link_requirement(self, req_id, token):
        ref = classify(token)
        if ref.kind == "x" and ref.prd == self.prd_id:
            ref = Ref("local", None, ref.req)
        if ref.kind == "local":
            self.link_local(req_id, ref.req)
        elif ref.kind == "x":
            self.link_cross(req_id, ref)
        elif ref.kind == "prd":
            self.link_prd(req_id, ref.prd)
        else:
            self.errors.append(f"{req_id}: cannot read reference '{token}'")

    def link_local(self, req_id, target_id):
        target = self.kind_of(target_id)
        if target_id == req_id:
            self.errors.append(f"{req_id} depends on itself")
        elif target == "question":
            self.edges.append({"from": target_id, "to": req_id, "kind": "affects"})
        elif target == "req":
            self.edges.append({"from": req_id, "to": target_id, "kind": "depends"})
        else:
            self.errors.append(f"{req_id} depends on unknown requirement or question {target_id}")

    def link_cross(self, req_id, ref):
        if ref.prd not in self.index:
            self.errors.append(f"{req_id}: {self.unknown_prd(ref.prd)}")
        elif ref.req not in self.index[ref.prd]:
            self.errors.append(f"{req_id} depends on {ref.prd}/{ref.req}, but {ref.prd} has no requirement {ref.req}")
        else:
            self.links.append({"req": req_id, "prd": ref.prd, "to": ref.req})

    def link_prd(self, req_id, prd):
        if prd == self.prd_id:
            self.errors.append(f"{req_id} depends on its own PRD")
        elif prd not in self.index:
            self.errors.append(f"{req_id}: {self.unknown_prd(prd)}")
        else:
            self.links.append({"req": req_id, "prd": prd, "to": None})

    def unknown_prd(self, token):
        hint = f" (PRD IDs are lowercase file names: {', '.join(sorted(self.index)[:4])}...)" if self.index else ""
        return f"unknown PRD {token}{hint}"

    def link_questions(self):
        for question in self.doc["questions"]:
            qid = question["id"]
            affected = 0
            for word, tokens in question["clauses"]:
                if word != "affects":
                    self.warnings.append(f"{qid}: 'Depends on:' belongs on requirements and was ignored")
                    continue
                for token in tokens:
                    if self.kind_of(token) in ("req", "part"):
                        self.edges.append({"from": qid, "to": token, "kind": "affects"})
                        affected += 1
                    else:
                        self.errors.append(f"{qid} affects unknown requirement or part {token}"
                                           " (a question can only affect items in its own PRD)")
            if not affected and not any(e["from"] == qid for e in self.edges):
                self.warnings.append(f"{qid} does not say what it affects")


def find_cycles(edges, label="dependency cycle"):
    graph = {}
    for edge in edges:
        if edge["kind"] == "depends":
            graph.setdefault(edge["from"], []).append(edge["to"])
    state, stack, found = {}, [], []

    def visit(node):
        state[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                found.append(f"{label}: " + " -> ".join(stack[stack.index(nxt):] + [nxt]))
            elif nxt not in state:
                visit(nxt)
        stack.pop()
        state[node] = 2

    for node in list(graph):
        if node not in state:
            visit(node)
    return found


# ------------------------------------------------------------- the program

def slugify(stem):
    return re.sub(r"[^a-z0-9_-]+", "-", stem.lower()).strip("-")


def collect(path):
    """Return (program_file or None, [(prd_id, area_hint, file)])."""
    root = Path(path)
    if root.is_file():
        return None, [(slugify(root.stem), "", root)]
    program = root / "program.md"
    entries = []
    for file in sorted(root.rglob("*.md")):
        relative = file.relative_to(root)
        if file == program or file.name.lower() == "readme.md" or file.name.startswith("_"):
            continue
        entries.append((slugify(file.stem), relative.parts[0] if len(relative.parts) > 1 else "", file))
    return (program if program.exists() else None), entries


def build_program(program_file, entries):
    """Return (program, errors, warnings). Each step adds its problems to the shared lists."""
    errors, warnings = [], []
    docs = load_docs(entries, errors)
    by_id = build_prds(docs, errors, warnings)
    edges = link_prds(by_id, errors)
    program = read_program_file(program_file, by_id, errors, warnings)
    prds = list(by_id.values())

    if program["title"] is None:
        program["title"] = fallback_title(program_file, prds)
        if program_file is None and len(prds) > 1:
            warnings.append("no program.md; the graph is untitled")
    if len(prds) > 1:
        lonely = [p["id"] for p in prds if not p["needs"] and not p["needed_by"]]
        if lonely:
            warnings.append(f"{len(lonely)} PRD(s) link to no other PRD: {', '.join(lonely)}")
    program["prds"], program["edges"] = prds, edges
    return program, errors, warnings


def load_docs(entries, errors):
    """Parse every PRD file into {prd_id: {doc, area, warnings}}."""
    docs = {}
    for prd_id, area_hint, file in entries:
        doc, parse_warnings = parse_prd(file.read_text(encoding="utf-8"))
        if not prd_id:
            errors.append(f"{file.name}: cannot make a PRD ID from the file name")
        elif prd_id == RESERVED:
            errors.append(f"{file.name}: '{RESERVED}' is reserved for the program file at the top level")
        elif prd_id in docs:
            errors.append(f"duplicate PRD ID {prd_id} ({file.name})")
        else:
            if doc["title"] is None:
                doc["title"] = prd_id
            docs[prd_id] = {"doc": doc, "area": area_hint, "warnings": parse_warnings}
    if not docs:
        errors.append("no PRD markdown files found")
    return docs


def build_prds(docs, errors, warnings):
    """Build each PRD's graph. Returns the PRDs by ID, in file order."""
    index = {pid: {r["id"] for part in d["doc"]["parts"] for r in part["reqs"]} for pid, d in docs.items()}
    prds = {}
    for pid, entry in docs.items():
        doc = entry["doc"]
        graph, links, errs, warns = PrdBuilder(pid, doc, index).build()
        errors.extend(f"{pid}: {m}" for m in errs)
        warnings.extend(f"{pid}: {m}" for m in entry["warnings"] + warns)
        reqs = [n for n in graph["nodes"] if n["kind"] == "req"]
        prds[pid] = {
            "id": pid, "title": doc["title"], "doc": doc, "graph": graph, "links": links,
            "area": (doc["meta"].get("area") or entry["area"] or "General").strip(),
            "status": (doc["meta"].get("status") or "draft").strip(),
            "counts": {"reqs": len(reqs), "parts": len(doc["parts"]), "questions": len(doc["questions"]),
                       "shall": sum(n["priority"] == "shall" for n in reqs),
                       "should": sum(n["priority"] == "should" for n in reqs)},
            "needs": [], "needed_by": [],
        }
    return prds


def link_prds(by_id, errors):
    """Work out which PRD depends on which, from the Depends on: lines and the requirement links.

    Fills in each PRD's needs and needed_by, marks the far end of every link on its node,
    and returns the dependency edges between PRDs.
    """
    pairs = {}

    def pair(dependent, prerequisite):
        return pairs.setdefault((dependent, prerequisite), {
            "from": dependent, "to": prerequisite, "kind": "depends", "declared": False, "via": []})

    for prd in by_id.values():
        for token in prd["doc"]["meta"].get("depends on", []):
            ref = classify(token)
            if ref.kind != "prd" or ref.prd not in by_id:
                errors.append(f"{prd['id']}: 'Depends on:' under the title must name PRDs; got '{token}'")
            elif ref.prd == prd["id"]:
                errors.append(f"{prd['id']} depends on itself")
            else:
                pair(prd["id"], ref.prd)["declared"] = True
        nodes = {n["id"]: n for n in prd["graph"]["nodes"]}
        for link in prd["links"]:
            pair(prd["id"], link["prd"])["via"].append({"from": link["req"], "to": link["to"]})
            nodes[link["req"]]["ext"]["needs"].append({"prd": link["prd"], "req": link["to"]})
            target = next(n for n in by_id[link["prd"]]["graph"]["nodes"] if n["id"] == (link["to"] or "PRD"))
            target["ext"]["needed_by"].append({"prd": prd["id"], "req": link["req"]})
    edges = list(pairs.values())
    for edge in edges:
        by_id[edge["from"]]["needs"].append(edge["to"])
        by_id[edge["to"]]["needed_by"].append(edge["from"])
    errors.extend(find_cycles(edges, "PRD dependency cycle"))
    return edges


def read_program_file(program_file, by_id, errors, warnings):
    """Read program.md: its title, problem, summary and open questions. Without the file, all are empty."""
    program = {"title": None, "problem": "", "summary": "", "questions": []}
    if program_file is None:
        return program
    doc, parse_warnings = parse_prd(program_file.read_text(encoding="utf-8"))
    warnings.extend(f"program: {m}" for m in parse_warnings)
    program.update(title=doc["title"], problem=doc["problem"], summary=doc["summary"])
    if doc["parts"]:
        warnings.append("program: requirements in program.md are ignored; write them in a PRD")
    seen = set()
    for question in doc["questions"]:
        if question["id"] in seen:
            errors.append(f"program: duplicate ID {question['id']}")
        seen.add(question["id"])
        affects = affected_prds(question, by_id, errors)
        if not affects:
            warnings.append(f"program: {question['id']} does not say which PRDs it affects")
        program["questions"].append({"id": question["id"], "text": question["text"], "affects": affects})
    return program


def affected_prds(question, by_id, errors):
    """The PRDs a program-level question says it affects, without repeats."""
    affects = []
    for word, tokens in question["clauses"]:
        if word != "affects":
            continue
        for token in tokens:
            ref = classify(token)
            if ref.kind in ("prd", "x") and ref.prd in by_id:
                affects.append(ref.prd)
            else:
                errors.append(f"program: {question['id']} affects unknown PRD {token}")
    return list(dict.fromkeys(affects))


def fallback_title(program_file, prds):
    if program_file is not None:
        name = program_file.parent.name
    elif len(prds) == 1:
        name = prds[0]["title"]
    else:
        name = "Program"
    return name or "Program"


# ---------------------------------------------------------------- layout

PAD = 24
# Inside one PRD: four columns.
COLUMN = {"root": (PAD, 200), "part": (PAD + 240, 230), "req": (PAD + 510, 340), "question": (PAD + 980, 300)}
HEIGHT = {"root": 96, "part": 66, "req": 66, "question": 66}
NODE_GAP, PART_GAP = 12, 30
WRAP = {"root": (24, 3), "part": (28, 2), "req": (46, 2), "question": (40, 2), "prd": (24, 2)}
# Across the program: one column per wave of the build order.
PRD_W, PRD_H, WAVE_GAP, ROW_GAP, TOP = 232, 108, 72, 16, 56


def plain(text):
    return re.sub(r"[*`]", "", text)


def inline_html(text):
    out = html.escape(text, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", out)


def paragraphs_html(text):
    return "".join(f"<p>{inline_html(p.strip())}</p>" for p in text.split("\n\n") if p.strip())


def plural(count, noun):
    return f"{count} {noun}" + ("" if count == 1 else "s")


def wrapped(text, kind):
    width, lines = WRAP[kind]
    rows = textwrap.wrap(plain(text), width=width, break_long_words=True) or [""]
    if len(rows) > lines:
        rows = rows[:lines]
        rows[-1] = rows[-1][: max(width - 1, 1)].rstrip() + "…"
    return rows


def centre_y(box):
    return box["y"] + box["h"] / 2


def layout_prd(graph):
    """Place one PRD's nodes in their columns. Returns ({id: node}, height)."""
    nodes = {n["id"]: n for n in graph["nodes"]}
    for node in nodes.values():
        node["x"], node["w"] = COLUMN[node["kind"]]
        node["h"] = HEIGHT[node["kind"]]
    total = place_requirements(graph, nodes)
    return nodes, place_questions(graph, nodes, total)


def place_requirements(graph, nodes):
    """Stack the requirements part by part, with each part beside its own and the root beside all.

    Returns the height of the column.
    """
    y = PAD
    for part in (n for n in graph["nodes"] if n["kind"] == "part"):
        reqs = [n for n in graph["nodes"] if n.get("part") == part["id"]]
        if reqs:
            for req in reqs:
                req["y"] = y
                y += req["h"] + NODE_GAP
            part["y"] = (reqs[0]["y"] + reqs[-1]["y"] + reqs[-1]["h"] - part["h"]) / 2
        else:
            part["y"] = y
            y += part["h"] + NODE_GAP
        y += PART_GAP - NODE_GAP
    total = max(y - PART_GAP + NODE_GAP, PAD + HEIGHT["root"]) + PAD - NODE_GAP
    nodes["PRD"]["y"] = (total - nodes["PRD"]["h"]) / 2
    return total


def place_questions(graph, nodes, total):
    """Put each question beside what it affects, top to bottom without overlap.

    Questions that affect nothing go last. Returns the height of the whole PRD.
    """
    asked = {}
    for edge in graph["edges"]:
        if edge["kind"] == "affects":
            asked.setdefault(edge["from"], []).append(centre_y(nodes[edge["to"]]))
    mean_asked = {qid: sum(ys) / len(ys) for qid, ys in asked.items()}
    questions = [n for n in graph["nodes"] if n["kind"] == "question"]
    questions.sort(key=lambda n: mean_asked.get(n["id"], total))
    cursor = PAD
    for question in questions:
        wanted = mean_asked[question["id"]] - question["h"] / 2 if question["id"] in mean_asked else cursor
        question["y"] = max(cursor, wanted)
        cursor = question["y"] + question["h"] + NODE_GAP
    return max(total, cursor + PAD - NODE_GAP)


def s_curve(x1, y1, x2, y2):
    mid = (x1 + x2) / 2
    return f"M{x1:.0f},{y1:.0f} C{mid:.0f},{y1:.0f} {mid:.0f},{y2:.0f} {x2:.0f},{y2:.0f}"


def edge_path(edge, nodes, order):
    a, b = nodes[edge["from"]], nodes[edge["to"]]
    if edge["kind"] == "contains":
        return s_curve(a["x"] + a["w"], centre_y(a), b["x"], centre_y(b))
    if edge["kind"] == "depends":
        # drawn from the prerequisite (b) to the requirement that needs it (a)
        x, y_dep, y_pre = a["x"] + a["w"], centre_y(a), centre_y(b)
        bulge = 26 + min(9 * abs(order[a["id"]] - order[b["id"]]), 100)
        return f"M{x:.0f},{y_pre:.0f} C{x + bulge:.0f},{y_pre:.0f} {x + bulge:.0f},{y_dep:.0f} {x:.0f},{y_dep:.0f}"
    return s_curve(a["x"], centre_y(a), b["x"] + b["w"], centre_y(b))


def marker_defs(name):
    return (f'<defs><marker id="arrow-{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="arrowhead"/></marker></defs>')


def visible_edges(graph, nodes):
    """The edges to draw.

    A question about a whole part is drawn to each of the part's requirements,
    so the line never runs behind a card and looks like it targets that card.
    """
    drawn = []
    for edge in graph["edges"]:
        kids = []
        if edge["kind"] == "affects" and nodes[edge["to"]]["kind"] == "part":
            kids = [n["id"] for n in graph["nodes"] if n.get("part") == edge["to"]]
        if kids:
            drawn.extend({"from": edge["from"], "to": kid, "kind": "affects"} for kid in kids)
        else:
            drawn.append(edge)
    return drawn


def node_svg(node, part_sizes):
    x, y, w, h = node["x"], node["y"], node["w"], node["h"]
    kind, priority = node["kind"], node.get("priority")
    classes = f"node {kind}" + (f" {priority}" if priority else "")
    label = {"root": "THIS PRD", "part": f"{node['id']} · {part_sizes[node['id']]} requirements",
             "req": node["id"], "question": f"{node['id']} · OPEN"}[kind]
    badge = (f'<text class="badge" x="{x + w - 10:.0f}" y="{y + 20:.0f}" text-anchor="end">{priority.upper()}</text>'
             if priority else "")
    outside = len(node["ext"]["needs"]) + len(node["ext"]["needed_by"])
    ext = (f'<text class="meta" x="{x + w - 10:.0f}" y="{y + h - 8:.0f}" text-anchor="end">'
           f'↔ {outside} in other PRDs</text>' if outside else "")
    body = "".join(
        f'<text class="body" x="{x + 12:.0f}" y="{y + 38 + 16 * i:.0f}">{html.escape(row)}</text>'
        for i, row in enumerate(wrapped(node["text"], kind)))
    return (
        f'<g class="{classes}" data-id="{node["id"]}" tabindex="0" role="button">'
        f'<title>{html.escape(node["id"] + ": " + plain(node["text"]))}</title>'
        f'<rect x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" rx="8"/>'
        f'<text class="label" x="{x + 12:.0f}" y="{y + 20:.0f}">{html.escape(label)}</text>'
        f'{badge}{body}{ext}</g>')


def render_prd_svg(key, graph, nodes, height):
    width = COLUMN["question"][0] + COLUMN["question"][1] + PAD
    reqs = [n for n in graph["nodes"] if n["kind"] == "req"]
    order = {n["id"]: i for i, n in enumerate(reqs)}
    part_sizes = Counter(e["from"] for e in graph["edges"] if e["kind"] == "contains" and e["from"] != "PRD")
    out = [f'<svg id="svg-{key}" viewBox="0 0 {width} {height:.0f}" role="group" aria-label="Requirements of {html.escape(key)}">',
           marker_defs(key)]
    for edge in visible_edges(graph, nodes):
        marker = f' marker-end="url(#arrow-{key})"' if edge["kind"] == "depends" else ""
        out.append(f'<path class="edge {edge["kind"]}" data-from="{edge["from"]}" data-to="{edge["to"]}" '
                   f'd="{edge_path(edge, nodes, order)}"{marker}/>')
    out.extend(node_svg(node, part_sizes) for node in graph["nodes"])
    out.append("</svg>")
    return "\n".join(out)


def layout_program(prds, edges):
    """Waves by dependency depth, left to right: wave 1 has no dependencies."""
    deps = {p["id"]: [] for p in prds}
    needed = {p["id"]: [] for p in prds}
    for edge in edges:
        deps[edge["from"]].append(edge["to"])
        needed[edge["to"]].append(edge["from"])
    cols = waves(prds, deps)
    centre = stack_columns(cols, deps, needed)

    shift = TOP - min(centre.values()) + PRD_H / 2
    pos = {}
    for k, col in enumerate(cols):
        for pid in col:
            pos[pid] = {"x": PAD + k * (PRD_W + WAVE_GAP), "y": centre[pid] + shift - PRD_H / 2, "w": PRD_W, "h": PRD_H}
    width = PAD * 2 + len(cols) * PRD_W + (len(cols) - 1) * WAVE_GAP
    height = max(p["y"] + PRD_H for p in pos.values()) + PAD
    return pos, cols, width, height


def waves(prds, deps):
    """Group PRD IDs into columns by dependency depth, each column ordered by area then ID."""
    depth = {}

    def depth_of(pid):
        if pid not in depth:
            depth[pid] = 1 + max((depth_of(d) for d in deps[pid]), default=-1)
        return depth[pid]

    for prd in prds:
        depth_of(prd["id"])
    cols = [[] for _ in range(max(depth.values(), default=0) + 1)]
    for prd in sorted(prds, key=lambda p: (p["area"], p["id"])):
        cols[depth[prd["id"]]].append(prd["id"])
    return cols


def stack_columns(cols, deps, needed):
    """Give every PRD a vertical centre. Reorders each column in place.

    Columns start centred on the tallest one, then are pulled towards the mean
    centre of each PRD's neighbours: first its dependencies, then its dependents.
    """
    row = PRD_H + ROW_GAP
    tallest = max(len(c) for c in cols) * row
    centre = {}
    for col in cols:
        start = TOP + (tallest - len(col) * row) / 2
        for k, pid in enumerate(col):
            centre[pid] = start + k * row + PRD_H / 2

    def settle(col, neighbours):
        target = {}
        for pid in col:
            near = neighbours[pid]
            target[pid] = sum(centre[n] for n in near) / len(near) if near else centre[pid]
        col.sort(key=target.get)
        cursor = TOP
        for pid in col:
            top = max(cursor, target[pid] - PRD_H / 2)
            centre[pid] = top + PRD_H / 2
            cursor = top + row

    for _ in range(2):
        for k in range(1, len(cols)):
            settle(cols[k], deps)
        for k in range(len(cols) - 2, -1, -1):
            settle(cols[k], needed)
    for k in range(1, len(cols)):
        settle(cols[k], deps)
    return centre


def prd_edge_svg(edge, pos):
    a, b = pos[edge["to"]], pos[edge["from"]]  # prerequisite -> dependent
    links = len(edge["via"])
    note = plural(links, "requirement link") if links else "declared at PRD level only"
    title = f'{edge["from"]} depends on {edge["to"]}: {note}'
    return (
        f'<path class="edge depends{"" if links else " decl"}" data-from="{edge["from"]}" data-to="{edge["to"]}" '
        f'style="stroke-width:{1.4 + 0.45 * min(links, 4):.2f}px" marker-end="url(#arrow-program)" '
        f'd="{s_curve(a["x"] + a["w"], centre_y(a), b["x"], centre_y(b))}"><title>{html.escape(title)}</title></path>')


def prd_card_svg(prd, box, area_class):
    x, y = box["x"], box["y"]
    counts = prd["counts"]
    summary = f'{counts["shall"]} shall · {counts["should"]} should · {counts["questions"]} open'
    ident = prd["id"] if len(prd["id"]) <= 22 else prd["id"][:21] + "…"
    title_rows = "".join(
        f'<text class="body" x="{x + 16}" y="{y + 42 + 16 * i}">{html.escape(row)}</text>'
        for i, row in enumerate(wrapped(prd["title"], "prd")))
    return (
        f'<g class="node prd {area_class[prd["area"]]}" data-id="{prd["id"]}" tabindex="0" role="button">'
        f'<title>{html.escape(prd["title"] + " (" + prd["id"] + ", " + prd["area"] + ", " + prd["status"] + ")")}</title>'
        f'<rect class="card" x="{x}" y="{y:.0f}" width="{box["w"]}" height="{box["h"]}" rx="8"/>'
        f'<rect class="stripe" x="{x}" y="{y:.0f}" width="7" height="{box["h"]}" rx="3"/>'
        f'<text class="label" x="{x + 16}" y="{y + 21:.0f}">{html.escape(ident)}</text>'
        f'<text class="badge" x="{x + box["w"] - 10}" y="{y + 21:.0f}" text-anchor="end">'
        f'{html.escape(prd["status"].upper()[:14])}</text>'
        f'{title_rows}'
        f'<text class="meta" x="{x + 16}" y="{y + 78:.0f}">{html.escape(summary)}</text>'
        f'<text class="meta area" x="{x + 16}" y="{y + 96:.0f}">{html.escape(prd["area"].upper()[:28])}</text>'
        f'</g>')


def render_program_svg(prds, edges, pos, cols, width, height, area_class):
    out = [f'<svg id="svg-program" viewBox="0 0 {width} {height:.0f}" role="group" aria-label="Program dependency graph">',
           marker_defs("program")]
    for k in range(len(cols)):
        label = f"WAVE {k + 1}" + (" · no dependencies" if k == 0 else "")
        out.append(f'<text class="wave" x="{PAD + k * (PRD_W + WAVE_GAP)}" y="34">{label}</text>')
    out.extend(prd_edge_svg(edge, pos) for edge in edges)
    out.extend(prd_card_svg(prd, pos[prd["id"]], area_class) for prd in prds)
    out.append("</svg>")
    return "\n".join(out)


# ------------------------------------------------------------------ page

def total_of(prds, key):
    return sum(p["counts"][key] for p in prds)


def open_questions(program):
    return total_of(program["prds"], "questions") + len(program["questions"])


def stats_line(program):
    prds = program["prds"]
    total, shall = total_of(prds, "reqs"), total_of(prds, "shall")
    return (f'{plural(len(prds), "PRD")} · {total} requirements ({shall} shall, {total - shall} should or unmarked)'
            f' · {len(program["edges"])} dependencies between PRDs · {open_questions(program)} open questions')


def program_data(program, cols, stats):
    return {
        "title": program["title"], "stats": stats,
        "problem": paragraphs_html(program["problem"]), "summary": paragraphs_html(program["summary"]),
        "questions": [{"id": q["id"], "text": q["text"], "html": inline_html(q["text"]), "affects": q["affects"]}
                      for q in program["questions"]],
        "layers": [list(col) for col in cols],
        "nodes": [{"id": p["id"], "kind": "prd", "text": p["title"], "area": p["area"], "status": p["status"],
                   "counts": p["counts"]} for p in program["prds"]],
        "edges": [{"from": e["from"], "to": e["to"], "kind": "depends", "declared": e["declared"], "via": e["via"]}
                  for e in program["edges"]],
    }


def prd_data(prd):
    return {
        "id": prd["id"], "title": prd["title"], "area": prd["area"], "status": prd["status"],
        "problem": paragraphs_html(prd["doc"]["problem"]), "summary": paragraphs_html(prd["doc"]["summary"]),
        "needs": prd["needs"], "neededBy": prd["needed_by"],
        "nodes": [{"id": n["id"], "kind": n["kind"], "text": n["text"], "html": inline_html(n["text"]),
                   "priority": n.get("priority"), "part": n.get("part"),
                   "ext": {"needs": n["ext"]["needs"], "neededBy": n["ext"]["needed_by"]}}
                  for n in prd["graph"]["nodes"]],
        "edges": prd["graph"]["edges"],
    }


def render_page(program, warnings):
    prds = program["prds"]
    areas = sorted({p["area"] for p in prds})
    area_class = {a: f"a{i % 8}" for i, a in enumerate(areas)}
    pos, cols, width, height = layout_program(prds, program["edges"])
    views = [f'<div class="view" id="view-program" data-kind="program">{render_program_svg(prds, program["edges"], pos, cols, width, height, area_class)}</div>']
    for prd in prds:
        nodes, h = layout_prd(prd["graph"])
        views.append(f'<div class="view" id="view-{prd["id"]}" data-kind="prd" hidden>{render_prd_svg(prd["id"], prd["graph"], nodes, h)}</div>')
    stats = stats_line(program)
    data = {
        "program": program_data(program, cols, stats),
        "prds": {p["id"]: prd_data(p) for p in prds},
        "order": [p["id"] for p in prds],
    }
    warn = ""
    if warnings:
        items = "".join(f"<li>{html.escape(w)}</li>" for w in warnings)
        warn = f'<details class="warn"><summary>{plural(len(warnings), "warning")}</summary><ul>{items}</ul></details>'
    chips = "".join(
        f'<label class="chip"><input type="checkbox" data-area="{html.escape(a)}" checked>'
        f'<i class="sw {area_class[a]}"></i>{html.escape(a)}</label>' for a in areas)
    values = {
        "TITLE": html.escape(program["title"]),
        "STATS": html.escape(stats),
        "WARN": warn,
        "CHIPS": chips,
        "VIEWS": "\n".join(views),
        "DATA": json.dumps(data).replace("<", "\\u003c"),
    }
    return re.sub(r"__([A-Z]+)__", lambda m: values[m.group(1)], PAGE)


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ program graph</title>
<style>
:root{--bg:#fafaf7;--ink:#1d1d1f;--muted:#6b6b70;--card:#fff;--line:#b9b9c2;--dep:#3b4a66;--shall:#1f5fd1;--shall-bg:#eaf1ff;
--should:#0b7a6b;--should-bg:#e3f5f1;--question:#a85f00;--question-bg:#fff2dc;--part-bg:#efeff2;
--a0:#2b6cb0;--a1:#c05621;--a2:#2f855a;--a3:#805ad5;--a4:#b83280;--a5:#2c7a7b;--a6:#975a16;--a7:#4a5568}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--ink:#f0f0f2;--muted:#9a9aa2;--card:#1d1d21;--line:#4a4a54;--dep:#9db4e0;
--shall:#7aa7ff;--shall-bg:#1b2742;--should:#4cc9b6;--should-bg:#12302b;--question:#f0a840;--question-bg:#3a2a10;--part-bg:#26262b;
--a0:#63b3ed;--a1:#f6ad55;--a2:#68d391;--a3:#b794f4;--a4:#f687b3;--a5:#4fd1c5;--a6:#ecc94b;--a7:#a0aec0}}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
header,main{padding:0 16px;max-width:1800px;margin:0 auto}
header{padding-top:20px}
h1{font-size:1.5rem;margin:0 0 4px}
.crumbs{font-size:.9rem;margin:0 0 2px;color:var(--muted)}
.crumbs button{all:unset;cursor:pointer;color:var(--shall)}
.crumbs button:hover,.crumbs button:focus-visible{text-decoration:underline}
.stats{color:var(--muted);margin:0 0 12px}
.bar{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin-bottom:12px;font-size:.85rem}
.bar label{display:inline-flex;gap:6px;align-items:center;cursor:pointer}
.bar input[type=search]{font:inherit;padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);width:200px}
.bar button{font:inherit;padding:3px 10px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);cursor:pointer}
.key{display:inline-flex;gap:6px;align-items:center;color:var(--muted)}
.key i{display:inline-block;width:14px;height:14px;border-radius:3px;border:2px solid}
.key .s{border-color:var(--shall);background:var(--shall-bg)}.key .h{border-color:var(--should);background:var(--should-bg);border-style:dashed}
.key .q{border-color:var(--question);background:var(--question-bg)}
.sw{display:inline-block;width:12px;height:12px;border-radius:3px}
.sw.a0{background:var(--a0)}.sw.a1{background:var(--a1)}.sw.a2{background:var(--a2)}.sw.a3{background:var(--a3)}
.sw.a4{background:var(--a4)}.sw.a5{background:var(--a5)}.sw.a6{background:var(--a6)}.sw.a7{background:var(--a7)}
.warn{margin:0 0 12px;font-size:.85rem;color:var(--question)}
.warn ul{margin:6px 0 0;padding-left:20px;color:var(--ink)}
.wrap{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:16px;padding-bottom:40px;align-items:start}
.scroll{overflow:auto;border:1px solid var(--line);border-radius:10px;background:var(--card)}
svg{display:block;height:auto}
.view[data-kind=prd] svg{width:100%;min-width:900px}
.view[data-kind=program] svg{max-width:none}
.edge{fill:none;stroke:var(--line);stroke-width:1.4}
.edge.depends{stroke:var(--dep)}
.edge.decl{stroke-dasharray:2 5}
.edge.affects{stroke:var(--question);stroke-dasharray:5 4}
.arrowhead{fill:var(--dep)}
.node{cursor:pointer;outline:none}
.node rect{fill:var(--card);stroke:var(--line);stroke-width:1.5}
.node.root rect,.node.part rect{fill:var(--part-bg)}
.node.shall rect{stroke:var(--shall);fill:var(--shall-bg)}
.node.should rect{stroke:var(--should);fill:var(--should-bg);stroke-dasharray:5 3}
.node.question rect{stroke:var(--question);fill:var(--question-bg)}
.node.prd rect.stripe{stroke:none}
.node.a0 rect.stripe{fill:var(--a0)}.node.a1 rect.stripe{fill:var(--a1)}.node.a2 rect.stripe{fill:var(--a2)}.node.a3 rect.stripe{fill:var(--a3)}
.node.a4 rect.stripe{fill:var(--a4)}.node.a5 rect.stripe{fill:var(--a5)}.node.a6 rect.stripe{fill:var(--a6)}.node.a7 rect.stripe{fill:var(--a7)}
.node .label{font-size:12px;font-weight:700;fill:var(--muted);letter-spacing:.02em}
.node .badge{font-size:11px;font-weight:700;fill:var(--muted)}
.node .body{font-size:13px;fill:var(--ink)}
.node .meta{font-size:11px;fill:var(--muted)}
.node .meta.area{letter-spacing:.06em;font-weight:700}
.node.root .body,.node.part .body,.node.prd .body{font-weight:600}
.wave{font-size:12px;font-weight:700;fill:var(--muted);letter-spacing:.06em}
.node:focus-visible rect.card,.node:focus-visible rect:first-of-type,.node.sel rect.card,.node.sel rect:first-of-type{stroke-width:3}
.node.sel rect.card,.node.sel rect:first-of-type{stroke:var(--ink)}
svg.dim .node:not(.hl),svg.dim .edge:not(.hl){opacity:.16}
.nomatch{opacity:.2!important}
.hide{display:none}
aside{position:sticky;top:12px;border:1px solid var(--line);border-radius:10px;background:var(--card);padding:14px 16px;font-size:.9rem;max-height:calc(100vh - 24px);overflow:auto}
aside h2{font-size:1rem;margin:0 0 6px}
aside .kind{display:inline-block;font-size:.7rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);margin-bottom:4px}
aside p{margin:6px 0}
aside p.muted,aside .note{color:var(--muted);font-size:.8rem}
aside h3{font-size:.75rem;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:12px 0 4px}
aside ul{list-style:none;margin:0;padding:0}
aside li{margin:2px 0}
aside button.lnk{all:unset;cursor:pointer;color:var(--shall);display:block;padding:2px 0}
aside button.lnk:hover,aside button.lnk:focus-visible{text-decoration:underline}
aside button.back{margin-bottom:8px;font-size:.85rem}
aside button.go{font:inherit;margin:8px 0 2px;padding:5px 12px;border:1px solid var(--shall);border-radius:6px;background:var(--shall-bg);color:var(--ink);cursor:pointer}
.wavechips{display:flex;flex-wrap:wrap;gap:2px 10px;margin-bottom:4px}
.wavechips .wl{font-size:.75rem;font-weight:700;color:var(--muted);min-width:52px}
code{font:.9em ui-monospace,Menlo,monospace}
@media (max-width:900px){.wrap{grid-template-columns:1fr}aside{position:static;order:-1;max-height:none}}
</style>
</head>
<body>
<header>
<p class="crumbs" id="crumbs"></p>
<h1>__TITLE__</h1>
<p class="stats">__STATS__</p>
__WARN__
<div class="bar" data-for="program">
<input type="search" id="q" placeholder="Search PRDs" aria-label="Search PRDs">
__CHIPS__
<span class="key">solid line: requirement-level link</span>
<span class="key">dotted: declared at PRD level only</span>
<span class="key">arrow: must be built before</span>
<button type="button" data-zoom="out" aria-label="Zoom out">&minus;</button>
<button type="button" data-zoom="in" aria-label="Zoom in">+</button>
<button type="button" data-zoom="fit">Fit</button>
<button type="button" data-zoom="one">100%</button>
</div>
<div class="bar" data-for="prd" hidden>
<label><input type="checkbox" data-filter="shall" checked> Shall</label>
<label><input type="checkbox" data-filter="should" checked> Should</label>
<label><input type="checkbox" data-filter="question" checked> Open questions</label>
<label><input type="checkbox" data-filter="depends" checked> Dependencies</label>
<span class="key"><i class="s"></i>shall (must ship)</span>
<span class="key"><i class="h"></i>should (wanted)</span>
<span class="key"><i class="q"></i>open question</span>
<span class="key">arrow: must come first</span>
</div>
</header>
<main class="wrap">
<div class="scroll" id="scroll">
__VIEWS__
</div>
<aside id="panel" aria-live="polite"></aside>
</main>
<script id="graph-data" type="application/json">__DATA__</script>
<script>
(function(){
var D=JSON.parse(document.getElementById('graph-data').textContent);
var panel=document.getElementById('panel'),scroller=document.getElementById('scroll');
var views={},cur=null,on={shall:true,should:true,question:true,depends:true};
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e;}
function clip(t,n){t=(t||'').replace(/[*`]/g,'');return t.length>n?t.slice(0,n).replace(/\\s+$/,'')+'\\u2026':t;}
function btn(text,fn,cls){var b=el('button',cls||'lnk',text);b.type='button';b.onclick=fn;return b;}
function group(title,items){
  if(!items.length)return null;
  var w=el('div'),ul=el('ul');w.appendChild(el('h3',null,title));
  items.forEach(function(n){var li=el('li');li.appendChild(n);ul.appendChild(li);});
  w.appendChild(ul);return w;
}
function add(p,n){if(n)p.appendChild(n);}
function html(p,h){var d=el('div');d.innerHTML=h;p.appendChild(d);}

function mkView(key,data){
  var svg=document.getElementById('svg-'+key);
  var v={key:key,data:data,svg:svg,byId:{},els:{},edgeEls:[],nbr:{},vw:svg.viewBox.baseVal.width,scale:1,sized:false};
  data.nodes.forEach(function(n){v.byId[n.id]=n;v.nbr[n.id]={deps:[],needed:[],asks:[],asked:[],kids:[],up:[]};});
  [].forEach.call(svg.querySelectorAll('.node'),function(e){v.els[e.dataset.id]=e;});
  v.edgeEls=[].slice.call(svg.querySelectorAll('.edge'));
  data.edges.forEach(function(e){
    if(e.kind==='depends'){v.nbr[e.from].deps.push(e.to);v.nbr[e.to].needed.push(e.from);}
    else if(e.kind==='affects'){v.nbr[e.from].asks.push(e.to);v.nbr[e.to].asked.push(e.from);}
    else{v.nbr[e.from].kids.push(e.to);v.nbr[e.to].up.push(e.from);}
  });
  return v;
}
function closure(v,id,key){var seen={},stack=[id];while(stack.length){var c=stack.pop();v.nbr[c][key].forEach(function(n){if(!seen[n]){seen[n]=1;stack.push(n);}});}return Object.keys(seen);}
function partAsked(v,id){var out=[];v.nbr[id].up.forEach(function(p){out=out.concat(v.nbr[p].asked);});return out;}
function related(v,id){
  var n=v.byId[id],b=v.nbr[id],up={},down={},set={};
  up[id]=down[id]=set[id]=1;
  closure(v,id,'deps').forEach(function(k){up[k]=1;set[k]=1;});
  closure(v,id,'needed').forEach(function(k){down[k]=1;set[k]=1;});
  if(v.key!=='program'){
    if(n.kind==='root')b.kids.forEach(function(k){set[k]=1;});
    if(n.kind==='part')b.kids.concat(b.asked).forEach(function(k){set[k]=1;});
    if(n.kind==='req')b.up.concat(b.asked,partAsked(v,id)).forEach(function(k){set[k]=1;});
    if(n.kind==='question')b.asks.forEach(function(k){set[k]=1;if(v.byId[k].kind==='part')v.nbr[k].kids.forEach(function(r){set[r]=1;});});
  }
  return {set:set,up:up,down:down};
}
function edgeOn(e,r,id){
  var f=e.dataset.from,t=e.dataset.to;
  if(e.classList.contains('depends'))return !!((r.up[f]&&r.up[t])||(r.down[f]&&r.down[t]));
  return !!(r.set[f]&&r.set[t])&&!(f==='PRD'&&id!=='PRD');
}
function paint(v,set,edgeTest,id){
  v.svg.classList.add('dim');
  Object.keys(v.els).forEach(function(k){v.els[k].classList.toggle('hl',!!set[k]);v.els[k].classList.toggle('sel',k===id);});
  v.edgeEls.forEach(function(e){e.classList.toggle('hl',edgeTest(e));});
}
function select(v,id,scroll){
  var r=related(v,id);
  paint(v,r.set,function(e){return edgeOn(e,r,id);},id);
  v.sel=id;
  if(v.key==='program')programPanel(v,id);else prdPanel(v,id);
  if(scroll&&v.els[id])v.els[id].scrollIntoView({block:'center',inline:'center',behavior:'smooth'});
}
function clear(v){
  v.svg.classList.remove('dim');v.sel=null;
  Object.keys(v.els).forEach(function(k){v.els[k].classList.remove('hl','sel');});
  v.edgeEls.forEach(function(e){e.classList.remove('hl');});
  if(v.key==='program')programRoot();else prdPanel(v,'PRD');
}

function viaNote(from,to){
  var e=D.program.edges.filter(function(x){return x.from===from&&x.to===to;})[0];
  if(!e)return '';
  if(!e.via.length)return 'Declared at PRD level';
  return e.via.map(function(p){return p.from+' needs '+(p.to?to+'/'+p.to:'the whole PRD');}).join('; ');
}
function prdRow(id,from,to){
  var d=el('div');d.appendChild(btn(D.prds[id].title,function(){select(views.program,id,true);}));
  if(from){var n=viaNote(from,to);if(n)d.appendChild(el('div','note',n));}
  return d;
}
function programRoot(){
  var P=D.program;panel.textContent='';
  panel.appendChild(el('div','kind','Program'));
  panel.appendChild(el('h2',null,P.title));
  panel.appendChild(el('p','muted',P.stats));
  if(P.problem){panel.appendChild(el('h3',null,'Problem statement'));html(panel,P.problem);}
  if(P.summary){panel.appendChild(el('h3',null,'Summary'));html(panel,P.summary);}
  panel.appendChild(el('h3',null,'Build order'));
  P.layers.forEach(function(ids,i){
    var row=el('div','wavechips');row.appendChild(el('span','wl','Wave '+(i+1)));
    ids.forEach(function(id){row.appendChild(btn(D.prds[id].title,function(){select(views.program,id,true);}));});
    panel.appendChild(row);
  });
  add(panel,group('Open questions across PRDs',P.questions.map(function(q){return btn(q.id+'  '+clip(q.text,70),function(){programQuestion(q);});})));
}
function programQuestion(q){
  var v=views.program,set={};q.affects.forEach(function(i){set[i]=1;});
  paint(v,set,function(){return false;},null);
  panel.textContent='';
  panel.appendChild(btn('\\u2190 Program',function(){clear(v);},'lnk back'));
  panel.appendChild(el('div','kind','Open question across PRDs'));
  panel.appendChild(el('h2',null,q.id));
  var p=el('p');p.innerHTML=q.html;panel.appendChild(p);
  add(panel,group('Affects',q.affects.map(function(i){return prdRow(i);})));
}
function programPanel(v,id){
  var n=v.byId[id],P=D.prds[id],c=n.counts;panel.textContent='';
  panel.appendChild(btn('\\u2190 Whole program',function(){clear(v);},'lnk back'));
  panel.appendChild(el('div','kind',P.area+' \\u00b7 '+P.status));
  panel.appendChild(el('h2',null,P.title));
  panel.appendChild(el('p','muted',id+' \\u00b7 '+c.reqs+' requirements ('+c.shall+' shall, '+c.should+' should) \\u00b7 '+c.questions+' open questions'));
  panel.appendChild(btn('Open requirements \\u203a',function(){go(id);},'go'));
  if(P.problem){panel.appendChild(el('h3',null,'Problem statement'));html(panel,P.problem);}
  if(P.summary){panel.appendChild(el('h3',null,'Summary'));html(panel,P.summary);}
  add(panel,group('Depends on',P.needs.map(function(d){return prdRow(d,id,d);})));
  add(panel,group('Needed by',P.neededBy.map(function(d){return prdRow(d,d,id);})));
  add(panel,group('Open questions across PRDs',D.program.questions.filter(function(q){return q.affects.indexOf(id)>=0;}).map(function(q){return btn(q.id+'  '+clip(q.text,70),function(){programQuestion(q);});})));
}
function textOf(prd,req){var n=views[prd].byId[req||'PRD'];return n?n.text:'';}
function extItems(list){return list.map(function(x){
  var label=x.prd+(x.req?'/'+x.req:'');
  return btn(label+'  '+clip(textOf(x.prd,x.req),60),function(){go(x.prd,x.req||'PRD');});});}
function prdPanel(v,id){
  var n=v.byId[id],b=v.nbr[id],P=D.prds[v.key];panel.textContent='';
  panel.appendChild(btn('\\u2190 Program',function(){go('program',P.id);},'lnk back'));
  var k=el('div','kind',n.kind==='root'?'PRD \\u00b7 '+P.area+' \\u00b7 '+P.status:n.kind==='part'?'Functional part':n.kind==='question'?'Open question':(n.priority||'requirement'));
  panel.appendChild(k);
  panel.appendChild(el('h2',null,n.kind==='root'?P.title:n.id));
  if(n.kind==='root'){
    if(P.problem){panel.appendChild(el('h3',null,'Problem statement'));html(panel,P.problem);}
    if(P.summary){panel.appendChild(el('h3',null,'Summary'));html(panel,P.summary);}
    add(panel,group('Depends on (PRDs)',P.needs.map(function(d){return btn(D.prds[d].title,function(){go(d,'PRD');});})));
    add(panel,group('Needed by (PRDs)',P.neededBy.map(function(d){return btn(D.prds[d].title,function(){go(d,'PRD');});})));
  }else{
    var t=el('p');t.innerHTML=n.html;panel.appendChild(t);
  }
  function local(title,ids){return group(title,ids.map(function(i){var q=v.byId[i],s=clip(q.text,70);
    return btn(i+'  '+s,function(){select(v,i,true);});}));}
  add(panel,local('Part',b.up.filter(function(i){return v.byId[i].kind==='part';})));
  add(panel,local(n.kind==='root'?'Parts':'Requirements',b.kids));
  add(panel,local('Depends on',b.deps));
  add(panel,local('Needed by',b.needed));
  add(panel,local('Open questions',b.asked.concat(partAsked(v,id))));
  add(panel,local('Affects',b.asks));
  add(panel,group('Depends on (other PRDs)',extItems(n.ext.needs)));
  add(panel,group('Needed by (other PRDs)',extItems(n.ext.neededBy)));
}

function setScale(v,s){v.scale=Math.max(.3,Math.min(2.2,s));v.svg.style.width=Math.round(v.vw*v.scale)+'px';}
function applyProgramFilters(){
  var v=views.program,q=(document.getElementById('q').value||'').trim().toLowerCase(),areaOn={},hide={},dim={};
  [].forEach.call(document.querySelectorAll('[data-area]'),function(c){areaOn[c.dataset.area]=c.checked;});
  v.data.nodes.forEach(function(n){
    var off=!areaOn[n.area],miss=!!q&&((n.text+' '+n.id+' '+n.area+' '+n.status).toLowerCase().indexOf(q)<0);
    if(off)hide[n.id]=1;if(miss)dim[n.id]=1;
    v.els[n.id].classList.toggle('hide',off);v.els[n.id].classList.toggle('nomatch',miss&&!off);
  });
  v.edgeEls.forEach(function(e){var a=e.dataset.from,b=e.dataset.to;
    e.classList.toggle('hide',!!(hide[a]||hide[b]));e.classList.toggle('nomatch',!!(dim[a]||dim[b]));});
}
function applyPrdFilters(v){
  var hidden={};
  v.data.nodes.forEach(function(n){
    var off=(n.kind==='req'&&!on[n.priority||'shall'])||(n.kind==='question'&&!on.question);
    if(off)hidden[n.id]=1;v.els[n.id].classList.toggle('hide',off);
  });
  v.edgeEls.forEach(function(e){
    var off=hidden[e.dataset.from]||hidden[e.dataset.to]||(e.classList.contains('depends')&&!on.depends);
    e.classList.toggle('hide',!!off);
  });
}

function show(key,sel){
  cur=views[key];var prog=key==='program';
  Object.keys(views).forEach(function(k){document.getElementById('view-'+k).hidden=(k!==key);});
  [].forEach.call(document.querySelectorAll('[data-for]'),function(e){e.hidden=((e.dataset.for==='program')!==prog);});
  var c=document.getElementById('crumbs');c.textContent='';
  if(prog){c.textContent='Program';}else{c.appendChild(btn('Program',function(){go('program');}));c.appendChild(document.createTextNode(' \\u203a '+D.prds[key].title));}
  if(prog&&!cur.sized){setScale(cur,Math.max(.62,Math.min(1,(scroller.clientWidth-2)/cur.vw)));cur.sized=true;}
  if(prog)applyProgramFilters();else applyPrdFilters(cur);
  if(sel&&cur.els[sel])select(cur,sel,true);else clear(cur);
}
function go(key,sel){var h='#'+key+(sel?'/'+sel:'');if(location.hash===h)route();else location.hash=h;}
function route(){var p=decodeURIComponent(location.hash.slice(1)).split('/');show(views[p[0]]?p[0]:'program',p[1]);}

views.program=mkView('program',D.program);
D.order.forEach(function(id){views[id]=mkView(id,D.prds[id]);});
Object.keys(views).forEach(function(k){
  var v=views[k];
  Object.keys(v.els).forEach(function(i){
    v.els[i].addEventListener('click',function(ev){ev.stopPropagation();select(v,i,false);});
    v.els[i].addEventListener('dblclick',function(ev){ev.stopPropagation();if(k==='program')go(i);});
    v.els[i].addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();select(v,i,false);}});
  });
  v.svg.addEventListener('click',function(){clear(v);});
});
document.addEventListener('keydown',function(ev){if(ev.key==='Escape'&&cur)clear(cur);});
[].forEach.call(document.querySelectorAll('[data-area]'),function(c){c.addEventListener('change',applyProgramFilters);});
document.getElementById('q').addEventListener('input',applyProgramFilters);
[].forEach.call(document.querySelectorAll('[data-filter]'),function(c){c.addEventListener('change',function(){
  on[c.dataset.filter]=c.checked;if(cur.key!=='program')applyPrdFilters(cur);});});
[].forEach.call(document.querySelectorAll('[data-zoom]'),function(b){b.addEventListener('click',function(){
  var v=views.program,m=b.dataset.zoom;
  setScale(v,m==='in'?v.scale*1.2:m==='out'?v.scale/1.2:m==='fit'?(scroller.clientWidth-2)/v.vw:1);});});
window.addEventListener('hashchange',route);
route();
})();
</script>
</body>
</html>
"""


# -------------------------------------------------------------------- cli

def export_json(program):
    """The extracted graph without layout details, for --json."""
    keep = ("id", "kind", "text", "priority", "part", "name")
    return {
        "title": program["title"], "problem": program["problem"], "summary": program["summary"],
        "questions": program["questions"], "edges": program["edges"],
        "prds": [{"id": p["id"], "title": p["title"], "area": p["area"], "status": p["status"],
                  "problem": p["doc"]["problem"], "summary": p["doc"]["summary"], "counts": p["counts"],
                  "nodes": [{k: n[k] for k in keep if n.get(k) is not None} for n in p["graph"]["nodes"]],
                  "edges": p["graph"]["edges"], "links": p["links"]} for p in program["prds"]],
    }


def main():
    parser = argparse.ArgumentParser(description="Render a folder of PRDs as one self-contained HTML program graph.")
    parser.add_argument("path", help="a folder of PRD markdown files (plus optional program.md), or one PRD file")
    parser.add_argument("-o", "--output", help="HTML output path (default: program.graph.html in the folder, or <prd>.graph.html)")
    parser.add_argument("--json", metavar="PATH", help="also write the extracted graph as JSON")
    parser.add_argument("--check", action="store_true", help="validate only; write nothing")
    args = parser.parse_args()

    root = Path(args.path)
    if not root.exists():
        print(f"error: {root} does not exist", file=sys.stderr)
        return 2
    try:
        program_file, entries = collect(root)
        program, errors, warnings = build_program(program_file, entries)
    except OSError as error:
        print(f"error: cannot read {error.filename}: {error.strerror}", file=sys.stderr)
        return 2

    for message in warnings:
        print(f"warning: {message}", file=sys.stderr)
    if errors:
        for message in errors:
            print(f"error: {message}", file=sys.stderr)
        print(f"{len(errors)} error(s); nothing written", file=sys.stderr)
        return 2

    prds = program["prds"]
    summary = (f"{len(prds)} PRDs, {total_of(prds, 'reqs')} requirements, {len(program['edges'])} dependencies between PRDs, "
               f"{open_questions(program)} open questions, {len(warnings)} warnings")
    if args.check:
        print(f"ok: {summary}")
        return 0

    default = root / "program.graph.html" if root.is_dir() else root.with_suffix(".graph.html")
    output = Path(args.output) if args.output else default
    output.write_text(render_page(program, warnings), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(export_json(program), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {output}: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
