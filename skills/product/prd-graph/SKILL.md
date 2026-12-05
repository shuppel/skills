---
name: prd-graph
description: Plan a program made of many PRDs, such as 32 features for an AI harness or a whole AI-native product. Write one PRD per feature (problem statement, summary, functional requirements as shall and should statements, open questions), then render all of them as one interactive graph of the dependencies between PRDs, with a drill-down into each PRD's requirements. Use when the user is planning or sequencing several features, asks for a PRD or product requirements, or wants to see build order and how PRDs depend on each other.
---

# PRD graph

Plan a whole program, such as 32 features of an AI harness or an entire AI-native CRM, as one PRD per feature. Then render every PRD as one self-contained HTML graph: each PRD is a node, the dependencies between PRDs are the edges, and each PRD opens into its own requirements.

The PRD files are the source of truth. The graph is generated from them by `scripts/prd_graph.py`, so the two cannot drift apart. Never edit the generated HTML; edit the PRDs and render again.

`SKILL_DIR` below means the directory containing this file.

## 1. Shape the program first

Do not write 32 full PRDs in one go. Settle the shape, look at it, then fill it in.

1. **Intake.** Be able to say in one sentence what the program is for, who it serves, and what is out of scope. If the request does not say, ask once, in one message, for only what is missing.
2. **List the PRDs.** For each: an ID, a one-line problem, an area (a group of four to eight areas works well), and which other PRDs must ship first. One PRD is one feature that can ship on its own and is readable in one sitting, usually five to thirty requirements. Split anything bigger, and merge anything that cannot ship alone.
3. **Write skeletons.** Create `program.md` and one file per PRD with only the title, `Area:`, `Status:`, `Depends on:`, problem statement and summary. No requirements yet; the script warns about that, which is fine at this stage.
4. **Render and look.** Show the graph. The user reacts to the shape: a missing prerequisite, a wave that looks wrong, a feature that should split or merge.
5. **Fill in the requirements**, wave by wave starting with wave 1, and render again as you go.

If the user only wants a single PRD, skip steps 2 to 4 and write one file; it still renders, as a one-node program that opens into its requirements.

Never invent facts, numbers or constraints to fill a gap. Put unknowns in **Open questions**. If the user supplies notes or an existing doc, restructure it rather than rewriting it, and keep their numbers and wording.

## 2. The files

```
prds/
  program.md              the program itself (optional, recommended)
  platform/               subfolders are optional; the first folder is the default area
    identity-and-access.md
    data-model.md
  agents/
    agent-runtime.md
```

A PRD's ID is its file name without `.md`, in lowercase (`identity-and-access`). IDs must be unique across folders. `program` is reserved for the program file at the top level. A complete example is in `assets/example-program/`, and a blank template is in `references/prd-template.md`.

Each PRD has exactly this shape:

```markdown
# <Feature name>

Area: <group>
Status: <idea, draft, in review, approved, building or shipped>
Depends on: <prd-id>, <prd-id>

## Problem statement
## Summary
## Requirements
### <Functional part>
- **FR-1.1** The <subject> shall <one behavior>. Depends on: other-prd/FR-2.3
- **FR-1.2** The <subject> should <one behavior>. Depends on: FR-1.1
## Open questions
- **Q1** <A question someone must answer?> Affects: FR-1.2
```

`Area`, `Status` and `Depends on` are optional lines directly under the title. `program.md` has a title, a problem statement and a summary for the whole program, and open questions that cut across PRDs, ending with `Affects: prd-a, prd-b`.

**Writing each PRD**

