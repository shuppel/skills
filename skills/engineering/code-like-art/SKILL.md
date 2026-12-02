---
name: "code-like-art"
description: "Refine or review code through ma, kanso, shibui and mono no aware. Use for /code-like-art, making code clean or art-like, or as an aesthetic check on a file or diff."
---

# Code like art

Code is read far more often than it is written. This skill treats code as a composition and holds it to four Japanese aesthetic principles.

| Principle | Meaning | In code |
|---|---|---|
| **Ma** 間 | Negative space; the meaningful pause | Rhythm, grouping, clear boundaries |
| **Kanso** 簡素 | Simplicity; nothing extra | Fewer concepts, lines and layers |
| **Shibui** 渋い | Subtle, unobtrusive beauty | Plain, precise, idiomatic |
| **Mono no aware** 物の哀れ | Gentle awareness of impermanence | Easy to change, delete and let go |

Correctness, security and stated performance requirements always come first. Beauty that breaks behavior is not beauty.

## Two modes

- **Check**: review code and report findings. Never edit. Use for requests to check, review, audit, score or gate code.
- **Refine**: rewrite code so it embodies the principles while preserving behavior. Use for requests to make code clean, elegant or art-like.

Read the mode from the request or arguments:

- `/code-like-art check <path or diff> [--json]`
- `/code-like-art refine <path>`

If no mode is stated: Refine when the person asks to change or clean up code; Check when they ask what is wrong, for a score, or for a gate. If it is still unclear, run Check, then offer Refine.

## The four principles

### Ma 間: the space between

Ma is not emptiness. It is the interval that gives shape to what surrounds it. In code, space tells the reader where one thought ends and the next begins.

Look for:
- Functions written as paragraphs: blank lines separate phases (gather, decide, act, return), one idea per paragraph.
- A clear main path. Guard clauses and early returns clear the space so the happy path runs down the left margin instead of nesting.
- One idea per line, with no long chained expressions the reader must hold in their head at once.
- Clean boundaries between modules, layers and functions, each with a small, quiet interface. The gap between parts is where change happens.
- Room left around the code: not every case pre-built, not every comment written.

Violations: walls of unbroken code; nesting deeper than three levels; a function doing several things with no visible seams; interfaces that leak internals.

Counterfeit ma: blank lines scattered at random. Space without meaning is noise.

### Kanso 簡素: nothing extra

Kanso removes until only the essential remains. Every line, parameter, abstraction and comment must earn its place.

Ask what can be deleted with no loss:
- Dead code, unused imports, variables, parameters and branches.
- Commented-out code (version control remembers).
- Comments that restate the code (`i += 1  # increment i`).
- Wrappers that only forward; interfaces with one implementation and no seam to protect; layers added "in case".
- Defensive checks for states the types or callers already rule out.
- Configuration and flags no one sets.
- Duplication that shares a reason to change. Two similar-looking pieces with different reasons to change are not duplication.

Counterfeit kanso: fewest characters. Code golf, cryptic one-liners and single-letter names remove clarity, not clutter.

### Shibui 渋い: quiet quality

Shibui is beauty that does not call attention to itself: understated, a little austere, revealing its care only on closer reading. Shibui code looks obvious, as if it could not have been written another way.

Look for:
- Names that are precise and calm: nouns for things, verbs for actions, the domain's own words. No `Manager`, `Helper`, `Util`, `data2`, `doStuff`, and no type-prefix noise.
- The idiomatic construct of the language rather than the clever one. No metaprogramming, operator tricks or dense functional chains where a plain loop reads better.
- Consistency: the same thing named and done the same way everywhere, in harmony with the surrounding codebase.
- Restraint in comments and logs: present where they add the why, absent elsewhere.
- Errors that are specific and honest, neither shouted nor swallowed.

Violations: cleverness a reviewer must decode; showy patterns (a factory of factories for two cases); inconsistent naming; novelty for its own sake.

Counterfeit shibui: dull or careless. Shibui is plain on the surface and meticulous underneath.

### Mono no aware 物の哀れ: the code will pass

Mono no aware is the gentle awareness that all things are transient. Code is too: requirements shift, teams change, and every line will someday be rewritten or deleted. Write with that in mind, not with despair but with lightness.

Look for:
- Easy to delete: small units with few dependents, side effects at the edges, no hidden global state. Code that is easy to delete is easy to change.
- Lifetimes made explicit: files, connections, locks, subscriptions, timers and caches are acquired and released in visible scopes (`with`, `using`, `defer`, RAII, try/finally). Nothing is held longer than needed.
- Comments that record *why* (the constraint, the trade-off, the incident), because the reasons fade from memory before the code does.
- Temporary things labeled as temporary: workarounds and TODOs say why they exist and what will let them go (a ticket, a version, a date).
- Tests that describe behavior rather than implementation, so the code can be replaced while its promise stays.
- No monuments: no abstraction built for an imagined permanent future. Impermanence argues for less structure, not more.
- Letting go of the past: no deprecated paths without a removal plan.

Violations: resource leaks; coupling that makes deletion frightening; TODOs with no context; speculative frameworks; comments describing a version of the code that no longer exists.

## When the principles pull against each other

