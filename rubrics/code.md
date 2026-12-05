---
name: code
description: Grade code, whether a change, file, module or script, on correctness, verification, design, readability, robustness and fit with the codebase. Use when reviewing or improving code against a quality bar.
---

# Code rubric

Grades code as something that will be run, read and changed by other people. Covers a diff, a file, a module or a standalone script. It does not grade the product decision behind the code, so use the prd rubric for that.

## Gates

- **Does not build, run or load**: cap at F.
- **Known security hole or data-loss path** (injection, leaked secret, authorization bypass, destructive default): cap at D.
- **Breaks existing behavior that was not meant to change**: cap at D.

## Criteria

### 1. Correctness (core)

Does it do what it is meant to, including on awkward inputs?

Evidence: run it. Feed it empty, huge, malformed, repeated and out-of-order input. Read the branches nobody exercised.

- **S** Correct in ways that are demonstrated, not assumed. Edge cases, ordering and failure inputs were considered, and the behavior at each is deliberate and stated.
- **A** Correct on every input found by a deliberate hunt for bad ones. Known limits are documented.
- **B** Correct on the main paths and the obvious edge cases. A rare edge may be unhandled, but nothing common breaks.
- **C** Works on the happy path. Edge cases or error paths misbehave in ways a user would hit.
- **D** Works only for a narrow case, or the logic is wrong in ways that produce bad results silently.
- **F** Does not do what it was written to do.

### 2. Verification (core)

Is there evidence that it works, and would that evidence catch a regression?

Evidence: run the tests. Break the code on purpose and see whether a test fails. Check that tests assert behavior, not just that code ran.

- **S** The checks pin down the behavior that matters, fail when it breaks, and read like a specification. A failure points to its cause.
- **A** Meaningful tests cover behavior and failure paths, and they were run and pass. The change was exercised for real, not only compiled.
- **B** Tests cover the main behavior and were run. Where tests are out of reach, a manual run was done and described.
- **C** Some tests or a quick manual try. Coverage is thin where it is most likely to break.
- **D** "Should work" with little or no run, or tests that do not test anything.
- **F** Never run, or the tests fail or assert nothing.

### 3. Design and simplicity

Is it the smallest structure that solves the problem, with seams in the right places?

Evidence: list the abstractions, layers and parameters and ask what each one buys. Imagine the most likely next change and count the places it touches.

- **S** The simplest design the problem allows, and it makes the next change easier: the right seams and no speculative layers. Deleting any part would lose behavior.
- **A** Simple and well bounded. Abstractions earn their place, dependencies point one way, and no obviously simpler shape exists.
- **B** Sound structure with some avoidable complexity: an extra layer, an unused parameter, a little duplication.
- **C** Works, but is over or under structured: tangled responsibilities, copy-paste, or abstraction ahead of need.
- **D** Hard to reason about: a god function, hidden coupling or shared state that makes change risky.
- **F** The structure blocks understanding or change. It would be rewritten before it was extended.

### 4. Readability and maintainability

Can a newcomer understand it and change it safely?

Evidence: read it cold, top to bottom, as someone who has not seen it. Note where you had to scroll back, trace a call or guess a meaning.

- **S** Reads like prose the first time. Names carry the meaning, comments say only what the code cannot, and a newcomer could change it safely.
- **A** Clear names and shape. Comments explain why where it is not obvious, and the main path is easy to follow.
- **B** Mostly clear. Some names, long functions or missing "why" comments slow a reader down.
- **C** Understandable with effort: cryptic names, dense lines or stale comments.
- **D** The reader must trace the code to learn what it is for.
- **F** Obfuscated or unreadable. The intent cannot be recovered.

### 5. Robustness and safety

Does it fail well, handle outside input safely, and use resources in proportion to the need?

Evidence: pull the network, pass hostile strings, fill the disk or the queue, kill it halfway. Trace where outside input goes.

- **S** Failure is designed in. Errors are handled where they can be and surfaced clearly where they cannot, outside input is validated at the boundary, and resource use stays bounded under load.
- **A** Errors are handled deliberately with useful messages, inputs are validated, there is no known security issue, and performance is in proportion to the need.
- **B** Common failures are handled and the main entry points validate. Remaining gaps are unlikely to bite.
- **C** Errors are mostly swallowed or crash loudly, and validation is patchy. Security was not considered, but nothing is obviously broken.
- **D** Fails badly on bad input, with an obvious risk such as unvalidated input reaching a shell or query, secrets in source, or unbounded growth.
- **F** Dangerous: an exploitable hole, a data-loss path, or leaked secrets.

### 6. Fit with the codebase and scope

Does it look like it belongs, and does it change only what the task needs?

Evidence: read the diff. Compare it with the nearest similar code. Look for unrelated edits, duplicated helpers and missing docs, types or changelog entries the project expects.

- **S** Indistinguishable from the best code in the repo, and smaller than expected: it reuses what exists, leaves the neighborhood a little better, and touches only what the task needs.
- **A** Follows the conventions and reuses existing helpers. The diff is minimal and focused, and docs, types and changelogs are updated where the project expects.
- **B** Follows the conventions with small deviations. The diff is mostly focused, with a little incidental churn.
- **C** Ignores some conventions or duplicates an existing helper, with some unrelated edits.
- **D** Fights the codebase's patterns, with large unrelated changes a reviewer must untangle.
- **F** Breaks conventions wholesale or rewrites unrelated parts.

## Climbing

- **C to B:** run it for real and fix whatever breaks. Add a test for the happy path and one for the failure you are most nervous about. Rename whatever you had to explain.
- **B to A:** attack it with empty, huge and malformed input. Delete everything not needed. Read the diff as a reviewer would. Match the repo's idioms.
- **A to S:** ask what you can delete, which test would catch the next bug, and what the next change will cost. Look for a simpler shape for the problem, not a tidier version of the current one.