- **Problem statement**: who is affected, what goes wrong, what it costs them. Describe the symptom, not the solution. Two to five sentences.
- **Summary**: what the feature is, in three to six sentences, including what is out of scope.
- **Functional parts**: group by what the feature does for the user, not by team or component. Usually two to six.
- **Requirements**: one behavior and one verb each, using exactly one of **shall** (must ship) or **should** (wanted, can slip). Make each testable with a number, a threshold or an observable condition. If you cannot say how it would be checked, write an open question instead.
- **No implementation** (technologies, vendors, libraries) unless it is a real constraint, and then say why.
- **IDs**: `FR-<part>.<n>`, in bold at the start of the line. Do not renumber after a PRD has been shared; delete retired requirements and leave the gap.
- **Open questions**: each is a decision someone must make or a fact someone must find, written as a question, ending with `Affects:` and the requirement or part IDs (`P2` for a whole part) in the same PRD it could change. A PRD with no open questions is hiding them.

**Dependencies between PRDs**

- `Depends on: other-prd` under the title says the other PRD must ship first. It is coarse, and right while a PRD has no requirements yet.
- `Depends on: other-prd/FR-2.3` at the end of a requirement says this requirement needs that one. It is traceable, and the script derives the PRD-to-PRD dependency from it, so there is no need to repeat it under the title.
- `Depends on: other-prd` at the end of a requirement means it needs the other PRD as a whole.
- Inside one PRD, `Depends on: FR-1.1` links requirements, and `Depends on: Q2` means the answer to Q2 decides this requirement.
- Dependencies must not form a cycle. If two features need each other, pull the shared part out into its own PRD.

The relation clause goes at the end of the line, or alone on an indented sub-bullet.

## 3. Render the graph

```bash
python3 SKILL_DIR/scripts/prd_graph.py prds              # writes prds/program.graph.html
python3 SKILL_DIR/scripts/prd_graph.py prds --check      # validate only
python3 SKILL_DIR/scripts/prd_graph.py prds -o out.html --json graph.json
```

Python 3.8 or later, standard library only. The script exits 2 and writes nothing on an error: a duplicate PRD or requirement ID, a reference to a PRD or requirement that does not exist, or a dependency cycle (between PRDs, or between requirements). Fix the files and run it again. Warnings do not block the render, but act on the ones that point at real gaps: a requirement with neither shall nor should, an empty part, a PRD that links to no other PRD, a question that says nothing about what it affects.

The page opens on the program view:

- One card per PRD, laid out in waves from left to right. Wave 1 has no dependencies, and each later wave needs something from an earlier one, so left to right is build order. A card shows the PRD's title, status, counts of shall, should and open questions, and its area as a color stripe and a text label.
- Arrows run from the PRD that must come first to the PRD that needs it. A solid line has at least one requirement-level link behind it, and a dotted line is declared at PRD level only.
- Clicking a card highlights everything it needs and everything it unblocks. The side panel shows its problem statement and summary, and the exact requirement links on each dependency. With nothing selected, the panel shows the program's problem and summary, the build order, and the questions that cut across PRDs.
- **Open requirements** (or a double-click) drills into that PRD: its functional parts, shall requirements (solid) and should requirements (dashed), open questions, and dependencies. Requirements with links to other PRDs are marked, and the side panel links straight to the requirement in the other PRD. The breadcrumb or the browser's Back button returns to the program.
- Search, area filters and zoom buttons in the program view. Shall, should, question and dependency filters inside a PRD. Escape clears the selection. It follows the viewer's light or dark setting.

## 4. Report back

Give the folder and the HTML path, then one line of counts: PRDs, requirements, dependencies between PRDs, open questions. Say how many waves the program has, name any PRDs that link to nothing, and name the two or three open questions that affect the most PRDs or requirements. Mention any warnings you chose to leave. Do not paste the PRDs back into the chat. If the environment can preview or publish HTML, do that; otherwise hand over the file path.

## 5. If Python is not available

Write the HTML directly. Read `references/graph-format.md`, build the same nodes and edges from the PRDs, and write one self-contained file with inline SVG and no external scripts, fonts or images. Do the checks by eye, since no script will: duplicate IDs, references to things that do not exist, dependency cycles.

## 6. Changing things later

Edit the markdown, then render again. When an open question is answered, delete it, update what it affected, remove any `Depends on: Qn` that pointed at it, and render again. When a PRD ships, change its `Status:`.
