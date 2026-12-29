"""Place cards on a grid, then route each line around them.

Everything is measured in units of 12 px, so cards, lines and gaps share one grid.
"""

import heapq
import math

from spec import ancestors, is_open, plain

UNIT = 12
CARD_W, CARD_H = 19, 8
SIDE, TITLE = 2, 4          # room a group keeps around its contents, and above them
STUB = 2                    # a line leaves and enters a card straight for this long
LABEL_ROOM = 4              # two lines this far apart can each carry a label
PASSES = 6

BEND, CROSS, SHARE, NEAR = 6, 9, 220, 3
ON_BORDER, ON_TITLE, ON_LABEL, STRANGER = 7, 18, 45, 0.7


# ------------------------------------------------------------------- text

def text_width(text, size, bold=False):
    """Width in px, a little generous because the reader's font is unknown."""
    total = 0
    for ch in text:
        if ch in "iljtfI.,:;|'!()[] ":
            total += 0.31
        elif ch in "r-/":
            total += 0.38
        elif ch in "mwMW%@":
            total += 0.88
        elif ch.isupper():
            total += 0.68
        else:
            total += 0.56
    return total * size * (1.1 if bold else 1.04)


def wrap(text, size, width, lines, bold=False):
    rows, row = [], ""
    for word in text.split():
        trial = f"{row} {word}".strip()
        if row and text_width(trial, size, bold) > width:
            rows.append(row)
            row = word
        else:
            row = trial
    rows.append(row)
    if len(rows) > lines:
        rows = rows[:lines]
        rows[-1] += "…"
    while rows and text_width(rows[-1], size, bold) > width and len(rows[-1]) > 2:
        rows[-1] = rows[-1].rstrip("…")[:-1] + "…"
    return [r for r in rows if r]


def edge_detail(spec, edge):
    values = [edge["meta"][k] for k in spec["onEdge"] if edge["meta"].get(k)]
    return " · ".join("?" if is_open(v) else plain(v) for v in values)


def label_size(spec, edge):
    detail = edge_detail(spec, edge)
    if not (edge["label"] or detail or "step" in edge):
        return None
    badge = 22 if "step" in edge else 0
    width = max(text_width(edge["label"], 13, True), len(detail) * 7.3) + badge + 22
    return math.ceil(width), 42 if edge["label"] and detail else 26


# -------------------------------------------------------------- placement

def extent(spec, group_id):
    """Columns and rows a group covers: first column, first row, last column, last row."""
    inside = [n for n in spec["nodes"] if group_id in ancestors(spec, n)]
    return (min(n["at"][0] for n in inside), min(n["at"][1] for n in inside),
            max(n["at"][0] + n["span"][0] - 1 for n in inside),
            max(n["at"][1] + n["span"][1] - 1 for n in inside))


def group_padding(spec, extents):
    """A group that shares an edge with one inside it needs room for both borders."""
    children = {g["id"]: [c["id"] for c in spec["groups"] if c.get("in") == g["id"]] for g in spec["groups"]}

    def pad(gid, side):
        base = TITLE if side == 1 else SIDE
        return base + max((pad(c, side) for c in children[gid] if extents[c][side] == extents[gid][side]), default=0)

    return {gid: [pad(gid, side) for side in range(4)] for gid in children}


def axis_positions(spec, axis, extents, pads, size):
    """Where each column (axis 0) or row (axis 1) starts, and the total length."""
    count = max(n["at"][axis] + n["span"][axis] for n in spec["nodes"])
    near, far = axis, axis + 2
    opens = [max((pads[g][near] for g in pads if extents[g][near] == i), default=0) for i in range(count)]
    closes = [max((pads[g][far] for g in pads if extents[g][far] == i), default=0) for i in range(count)]

    nodes = {n["id"]: n for n in spec["nodes"]}
    room = [4 if axis else 5] * count
    for edge in spec["edges"]:
        first, second = sorted((nodes[edge["from"]], nodes[edge["to"]]), key=lambda n: n["at"][axis])
        last = first["at"][axis] + first["span"][axis] - 1
        label = label_size(spec, edge)
        if label and second["at"][axis] == last + 1:
            room[last] = max(room[last], math.ceil(label[axis] / UNIT) + 2 * STUB + (0 if axis else 1))

    starts, cursor = [], 3 + opens[0]
    for i in range(count):
        starts.append(cursor)
        cursor += size
        if i + 1 < count:
            cursor += closes[i] + room[i] + opens[i + 1]
    return starts, cursor + closes[-1] + 3


