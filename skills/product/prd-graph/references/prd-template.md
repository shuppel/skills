# PRD and program templates

Copy these, replace the placeholders, delete the guidance. The script reads headings and bullets, so keep the `##` section names and the `### <part>` headings exactly as shown.

## One PRD (`prds/<prd-id>.md`)

````markdown
# <Feature name>

Area: <group, for example Platform>
Status: <idea | draft | in review | approved | building | shipped>
Depends on: <prd-id>, <prd-id>

## Problem statement

<Who is affected. What goes wrong for them, as something you could observe. What it costs them. No solution language.>

## Summary

<What this feature is, in three to six sentences. What is out of scope.>

## Requirements

### <Functional part, named for what the feature does>

- **FR-1.1** The <subject> shall <one testable behavior>.
- **FR-1.2** The <subject> should <one testable behavior>. Depends on: FR-1.1

### <Next functional part>

- **FR-2.1** The <subject> shall <one testable behavior>. Depends on: FR-1.1, other-prd/FR-1.3

## Open questions

- **Q1** <A decision or a fact someone must supply, as a question?> Affects: FR-2.1
- **Q2** <A question about a whole part?> Affects: P2
````

## The program (`prds/program.md`)

````markdown
# <Program name>

## Problem statement

<The problem the whole program solves.>

## Summary

<What the program delivers, which PRDs it contains in broad terms, and what is out of scope.>

## Open questions

- **Q1** <A question that cuts across PRDs?> Affects: prd-a, prd-b
````

## A skeleton PRD, for shaping a big program

Write these first, render the graph, and fill in requirements afterwards.

````markdown
# <Feature name>

Area: <group>
Status: idea
Depends on: <prd-id>

## Problem statement

<Two or three sentences.>

## Summary

<Two or three sentences, including what is out of scope.>
````

## Format the script accepts

| Thing | Written as | Notes |
|---|---|---|
| PRD ID | the file name without `.md`, lowercase | Unique across all folders. `program` is reserved at the top level. |
| Title | the first `# ` line | |
| Area | `Area: Name` under the title | Defaults to the PRD's first subfolder, then `General`. |
| Status | `Status: draft` under the title | Free text, shown on the card. Defaults to `draft`. |
| PRD dependency | `Depends on: prd-a, prd-b` under the title | Must name PRDs. |
| Sections | `## Problem statement`, `## Summary`, `## Requirements`, `## Open questions` | Names are matched loosely and case does not matter. Other `##` sections are ignored with a warning. |
| Functional part | `### Name` under Requirements | Numbered `P1`, `P2` in order. Write `### P3: Name` to choose the number. |
| Requirement | a bullet starting `**FR-1.1**` | Any ID shaped like `FR-1.1`, `NFR-2` or `R3` works. Without an ID it is numbered for you, with a warning. |
| Question | a bullet starting `**Q1**` | |
| Dependency on a requirement | `Depends on: FR-1.1` | In the same PRD. |
| Dependency on a question | `Depends on: Q2` | The answer decides this requirement. |
| Dependency on another PRD's requirement | `Depends on: other-prd/FR-2.3` | Creates the link between the two PRDs. |
| Dependency on another PRD as a whole | `Depends on: other-prd` | On a requirement, not under the title. |
| Several targets | `Depends on: FR-1.1, other-prd/FR-2.3` | Separate with commas, semicolons or "and". |
| Affects | `Affects: FR-2.1, P3` | On questions only. In `program.md`, name PRDs: `Affects: prd-a, prd-b/FR-1.1`. |
| Where a relation goes | at the end of the line, or alone on an indented sub-bullet | |
| Continuation | an indented line or sub-bullet | Joins the bullet above it. |
| Bold and code | `**bold**`, `` `code` `` | The only inline markup rendered. |

## Shall and should

- **shall**: must ship. If it is not true at launch, the release is wrong.
- **should**: wanted. It can slip without blocking the release.

Use one per requirement. `shall not` and `should not` count. A requirement with neither word, or both, gets a warning.

## Writing a good requirement

| Weak | Better |
|---|---|
| The app shall be fast. | The app shall show search results within 800 ms for 95% of queries. |
| The user shall be able to manage notifications. | The user shall be able to turn each notification type on and off in settings. |
| The system shall handle errors and retry. | The system shall retry a failed upload up to three times before showing an error. |

If you cannot write the number or condition yet, that is an open question, not a vague requirement.
