---
name: create-rubric
description: Write a new F to S tier rubric for any kind of work. Picks the criteria, writes a descriptor for every tier, tests that the tiers can be told apart, and saves the rubric in rubrics/. Use when the user asks to create, write, draft or add a rubric, quality bar, scoring guide or grading criteria, for code, writing, design, a PRD or any other domain, or when apply-rubric finds no rubric that fits.
---

# Create a rubric

A rubric says what good looks like for one kind of work, on six tiers: S, A, B, C, D, F. This skill writes one that can be used, meaning a grader can place real work on it, can say why, and can tell what to change to reach the next tier. The [apply-rubric](../apply-rubric/SKILL.md) skill grades work against it and climbs.

A rubric is only worth saving if its tiers can be told apart by looking at the work. "Good", "great" and "excellent" in neighbouring descriptors fail that test, however fluent they read.

`SKILL_DIR` below means the directory containing this file.

## 1. Intake

Be able to say, in one sentence each: what kind of work this grades, who it is for (the person who reads, runs or uses it), and what the best version of it looks like to someone who knows the field. If the request does not give those, ask once, in one message, for only what is missing. If the user can point to an example of work they consider excellent and one they consider weak, ask for both. Real examples beat anything you would invent.

If the user hands you existing standards, such as a style guide, review checklist, past feedback or an acceptance template, restructure them into the rubric format and keep their wording and priorities. Do not substitute your own idea of quality for theirs.

Before writing anything new, look in `rubrics/` for overlap. When an existing rubric covers most of it, `apply-rubric` can already adapt that rubric by dropping a criterion or adding up to two from the brief, and that is enough. Write a new one when the domain has criteria of its own, or when it will be used again.

## 2. Choose the criteria

Aim for four to six. Fewer cannot tell two weak pieces apart. More makes a grader tick boxes instead of judging.

- **Name what a reader or user would complain about.** Start from how this kind of work fails in practice, and from what the best people in the field are known for. Each criterion is one dimension of quality, such as "Correctness", "Hierarchy", "Problem clarity".
- **Keep them independent.** If two criteria would almost always get the same tier, merge them. If one criterion hides two failures ("Clarity and accuracy"), split it.
- **Mark one to three as `(core)`.** Core criteria are the ones where failure makes the work pointless: a PRD with no clear problem, code that is wrong. The overall tier cannot rise more than one tier above the weakest core criterion, so choose carefully. Most criteria are not core.
- **Add gates sparingly, zero to three.** A gate is a hard cap for a fault that makes the work unusable however good the rest is, such as "does not run: cap at F". If the cap would not change the verdict you want, it is not a gate, it is a criterion.
- **Include a criterion that reaches S.** At least one criterion should capture what makes the best work in this field stand out, such as insight, economy or craft. Without it, nothing in the rubric tells a grader what S is.

## 3. Write the descriptors

Every criterion gets: one sentence saying what it asks, an `Evidence` line saying how to check it, and one descriptor for each tier, S to F, as a bullet starting `- **S**`. Follow the shape in `assets/rubric-template.md`; `references/descriptors.md` has worked examples of weak and strong descriptors.

The tiers mean the same in every rubric:

| Tier | In this criterion, the work... |
|---|---|
| **S** | has a quality others would copy, beyond having no faults. Name that quality. |
| **A** | is what a skilled expert would deliver. A deliberate hunt for faults finds little. |
| **B** | is solid, with minor weaknesses you can name. |
| **C** | does the job, with a real weakness the person would work around. Where a first draft lands. |
| **D** | attempts it but misses in a way that matters. |
| **F** | fails the purpose, or does harm. |

Rules:

- **Each descriptor differs from its neighbours by something observable.** Say what you would see in the work, "one case is unhandled" or "the reader stalls twice", not "better" or "more polished".
- **Be qualitative.** Use "for example" cues in place of hard numbers unless the field has real thresholds (a contrast ratio, a test that passes or fails). A rubric that says "at least 5 examples" gets padded, and one that says "examples chosen from the reader's own world" gets better work.
- **Write F and D as real failures,** not as the absence of the S quality. F fails the purpose or does harm. D is an honest attempt that misses.
- **S is not A with a bigger adjective.** If you cannot say what S has that A lacks, say that S needs a judgment call from an expert and describe what that judgment looks at. Do not invent a checklist for it.
- **Descriptors are anchors, not checklists.** Write each so that the best-fitting tier is clear for work that is only partly like it.
- **Evidence lines are actions.** "Run it with empty and malformed input", "read it aloud and mark where you stumble", "list the open questions and what each affects". Not "consider the quality of".

Finish with a short **Climbing** section: for C to B, B to A and A to S, the moves that usually raise the work. `apply-rubric` reads this when choosing what to change next, so write them as moves ("delete the first paragraph if it only warms up"), not as aspirations ("be more concise").

## 4. Test it

Before saving, check the rubric the way a grader will meet it.

1. **Ladder test.** For each criterion, read the six descriptors in order and ask what you would see in the work to move up one tier. If the answer is "it would be better" or "more of the same", rewrite the pair.
2. **Sample test.** Take three samples of the kind of work: real ones if you have them, otherwise short ones you write that are clearly weak, middling and strong. Grade each against every criterion. If a grade disagrees with your judgment of the sample, the rubric is wrong. Fix the descriptor, not your judgment. If all three land in the same tier, the rubric cannot discriminate.
3. **Pressure test the top.** Take your best sample and try to justify S on one criterion. If it takes no effort, the S descriptor is too easy.
4. **Gate test.** For each gate, ask whether you would cap a piece of work that is otherwise excellent. If not, make it a criterion.

Say in one line what you tested and what you changed.

## 5. Save and register

- **Name.** `rubrics/<name>.md`, kebab-case, named for the work it grades (`research-brief`, `api-design`), not "rubric-for-...". The `name:` in the frontmatter must match the file name. The `description:` says what it grades and when to use it, in a sentence or two.
- **Where.** In this repo, `rubrics/` at the top level. In another project, `rubrics/` in the working directory, unless the user names a place. If the rubric is only for one task, offer to keep it inline in the first scorecard and not save it.
- **Register it (in this repo).** Add it to the list in `rubrics/README.md` and to the Rubrics list in the top-level `README.md`, then run `python3 scripts/check-skills.py`. It fails on a missing tier, no `(core)` criterion, a name that does not match, or a missing link. Rubrics do not go in `plugin.json`.

## 6. Report back

Give the path, then a few lines: the criteria and which are core, the gates, and what the tests showed. Name the one or two descriptors you are least sure of, since those are the ones to check against real work. Offer to run `apply-rubric` on a piece of work with it, which is the best test there is. Do not paste the whole rubric into the chat.