def place(spec):
    extents = {g["id"]: extent(spec, g["id"]) for g in spec["groups"]}
    pads = group_padding(spec, extents)
    xs, width = axis_positions(spec, 0, extents, pads, CARD_W)
    ys, height = axis_positions(spec, 1, extents, pads, CARD_H)

    boxes = {}
    for node in spec["nodes"]:
        (col, row), (wide, tall) = node["at"], node["span"]
        boxes[node["id"]] = (xs[col], ys[row], xs[col + wide - 1] + CARD_W, ys[row + tall - 1] + CARD_H)
    for gid, (c0, r0, c1, r1) in extents.items():
        left, top, right, bottom = pads[gid]
        boxes[gid] = (xs[c0] - left, ys[r0] - top, xs[c1] + CARD_W + right, ys[r1] + CARD_H + bottom)
    return boxes, width, height


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def placement_errors(spec, boxes):
    """A group must hold its own cards and no others."""
    errors = []
    inside = {i["id"]: ancestors(spec, i) for i in spec["groups"] + spec["nodes"]}
    for i, group in enumerate(spec["groups"]):
        gid = group["id"]
        for node in spec["nodes"]:
            if gid not in inside[node["id"]] and overlap(boxes[gid], boxes[node["id"]]):
                errors.append(f"{node['id']} falls inside {gid} but does not belong to it; move one of them")
        for other in spec["groups"][i + 1:]:
            oid = other["id"]
            if gid not in inside[oid] and oid not in inside[gid] and overlap(boxes[gid], boxes[oid]):
                errors.append(f"groups {gid} and {oid} overlap; move one of them")
    return errors


# ---------------------------------------------------------------- routing

