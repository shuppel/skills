#!/usr/bin/env python3
"""Draw a diagram spec as one interactive HTML page.

usage: diagram_it.py SPEC.json [-o OUT.html] [--svg OUT.svg] [--check]
       diagram_it.py --icons [WORD]

Standard library only, Python 3.8 or later. Exits 2 and writes nothing when the
spec cannot be drawn. Warnings do not block the drawing.
"""

import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path

import draw
import layout
from spec import ancestors, load, open_questions, plain, structure_errors, warnings_for
from views import all_views, order_shades

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def layout_warnings(spec, router):
    names = {e["id"]: f"{e['from']} -> {e['to']} ({e['label']})" for e in spec["edges"]}
    found = [f"lines cross: {names[a]} and {names[b]}" for a, b in router.crossings()]
    return found + [f"no clear place for the label on {names[e['id']]}" for e in router.crowded()]


def icon_markup(spec, icons, base):
    """Only the icons this diagram uses."""
    used = {item.get("icon") for item in spec["nodes"] + spec["groups"]} - {None}
    return {name: draw.icon_svg(name, spec, icons, base, 0, 0, 24) for name in sorted(used)}


def plain_words(spec):
    """Everyday meanings for the technical terms this diagram uses. The spec's own come first."""
    known = {**json.loads((ASSETS / "glossary.json").read_text(encoding="utf-8")), **spec.get("glossary", {})}
    items = spec["nodes"] + spec["groups"] + spec["edges"]
    said = " ".join(f"{key} {plain(value)}" for item in items for key, value in item["meta"].items()).lower()
    return {term: meaning for term, meaning in known.items() if term.lower() in said}


def page_data(spec, views, icons, base):
    keep = ("id", "label", "sub", "kind", "tags", "meta", "note", "icon", "status")
    return {
        "title": spec["title"], "question": spec.get("question", ""), "note": spec.get("note", ""),
        "sample": bool(spec.get("sample")),
        "nodes": [{**{k: n[k] for k in keep if k in n}, "groups": ancestors(spec, n)} for n in spec["nodes"]],
        "groups": [{**{k: g[k] for k in keep if k in g}, "groups": ancestors(spec, g)} for g in spec["groups"]],
        "lines": spec["edges"], "onEdge": spec["onEdge"], "glossary": plain_words(spec),
        "kinds": spec["kinds"], "flows": spec["flows"], "sources": spec["sources"],
        "order": order_shades(spec), "views": views, "icons": icon_markup(spec, icons, base),
    }


def render_page(spec, views, icons, base, source):
    font = base64.b64encode((ASSETS / "Shupp.otf").read_bytes()).decode()
    values = {
        "TITLE": html.escape(spec["title"]),
        "ABOUT": html.escape(spec.get("question") or spec["title"], quote=True),
        "FONT": font,
        "DATA": json.dumps(page_data(spec, views, icons, base)).replace("<", "\\u003c"),
        "SOURCE": json.dumps(source).replace("<", "\\u003c"),
    }
    page = (ASSETS / "page.html").read_text(encoding="utf-8")
    return re.sub(r"__([A-Z]+)__", lambda m: values.get(m.group(1), m.group(0)), page)


def main():
    parser = argparse.ArgumentParser(description="Draw a diagram spec as one interactive HTML page.")
    parser.add_argument("spec", nargs="?", help="the diagram, as JSON")
    parser.add_argument("-o", "--output", help="HTML path (default: the spec's name with .html)")
    parser.add_argument("--svg", metavar="PATH", help="also write a standalone SVG with its title and legend")
    parser.add_argument("--check", action="store_true", help="check only; write nothing")
    parser.add_argument("--icons", nargs="?", const="", metavar="WORD", help="list icon names, or those containing WORD")
    args = parser.parse_args()

    icons = json.loads((ASSETS / "icons.json").read_text(encoding="utf-8"))
    if args.icons is not None:
        print(" ".join(sorted(name for name in icons if args.icons in name)))
        return 0
    if not args.spec:
        parser.error("give a spec file, or --icons")

    try:
        spec = load(args.spec)
    except (OSError, ValueError) as error:
        print(f"error: cannot read {args.spec}: {error}", file=sys.stderr)
        return 2
    base = Path(args.spec).resolve().parent
    errors = structure_errors(spec, icons)
    errors += [f"icon file not found: {file}" for file in spec["icons"].values() if not (base / file).is_file()]
    if not errors:
        boxes, width, height = layout.place(spec)
        errors = layout.placement_errors(spec, boxes)
    if not errors:
        router = layout.Router(spec, boxes, width, height)
        try:
            router.run()
        except ValueError as error:
            errors = [str(error)]
    if errors:
        for message in errors:
            print(f"error: {message}", file=sys.stderr)
        print(f"{plural(len(errors), 'error')}; nothing written", file=sys.stderr)
        return 2

    warnings = warnings_for(spec) + layout_warnings(spec, router)
    for message in warnings:
        print(f"warning: {message}", file=sys.stderr)
    summary = ", ".join(plural(n, w) for n, w in (
        (len(spec["nodes"]), "part"), (len(spec["edges"]), "connection"),
        (len(open_questions(spec)), "open question"), (len(warnings), "warning")))
    if args.check:
        print(f"ok: {summary}")
        return 0

    output = Path(args.output) if args.output else Path(args.spec).with_suffix(".html")
    source = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    output.write_text(render_page(spec, all_views(spec, boxes, router), icons, base, source), encoding="utf-8")
    if args.svg:
        style = (ASSETS / "export.css").read_text(encoding="utf-8")
        Path(args.svg).write_text(draw.draw(spec, boxes, router, icons, base, style), encoding="utf-8")
    print(f"wrote {output}: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
