#!/usr/bin/env python3
"""Turn a PRD written in the prd-graph format into a self-contained HTML graph.

usage: prd_graph.py PRD.md [-o OUT.html] [--json OUT.json] [--check]

Standard library only (Python 3.8+). Exits 2 and writes nothing when the PRD
has errors (duplicate IDs, unknown references, dependency cycles).
"""

import argparse
import html
import json
import re
import sys
import textwrap
from pathlib import Path

ID = r"[A-Z]{1,5}-?\d+(?:\.\d+)*"
BULLET = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
ITEM_ID = re.compile(rf"^(?:\*\*({ID})\*\*[:.)\-]?|({ID}):)\s*(.*)$", re.S)
RELATION = re.compile(r"[_*(\[]*\s*\b(depends on|affects)\s*:\s*(.+?)\s*[_*)\]]*\s*$", re.I | re.M)
REF = re.compile(rf"(?<![A-Za-z0-9])({ID})(?![A-Za-z0-9])")
MODAL = re.compile(r"\b(shall|should)\b", re.I)


# ---------------------------------------------------------------- parsing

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
        clauses.append((found.group(1).lower(), REF.findall(found.group(2))))
        return ""

    rest = RELATION.sub(take, rest)
    return {
        "id": item_id or default_id,
        "auto_id": item_id is None,
        "text": " ".join(rest.split()),
        "clauses": clauses,
    }


def parse_prd(source):
    doc = {"title": None, "problem": "", "summary": "", "parts": [], "questions": []}
    warnings = []
    section, part, current, base = None, None, None, None
    raw = {"problem": [], "summary": []}
    items = []  # (kind, part, [lines])

    for line in source.splitlines():
        if re.match(r"^#\s+\S", line) and doc["title"] is None:
            doc["title"] = line[1:].strip()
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
            part = {
                "id": f"P{explicit.group(1)}" if explicit else f"P{len(doc['parts']) + 1}",
                "name": explicit.group(2) if explicit else name,
                "reqs": [],
            }
            doc["parts"].append(part)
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
                        part = {"id": f"P{len(doc['parts']) + 1}", "name": "Requirements", "reqs": []}
                        doc["parts"].append(part)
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
        doc["title"] = "Untitled PRD"
        warnings.append("no '# Title' line")
    return doc, warnings


# ------------------------------------------------------------- graph model

def build_graph(doc):
    nodes, edges, errors, warnings = [], [], [], []
    seen = {}

    def add(node):
        if node["id"] in seen:
            errors.append(f"duplicate ID {node['id']}")
            return
        seen[node["id"]] = node
        nodes.append(node)

    add({"id": "PRD", "kind": "root", "name": doc["title"], "text": doc["title"]})
    for part in doc["parts"]:
        add({"id": part["id"], "kind": "part", "name": part["name"], "text": part["name"]})
        edges.append({"from": "PRD", "to": part["id"], "kind": "contains"})
        if not part["reqs"]:
            warnings.append(f"{part['id']} ({part['name']}) has no requirements")
        for req in part["reqs"]:
            modal = {m.lower() for m in MODAL.findall(req["text"])}
            if not modal:
                warnings.append(f"{req['id']} has neither shall nor should")
            elif len(modal) == 2:
                warnings.append(f"{req['id']} mixes shall and should; split it")
            if len(req["text"]) > 240:
                warnings.append(f"{req['id']} is long; it may hold several requirements")
            if req["auto_id"]:
                warnings.append(f"requirement without an ID was numbered {req['id']}")
            add({
                "id": req["id"], "kind": "req", "part": part["id"], "text": req["text"],
                "priority": "shall" if "shall" in modal else "should" if modal else None,
            })
            edges.append({"from": part["id"], "to": req["id"], "kind": "contains"})
    for question in doc["questions"]:
        add({"id": question["id"], "kind": "question", "text": question["text"]})

    for part in doc["parts"]:
        for req in part["reqs"]:
            for word, targets in req["clauses"]:
                for target in targets:
                    if word != "depends on":
                        continue
                    if target == req["id"]:
                        errors.append(f"{req['id']} depends on itself")
                    elif target.startswith("Q") and seen.get(target, {}).get("kind") == "question":
                        edges.append({"from": target, "to": req["id"], "kind": "affects"})
                    elif seen.get(target, {}).get("kind") == "req":
                        edges.append({"from": req["id"], "to": target, "kind": "depends"})
                    else:
                        errors.append(f"{req['id']} depends on unknown requirement or question {target}")
    for question in doc["questions"]:
        affected = 0
        for word, targets in question["clauses"]:
            for target in targets if word == "affects" else []:
                if seen.get(target, {}).get("kind") in ("req", "part"):
                    edges.append({"from": question["id"], "to": target, "kind": "affects"})
                    affected += 1
                else:
                    errors.append(f"{question['id']} affects unknown requirement or part {target}")
        if not affected and not any(e["from"] == question["id"] for e in edges):
            warnings.append(f"{question['id']} does not say what it affects")

    for key, label in (("problem", "Problem statement"), ("summary", "Summary")):
        if not doc[key]:
            warnings.append(f"{label} is empty")
    if not doc["questions"]:
        warnings.append("no open questions; every PRD has unknowns, so list them")

    errors.extend(find_cycles(edges))
    unique = []
    for edge in edges:
        if edge not in unique:
            unique.append(edge)
    return {"nodes": nodes, "edges": unique}, errors, warnings


