# The spec

One JSON file. Only `nodes` is required.

```json
{
  "title": "Checkout",
  "question": "Where does card data go?",
  "note": "One or two sentences for the drawer.",
  "onEdge": ["Protocol", "Port"],
  "kinds": {"service": {"label": "Our service", "color": "teal"}},
  "flows": {"data": {"label": "Card data", "color": "red", "line": "solid"}},
  "groups": [{"id": "vpc", "label": "Private network", "icon": "network", "kind": "zone"}],
  "nodes": [
    {"id": "api", "label": "Checkout API", "sub": "Go service", "icon": "api", "kind": "service", "in": "vpc", "at": [0, 0],
     "tags": ["PCI"], "meta": {"Owner": "Payments"}, "note": "Shown when clicked."},
    {"id": "db", "label": "Orders", "icon": "database", "kind": "service", "in": "vpc", "at": [1, 0]}
  ],
  "edges": [
    {"from": "api", "to": "db", "flow": "data", "label": "Save order",
     "meta": {"Protocol": "PostgreSQL", "Port": "5432", "Encryption": "? Is TLS required on this connection?"}}
  ],
  "sources": [{"label": "Runbook", "url": "https://example.com/runbook"}]
}
```

**Top level**

| Field | Meaning |
|---|---|
| `title`, `question`, `note` | The wordmark, and what the whole-diagram drawer opens with |
| `onEdge` | The `meta` keys printed under each line's label, in order. Two at most |
| `profile` | `boundary` or `auth` turns on that kind of diagram's checks |
| `sample` | `true` when the system is made up; the page says so |
| `icons` | Your own icons: `{"acme": "icons/acme.svg"}`, relative to the spec. They are embedded in the page |
| `glossary` | Plain meanings for terms: `{"RelayState": "a note of where to return afterwards"}`. Adds to, or replaces, the ones in `assets/glossary.json` |
| `sources` | Links that back the facts |

**kinds and flows** are names you choose. `color` is one of blue, orange, green, purple, pink, teal, gold, gray, red, ink. `line` is solid, dashed or dotted. Never rely on color alone: flows that matter should differ in `line`, `label` or step as well.

**groups** hold cards or other groups (`in`). `kind` is `boundary` (solid red), `zone` (dashed) or `outer` (plain). A group is drawn around its cards, so its cards must sit together on the grid with no outsider between them. `meta`, `note` and `role` (`idp`, `sp`) are optional.

**nodes**

| Field | Meaning |
|---|---|
| `at` | `[column, row]`, counted from 0. One card to a cell |
| `span` | `[columns, rows]` the card covers, `[1, 1]` by default |
| `label`, `sub` | Two short lines at most each; longer text is cut with … on the card |
| `tags` | One or two short facts worth seeing without a click. Tags that don't fit are left off |
| `meta` | Any keys. The first three show on hover, all of them in the drawer |
| `status` | `active`, `planned`, `later` or `done`: the same corner dot as on the PRD graph |

**edges** take `from`, `to`, `label`, `flow`, `meta`, `note`, `step` (a number, drawn as a badge; steps also turn on the sequence layout and the step bar) and `both` (arrows at each end). Meta keys become columns in the table of every line, so spell them the same way every time.

**How `meta` values look.** The page reads the value and picks a notation, with a symbol beside it so it never depends on color:

| Write | Symbol | Shown as |
|---|---|---|
| `"443"` | `#` | a number |
| `"/saml/acs"`, or an address in backticks | `/` | an address or file |
| `` "`cargo build`" `` (the whole value in backticks) | `$` | a command |
| `["Signature", "Issuer"]`, or a few short words with commas | `[ ]` | a list of chips |
| `"HTTPS"`, or any other term in the glossary | `< >` | a technical name |
| `"Certified, Class C"` / `"Not certified"` | `✓` / `✕` | yes / no |
| `"None. ..."` | `–` | nothing |
| `"? Who owns this?"` | `?` | not known yet |
| anything else | `“` | plain words; backticks inside mark code |

Glossary terms found in a value get their meaning underneath: two at most for each value, and once in each block. Keep a meaning under ten words, say what the thing does for someone, and use no other jargon.

**Unknowns.** Any `meta` value that starts with `?` is an open question. Write it as a full question, because it is listed on its own: `"? Who rotates this key?"`

**The files.** The page is one file. Its only outside request is for IBM Plex from Google Fonts, and it falls back to the system font without it. The SVG is a light, still copy of the map for documents, with names in their normal case.
