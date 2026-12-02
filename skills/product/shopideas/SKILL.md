---
name: "shopideas"
description: "Use when the user says /shopideas or asks to shop ideas for a feature: set a token budget, explore and iterate concepts internally, return best-in-class wireframes or prototypes."
---

# Shop Ideas

Before building a feature, shop around first. Generate many truly different ways to solve it, iterate on them privately, compare them with the best products out there, and show the user only the finalists, as wireframes or prototypes. Nothing gets built for real until the user picks a direction.

## 1. Set the budget first

If the user has already said how much to spend (e.g. `/shopideas napkin ...`, "keep it cheap", "go all out"), use that. Otherwise ask one question, using AskUserQuestion if it's available, and offer these tiers:

| Tier | Rough cost | Concepts explored | Iteration rounds | What the user gets |
|---|---|---|---|---|
| **Napkin** (cheapest) | a few thousand tokens | 5–6 | 1 | ASCII/text wireframes of the top 3, in the reply |
| **Wireframe** (recommended) | ~10–30k tokens | 8–10 | 2 | Low-fi grayscale wireframes of the top 3 |
| **Prototype** | 50k+ tokens | 10–15 | 3, plus quick research | A clickable HTML prototype of the winner, plus wireframes of 2 runners-up |

Token figures are rough guides, not guarantees.

Aliases: `napkin` / cheap / quick / lean → Napkin; `wire` / wireframe / medium → Wireframe; `proto` / prototype / rich / all-out → Prototype.

If the user isn't there to answer, pick Wireframe and say so in the first line of the output.

## 2. Frame the problem (briefly, for yourself)

Write a short internal brief:
- **Job to be done:** who is trying to do what, and why
- **Constraints:** platform, existing design system or codebase, technical limits, must-haves
- **Success looks like:** 2–3 things you could actually observe
- **Rubric:** 4–6 criteria to score ideas against. The default set is clarity, speed-to-task, delight, build cost, fit with the existing product, and how well it handles edge cases.

If you're working in a codebase, skim the existing UI and components so the ideas fit what's there. Keep it to a few reads; at Napkin tier, skip anything deeper.

Only stop to ask the user something if a missing fact would change the whole direction. Otherwise make an assumption and list it in the final output.

## 3. Shop for ideas (diverge)

Generate concepts that are genuinely different approaches, not small variations on one layout. Use these angles to get range:
- **Borrow from best-in-class:** what do the products known for getting this right actually do? Examples: Linear for keyboard-first workflows, Stripe for forms and checkout, Figma for multiplayer, Notion for flexible blocks, Apple for onboarding, Superhuman for speed. Name the product and the specific move you're borrowing.
- **Invert it:** what if the feature were invisible, automatic, or had no UI at all?
- **Extreme constraint:** one screen, one tap, no typing, mobile only.
- **Different metaphor:** wizard vs. canvas vs. chat vs. inline vs. command palette vs. template gallery.
- **Different user:** a power user vs. a first-timer.

At Prototype tier, run 2–3 quick web searches to check current best-in-class patterns instead of relying on memory. At the lower tiers, work from what you already know.

## 4. Iterate internally (converge)

This happens in your own working, not in front of the user. In each round:
1. Score every remaining concept against the rubric (1–5).
2. Write the single strongest objection to each one: what a skeptical senior designer would say.
3. Drop the bottom half.
4. Improve what's left: fix the objection, take the best part of a dropped idea, or merge two survivors.

Run as many rounds as the tier allows. Stop early if one concept is clearly ahead.

Keep a one-line log for each round (e.g. "dropped X because Y; merged A+B"). It becomes the "How we got here" section.

## 5. Make the finalists tangible

Match the fidelity to the tier. Wireframes are for judging structure and flow, so keep them grayscale, use placeholder text, and don't polish beyond what the tier asks for.

- **Napkin:** ASCII or box-drawing wireframes in a code block, one per finalist, key screen only.
- **Wireframe:** low-fi, labeled, grayscale wireframes (SVG or simple HTML) of the key screen(s) for each finalist. Show them inline if the environment supports inline visuals. Otherwise, put all finalists side by side in a single HTML file.
- **Prototype:** one self-contained HTML file. The winner should be clickable through its main flow, with real interactions on the happy path and stubs everywhere else. Put the runners-up' wireframes on tabs. Publish it as an artifact if the environment supports that; otherwise write the file and send it.

**Features without a UI** (API, CLI, backend, data model): the "wireframe" is a sketch of the interface instead, such as a sample CLI session, request/response examples, a sequence diagram, or a schema. The process is the same.

Prototypes are throwaway. Never change production code. Keep files in a scratch location (e.g. `prototypes/shopideas-<feature>/`) or as standalone files.

## 6. Present

Make it easy to scan:
1. **Pick:** the winner in one sentence, and why it wins (the rubric scores that stand out).
2. **Finalists:** the wireframes or prototype. Give each one a one-line pitch, the best-in-class product it borrows from, and its main trade-off.
3. **How we got here:** 3–5 lines from the iteration log covering what was considered, what was dropped, and why. This shows the shopping actually happened.
4. **Assumptions:** anything you assumed in step 2.
5. **Next:** offer to build the winner, to mix elements ("A's layout with C's empty state"), or to run another round at a higher tier.

Don't build the feature until the user picks one.

## Guardrails
- Stay within the budget the user chose. If the problem needs more, say so and offer to move up a tier rather than quietly spending more.
- Prefer range over volume: three truly different ideas beat ten similar ones.
- Borrow patterns, not brands. Name products as inspiration, but don't copy their logos, branding, or exact UI.