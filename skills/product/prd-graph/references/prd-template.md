# PRD template

Copy this, replace the placeholders, delete the guidance lines. The script reads headings and bullets, so keep the `##` section names and the `### <part>` headings exactly as shown.

````markdown
# <Product or feature name>

## Problem statement

<Who is affected. What goes wrong for them, as something you could observe. What it costs them. No solution language.>

## Summary

<What we are building, in three to six sentences. What is out of scope.>

## Requirements

### <Functional part, named for what the product does>

- **FR-1.1** The <subject> shall <one testable behavior>.
- **FR-1.2** The <subject> should <one testable behavior>. Depends on: FR-1.1

### <Next functional part>

- **FR-2.1** The <subject> shall <one testable behavior>. Depends on: FR-1.1, Q1

## Open questions

- **Q1** <A decision or a fact someone must supply, as a question?> Affects: FR-2.1
- **Q2** <A question about a whole part?> Affects: P2
````

## Format the script accepts

| Thing | Written as | Notes |
|---|---|---|
| Title | the first `# ` line | |
| Sections | `## Problem statement`, `## Summary`, `## Requirements`, `## Open questions` | Names are matched loosely and case does not matter. Other `##` sections are ignored with a warning. |
| Functional part | `### Name` under Requirements | Numbered `P1`, `P2` in order. Write `### P3: Name` to choose the number. |
| Requirement | a bullet starting `**FR-1.1**` | Any ID shaped like `FR-1.1`, `NFR-2` or `R3` works. Without an ID it is numbered for you, with a warning. |
| Question | a bullet starting `**Q1**` | |
| Dependency | `Depends on: FR-1.1, Q2` | At the end of the line, or alone on an indented sub-bullet. Targets must be requirements or questions. |
| Affects | `Affects: FR-2.1, P3` | On questions only. Targets are requirements or parts. |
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
