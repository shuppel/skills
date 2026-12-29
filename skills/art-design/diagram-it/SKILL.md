---
name: diagram-it
description: "Draw a system as cards with icons joined by labelled lines that carry metadata such as protocol, port, auth and data. Makes one page with an endless canvas, plus an SVG. Use for /diagram-it, or for an architecture, boundary, network, data flow, sign-in, pipeline or how-it-works diagram."
---

# Diagram it

Turn a system into a picture someone can check. Parts are cards with icons, lines say what moves between them, and every card, line and border opens into its details. The page is the same canvas as the person's PRD, dependency and spec graphs: warm paper by day and ink by night, dotted and endless, Shupp for titles, small lit toolbar, details in a drawer. Keep it that way; don't restyle it for one diagram.

You write a small JSON spec. The script places the cards on a grid, routes the lines around them, finds room for the labels, and reports what is missing. Edit the spec and render again; never edit the HTML.

`SKILL_DIR` below is the folder holding this file. It needs `scripts/` and `assets/`, including `assets/Shupp.otf`. If they are missing, only this file was installed: ask the person for the full `diagram-it.skill`. Python 3.8 or later, nothing else.

## 1. Find the question

A diagram answers one question: "What is assessed, and what crosses the line?" or "How does a signed-out person reach the app?" Write it down first, and leave out every part that does not help answer it. Two questions make two diagrams. Aim for 6 to 16 cards; past 20, split it. Keep the title to two to five words, because it is the wordmark on the page.

| The person wants | Read first | Start from |
|---|---|---|
| A compliance or trust boundary, FedRAMP, a data flow for a reviewer | `references/boundary.md` | `assets/examples/fedramp-boundary.json` |
| Sign-in, SSO, SAML, OIDC, tokens | `references/auth.md` | `assets/examples/cloudflare-saml.json` |
| Two ways of doing the same thing, or a pipeline | `references/format.md` | `assets/examples/rust-wasm-vs-js.json` |
| Anything else | `references/format.md` | the closest of the three |

**Get the facts from where they live**: the code, the config, the person's documents, the vendor's current docs. Look up anything that changes, such as product names, endpoints and rules. **Never invent a value.** If a port, a cipher or an owner is not known, write a question that starts with `?`. It hangs under the card as a small open dot and is listed on the page, which is more use than a plausible guess. If the whole system is made up, set `"sample": true`.

## 2. Write the spec

Every field is in `references/format.md`. The choices that decide whether it reads well:

- **Place cards by meaning.** `at` is `[column, row]`. Outsiders go left, what they reach goes in the middle, and stores and third parties go right. Keep the main path on one straight row.
- **Compare side by side.** For two ways of doing one thing, give each its own column and let time run down, so equal stages share a row. A strip of six or more columns turns tiny in a side pane.
- **Leave space.** An empty cell is a road for lines. Put cards that talk to each other side by side.
- **Stretch the busy card.** When a card has four or more lines, give it `"span": [1, 3]`. In a sign-in flow, stretch the browser and both parties, and the lines stack in step order.
- **Label a line with a verb** in one to three words: "Read, write", "Ask for sign-in". Protocol and port go in `meta`, and `onEdge` picks the keys shown on the line.
- **Point the arrow** from whoever opens the connection. Use `"both": true` only for a question and its answer drawn as one line.
- **Color says who or what kind**, with four or five kinds at most. Red is for the boundary and for what would hurt if it leaked.
- **Write values so their kind shows.** The page gives numbers, paths, commands, lists, yes or no, and unknowns each their own look, and adds a plain-words line under technical terms. Give several things as a JSON list and put code in backticks. If a term a newcomer won't know has no plain meaning yet, add it to the spec's `glossary`.
- **Icons are generic.** Find one with `--icons WORD`. For a vendor's own icon, use a file the person supplies (see `icons` in the format); don't draw a logo from memory.

## 3. Render and look

```bash
python3 SKILL_DIR/scripts/diagram_it.py spec.json --check                  # find problems, write nothing
python3 SKILL_DIR/scripts/diagram_it.py spec.json -o out.html --svg out.svg
python3 SKILL_DIR/scripts/diagram_it.py --icons data                       # icon names containing "data"
```

An **error** means it can't be drawn: an unknown id, two cards in one cell, a card sitting inside a group it doesn't belong to. A **warning** still draws. Fix each one, or say why it stays:

| Warning | What to do |
|---|---|
| `lines cross` | Swap two rows, or move one card a column over. One crossing can stay; three means the placement is wrong |
| `no clear place for the label` | Shorten the label, add an empty row or column, or stretch the card |
| `does not say: Port` | Find it, or write a `?` question |

**Then look at the picture** at full width and at 700 px, in `map` and in the second layout. Can you answer the question in ten seconds without clicking? Could someone who doesn't code follow the drawer? Is the main path the most obvious thing? If not, move cards before you touch anything else. Check each line against its source, both ends and the direction.

## 4. Hand it over

Give the page first, or publish it if the environment can. The SVG is for documents and slides, and carries its own title and legend. Then say in two or three lines what the diagram shows, which questions are open, and any warning you left. Don't describe the picture back to the person.

What the page can do, so you can answer questions about it:

- **Canvas**: drag to pan, scroll or pinch to move and zoom, `fit` to see it all. Hover a card or line for the short version, click for the sidebar. It takes at most a third of the screen, or the lower half on a small one. The canvas holds still unless the sidebar would cover what was picked or its connections; then it moves just enough, and goes back on close. A border's drawer lists what crosses it. The count beside the title opens the whole diagram: its question, open questions, every line, and sources. `table` widens it to show every line's details side by side.
- **style** menu: `layout` is `map` (your placement) plus `flow` (left to right by distance from the start) or, when lines have steps, `sequence`. `colour` is by kind or by order, dark first. `words on lines` is all, names or none. `show` hides kinds and flows. `find` dims what doesn't match. Choices are remembered in that browser.
- **Steps**: the bar at the bottom, or the left and right arrow keys, walks a numbered flow.
- **copy** copies the spec.

## 5. Changing it

Edit the spec and render again. When a `?` is answered, replace the value. Keep the spec next to the thing it describes, so whoever changes the system can change the picture.
