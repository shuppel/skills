---
name: apply-rubric
description: Grade work against an F to S tier rubric and keep revising it until it reaches a target tier. Use when the user asks to grade, score, rate or tier something, to review work against a rubric or quality bar, to "make this an A" or "S tier", or to keep improving or push work further, whether it is code, writing, design, a PRD or anything else. Uses the rubrics in the repo's rubrics folder and writes a new rubric when none fits.
---

# Apply a rubric

A rubric turns "is this good?" into a tier (F is worst, S is best), a reason for every criterion, and the next change that would raise it. This skill grades honestly, then loops: fix the weakest thing, re-grade everything, repeat until the target tier or a real limit.

The aim is better work, not a better score. A tier is only worth reporting if it survives a skeptical reader.

`SKILL_DIR` below means the directory containing this file.

## The tiers

| Tier | Name | What it means |
|---|---|---|
| **S** | Standout | Beyond flawless. Nothing to add or remove, and it has a quality others would copy: an insight, an economy, a craft. Rare. |
| **A** | Excellent | What a skilled expert would deliver. A deliberate hunt for faults finds little. Only polish is left. |
| **B** | Good | Solid and reliable. Weaknesses are minor, and you can name them. |
| **C** | Competent | Does the job, but the person would have to work around real weaknesses. Where a first draft usually lands. |
| **D** | Deficient | Attempts the job but misses in ways that matter. Substantial rework needed. |
| **F** | Fails | Does not do the job, does the wrong job, or does harm. |

Calibration: a first draft is usually C or B. If your first grade is A or S, you have probably graded softly, or the task was trivial. Look again before you believe it.

A tier descriptor is an anchor, not a checklist. Take the best-fitting tier, and when the work sits between two, take the lower one. You may add `+` or `-` when it is clearly in the upper or lower part of a tier. Modifiers show progress and break ties when choosing what to fix, but they do not change the overall tier.

## 1. Pick the rubric, mode and target

**Rubric.** Use the one the user names. Otherwise look for one whose `description` fits the work, in this order:

1. `rubrics/` in the working directory (the user's own rubrics win).
2. `SKILL_DIR/../../../rubrics`, this repo's starter set. Resolve symlinks first (`readlink -f`). It is there when this skill is installed as a plugin or linked from the repo, and absent when only this one folder was copied.

The starter set is `general`, `code`, `writing`, `design` and `prd`. When the work spans two, grade against each and report the lower tier as the overall one. When none fits, use `general`; when there is no rubric folder at all, write one (section 5).

**Adapt, don't rewrite.** You may drop a criterion that does not apply (say why), add up to two criteria taken from the user's brief (acceptance criteria, house style, a length limit), and re-mark which criteria are `core`. Say what you changed in one line. Never adapt in order to make grading easier.

**Mode.**

- **Grade**: assess and report, and do not change the work. Use when the work is the user's and they asked to grade, rate, score or review it.
- **Climb**: grade, then revise and re-grade until the target. Use when the work is yours, or the user asked to improve, fix, push or "make it an A".

If it is unclear, Grade, then offer to Climb.

**Target.** The user's, or A overall. Say plainly when work is so small that B is the honest target. Aim for S only when asked. After reaching A, say in one sentence what S would take, and stop unless the user wants it.

**Budget.** At most four revision rounds unless the user gives a different limit.

## 2. Grade

1. **Inspect the artifact, not your memory of making it.** Run it, open it, re-read it. Your memory holds your intent, and the intent is what is being judged.
2. **Check the gates.** A gate is a hard cap: a failed gate limits the overall tier whatever else is true.
3. **Grade each criterion.** Read its descriptors from S downward and stop at the highest tier whose descriptor is fully true of the work. Do not stop at one that is mostly true.
4. **Cite evidence for every criterion.** A file and line, a quote, a measurement, a command and its output, a screenshot. The criterion's `Evidence` line says what to look at. No citation means no tier above C.
5. **Skeptic pass on every A and S.** Argue as a reviewer who wants to bring it down, and write down the strongest objection. If you cannot answer it, drop a tier. Say what you looked for and did not find.
6. **Aggregate.** The overall tier is the median criterion tier (round down when it falls between two). It cannot exceed the weakest `core` criterion by more than one tier, and it cannot exceed any failed gate's cap.

If the user wants an independent grade, or has allowed a separate reviewer, have a grader who has not seen the work being made score it, and trust that score over yours.

### Scorecard

Use this shape, and keep each cell to a line:

```markdown
## <Artifact> against the <rubric> rubric (round N)

**Overall: B** (target A). Capped by Clarity, a core criterion at C.
Gates: all pass.

| Criterion | Tier | Evidence | To reach the next tier |
|---|---|---|---|
| Fitness for purpose (core) | B | <cited evidence> | <the specific change> |
| Clarity (core) | C | <cited evidence> | <the specific change> |

Trajectory: C → B
```

## 3. Climb

Repeat until a stop condition is met:

1. **Find the lever.** Take the weakest core criterion first. Among ties, take the one where the next tier is nearest and cheapest. Write the specific change ("Clarity C to B: split the three paragraphs in section 2 that hold two ideas each, and put the decision first"), never "improve clarity". The rubric's Climbing section lists moves that usually work.
2. **Change the work.** Not the rubric, the target or the evidence.
3. **Re-grade every criterion**, not just the one you worked on, and fix any regression before moving on.
4. **Log the round** in one line: the round number, the overall tier, and which criteria moved.

**Stop** when the overall tier meets the target and no gate fails; or after two rounds in a row in which no criterion moved up (including `+` and `-`); or when the round budget is spent; or when the next tier needs something you cannot supply, such as a fact, access or a decision. In that last case, ask once, saying exactly what you need and which criterion it unlocks.

Keep the best version. If a round lowers the overall tier, revert it.

### Guard rails

- **Improve the work for the person who asked for it, not for the grader.** Padding, hedging, boilerplate, extra features and ornament added to satisfy a descriptor are regressions. Most rubrics reward economy, and S usually comes from removing.
- **Do not lower the target, reinterpret a descriptor or drop a criterion mid-climb.** If the target is out of reach, say so in the report.
- **Do not report a tier you have not re-checked since your last edit.**
- **Keep what the work is.** Do not change the author's voice, intent, scope or stated requirements to climb. On work that is not yours, change what the user asked you to change.
- **Last check:** set the rubric aside and ask whether the person who asked would prefer the final version to the first. If not, revert whatever the rubric talked you into.

## 4. Report

Lead with the result: "Took the README from C to A in three rounds" or "B overall, held back by clarity". Then the final scorecard, the trajectory with one line per round, and where the work is (a path or link). Say what is still below target and what it would take. Do not paste the history of every round.

## 5. Writing a rubric

When none fits and the domain is clear, write one without asking. Copy `assets/rubric-template.md` and follow these rules:

- Four to six criteria. Mark one to three as `(core)`: the ones where failure makes the work pointless. Zero to three gates, and only for things that make work unusable however good the rest is.
- Every criterion has all six descriptors, S to F. Each must differ from its neighbours by something you could point at in the work, not only by an adjective. Describe observable qualities, and use "for example" cues rather than hard numbers unless the domain has real thresholds.
- F means it fails the purpose. S means more than "no faults": name the quality that makes it stand out.
- Give each criterion an `Evidence` line saying how to check it, and finish with a short Climbing section.

If the rubric is only for this task, put it inline in the first scorecard. If it should be kept, save it as `rubrics/<name>.md` in the repo, then link it from `rubrics/README.md` and the top-level `README.md` and run `python3 scripts/check-skills.py`.
