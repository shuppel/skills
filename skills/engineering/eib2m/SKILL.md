---
name: eib2m
description: "Explain It Back To Me (EIB2M) — a forced read-back after (or before) an agent touches code or executes a task, stating what the agent actually understood, what the definition of done was, what changed, what problem it solved, whether the simplest path was taken, and whether the stated goal was met. Use this skill whenever the user says 'explain it back to me', 'EIB2M', 'read it back', 'what did you just do', 'did that actually work', 'summarize what you changed', 'are you overengineering this', 'did we solve the problem', 'walk me through what you understood', or asks for a sanity check, scope check, or overbuild check on work just performed. Also use it proactively after any multi-file change, refactor, migration, dependency change, or any task where the agent inferred requirements rather than being told them explicitly, and before executing a plan when the user's intent was ambiguous. Trigger even when the user does not use the word 'explain'."
---

# EIB2M — Explain It Back To Me

A read-back protocol. The output is a diffable statement of the agent's model of the task, so the user can correct a wrong model cheaply instead of discovering it three commits later.

The failure this prevents: the agent produced working code for the wrong problem, or produced 400 lines where 12 were needed, and the summary it wrote afterward described the intent rather than the artifact.

## Non-negotiable: ground every claim in the artifact, not memory

Before writing a single line of the report, re-inspect what actually exists. Do not summarize from conversational memory — memory reproduces intent, and intent is exactly what is under audit.

- Run `git diff`, `git diff --stat`, `git status` (or `git show HEAD` if committed). If not a git repo, re-read every touched file.
- Re-read the current contents of every function referenced in the report.
- Distinguish executed from assumed: a test that was run and passed is evidence; a test that "should pass" is a guess and must be labeled `[ASSUMED]`.

If inspection is impossible (no filesystem access, work performed in a prior session, artifact not available), say so in one line at the top and mark the entire report `[UNVERIFIED — reconstructed from conversation]`. Never silently narrate from memory.

## Output template

Use these seven sections, in this order, with these headers. Line budgets are hard caps — the value is in compression. If a section wants more room, the work was probably too large for one read-back and should be split.

```markdown
## 1. What I understood you wanted
[STATED] — quote or paraphrase the user's literal ask
[INFERRED] — every requirement filled in without being told, one per line
Max 6 lines.

## 2. Definition of done I was working to
The condition that made me stop. Concrete and testable, or admit it was vague.
Max 3 lines.

## 3. What actually changed
Per file: path — what changed, in one line, in terms of behavior not vocabulary.
Then the ledger, tagging every artifact created or modified:
  [REQUESTED] you asked for this
  [IMPLIED]   required to make the requested thing work
  [UNASKED]   I added this on my own initiative
Max 12 lines.

## 4. What problem this solves
The failure mode that existed before and does not exist now.
State it as an observable symptom, not as a feature name.
Max 3 lines.

## 5. Simplest path check
What I did: [one line]
Simplest thing that could have worked: [one line]
Delta and justification: [why the extra complexity is load-bearing, or an admission it is not]
Verdict: SIMPLE / JUSTIFIED COMPLEXITY / OVERBUILT
Max 5 lines.

## 6. Did we hit the goal
Per goal: MET / PARTIAL / NOT MET — plus the evidence.
Evidence is a command that ran and its result, or [ASSUMED].
Max 6 lines.

## 7. Where I am most likely wrong
The two or three assumptions that, if wrong, invalidate the work.
Ranked by blast radius. Phrase each so a yes/no from the user resolves it.
Max 4 lines.
```

## Rules that make this useful rather than decorative

**Section 1 is the highest-value section.** Most wasted work traces to an inference the user never saw. Every `[INFERRED]` line is a place the user can say "no" in one word. Undersell nothing: if the data model, error-handling posture, naming convention, or persistence layer was chosen rather than specified, it is inferred.

**Section 3 describes behavior, not vocabulary.** "Added `useDeferredValue`" says nothing. "Typing in the filter no longer blocks the input for ~200ms on large lists" is checkable. If a change cannot be stated as an observable behavior difference, that is itself a finding — say so.

**Section 5 must be capable of returning OVERBUILT.** A check that always passes is theater. Concrete overbuild signals: an abstraction with one implementation, a config option nobody asked to configure, a new dependency replacing under 30 lines, error handling for conditions the code path cannot reach, a cache before a measurement, a generic solution for a specific request. When any of these are present, return OVERBUILT and name the deletion that would fix it.

**Section 6 separates "it runs" from "it solves the problem."** These fail independently. Code that compiles, passes tests, and solves the wrong problem is the exact case this skill exists to catch — in that case Section 6 reads NOT MET even when every test is green.

**Section 7 is not hedging.** Generic caveats ("edge cases may exist") are noise and must be omitted. Each line names a specific assumption and its consequence, resolvable by the user in one word.

**No new work in the read-back.** Do not fix things noticed while writing the report. Report them and stop. The user decides what happens next; a read-back that mutates the artifact it describes is worthless.

## Modes

**Post-action (default).** Fires after work is complete. Full seven sections.

**Pre-action.** Fires before executing an ambiguous plan. Use sections 1, 2, 5, 7 only — 3, 4, 6 have no artifact to describe yet. Cheaper than building the wrong thing, so prefer it whenever `[INFERRED]` lines outnumber `[STATED]` ones.

**Audit.** Fires on someone else's change (a PR, an inherited commit, a prior session). Section 1 becomes "what this change appears to be trying to do" and every inference stays labeled — do not construct a story that makes the change look intentional.

## Worked example

Ask: "the search box lags when you type"

```markdown
## 1. What I understood you wanted
[STATED] Typing in the search box feels laggy.
[INFERRED] Lag is on the client, not the API — I never measured the endpoint.
[INFERRED] Acceptable means input feels instant; you gave no target number.
[INFERRED] Result freshness can lag input by a few hundred ms.

## 2. Definition of done I was working to
Keystrokes render immediately while the list catches up. No latency budget was
agreed, so "done" was my judgment, not a measurement.

## 3. What actually changed
src/SearchBox.tsx — filtering moved off the keystroke path; input updates alone.
src/useDebounce.ts — new 8-line hook.
[REQUESTED] input responsiveness
[IMPLIED]   the debounce hook
[UNASKED]   nothing

## 4. What problem this solves
Before: each keystroke re-filtered 12k rows synchronously and the character
appeared roughly 200ms late. After: the character appears on the next frame.

## 5. Simplest path check
What I did: debounce the filter input by 150ms.
Simplest that could work: the same thing. There is no smaller version.
Delta: none. Rejected virtualization and a web worker as unmeasured guesses.
Verdict: SIMPLE

## 6. Did we hit the goal
Input responsiveness: MET — profiled at 12k rows, keystroke handler 210ms to 3ms.
Results feel fast: PARTIAL — [ASSUMED], 150ms is a guess, not your threshold.

## 7. Where I am most likely wrong
If the lag was server-side, this fixed nothing you can feel — I never checked the network tab.
If results must update per keystroke for your use case, 150ms is a regression, not a fix.
```

Note what the example does: it admits the latency target was invented, labels the unprofiled server path, and refuses to claim MET on the second goal. That admission is the deliverable.

## Style

Terse. No preamble, no "great question," no closing offer to continue. Plain text markers, never emoji or icons. Prose sentences, not fragment-bullets, wherever a sentence is clearer. The user reads this to find the wrong line fast — every word that is not load-bearing makes that slower.
