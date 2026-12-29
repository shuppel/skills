"""Every way the page can lay the same diagram out, in px, ready for the browser."""

import copy

from draw import corner_points, rounded
from layout import CARD_H, CARD_W, UNIT, Router, place


def packed(spec, boxes, router):
    def px(box):
        x0, y0, x1, y1 = box
        return [x0 * UNIT, y0 * UNIT, (x1 - x0) * UNIT, (y1 - y0) * UNIT]

    lines = {}
    for eid, path in router.paths.items():
        box = router.labels[eid]
        points = corner_points(path)
        middle = [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2] if box else list(points[len(points) // 2])
        lines[eid] = {"d": rounded(path), "at": middle}
    return {"nodes": {n["id"]: px(boxes[n["id"]]) for n in spec["nodes"]},
            "groups": {g["id"]: px(boxes[g["id"]]) for g in spec["groups"]},
            "lines": lines, "lives": {}}


def ranks(spec):
    """How many lines away each card is from a start. A line that closes a loop is ignored."""
    out = {n["id"]: [] for n in spec["nodes"]}
    for edge in spec["edges"]:
        out[edge["from"]].append(edge["to"])
    done, open_now, order = set(), set(), []
    place = {n["id"]: n["at"] for n in spec["nodes"]}

    def reaches(start, goal):
        seen, todo = set(), [start]
        while todo:
            node = todo.pop()
            if node == goal:
                return True
            if node not in seen:
                seen.add(node)
                todo += out[node]
        return False

    # In a loop, the line that runs back up or left on the map is the one that closes it.
    back = {(a, b) for a in out for b in out[a]
            if (place[b][1], place[b][0]) < (place[a][1], place[a][0]) and place[b][0] <= place[a][0] + 1 and reaches(b, a)}

    def visit(node):
        open_now.add(node)
        for nxt in out[node]:
            if (node, nxt) in back:
                continue
            if nxt in open_now:
                back.add((node, nxt))
            elif nxt not in done:
                visit(nxt)
        open_now.discard(node)
        done.add(node)
        order.append(node)

    for node in out:
        if node not in done:
            visit(node)
    rank = dict.fromkeys(out, 0)
    for node in reversed(order):
        for nxt in out[node]:
            if (node, nxt) not in back:
                rank[nxt] = max(rank[nxt], rank[node] + 1)
    return rank


def flow_view(spec):
    """Left to right by distance from the start, with no borders."""
    rank, flat = ranks(spec), copy.deepcopy(spec)
    columns = {}
    for node in spec["nodes"]:
        columns.setdefault(rank[node["id"]], []).append(node["id"])
    near = {n["id"]: [] for n in spec["nodes"]}
    for edge in spec["edges"]:
        near[edge["from"]].append(edge["to"])
        near[edge["to"]].append(edge["from"])

    tallest = max(len(c) for c in columns.values())
    row = {}

    def settle(column):
        for i, node in enumerate(column):
            row[node] = i + (tallest - len(column)) // 2

    for column in columns.values():
        settle(column)
    for _ in range(6):                       # pull each card toward the cards it talks to
        for key in sorted(columns):
            columns[key].sort(key=lambda n: sum(row[m] for m in near[n]) / len(near[n]) if near[n] else row[n])
            settle(columns[key])

    flat["groups"] = []
    for node in flat["nodes"]:
        node["at"], node["span"] = [rank[node["id"]], row[node["id"]]], [1, 1]
        node.pop("in", None)
    boxes, width, height = place(flat)
    router = Router(flat, boxes, width, height)
    router.run()
    return packed(flat, boxes, router)


def sequence_view(spec):
    """One column for each party, one row for each step."""
    steps = sorted((e for e in spec["edges"] if "step" in e), key=lambda e: e["step"])
    talking = {e[end] for e in steps for end in ("from", "to")}
    cast = sorted((n for n in spec["nodes"] if n["id"] in talking), key=lambda n: n["at"])
    wide, high, apart, first, drop = CARD_W * UNIT, CARD_H * UNIT, 300, 170, 66
    middle = {n["id"]: i * apart + wide / 2 for i, n in enumerate(cast)}
    lines = {}
    for i, edge in enumerate(steps):
        x0, x1, y = middle[edge["from"]], middle[edge["to"]], first + i * drop
        lines[edge["id"]] = {"d": f"M{x0:g},{y} L{x1:g},{y}", "at": [(x0 + x1) / 2, y]}
    foot = first + len(steps) * drop - 10
    return {"nodes": {n: [x - wide / 2, 0, wide, high] for n, x in middle.items()}, "groups": {},
            "lines": lines, "lives": {n: [x, high, foot] for n, x in middle.items()}}


def order_shades(spec):
    """1 (first) to 6 (last): by step when there are steps, otherwise by distance from a start."""
    if any("step" in e for e in spec["edges"]):
        when = {}
        for edge in sorted((e for e in spec["edges"] if "step" in e), key=lambda e: e["step"]):
            when.setdefault(edge["from"], edge["step"])
            when.setdefault(edge["to"], edge["step"])
        last = max(when.values())
        when = {n["id"]: when.get(n["id"], last) - 1 for n in spec["nodes"]}
    else:
        when = ranks(spec)
    last = max(when.values()) or 1
    return {node: 1 + round(5 * value / last) for node, value in when.items()}


def all_views(spec, boxes, router):
    views = {"map": packed(spec, boxes, router)}
    if any("step" in e for e in spec["edges"]):
        views["sequence"] = sequence_view(spec)
    elif spec["edges"]:
        views["flow"] = flow_view(spec)
    return views
