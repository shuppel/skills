---
name: prd-graph
description: Write a PRD in a fixed shape (problem statement, summary, functional requirements as shall and should statements, open questions) and render it as an interactive requirements graph in one self-contained HTML file. Use when the user asks for a PRD, product requirements, a requirements doc, to turn notes or an idea into requirements, or to see how requirements and open questions connect.
---

# PRD graph

Write a product requirements document in a fixed shape, then render it as a requirements graph: one self-contained HTML file that opens anywhere, with no server and no network.

The PRD is the source of truth. The graph is generated from it by `scripts/prd_graph.py`, so the two cannot drift apart. Never edit the generated HTML; edit the PRD and re-render.

`SKILL_DIR` below means the directory containing this file.

## 1. Intake

Before drafting, be able to say in one sentence: who has the problem, what goes wrong for them (an observable symptom), and what is being built. If the request does not give those, ask once, in one message, for only what is missing.

Everything else you do not know goes into **Open questions**. Never invent facts, numbers or constraints to fill a gap. If the user supplies existing notes or a doc, restructure them rather than rewriting, and keep their numbers and wording.

## 2. Write the PRD

Save it as markdown: `prd.md` in the working directory unless the user names a path. Use exactly this shape (a blank template is in `references/prd-template.md`, a complete example in `assets/example-prd.md`):

```markdown
# <Product or feature name>

## Problem statement
## Summary
## Requirements
### <Functional part>
- **FR-1.1** The <subject> shall <one behavior>. Depends on: FR-1.0
- **FR-1.2** The <subject> should <one behavior>.
## Open questions
- **Q1** <A question someone must answer?> Affects: FR-1.2
```

Rules:

- **Problem statement**: who is affected, what goes wrong, what it costs them. Describe the symptom, not the solution. Two to five sentences.
- **Summary**: what you are building, in three to six sentences, including what is out of scope.
- **Functional parts**: group by what the product does for the user, not by team or component. Usually three to eight.
- **Requirements**: one behavior and one verb each, using exactly one of **shall** (must ship) or **should** (wanted, can slip). Make each testable: a number, a threshold or an observable condition. If you cannot say how it would be checked, write an open question instead.
- **No implementation** (technologies, vendors, libraries) unless it is a real constraint, and then say why.
- **IDs**: `FR-<part>.<n>`, written in bold at the start of the line. Do not renumber after the PRD has been shared; delete retired requirements and leave the gap.
- **Dependencies**: end the line with `Depends on: FR-1.1, FR-2.3`, only when one requirement cannot work or be tested without the other. `Depends on: Q2` means the answer to Q2 decides this requirement.
- **Open questions**: each is a decision someone must make or a fact someone must find, written as a question, ending with `Affects:` and the requirement or part IDs (`P2` for a whole part) it could change. A PRD with no open questions is hiding them, so list the real unknowns.

The relation clause (`Depends on:` or `Affects:`) goes at the end of the line, or alone on an indented sub-bullet.

## 3. Render the graph

```bash
python3 SKILL_DIR/scripts/prd_graph.py prd.md                          # writes prd.graph.html beside the PRD
python3 SKILL_DIR/scripts/prd_graph.py prd.md --check                  # validate only
python3 SKILL_DIR/scripts/prd_graph.py prd.md -o out.html --json graph.json
```

Python 3.8 or later, standard library only. The script exits 2 and writes nothing when the PRD has an error: a duplicate ID, a reference to an ID that does not exist, or a dependency cycle. Fix the PRD and run it again. Warnings do not block the render, but act on the ones that point at real gaps: a requirement with neither shall nor should, one that mixes both, an empty part, a question that says nothing about what it affects.

The page shows four columns: the PRD, its functional parts, the requirements, and the open questions. Shall requirements are solid blue, should requirements are dashed teal, open questions are amber, and each carries a text label so color is never the only signal. Solid arrows between requirements mean "depends on"; dashed lines from a question mean "affects". Clicking a node highlights what it needs, what needs it, and the questions that could change it, and shows its full text in the side panel. Checkboxes hide shall, should, questions or dependency arrows. Escape clears the selection. It follows the viewer's light or dark setting.

## 4. Report back

Give the paths to the PRD and the HTML, then one line of counts (requirements, shall and should, parts, open questions). Name the two or three open questions that affect the most requirements, since those block the most work. Mention any warnings you chose to leave. Do not paste the PRD back into the chat. If the environment can preview or publish HTML, do that; otherwise hand over the file path.

## 5. If Python is not available

Write the HTML directly. Read `references/graph-format.md`, build the same nodes and edges from the PRD, and write one self-contained file: inline SVG in four columns, no external scripts, fonts or images. Do the checks by eye, since no script will: duplicate IDs, references to IDs that do not exist, dependency cycles.

## 6. Changing a PRD later

Edit the markdown, then re-render. When an open question is answered, delete it, update the requirements it affected, remove any `Depends on: Qn` that pointed at it, and re-render.
