"""Turn a placed and routed diagram into SVG."""

import base64
import html
import mimetypes
from pathlib import Path

from layout import CARD_H, UNIT, edge_detail, text_width, wrap
from spec import is_open, open_questions

ESC = html.escape


def icon_svg(name, spec, icons, base, x, y, size):
    """A built-in icon as strokes, or the user's own file embedded as a picture."""
    if name in spec["icons"]:
        file = base / spec["icons"][name]
        mime = mimetypes.guess_type(file.name)[0] or "image/svg+xml"
        data = base64.b64encode(file.read_bytes()).decode()
        return f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="data:{mime};base64,{data}"/>'
    if name not in icons:
        return ""
    return f'<svg class="icon" x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 24 24">{icons[name]}</svg>'


def corner_points(path):
    """Only the points where a line starts, turns or ends, in px."""
    kept = [path[0]]
    for a, b, c in zip(path, path[1:], path[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            kept.append(b)
    kept.append(path[-1])
    return [(x * UNIT, y * UNIT) for x, y in kept]


def rounded(path, radius=16):
    points = corner_points(path)
    out = [f"M{points[0][0]},{points[0][1]}"]
    for before, turn, after in zip(points, points[1:], points[2:]):
        near = []
        for end in (before, after):
            length = abs(end[0] - turn[0]) + abs(end[1] - turn[1])
            r = min(radius, length / 2) / length
            near.append((turn[0] + (end[0] - turn[0]) * r, turn[1] + (end[1] - turn[1]) * r))
        out.append(f"L{near[0][0]:g},{near[0][1]:g} Q{turn[0]},{turn[1]} {near[1][0]:g},{near[1][1]:g}")
    out.append(f"L{points[-1][0]},{points[-1][1]}")
    return " ".join(out)


def draw_group(group, box, spec, icons, base):
    x0, y0, x1, y1 = (v * UNIT for v in box)
    kind = group.get("kind", "zone")
    icon = icon_svg(group.get("icon"), spec, icons, base, x0 + 20, y0 + 13, 18)
    return (f'<g class="group {kind}" data-id="{ESC(group["id"])}" tabindex="0" role="button">'
            f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="20"/>{icon}'
            f'<text x="{x0 + (46 if icon else 20)}" y="{y0 + 29}">{ESC(group["label"])}</text></g>')


def draw_edge(edge, path, spec):
    flow = spec["flows"].get(edge.get("flow"), {})
    color, line = flow.get("color", "ink"), flow.get("line", "solid")
    curve = rounded(path)
    start = f' marker-start="url(#tip-{color})"' if edge.get("both") else ""
    return (f'<g class="edge c-{color} {line}" data-id="{edge["id"]}"><path class="hit" d="{curve}"/>'
            f'<path class="line" d="{curve}" marker-end="url(#tip-{color})"{start}/></g>')


def draw_label(edge, box, spec):
    x0, y0, x1, y1 = box
    color = spec["flows"].get(edge.get("flow"), {}).get("color", "ink")
    detail, left = edge_detail(spec, edge), x0 + 11
    unanswered = any(is_open(v) for v in edge["meta"].values())
    nodes = {n["id"]: n["label"] for n in spec["nodes"]}
    spoken = f'{nodes[edge["from"]]} to {nodes[edge["to"]]}: {edge["label"]} {detail}'
    out = [f'<g class="tag c-{color}{" open" if unanswered else ""}" data-id="{edge["id"]}" tabindex="0" role="button" '
           f'aria-label="{ESC(spoken)}"><rect x="{x0:g}" y="{y0:g}" width="{x1 - x0:g}" height="{y1 - y0:g}" rx="10"/>']
    if "step" in edge:
        middle = (y0 + y1) / 2
        out.append(f'<circle cx="{x0 + 19:g}" cy="{middle:g}" r="9"/>'
                   f'<text class="step" x="{x0 + 19:g}" y="{middle + 4:g}" text-anchor="middle">{edge["step"]}</text>')
        left += 22
    if edge["label"]:
        out.append(f'<text class="what" x="{left:g}" y="{y0 + 17:g}">{ESC(edge["label"])}</text>')
    if detail:
        out.append(f'<text class="how" x="{left:g}" y="{y0 + (33 if edge["label"] else 17):g}">{ESC(detail)}</text>')
    return "".join(out) + "</g>"


def draw_node(node, box, spec, icons, base):
    x0, y0, x1, y1 = (v * UNIT for v in box)
    width = x1 - x0
    color = spec["kinds"].get(node.get("kind"), {}).get("color", "gray")
    room = width - 68
    title = wrap(node["label"], 14.5, room, 2, bold=True)
    sub = wrap(node.get("sub", ""), 12.5, room, 3 - len(title)) if node.get("sub") else []

    tags, tag_x = [], 0
    for tag in node["tags"]:
        wide = text_width(tag, 11, True) + 12
        if tag_x + wide <= width - 26:
            tags.append((tag, tag_x, wide))
            tag_x += wide + 5

    block = 17 * len(title) + 15 * len(sub) + (22 if tags else 0)
    top = (y0 + y1 - block) / 2
    unanswered = any(is_open(v) for v in node["meta"].values())
    out = [f'<g class="node c-{color}{" open" if unanswered else ""}" data-id="{ESC(node["id"])}" tabindex="0" role="button">'
           f'<title>{ESC(node["label"])}</title>'
           f'<rect class="card" x="{x0}" y="{y0}" width="{width}" height="{y1 - y0}" rx="14"/>'
           f'<rect class="stripe" x="{x0}" y="{y0 + 14}" width="3" height="{y1 - y0 - 28}" rx="1.5"/>' + icon_svg(node.get("icon"), spec, icons, base, x0 + 20, f"{top:g}", 24)]
    y = top + 12
    for row in title:
        out.append(f'<text class="name" x="{x0 + 58}" y="{y:g}">{ESC(row)}</text>')
        y += 17
    for row in sub:
        out.append(f'<text class="sub" x="{x0 + 58}" y="{y - 1:g}">{ESC(row)}</text>')
        y += 15
    y = max(y, top + 44) - 6
    for tag, offset, wide in tags:
        out.append(f'<rect class="chip" x="{x0 + 16 + offset:g}" y="{y:g}" width="{wide:g}" height="17" rx="8.5"/>'
                   f'<text class="chiptext" x="{x0 + 16 + offset + wide / 2:g}" y="{y + 12.5:g}" text-anchor="middle">{ESC(tag)}</text>')
    if unanswered:
        out.append(f'<text class="mark" x="{x1 - 14}" y="{y0 + 19}" text-anchor="middle">?</text>')
    return "".join(out) + "</g>"


def legend_items(spec):
    items = [("kind", k.get("color", "gray"), k.get("label", name)) for name, k in spec["kinds"].items()]
    items += [("flow " + f.get("line", "solid"), f.get("color", "ink"), f.get("label", name))
              for name, f in spec["flows"].items()]
    items += [("border", "red", g["label"]) for g in spec["groups"] if g.get("kind") == "boundary"]
    if open_questions(spec):
        items.append(("question", "gold", "Open question"))
    return items


def draw_legend(spec, width, y):
    out, x = [], 24
    for kind, color, label in legend_items(spec):
        wide = 30 + text_width(label, 12) + 20
        if x + wide > width - 24 and x > 24:
            x, y = 24, y + 24
        if kind == "kind":
            mark = f'<rect class="swatch" x="{x + 4}" y="{y - 10}" width="12" height="12" rx="3"/>'
        elif kind == "border":
            mark = f'<rect class="ring" x="{x + 1}" y="{y - 11}" width="18" height="13" rx="3"/>'
        elif kind == "question":
            mark = f'<text class="mark" x="{x + 10}" y="{y}" text-anchor="middle">?</text>'
        else:
            mark = f'<path class="line" d="M{x},{y - 4} H{x + 21}"/>'
        out.append(f'<g class="key c-{color} {kind.split()[-1]}">{mark}<text x="{x + 28}" y="{y}">{ESC(label)}</text></g>')
        x += wide
    return "".join(out), y + 20


def draw(spec, boxes, router, icons, base, style):
    """The map as one standalone SVG, with its title and legend drawn in."""
    width, height = router.width * UNIT, router.height * UNIT
    colors = sorted({f.get("color", "ink") for f in spec["flows"].values()} | {"ink"})
    tips = "".join(f'<marker id="tip-{c}" class="tip c-{c}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" '
                   f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z"/></marker>' for c in colors)
    depth = {g["id"]: 0 for g in spec["groups"]}
    parents = {g["id"]: g.get("in") for g in spec["groups"]}
    for gid in depth:
        parent = parents[gid]
        while parent:
            depth[gid] += 1
            parent = parents[parent]

    body = [draw_group(g, boxes[g["id"]], spec, icons, base) for g in sorted(spec["groups"], key=lambda g: depth[g["id"]])]
    body += [draw_edge(e, router.paths[e["id"]], spec) for e in spec["edges"]]
    body += [draw_node(n, boxes[n["id"]], spec, icons, base) for n in spec["nodes"]]
    body += [draw_label(e, router.labels[e["id"]], spec) for e in spec["edges"] if router.labels[e["id"]]]
    art = "\n".join(body)
    name = ESC(spec["title"], quote=True)
    head = 56
    legend, bottom = draw_legend(spec, width, head + height + 14)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {bottom}" width="{width}" height="{bottom}">'
            f"<title>{name}</title><style>{style}</style><defs>{tips}</defs>"
            f'<rect class="paper" width="{width}" height="{bottom}"/>'
            f'<text class="heading" x="24" y="38">{name}</text>'
            f'<g transform="translate(0 {head})">{art}</g>{legend}</svg>')
