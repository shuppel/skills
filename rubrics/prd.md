---
name: prd
description: Grade a product requirements document (PRD) on problem clarity, requirement quality, coverage and scope, honesty about unknowns, and traceability. Use when reviewing or improving a PRD, spec or requirements doc.
---

# PRD rubric

Grades a requirements document as the thing a team builds, tests and decides from. It fits the shape the [prd-graph](../skills/product/prd-graph/SKILL.md) skill writes (problem statement, summary, shall and should requirements, open questions), and works for any PRD or spec. The prose quality of the document is the writing rubric's job, not this one's.

## Gates

- **No stated problem, or the problem is just the solution restated**: cap at D.
- **Invented facts, numbers or constraints presented as known**: cap at C.

## Criteria

### 1. Problem clarity (core)

Does the document say who is affected, what goes wrong and what it costs, without prescribing the fix?

Evidence: find the problem statement and check that it names a person, an observable symptom and a cost. Check that it would still be true if the planned solution were different.

- **S** The problem is so well drawn that the solution space narrows by itself. It names the person, the observable symptom and the cost with evidence, and separates what is known from what is believed.
- **A** Names the affected person, an observable symptom and the cost, in solution-free language. A skeptic would accept that it is worth solving.
- **B** Clear who and what, with a thin or unevidenced cost. A little solution language leaks in.
- **C** States a need but not a symptom ("users want X"), or buries the problem in background.
- **D** The problem is the solution restated ("we need a dashboard"), or so broad it excludes nothing.
- **F** No problem stated.

### 2. Requirement quality (core)

Is each requirement one testable behavior, honestly ranked, and free of premature implementation?

Evidence: pick five requirements at random and for each ask how a tester would check it, whether it holds one behavior, and whether shall and should reflect a real priority. Scan for technologies and vendors that are not real constraints.

- **S** Requirements read as acceptance tests. Each is atomic, checkable by number, threshold or observable condition, and ranked so a team could cut every should and still ship something coherent.
- **A** Each requirement is one behavior, testable, and uses shall and should honestly. Implementation appears only as a stated constraint.
- **B** Mostly atomic and testable. A few bundle two behaviors, or lack a threshold a tester would need.
- **C** Many requirements are vague ("fast", "easy", "intuitive") or bundle several behaviors. Shall and should are used loosely.
- **D** Mostly wishes and design decisions, not checkable requirements.
- **F** No requirements, or they contradict each other.

### 3. Coverage and scope

Does it cover what the user needs to succeed, and say what it leaves out?

Evidence: walk the user's journey from trigger to done and mark every step with no requirement. Look for failure, empty and permission cases. Check for an out-of-scope statement and a way to tell if it worked.

- **S** Covers the whole journey including failure paths, makes the boundary explicit with reasons, and defines how success will be measured. Reading it, a team could estimate, sequence and cut with confidence.
- **A** Covers the main journey and the important failure and edge cases. Out of scope is stated, and there is a measurable definition of success.
- **B** Covers the main journey. A failure or edge case is missing, or the scope boundary is implied rather than stated.
- **C** Covers the happy path. Failure cases, scope limits and success measures are absent or thin.
- **D** Large gaps in the journey, or scope so open that no team could size it.
- **F** Covers a fragment of the need, or none of it.

### 4. Honesty about unknowns

Does it name what is not known, and say what each unknown could change?

Evidence: list the open questions and check that each is a real decision or missing fact, with the requirements it affects. Look for confident statements about things the author cannot know.

- **S** The unknowns are the map of the risk. Each is a sharp question with an owner or a way to resolve it, tied to the requirements it could change, and the biggest ones are surfaced first.
- **A** Real open questions, each linked to what it affects. Assumptions are flagged as assumptions, and no number is invented.
- **B** Open questions exist and are mostly real. A few are vague or not tied to requirements.
- **C** Few or token open questions. Some assumptions are written as facts.
- **D** No open questions in a document that obviously has some, or numbers and constraints that appear from nowhere.
- **F** Fabricated certainty throughout.

### 5. Structure and traceability

Can a reader follow how the problem, requirements, dependencies and questions connect?

Evidence: render or sketch the dependency graph. Look for cycles, orphaned requirements that serve no part of the problem, duplicated IDs and requirements that need others to be testable but do not say so. If you used prd-graph, its errors and warnings are evidence here.

- **S** The structure shows the shape of the product at a glance. Parts are named for what the product does for the user, dependencies are explicit and acyclic, IDs are stable, and every requirement traces to the problem.
- **A** Clear parts, stable IDs and explicit dependencies without cycles. Each requirement can be traced to the problem it serves.
- **B** Clear structure. A dependency is implicit, or a requirement is hard to trace to the problem.
- **C** Organized by team or component, not by user value. Dependencies are mostly implicit and IDs are inconsistent.
- **D** Hard to navigate: duplicated or missing IDs, cycles, or requirements scattered by when they were thought of.
- **F** No usable structure.

## Climbing

- **C to B:** rewrite the problem as who, symptom and cost, with no solution word in it. Replace every "fast", "easy" and "intuitive" with a number or an observable condition. Split any requirement with "and" in it.
- **B to A:** walk the user journey and add the missing failure and empty cases. Add an out-of-scope paragraph. Turn every confident guess into an assumption or an open question, and link each question to what it affects. Remove implementation that is not a real constraint.
- **A to S:** read it as the team that has to cut it in half, and make that cut obvious in the shall and should ranking. Put the biggest-risk question first. Ask what one requirement, if wrong, would make the rest pointless, and test that one hardest.