- **Kanso vs ma**: removing blank lines is not simplicity, and adding them is not clutter. Cut concepts, keep space.
- **Kanso vs shibui**: the shortest form is not always the quietest. If a one-liner must be decoded, the spelled-out version is more beautiful.
- **Mono no aware vs future-proofing**: preparing for change means keeping code small and replaceable, not adding extension points.
- **Shibui vs the existing codebase**: harmony with the garden matters more than the perfect stone. Follow local conventions even where you would choose differently, and mention them rather than changing them.

## Check mode

1. Set the scope. For a diff, review only changed lines and their immediate context; do not critique untouched code. For a file or folder, review what was named.
2. Read for understanding first: what does this code do, and who calls it?
3. Walk the four principles and note concrete findings with locations. Skip anything a formatter or linter already enforces.
4. Score each principle from 1 to 5:
   - 5: reads as inevitable; nothing to add or remove
   - 4: one or two small touches
   - 3: noticeable friction; several findings
   - 2: principle mostly absent
   - 1: actively violated throughout
5. Give each finding a severity. **important**: it materially hurts understanding or safe change (resource leaks, misleading names, dead branches, deep nesting in core logic, speculative layers). **minor**: a matter of taste.
6. Set the verdict. **rework** if there is any important finding or any score of 2 or below. **polish** if there is any minor finding or any score of 3. Otherwise **pass**.

The review practices what it preaches: at most 10 findings, most significant first, each one earning its place. If a principle has nothing to say, say nothing; empty space is fine. Never invent findings to fill a section.

Default output:

```
Code like art: <scope>
Verdict: polish   ma 4 · kanso 3 · shibui 4 · mono no aware 3

kanso   minor      src/report.py:12  `debug` parameter is never read → remove it and update the 2 callers
mono    important  src/report.py:20  file opened but never closed → open it in a `with` block

<one sentence on the code's character and the single most valuable change>
```

When `--json` is passed or the request asks for machine-readable output, return only this JSON:

```json
{
  "verdict": "pass | polish | rework",
  "scores": {"ma": 4, "kanso": 3, "shibui": 4, "mono_no_aware": 3},
  "findings": [
    {
      "principle": "ma | kanso | shibui | mono_no_aware",
      "severity": "important | minor",
      "location": "path:line",
      "issue": "what is wrong, in one sentence",
      "suggestion": "the change, in one sentence"
    }
  ],
  "summary": "one sentence"
}
```

## Refine mode

1. **Understand first.** Read the code, its callers and its tests, and note the project's conventions. Know what the code does before changing how it looks.
2. **Find the issues.** Run Check silently.
3. **Refine in this order**, each step making the next easier:
   1. Kanso, subtract: delete what is not needed.
   2. Ma, arrange: flatten nesting, group into paragraphs, clarify boundaries.
   3. Shibui, quiet: precise names, idiomatic constructs, consistent style.
   4. Mono no aware, release: explicit lifetimes, why-comments, temporary things labeled, coupling loosened.
4. **Preserve behavior.** Same inputs, same outputs, same errors, same public API. Watch for subtle shifts: truthiness vs explicit comparison, iterating a generator twice, evaluation order, exception types, number formatting. If an improvement changes behavior (even a fix such as closing a leaked file or renaming a public function), apply it only when clearly safe and list it under *Behavior changes*; otherwise suggest it without applying it.
5. **Stay in scope.** Touch what was asked. Prefer a small, coherent diff to a rewrite. Leave formatting to the formatter.
6. **Verify.** Run tests and linters if they exist. Re-read the result as someone seeing it for the first time.
7. **Report briefly.** Give the refined code (or the edits made), a few lines mapping changes to principles, then any behavior changes. Do not narrate every step.

## Example

Before:

```python
def handle(req):
    # get user
    u = db.get_user(req.user_id)
    if u:
        if u.active:
            f = open("/tmp/report_" + str(u.id) + ".csv", "w")
            total = 0
            for r in db.orders(u.id):
                total = total + r.amount
                f.write(str(r.id) + "," + str(r.amount) + "\n")
            f.write("total," + str(total) + "\n")
            # f.close()
            return {"ok": True, "total": total}
        else:
            return {"ok": False}
    else:
        return {"ok": False}
```

After:

```python
def export_order_report(request):
    user = db.get_user(request.user_id)
    if not user or not user.active:
        return {"ok": False}

    total = 0
    with open(f"/tmp/report_{user.id}.csv", "w") as report:
        for order in db.orders(user.id):
            report.write(f"{order.id},{order.amount}\n")
            total += order.amount
        report.write(f"total,{total}\n")

    return {"ok": True, "total": total}
```

Notes:
- Kanso: removed the restating comment, the commented-out `close` and the duplicated `else` branches.
- Ma: a guard clause removes two levels of nesting, leaving three paragraphs: decide, write, return.
- Shibui: `u`, `r`, `f` and `handle` became `user`, `order`, `report` and `export_order_report`; f-strings replace concatenation.
- Mono no aware: the file's lifetime is now a visible `with` scope.

Behavior changes:
- The file is now closed and flushed before returning (previously left to the garbage collector).
- The public name changed from `handle` to `export_order_report`, so callers must be updated, or `handle` kept as an alias.

## What this skill is not

- Not a formatter or linter. Leave whitespace mechanics and lint rules to the tools that own them.
- Not a license to rewrite working code wholesale or to put personal taste above a project's conventions.
- Not decoration. No Japanese-themed names, comments or ASCII art: the aesthetics live in the structure, not the surface.