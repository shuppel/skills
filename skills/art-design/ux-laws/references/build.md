# Build mode

Build a screen, flow or component, or substantially redesign one, with UX laws as explicit constraints. The method is: decide which laws govern, turn each into a decision and a check, build, then hold the result to the checks.

## 1. Intake

Be able to say in one sentence who uses this, what task they come to do, and where it runs (surface and device). Also find out the constraints: an existing codebase, design system, framework or brand. If the request does not give those, ask once, in one message, for only what is missing. Otherwise proceed and state your assumptions in the reply.

- **Existing code**: read it first. Match its stack, tokens and components. Never add a second styling system or a new dependency for something it already does.
- **No code**: build one self-contained HTML file with inline CSS and no external dependencies, unless the person names a stack.
- **Content**: use real wording whenever the brief gives enough to write it. If it does not, use believable placeholders and say so. Do not use lorem ipsum.

## 2. Write the law brief

Before any pixels, choose the three to five laws that govern this surface (from `surfaces.md`), plus any the brief itself raises (a long form brings Miller, Parkinson and Postel). For each one, write the decision it forces and one check you can verify on the finished build.

```markdown
| Law | Decision | Check |
|---|---|---|
| Hick | One primary action per view; secondary actions grouped in a menu | At most one filled button in the first view; no group of peer options over 7 |
| Fitts | Primary action at the bottom of the form, full width on mobile | Every target at least 44 by 44 px with at least 8 px between |
| Proximity | Fields in labelled groups; space between groups larger than between fields | `labelSpacing` shows no label closer to the field above than its own |
```

Keep it short. It is the contract for the build and the yardstick for step 5. If two chosen laws conflict, decide now using the tensions at the end of `laws.md`, and record the decision in the brief.

## 3. Structure before style

Settle these, in this order, before choosing colors or type:

1. **The job**: the one thing the person is here to do.
2. **Hierarchy**: what is primary, what is secondary, and what can wait behind a click (progressive disclosure).
3. **Grouping**: use space and containers to show what belongs together before reaching for color or borders.
4. **Convention**: put things where people expect them and use standard patterns for standard jobs. Spend novelty only where it pays for itself.

For anything non-trivial, write the structure as an outline of regions in reading order and check it against the brief before you build.

## 4. Build

Rules that fall out of the laws:

- **One primary action per view**, visibly the loudest thing. Every other action is visibly quieter.
- **Space groups things.** The gap inside a group is clearly smaller than the gap between groups. Use steps from one spacing scale.
- **Targets are at least 44 by 44 CSS px** with padding, and at least 8 px apart. Destructive actions are separated from primary ones.
- **Labels are always visible**, above or beside the field. Placeholders show an example, never the label.
- **Accept input liberally.** Trim and normalize it in code. Say what went wrong and how to fix it, next to the field.
- **Acknowledge every action** within about 100 ms. Show progress for anything over about a second. Keep transitions between 100 and 300 ms.
- **Default for the person.** Pre-fill what you know. Pick the most common option as the default.
- **Keep the visual vocabulary small**: few type sizes, few colors, one accent, one style per role.
- **Cover the other states**: empty, loading, error, partial, long text and a narrow screen. A build that only works in the happy state is half built.
- **No law names in the interface or its copy.**
- **No manipulation.** No fake progress, invented scarcity, countdown pressure or guilt-trip wording.

Accessibility is separate from the laws and still required: contrast, focus order, visible focus, semantic elements, labels for every control.

## 5. Self-review

Review what you built against the law brief, using steps 2 to 4 of `review.md`. If you have a browser tool, render the result at about 1280 px and about 390 px wide and run `scripts/measure.js`. Compare each measured value with the check in your brief.

Fix every Blocker and Major finding before you report. If you leave any, list them and say why.

## 6. Report

Say where the files are and how to open them, then give:

- The law brief as built. If you changed it during the build, show the final version.
- The decisions where laws conflicted, and which way you went.
- What the laws cannot settle: the one or two things to test with real people, stated as a task and a measure ("can a new user find where to change their plan in under 30 seconds").
- Any Major or Blocker findings left in place.

Do not paste the code back into the chat. Laws narrow the design space; they do not replace testing with people.
