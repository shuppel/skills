# Graph format

This is the data model behind the page. Use it to write the HTML directly when Python is not available, or to read the JSON that `--json` writes.

There are two levels. The **program** graph has one node per PRD. Each PRD has its **own** graph of parts, requirements and open questions.

## Program graph

| Item | Fields |
|---|---|
| PRD node | `id` (file name without `.md`), `title`, `area`, `status`, counts of `reqs`, `shall`, `should`, `parts`, `questions` |
| `depends` edge | `from` depends on `to`. `declared` is true when the PRD names `to` under its title. `via` lists requirement-level links, each `{"from": <requirement in from>, "to": <requirement in to, or null for the whole PRD>}`. |

An edge exists when the PRD declares the dependency, when any of its requirements has a `via` link, or both. `via` is empty for a declared-only edge.

Program-level open questions are `{id, text, affects: [prd ids]}`.

**Waves.** Wave 1 holds every PRD with no dependencies. Every other PRD sits one wave after the latest wave among the PRDs it depends on. Left to right is build order.

## One PRD's graph

| `kind` | One per | `id` | Other fields |
|---|---|---|---|
| `root` | the PRD | `PRD` | `name`, `text` (both the title) |
| `part` | `###` heading | `P1`, `P2`, ... | `name`, `text` (both the part name) |
| `req` | requirement bullet | `FR-1.1`, ... | `text`, `part` (its part ID), `priority` (`shall`, `should`, or absent if neither) |
| `question` | open question bullet | `Q1`, ... | `text` |

`text` has the relation clause removed and whitespace collapsed. Each edge is `{"from": id, "to": id, "kind": ...}`.

| `kind` | From to | Meaning |
|---|---|---|
| `contains` | `PRD` to part, part to requirement | Structure. |
| `depends` | requirement to requirement | `from` depends on `to`. |
| `affects` | question to requirement or part | The answer could change `to`. A `Depends on: Qn` on a requirement becomes `Qn affects` that requirement. |

A requirement's links to other PRDs are kept apart from these edges, as `{"req": <id>, "prd": <prd id>, "to": <requirement id or null>}`.

## Rules to check

- PRD IDs are unique, and requirement and question IDs are unique within a PRD.
- Every reference resolves: PRD IDs to PRD files, `prd/FR-x` to a requirement that exists, `Qn` and `FR-x` to items in the same PRD.
- No requirement depends on itself or on its own PRD.
- `depends` edges form no cycle inside a PRD, and the program's PRD-to-PRD edges form no cycle.

## Drawing it by hand

Match the generated page so the output looks the same whichever path produced it.

**Program view**

- One inline SVG with a column per wave, a small "WAVE n" heading over each column, and PRDs stacked within a wave. Order each wave so that connected PRDs sit at similar heights and cards never overlap.
- A PRD card shows its ID, a status label, its title wrapped to two lines, its counts (shall, should, open questions), and its area as an uppercase text label plus a colored stripe down the left edge. The stripe color is never the only signal.
- One curve per `depends` edge, from the right edge of the prerequisite to the left edge of the dependent, with an arrowhead at the dependent. Solid when `via` is not empty and dotted when it is. Thicker for more links. Draw edges first, then cards on top.
- A `<title>` on each card and edge gives the full text on hover.

**PRD view**

- One inline SVG in four columns, left to right: the PRD, its parts, its requirements, its open questions. Requirements are stacked in PRD order, grouped by part, with a larger gap between parts. A part sits at the vertical centre of its requirements. Questions sit near the average height of what they affect.
- Each node is a rounded card with an ID line, a priority label (`SHALL`, `SHOULD`) or `OPEN`, and the text wrapped to two lines with an ellipsis. Shall requirements: solid blue border on a pale blue fill. Should requirements: dashed teal border on pale teal. Questions: amber. Parts and the PRD: neutral grey. A requirement with links to other PRDs carries a small "in other PRDs" count.
- `contains` edges: thin grey curves. `depends` edges: curves with an arrowhead, from the prerequisite to the requirement that needs it, looping out on the right of the requirement column. `affects` edges: dashed amber curves from the question. Draw a question about a whole part to each requirement in that part, not to the part card.

**Both**

- Colors as CSS variables with a `prefers-color-scheme: dark` override. No external fonts, scripts or images.
- Keep any interaction to what the script does: click a node to highlight what it needs and what it unblocks and show its full text, a way to open a PRD from the program view, and Escape to clear.
