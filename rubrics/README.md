# Rubrics

A rubric says what good looks like for one kind of work, on six tiers from F to S, so that a person or a model can say where a piece of work stands, what holds it back, and what to change next. Rubrics are not skills. They are reference material that two skills work with: [apply-rubric](../skills/productivity/apply-rubric/SKILL.md) grades work against a rubric, then revises and re-grades until the work reaches a target tier, and [create-rubric](../skills/productivity/create-rubric/SKILL.md) writes new rubrics.

## The tiers

| Tier | Name | What it means |
|---|---|---|
| **S** | Standout | Beyond flawless. Nothing to add or remove, and a quality others would copy. Rare. |
| **A** | Excellent | What a skilled expert would deliver. Only polish is left. |
| **B** | Good | Solid and reliable. Weaknesses are minor and nameable. |
| **C** | Competent | Does the job, but the person would work around real weaknesses. Where a first draft usually lands. |
| **D** | Deficient | Attempts the job but misses in ways that matter. |
| **F** | Fails | Does not do the job, does the wrong job, or does harm. |

The tiers are qualitative on purpose. A descriptor is an anchor to judge the work against, not a checklist to tick, so a rubric stays useful across tasks of very different size. The pressure to improve comes from the structure: every criterion says what the next tier up looks like, and the overall tier is held down by the weakest core criterion, so the cheapest way up is to fix the thing that is actually worst.

## Starter rubrics

- **[general](./general.md)**: Any work product no other rubric covers, and the fallback when none fits. Fitness for purpose, correctness, clarity, craft, judgment.
- **[code](./code.md)**: Code, from a diff to a module. Correctness, verification, design, readability, robustness, fit with the codebase.
- **[writing](./writing.md)**: Prose, such as essays, emails, READMEs and reports. Audience fit, substance, structure, sentence craft, economy.
- **[design](./design.md)**: Interfaces, pages, slides and graphics. Task fit, hierarchy and cognitive load, usability, accessibility, visual craft, character.
- **[dejunk-ui](./dejunk-ui.md)**: Interfaces, judged by what should not be on them. Filler copy, duplicated numbers, loose buttons that belong in a filter, dropdown or ellipsis menu, and cognitive load.
- **[prd](./prd.md)**: Product requirements documents. Problem clarity, requirement quality, coverage, honesty about unknowns, traceability.

## Using one

Ask for it by name, or let the skill choose:

- "Grade this README against the writing rubric."
- "Take this PRD to an A."
- "Review my change with the code rubric, but don't edit it."

Grading is read-only. Climbing edits the work, one round at a time, and stops at the target, on a plateau, or when the round budget is spent.

## How a rubric is built

Each file has:

- **Gates**: a few hard caps, for faults that make the work unusable however good the rest is.
- **Criteria**: four to six, each with an `Evidence` line (how to check it) and one descriptor for every tier, S to F. One to three are marked `(core)`.
- **Climbing**: the moves that usually raise the work from C to B, B to A and A to S.

The overall tier is the median criterion tier. It cannot exceed the weakest core criterion by more than one tier, or any failed gate's cap.

## Writing a new rubric

Use the [create-rubric](../skills/productivity/create-rubric/SKILL.md) skill: "Write a rubric for research briefs." It asks only for what is missing (the kind of work, who it is for, what the best version looks like), then picks four to six criteria, writes a descriptor for every tier, tests that the tiers can be told apart on sample work, saves the file here, and registers it.

To write one by hand, copy [`rubric-template.md`](../skills/productivity/create-rubric/assets/rubric-template.md) to `rubrics/<name>.md`. The skill's [guide to descriptors](../skills/productivity/create-rubric/references/descriptors.md) shows weak and strong examples. Then add the rubric to the list above and to the top-level [README](../README.md), and run:

```bash
python3 scripts/check-skills.py
```