def find_cycles(edges):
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
                found.append("dependency cycle: " + " -> ".join(stack[stack.index(nxt):] + [nxt]))
            elif nxt not in state:
                visit(nxt)
        stack.pop()
        state[node] = 2

    for node in list(graph):
        if node not in state:
            visit(node)
    return found


# ---------------------------------------------------------------- layout

PAD = 24
COLUMN = {"root": (PAD, 200), "part": (PAD + 240, 230), "req": (PAD + 510, 340), "question": (PAD + 980, 300)}
HEIGHT = {"root": 96, "part": 66, "req": 66, "question": 66}
GAP, PART_GAP = 12, 30
WRAP = {"root": (24, 3), "part": (28, 2), "req": (46, 2), "question": (40, 2)}


def plain(text):
    return re.sub(r"[*`]", "", text)


def inline_html(text):
    out = html.escape(text, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", out)


def paragraphs_html(text):
    return "".join(f"<p>{inline_html(p.strip())}</p>" for p in text.split("\n\n") if p.strip())


def wrapped(text, kind):
    width, lines = WRAP[kind]
    rows = textwrap.wrap(plain(text), width=width, break_long_words=True) or [""]
    if len(rows) > lines:
        rows = rows[:lines]
        rows[-1] = rows[-1][: max(width - 1, 1)].rstrip() + "…"
    return rows


def layout(graph):
    nodes = {n["id"]: n for n in graph["nodes"]}
    for node in nodes.values():
        node["x"], node["w"] = COLUMN[node["kind"]]
        node["h"] = HEIGHT[node["kind"]]
    y = PAD
    parts = [n for n in graph["nodes"] if n["kind"] == "part"]
    for part in parts:
        reqs = [n for n in graph["nodes"] if n.get("part") == part["id"]]
        if not reqs:
            part["y"] = y
            y += part["h"] + GAP
        for req in reqs:
            req["y"] = y
            y += req["h"] + GAP
        if reqs:
            part["y"] = (reqs[0]["y"] + reqs[-1]["y"] + reqs[-1]["h"] - part["h"]) / 2
        y += PART_GAP - GAP
    total = max(y - PART_GAP + GAP, PAD + HEIGHT["root"]) + PAD - GAP
    nodes["PRD"]["y"] = (total - nodes["PRD"]["h"]) / 2

    centre = lambda n: n["y"] + n["h"] / 2
    asked = {}
    for edge in graph["edges"]:
        if edge["kind"] == "affects":
            asked.setdefault(edge["from"], []).append(centre(nodes[edge["to"]]))
    questions = [n for n in graph["nodes"] if n["kind"] == "question"]
    questions.sort(key=lambda n: sum(asked[n["id"]]) / len(asked[n["id"]]) if n["id"] in asked else total)
    cursor = PAD
    for question in questions:
        wanted = sum(asked[question["id"]]) / len(asked[question["id"]]) - question["h"] / 2 if question["id"] in asked else cursor
        question["y"] = max(cursor, wanted)
        cursor = question["y"] + question["h"] + GAP
    return nodes, max(total, cursor + PAD - GAP)


def edge_path(edge, nodes, order):
    a, b = nodes[edge["from"]], nodes[edge["to"]]
    if edge["kind"] == "contains":
        x1, y1, x2, y2 = a["x"] + a["w"], a["y"] + a["h"] / 2, b["x"], b["y"] + b["h"] / 2
        mid = (x1 + x2) / 2
        return f"M{x1:.0f},{y1:.0f} C{mid:.0f},{y1:.0f} {mid:.0f},{y2:.0f} {x2:.0f},{y2:.0f}"
    if edge["kind"] == "depends":
        x, y1, y2 = a["x"] + a["w"], a["y"] + a["h"] / 2, b["y"] + b["h"] / 2
        bulge = 26 + min(9 * abs(order[a["id"]] - order[b["id"]]), 100)
        return f"M{x:.0f},{y1:.0f} C{x + bulge:.0f},{y1:.0f} {x + bulge:.0f},{y2:.0f} {x:.0f},{y2:.0f}"
    x1, y1 = a["x"], a["y"] + a["h"] / 2
    x2, y2 = b["x"] + b["w"], b["y"] + b["h"] / 2
    mid = (x1 + x2) / 2
    return f"M{x1:.0f},{y1:.0f} C{mid:.0f},{y1:.0f} {mid:.0f},{y2:.0f} {x2:.0f},{y2:.0f}"


def render_svg(graph, nodes, height):
    width = COLUMN["question"][0] + COLUMN["question"][1] + PAD
    order = {n["id"]: i for i, n in enumerate(n for n in graph["nodes"] if n["kind"] == "req")}
    out = [f'<svg id="graph" viewBox="0 0 {width} {height:.0f}" role="group" aria-label="Requirements graph">',
           '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
           'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="arrowhead"/></marker></defs>']
    drawn = []
    for edge in graph["edges"]:
        # A question about a whole part is drawn to each of the part's requirements,
        # so the line never runs behind a card and looks like it targets that card.
        if edge["kind"] == "affects" and nodes[edge["to"]]["kind"] == "part":
            kids = [n["id"] for n in graph["nodes"] if n.get("part") == edge["to"]]
            drawn.extend({"from": edge["from"], "to": kid, "kind": "affects"} for kid in kids)
            if kids:
                continue
        drawn.append(edge)
    for edge in drawn:
        marker = ' marker-end="url(#arrow)"' if edge["kind"] == "depends" else ""
        out.append(f'<path class="edge {edge["kind"]}" data-from="{edge["from"]}" data-to="{edge["to"]}" '
                   f'd="{edge_path(edge, nodes, order)}"{marker}/>')
    counts = {}
    for edge in graph["edges"]:
        if edge["kind"] == "contains" and edge["from"] != "PRD":
            counts[edge["from"]] = counts.get(edge["from"], 0) + 1
    for node in graph["nodes"]:
        kind = node["kind"]
        classes = f"node {kind}" + (f" {node['priority']}" if node.get("priority") else "")
        label = {"root": "PRD", "part": f"{node['id']} · {counts.get(node['id'], 0)} requirements",
                 "req": node["id"], "question": f"{node['id']} · OPEN"}[kind]
        badge = f'<text class="badge" x="{node["x"] + node["w"] - 10:.0f}" y="{node["y"] + 20:.0f}" text-anchor="end">' \
                f'{node["priority"].upper()}</text>' if node.get("priority") else ""
        body = "".join(
            f'<text class="body" x="{node["x"] + 12:.0f}" y="{node["y"] + 38 + 16 * i:.0f}">{html.escape(row)}</text>'
            for i, row in enumerate(wrapped(node["text"], kind)))
        out.append(
            f'<g class="{classes}" data-id="{node["id"]}" tabindex="0" role="button">'
            f'<title>{html.escape(node["id"] + ": " + plain(node["text"]))}</title>'
            f'<rect x="{node["x"]:.0f}" y="{node["y"]:.0f}" width="{node["w"]}" height="{node["h"]}" rx="8"/>'
            f'<text class="label" x="{node["x"] + 12:.0f}" y="{node["y"] + 20:.0f}">{html.escape(label)}</text>'
            f'{badge}{body}</g>')
    out.append("</svg>")
    return "\n".join(out)


# ------------------------------------------------------------------ page

def render_page(doc, graph, nodes, height, warnings):
    reqs = [n for n in graph["nodes"] if n["kind"] == "req"]
    stats = (f'{len(reqs)} requirements ({sum(n["priority"] == "shall" for n in reqs)} shall, '
             f'{sum(n["priority"] == "should" for n in reqs)} should) · {len(doc["parts"])} parts · '
             f'{len(doc["questions"])} open questions')
    data = {
        "root": "PRD",
        "problem": paragraphs_html(doc["problem"]),
        "summary": paragraphs_html(doc["summary"]),
        "nodes": [{"id": n["id"], "kind": n["kind"], "text": n["text"], "html": inline_html(n["text"]),
                   "priority": n.get("priority"), "part": n.get("part")} for n in graph["nodes"]],
        "edges": graph["edges"],
    }
    warn = ""
    if warnings:
        warn = '<details class="warn"><summary>%d warning%s</summary><ul>%s</ul></details>' % (
            len(warnings), "" if len(warnings) == 1 else "s",
            "".join(f"<li>{html.escape(w)}</li>" for w in warnings))
    values = {
        "TITLE": html.escape(doc["title"]),
        "STATS": html.escape(stats),
        "WARN": warn,
        "SVG": render_svg(graph, nodes, height),
        "DATA": json.dumps(data).replace("<", "\\u003c"),
    }
    return re.sub(r"__([A-Z]+)__", lambda m: values[m.group(1)], PAGE)


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ requirements graph</title>
<style>
:root{--bg:#fafaf7;--ink:#1d1d1f;--muted:#6b6b70;--card:#fff;--line:#b9b9c2;--shall:#1f5fd1;--shall-bg:#eaf1ff;
--should:#0b7a6b;--should-bg:#e3f5f1;--question:#a85f00;--question-bg:#fff2dc;--part-bg:#efeff2}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--ink:#f0f0f2;--muted:#9a9aa2;--card:#1d1d21;--line:#4a4a54;
--shall:#7aa7ff;--shall-bg:#1b2742;--should:#4cc9b6;--should-bg:#12302b;--question:#f0a840;--question-bg:#3a2a10;--part-bg:#26262b}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
header,main{padding:0 16px;max-width:1700px;margin:0 auto}
header{padding-top:20px}
h1{font-size:1.5rem;margin:0 0 4px}
.stats{color:var(--muted);margin:0 0 12px}
.bar{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;margin-bottom:12px;font-size:.85rem}
.bar label{display:inline-flex;gap:6px;align-items:center;cursor:pointer}
.key{display:inline-flex;gap:6px;align-items:center;color:var(--muted)}
.key i{display:inline-block;width:14px;height:14px;border-radius:3px;border:2px solid}
.key .s{border-color:var(--shall);background:var(--shall-bg)}.key .h{border-color:var(--should);background:var(--should-bg);border-style:dashed}
.key .q{border-color:var(--question);background:var(--question-bg)}
.warn{margin:0 0 12px;font-size:.85rem;color:var(--question)}
.warn ul{margin:6px 0 0;padding-left:20px;color:var(--ink)}
.wrap{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:16px;padding-bottom:40px;align-items:start}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--card)}
svg{display:block;width:100%;min-width:900px;height:auto}
.edge{fill:none;stroke:var(--line);stroke-width:1.4}
.edge.depends{stroke:var(--shall);stroke-width:1.6}
.edge.affects{stroke:var(--question);stroke-dasharray:5 4}
.arrowhead{fill:var(--shall)}
.node{cursor:pointer;outline:none}
.node rect{fill:var(--card);stroke:var(--line);stroke-width:1.5}
.node.root rect,.node.part rect{fill:var(--part-bg)}
.node.shall rect{stroke:var(--shall);fill:var(--shall-bg)}
.node.should rect{stroke:var(--should);fill:var(--should-bg);stroke-dasharray:5 3}
.node.question rect{stroke:var(--question);fill:var(--question-bg)}
.node .label{font-size:12px;font-weight:700;fill:var(--muted);letter-spacing:.02em}
.node .badge{font-size:11px;font-weight:700;fill:var(--muted)}
.node .body{font-size:13px;fill:var(--ink)}
.node.root .body,.node.part .body{font-weight:600}
.node:focus-visible rect,.node.sel rect{stroke-width:3}
svg.dim .node:not(.hl),svg.dim .edge:not(.hl){opacity:.16}
.hide{display:none}
aside{position:sticky;top:12px;border:1px solid var(--line);border-radius:10px;background:var(--card);padding:14px 16px;font-size:.9rem}
aside h2{font-size:.95rem;margin:0 0 6px}
aside .kind{display:inline-block;font-size:.7rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);margin-bottom:4px}
aside p{margin:6px 0}
aside h3{font-size:.75rem;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:12px 0 4px}
aside ul{list-style:none;margin:0;padding:0}
aside li button{all:unset;cursor:pointer;color:var(--shall);display:block;padding:2px 0}
aside li button:hover,aside li button:focus-visible{text-decoration:underline}
code{font:.9em ui-monospace,Menlo,monospace}
@media (max-width:900px){.wrap{grid-template-columns:1fr}aside{position:static;order:-1}}
</style>
</head>
<body>
<header>
<h1>__TITLE__</h1>
<p class="stats">__STATS__</p>
__WARN__
<div class="bar">
<label><input type="checkbox" data-filter="shall" checked> Shall</label>
<label><input type="checkbox" data-filter="should" checked> Should</label>
<label><input type="checkbox" data-filter="question" checked> Open questions</label>
<label><input type="checkbox" data-filter="depends" checked> Dependencies</label>
<span class="key"><i class="s"></i>shall (must ship)</span>
<span class="key"><i class="h"></i>should (wanted)</span>
<span class="key"><i class="q"></i>open question</span>
<span class="key">solid arrow: A depends on B</span>
<span class="key">dashed: question affects</span>
</div>
</header>
<main class="wrap">
<div class="scroll">
__SVG__
</div>
<aside id="panel" aria-live="polite"></aside>
</main>
<script id="graph-data" type="application/json">__DATA__</script>
<script>
(function(){
var G=JSON.parse(document.getElementById('graph-data').textContent);
var svg=document.getElementById('graph'),panel=document.getElementById('panel');
var byId={},els={},nbr={};
G.nodes.forEach(function(n){byId[n.id]=n;nbr[n.id]={deps:[],needed:[],asks:[],asked:[],kids:[],up:[]};});
document.querySelectorAll('.node').forEach(function(e){els[e.dataset.id]=e;});
var edgeEls=Array.prototype.slice.call(document.querySelectorAll('.edge'));
G.edges.forEach(function(e){
  if(e.kind==='depends'){nbr[e.from].deps.push(e.to);nbr[e.to].needed.push(e.from);}
  else if(e.kind==='affects'){nbr[e.from].asks.push(e.to);nbr[e.to].asked.push(e.from);}
  else{nbr[e.from].kids.push(e.to);nbr[e.to].up.push(e.from);}
});
function closure(id,key){var seen={},stack=[id];while(stack.length){var c=stack.pop();nbr[c][key].forEach(function(n){if(!seen[n]){seen[n]=1;stack.push(n);}});}return Object.keys(seen);}
function related(id){
  var n=byId[id],set={};set[id]=1;var b=nbr[id];
  if(n.kind==='root'){b.kids.forEach(function(k){set[k]=1;});}
  if(n.kind==='part'){b.kids.concat(b.asked).forEach(function(k){set[k]=1;});}
  if(n.kind==='req'){b.up.concat(b.asked,partAsked(id),closure(id,'deps'),closure(id,'needed')).forEach(function(k){set[k]=1;});}
  if(n.kind==='question'){b.asks.forEach(function(k){set[k]=1;if(byId[k].kind==='part'){nbr[k].kids.forEach(function(r){set[r]=1;});}});}
  return set;
}
function partAsked(id){var out=[];nbr[id].up.forEach(function(p){out=out.concat(nbr[p].asked);});return out;}
function list(title,ids){
  if(!ids.length)return null;
  var wrap=document.createElement('div'),h=document.createElement('h3'),ul=document.createElement('ul');
  h.textContent=title;wrap.appendChild(h);
  ids.forEach(function(i){var li=document.createElement('li'),b=document.createElement('button');
    var t=byId[i].text.replace(/[*`]/g,'');
    b.textContent=i+'  '+(t.length>70?t.slice(0,70).trimRight()+'…':t);
    b.onclick=function(){select(i,true);};li.appendChild(b);ul.appendChild(li);});
  wrap.appendChild(ul);return wrap;
}
function show(id){
  var n=byId[id],b=nbr[id];panel.textContent='';
  var k=document.createElement('div');k.className='kind';
  k.textContent=n.kind==='root'?'Product requirements':n.kind==='part'?'Functional part':n.kind==='question'?'Open question':(n.priority||'requirement');
  var h=document.createElement('h2');h.textContent=n.kind==='root'?n.text:n.id;
  panel.appendChild(k);panel.appendChild(h);
  if(n.kind==='root'){
    var p=document.createElement('div');
    p.innerHTML='<h3>Problem statement</h3>'+(G.problem||'<p>(empty)</p>')+'<h3>Summary</h3>'+(G.summary||'<p>(empty)</p>');
    panel.appendChild(p);
  }else{
    var t=document.createElement('p');t.innerHTML=n.html;panel.appendChild(t);
  }
  var parts=[list('Part',b.up.filter(function(i){return byId[i].kind==='part';})),
    list('Requirements',b.kids),list('Depends on',b.deps),list('Needed by',b.needed),
    list('Open questions',b.asked.concat(partAsked(id))),list('Affects',b.asks)];
  parts.forEach(function(x){if(x)panel.appendChild(x);});
}
function select(id,scroll){
  var set=related(id);svg.classList.add('dim');
  Object.keys(els).forEach(function(k){els[k].classList.toggle('hl',!!set[k]);els[k].classList.toggle('sel',k===id);});
  edgeEls.forEach(function(e){e.classList.toggle('hl',!!set[e.dataset.from]&&!!set[e.dataset.to]&&!(e.dataset.from==='PRD'&&id!=='PRD'));});
  show(id);
  if(scroll)els[id].scrollIntoView({block:'center',inline:'nearest',behavior:'smooth'});
}
function clear(){svg.classList.remove('dim');Object.keys(els).forEach(function(k){els[k].classList.remove('hl','sel');});
  edgeEls.forEach(function(e){e.classList.remove('hl');});show(G.root);}
Object.keys(els).forEach(function(k){
  els[k].addEventListener('click',function(ev){ev.stopPropagation();select(k,false);});
  els[k].addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();select(k,false);}});
});
svg.addEventListener('click',clear);
document.addEventListener('keydown',function(ev){if(ev.key==='Escape')clear();});
function applyFilters(){
  var on={};document.querySelectorAll('[data-filter]').forEach(function(c){on[c.dataset.filter]=c.checked;});
  var hidden={};
  G.nodes.forEach(function(n){
    var off=(n.kind==='req'&&!on[n.priority||'shall'])||(n.kind==='question'&&!on.question);
    if(off)hidden[n.id]=1;els[n.id].classList.toggle('hide',off);
  });
  edgeEls.forEach(function(e){
    var off=hidden[e.dataset.from]||hidden[e.dataset.to]||(e.classList.contains('depends')&&!on.depends);
    e.classList.toggle('hide',!!off);
  });
}
document.querySelectorAll('[data-filter]').forEach(function(c){c.addEventListener('change',applyFilters);});
show(G.root);
})();
</script>
</body>
</html>
"""


# -------------------------------------------------------------------- cli

def main():
    parser = argparse.ArgumentParser(description="Render a prd-graph PRD as a self-contained HTML requirements graph.")
    parser.add_argument("prd", help="path to the PRD markdown file")
    parser.add_argument("-o", "--output", help="HTML output path (default: <prd>.graph.html beside the input)")
    parser.add_argument("--json", metavar="PATH", help="also write the extracted graph as JSON")
    parser.add_argument("--check", action="store_true", help="validate only; write nothing")
    args = parser.parse_args()

    source_path = Path(args.prd)
    try:
        source = source_path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"error: cannot read {source_path}: {error.strerror}", file=sys.stderr)
        return 2
    doc, parse_warnings = parse_prd(source)
    graph, errors, warnings = build_graph(doc)
    warnings = parse_warnings + warnings

    for message in warnings:
        print(f"warning: {message}", file=sys.stderr)
    if errors:
        for message in errors:
            print(f"error: {message}", file=sys.stderr)
        print(f"{len(errors)} error(s); nothing written", file=sys.stderr)
        return 2

    reqs = [n for n in graph["nodes"] if n["kind"] == "req"]
    summary = (f"{len(reqs)} requirements ({sum(n['priority'] == 'shall' for n in reqs)} shall, "
               f"{sum(n['priority'] == 'should' for n in reqs)} should), {len(doc['parts'])} parts, "
               f"{len(doc['questions'])} open questions, {len(warnings)} warnings")
    if args.check:
        print(f"ok: {summary}")
        return 0

    nodes, height = layout(graph)
    output = Path(args.output) if args.output else source_path.with_suffix(".graph.html")
    output.write_text(render_page(doc, graph, nodes, height, warnings), encoding="utf-8")
    if args.json:
        keep = ("id", "kind", "text", "priority", "part", "name")
        data = {"title": doc["title"], "problem": doc["problem"], "summary": doc["summary"],
                "nodes": [{k: n[k] for k in keep if n.get(k) is not None} for n in graph["nodes"]],
                "edges": graph["edges"]}
        Path(args.json).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {output}: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
