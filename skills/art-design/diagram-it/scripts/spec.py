"""Read a diagram spec and say what is wrong with it."""

import difflib
import json
from pathlib import Path

COLORS = ("blue", "orange", "green", "purple", "pink", "teal", "gold", "gray", "red", "ink")
LINES = ("solid", "dashed", "dotted")
GROUP_KINDS = ("boundary", "zone", "outer")
PROFILES = ("boundary", "auth")
STATUSES = ("active", "planned", "later", "done")


def is_open(value):
    """A value that starts with "?" is a question someone still has to answer."""
    return plain(value).startswith("?")


def plain(value):
    """A value as ordinary text: lists joined, code marks removed."""
    text = ", ".join(map(str, value)) if isinstance(value, list) else str(value)
    return text.replace("`", "")


def load(path):
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("groups", "nodes", "edges", "sources", "onEdge"):
        spec.setdefault(key, [])
    for key in ("kinds", "flows", "icons"):
        spec.setdefault(key, {})
    spec.setdefault("title", Path(path).stem)

    for i, item in enumerate(spec["groups"] + spec["nodes"]):
        item.setdefault("id", f"item-{i + 1}")
        item.setdefault("label", item["id"])
        item.setdefault("meta", {})
    for node in spec["nodes"]:
        node.setdefault("span", [1, 1])
        node.setdefault("tags", [])
    for i, edge in enumerate(spec["edges"]):
        edge["id"] = f"line-{i + 1}"
        edge.setdefault("label", "")
        edge.setdefault("meta", {})
    return spec


def ancestors(spec, item):
    """The groups an item sits in, innermost first."""
    parents = {g["id"]: g.get("in") for g in spec["groups"]}
    found, current = [], item.get("in")
    while current and current not in found:
        found.append(current)
        current = parents.get(current)
    return found


def cells(node):
    (col, row), (wide, tall) = node["at"], node["span"]
    return {(c, r) for c in range(col, col + wide) for r in range(row, row + tall)}


def structure_errors(spec, icons):
    """Problems that make the diagram impossible to draw."""
    errors, seen = [], set()
    group_ids = {g["id"] for g in spec["groups"]}
    node_ids = {n["id"] for n in spec["nodes"]}

    def known(value, choices, where):
        if value is not None and value not in choices:
            near = difflib.get_close_matches(str(value), list(choices), 3, 0.4)
            errors.append(f"{where} is unknown: {value}" + (f" (try {', '.join(near)})" if near else ""))

    if not spec["nodes"]:
        errors.append("the diagram has no nodes")
    known(spec.get("profile"), PROFILES, "profile")
    for name, kind in spec["kinds"].items():
        known(kind.get("color"), COLORS, f"kind {name}: color")
    for name, flow in spec["flows"].items():
        known(flow.get("color"), COLORS, f"flow {name}: color")
        known(flow.get("line"), LINES, f"flow {name}: line")

    for item in spec["groups"] + spec["nodes"]:
        if item["id"] in seen:
            errors.append(f"duplicate id {item['id']}")
        seen.add(item["id"])
        known(item.get("icon"), set(icons) | set(spec["icons"]), f"{item['id']}: icon")
        known(item.get("in"), group_ids, f"{item['id']}: group")
        if item.get("in") == item["id"] or item["id"] in ancestors(spec, item):
            errors.append(f"{item['id']} is inside itself")
    for group in spec["groups"]:
        known(group.get("kind"), GROUP_KINDS, f"{group['id']}: kind")
        if not any(group["id"] in ancestors(spec, n) for n in spec["nodes"]):
            errors.append(f"{group['id']} has nothing in it")

    taken = {}
    for node in spec["nodes"]:
        known(node.get("kind"), spec["kinds"], f"{node['id']}: kind")
        known(node.get("status"), STATUSES, f"{node['id']}: status")
        at = node.get("at")
        if not (isinstance(at, list) and len(at) == 2 and all(isinstance(v, int) and v >= 0 for v in at)):
            errors.append(f"{node['id']} needs \"at\": [column, row], counted from 0")
            continue
        for cell in cells(node):
            if cell in taken:
                errors.append(f"{node['id']} and {taken[cell]} are both at {list(cell)}")
            taken[cell] = node["id"]

    for edge in spec["edges"]:
        name = f"{edge.get('from')} -> {edge.get('to')}"
        known(edge.get("from", "missing"), node_ids, f"{name}: from")
        known(edge.get("to", "missing"), node_ids, f"{name}: to")
        known(edge.get("flow"), spec["flows"], f"{name}: flow")
        if edge.get("from") == edge.get("to"):
            errors.append(f"{name} points at itself")
    return errors