class Router:
    """Finds a right-angled path for every line, avoiding cards, labels and other lines."""

    def __init__(self, spec, boxes, width, height):
        self.spec, self.boxes, self.width, self.height = spec, boxes, width, height
        self.nodes = {n["id"]: n for n in spec["nodes"]}
        self.blocked = set()
        for nid in self.nodes:
            x0, y0, x1, y1 = boxes[nid]
            self.blocked |= {(x, y) for x in range(x0 - 1, x1 + 2) for y in range(y0 - 1, y1 + 2)}

        self.titles, self.borders = {}, ({}, {})
        for group in spec["groups"]:
            x0, y0, x1, y1 = boxes[group["id"]]
            wide = math.ceil((text_width(group["label"], 19) + 56) / UNIT)
            self.titles[group["id"]] = (x0, y0, x0 + wide, y0 + 3)
            for x in range(x0, x1 + 1):
                self.borders[0][x, y0] = self.borders[0][x, y1] = ON_BORDER
            for y in range(y0, y1 + 1):
                self.borders[1][x0, y] = self.borders[1][x1, y] = ON_BORDER
        self.title_cells = {(x, y) for x0, y0, x1, y1 in self.titles.values()
                            for x in range(x0, x1 + 1) for y in range(y0 + 1, y1 + 1)}
        self.wishes = self.port_wishes()
        self.paths, self.labels = {}, {}

    # Lines between the same two cards are spread out in step order.
    def port_wishes(self):
        pairs = {}
        for edge in self.spec["edges"]:
            pairs.setdefault(frozenset((edge["from"], edge["to"])), []).append(edge)
        wishes = {}
        for pair, edges in pairs.items():
            a, b = (self.boxes[n] for n in pair)
            axis = 1 if min(a[3], b[3]) > max(a[1], b[1]) else 0
            low, high = max(a[axis], b[axis]), min(a[axis + 2], b[axis + 2])
            if high <= low:
                continue
            edges.sort(key=lambda e: e.get("step", 0))
            step = (high - low) / (len(edges) + 1)
            first = low + step
            if len(edges) > 1 and step < LABEL_ROOM:
                first, step = low + 2, (high - low - 4) / (len(edges) - 1)
            for i, edge in enumerate(edges):
                wishes[edge["id"]] = (axis, first + i * step, 3 if len(edges) > 1 else 0.5)
        return wishes

    def ports(self, edge, node_id):
        """Places a line can meet a card: (point on the card, step outward, cost)."""
        x0, y0, x1, y1 = self.boxes[node_id]
        other = self.boxes[edge["to"] if node_id == edge["from"] else edge["from"]]
        aim = ((other[0] + other[2]) / 2, (other[1] + other[3]) / 2)
        wish = self.wishes.get(edge["id"])

        def cost(point, axis):
            if wish and wish[0] == axis:
                return abs(point[axis] - wish[1]) * wish[2]
            low, high = (x0, x1) if axis == 0 else (y0, y1)
            pull = min(max(aim[axis], low), high)
            return abs(point[axis] - (low + high) / 2) * 0.3 + abs(point[axis] - pull) * 0.15

        for y in range(y0 + 2, y1 - 1):
            for x, dx in ((x0, -1), (x1, 1)):
                yield (x, y), (dx, 0), cost((x, y), 1)
        for x in range(x0 + 4, x1 - 2):
            for y, dy in ((y0, -1), (y1, 1)):
                yield (x, y), (0, dy), cost((x, y), 0)

    def occupancy(self, skip):
        used = (set(), set())
        for eid, path in self.paths.items():
            if eid == skip:
                continue
            for (ax, ay), (bx, by) in zip(path, path[1:]):
                used[0 if ay == by else 1].update(((ax, ay), (bx, by)))
        covered = set()
        for eid, box in self.labels.items():
            if eid != skip and box:
                covered |= {(x, y) for x in range(math.floor(box[0] / UNIT), math.ceil(box[2] / UNIT) + 1)
                            for y in range(math.floor(box[1] / UNIT), math.ceil(box[3] / UNIT) + 1)}
        return used, covered

    def step_cost(self, cell, axis, used, covered, foreign):
        cost = 1 + self.borders[axis].get(cell, 0)
        if cell in used[axis]:
            cost += SHARE
        if cell in used[1 - axis]:
            cost += CROSS
        x, y = cell
        beside = ((x, y - 1), (x, y + 1)) if axis == 0 else ((x - 1, y), (x + 1, y))
        cost += NEAR * sum(c in used[axis] for c in beside)
        if cell in covered:
            cost += ON_LABEL
        if cell in self.title_cells:
            cost += ON_TITLE
        return cost + STRANGER * sum(b[0] < x < b[2] and b[1] < y < b[3] for b in foreign)

    def route(self, edge):
        used, covered = self.occupancy(edge["id"])
        home = set(ancestors(self.spec, self.nodes[edge["from"]]) + ancestors(self.spec, self.nodes[edge["to"]]))
        foreign = [self.boxes[g["id"]] for g in self.spec["groups"] if g["id"] not in home]

        def stub(point, way):
            return [(point[0] + way[0] * i, point[1] + way[1] * i) for i in range(STUB + 1)]

        def stub_cost(trail, axis):
            return sum(self.step_cost(c, axis, used, covered, foreign) for c in trail)

        goals = {}
        for point, way, cost in self.ports(edge, edge["to"]):
            trail, axis = stub(point, way), 0 if way[0] else 1
            total = cost + stub_cost(trail, axis)
            key = (trail[-1], axis)
            if key not in goals or total < goals[key][0]:
                goals[key] = (total, trail)
        x0, y0, x1, y1 = self.boxes[edge["to"]]

        def ahead(cell):
            return max(x0 - cell[0], cell[0] - x1, 0) + max(y0 - cell[1], cell[1] - y1, 0)

        queue, best, came = [], {}, {}
        for point, way, cost in self.ports(edge, edge["from"]):
            trail, axis = stub(point, way), 0 if way[0] else 1
            state, total = (trail[-1], axis), cost + stub_cost(trail, axis)
            if total < best.get(state, math.inf):
                best[state], came[state] = total, trail
                heapq.heappush(queue, (total + ahead(trail[-1]), total, state))

        finish, answer = math.inf, None
        while queue:
            guess, cost, state = heapq.heappop(queue)
            if guess >= finish:
                break
            if cost > best[state]:
                continue
            cell, axis = state
            for arrive in (0, 1):
                goal = goals.get((cell, arrive))
                if goal and cost + goal[0] + BEND * (arrive != axis) < finish:
                    finish, answer = cost + goal[0] + BEND * (arrive != axis), (state, goal[1])
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt, turn = (cell[0] + dx, cell[1] + dy), 0 if dx else 1
                if nxt in self.blocked or not (0 < nxt[0] < self.width and 0 < nxt[1] < self.height):
                    continue
                total = cost + self.step_cost(nxt, turn, used, covered, foreign) + BEND * (turn != axis)
                if total < best.get((nxt, turn), math.inf):
                    best[nxt, turn], came[nxt, turn] = total, state
                    heapq.heappush(queue, (total + ahead(nxt), total, (nxt, turn)))
        if answer is None:
            return None, math.inf

        state, tail = answer
        trail = []
        while isinstance(came[state], tuple):
            trail.append(state[0])
            state = came[state]
        path = came[state] + trail[::-1] + tail[::-1]
        return [p for i, p in enumerate(path) if i == 0 or p != path[i - 1]], finish

    def label_spot(self, edge):
        """The best place on the line for its label, in px, and how bad that place is."""
        size = label_size(self.spec, edge)
        if size is None:
            return None, 0
        wide, high = size
        path = self.paths[edge["id"]]
        used, _ = self.occupancy(edge["id"])
        ends = (path[0], path[-1])
        others = [b for e, b in self.labels.items() if b and e != edge["id"]]
        cards = [self.boxes[n] for n in self.nodes]
        middle = (len(path) - 1) / 2

        choices = []
        for i in range(STUB, len(path) - STUB):
            x, y = path[i][0] * UNIT, path[i][1] * UNIT
            box = (x - wide / 2, y - high / 2, x + wide / 2, y + high / 2)
            grid = tuple(v / UNIT for v in box)
            cost = abs(i - middle) * 0.6
            cost += 1000 * sum(overlap((grid[0] - .5, grid[1] - .5, grid[2] + .5, grid[3] + .5), c) for c in cards)
            cost += 1000 * sum(overlap((box[0] - 5, box[1] - 5, box[2] + 5, box[3] + 5), o) for o in others)
            cost += 200 * sum(overlap(grid, (t[0], t[1] + .5, t[2], t[3])) for t in self.titles.values())
            cost += 500 * any(grid[0] - .9 < e[0] < grid[2] + .9 and grid[1] - .9 < e[1] < grid[3] + .9 for e in ends)
            cost += 45 * sum(grid[0] <= cx <= grid[2] and grid[1] <= cy <= grid[3] for cx, cy in used[0] | used[1])
            cost += 14 * sum(self.cuts_border(grid, self.boxes[g["id"]]) for g in self.spec["groups"])
            turns = [p for a, p, b in zip(path, path[1:], path[2:]) if a[0] != b[0] and a[1] != b[1]]
            cost += 12 * sum(grid[0] - .5 < p[0] < grid[2] + .5 and grid[1] - .5 < p[1] < grid[3] + .5 for p in turns)
            cost += 1000 * (grid[0] < .5 or grid[2] > self.width - .5)
            choices.append((cost, box))
        cost, box = min(choices, default=(1000, None))
        return box, cost

    @staticmethod
    def cuts_border(box, group):
        fully_in = group[0] < box[0] and box[2] < group[2] and group[1] < box[1] and box[3] < group[3]
        return overlap(box, group) and not fully_in

    def run(self):
        """Route everything, then keep re-routing each line around the rest."""
        def reach(edge):
            a, b = self.boxes[edge["from"]], self.boxes[edge["to"]]
            return abs(a[0] + a[2] - b[0] - b[2]) + abs(a[1] + a[3] - b[1] - b[3])

        order = sorted(self.spec["edges"], key=reach)
        best, kept = math.inf, None
        for _ in range(PASSES):
            costs = {}
            for edge in order:
                eid = edge["id"]
                self.paths[eid], cost = self.route(edge)
                if self.paths[eid] is None:
                    raise ValueError(f"no way through from {edge['from']} to {edge['to']}; leave an empty row or column")
                self.labels[eid], label_cost = self.label_spot(edge)
                costs[eid] = cost + label_cost
            total = sum(costs.values())
            if total < best:
                best, kept = total, (dict(self.paths), dict(self.labels))
            order.sort(key=lambda e: -costs[e["id"]])
        self.paths, self.labels = kept
        return self.paths, self.labels

    def crossings(self):
        found = []
        ids = list(self.paths)
        lines = {}
        for eid in ids:
            path = self.paths[eid]
            lines[eid] = [{p for a, b in zip(path, path[1:]) if (a[1] == b[1]) == (axis == 0) for p in (a, b)}
                          for axis in (0, 1)]
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if lines[a][0] & lines[b][1] or lines[a][1] & lines[b][0] or \
                        lines[a][0] & lines[b][0] or lines[a][1] & lines[b][1]:
                    found.append((a, b))
        return found

    def crowded(self):
        """Lines whose label covers something."""
        return [e for e in self.spec["edges"] if self.label_spot(e)[1] >= 200]
