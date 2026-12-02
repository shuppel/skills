# Graph format

This is the data model behind the graph. Use it to write the HTML directly when Python is not available, or to read the JSON from `--json`.

## Nodes

| `kind` | One per | `id` | Other fields |
|---|---|---|---|
| `root` | PRD | `PRD` | `name`, `text` (both the title) |
| `part` | `###` heading | `P1`, `P2`, ... | `name`, `text` (both the part name) |
| `req` | requirement bullet | `FR-1.1`, ... | `text`, `part` (its part ID), `priority` (`shall`, `should`, or absent if neither) |
| `question` | open question bullet | `Q1`, ... | `text` |

`text` has the relation clause (`Depends on:`, `Affects:`) removed and whitespace collapsed.

## Edges

Each edge is `{"from": id, "to": id, "kind": ...}`.

| `kind` | From to | Meaning |
|---|---|---|
| `contains` | `PRD` to part, part to requirement | Structure. |
| `depends` | requirement to requirement | `from` depends on `to`. |
| `affects` | question to requirement or part | The answer could change `to`. A `Depends on: Qn` on a requirement becomes `Qn affects` that requirement. |

## Rules to check

- IDs are unique across all nodes.
- Every `depends` and `affects` target exists, and `depends` targets are requirements.
- No requirement depends on itself, and `depends` edges form no cycle.

## Drawing it by hand

Match the generated page so the output looks the same whichever path produced it.

- One inline SVG, four columns left to right: `PRD`, parts, requirements, open questions. Requirements are stacked in PRD order, grouped by part, with a larger gap between parts. A part sits at the vertical centre of its requirements. Questions sit near the average height of what they affect.
- Each node is a rounded card with an ID line, a priority label (`SHALL`, `SHOULD`) or `OPEN`, and the text wrapped to two lines with an ellipsis. Put the full text in a `<title>` so it shows on hover.
- Shall requirements: solid blue border on a pale blue fill. Should requirements: dashed teal border on pale teal. Questions: amber. Parts and root: neutral grey. Never use color as the only signal.
- `contains` edges: thin grey curves. `depends` edges: solid blue curves with an arrowhead, looping out on the right of the requirement column. `affects` edges: dashed amber curves from the question. Draw a question about a whole part to each requirement in that part, not to the part card.
- Draw edges first, then cards on top.
- Colors as CSS variables with a `prefers-color-scheme: dark` override. No external fonts, scripts or images.
- If you add interaction, keep it to what the script does: click a node to highlight its neighbours and show its full text, and Escape to clear.