def missing(meta, keys):
    return [k for k in keys if not str(meta.get(k, "")).strip()]


def boundary_warnings(spec):
    """What a reviewer of an assessment boundary will ask for."""
    inside_of = {n["id"]: ancestors(spec, n) for n in spec["nodes"]}
    boundaries = {g["id"] for g in spec["groups"] if g.get("kind") == "boundary"}
    if not boundaries:
        return ['no group has "kind": "boundary"']

    def within(node_id):
        return bool(boundaries & set(inside_of[node_id]))

    warnings = []
    for edge in spec["edges"]:
        wanted = ["Data", "Protocol", "Port", "Encryption"]
        if within(edge["from"]) != within(edge["to"]):
            wanted.append("Auth")
        gaps = missing(edge["meta"], wanted)
        if gaps:
            warnings.append(f"{edge['from']} -> {edge['to']} does not say: {', '.join(gaps)}")
    for node in spec["nodes"]:
        if within(node["id"]):
            gaps = missing(node["meta"], ["Security category"])
        elif node.get("kind") == "external":
            gaps = missing(node["meta"], ["Certification", "Usage", "Justification"])
            if str(node["meta"].get("Certification", "")).lower().startswith("not"):
                gaps += missing(node["meta"], ["Mitigation"])
        else:
            gaps = []
        if gaps:
            warnings.append(f"{node['id']} does not say: {', '.join(gaps)}")
    return warnings


def auth_warnings(spec):
    """What a reviewer of a sign-in flow will ask for."""
    warnings = []
    roles = {g.get("role") for g in spec["groups"]} | {n.get("role") for n in spec["nodes"]}
    for role in ("idp", "sp"):
        if role not in roles:
            warnings.append(f'nothing has "role": "{role}"')
    steps = sorted(e["step"] for e in spec["edges"] if "step" in e)
    if steps != list(range(1, len(steps) + 1)) or not steps:
        warnings.append(f"steps should run 1, 2, 3 with no gap or repeat; got {steps}")
    for edge in spec["edges"]:
        if "step" not in edge:
            continue
        gaps = missing(edge["meta"], ["Protocol", "Carries"])
        if edge.get("flow") == "token":
            gaps += missing(edge["meta"], ["Receiver checks"])
        if gaps:
            warnings.append(f"step {edge['step']} does not say: {', '.join(gaps)}")
    return warnings


def warnings_for(spec):
    checks = {"boundary": boundary_warnings, "auth": auth_warnings}
    found = checks[spec["profile"]](spec) if spec.get("profile") else []

    linked = {e[end] for e in spec["edges"] for end in ("from", "to")}
    found += [f"{n['id']} is connected to nothing" for n in spec["nodes"] if n["id"] not in linked]
    found += [f"{e['from']} -> {e['to']} has no label" for e in spec["edges"] if not e["label"]]
    return found


def open_questions(spec):
    """Every "?" value, with the item it belongs to."""
    return [{"on": item["id"], "key": key, "text": plain(value).lstrip("? ")}
            for item in spec["groups"] + spec["nodes"] + spec["edges"]
            for key, value in item["meta"].items() if is_open(value)]
