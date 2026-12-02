---
name: ux-laws
description: Review a UI against the laws of UX (Occam's razor, Fitts's, Jakob's, Hick's, Miller's, cognitive load, Gestalt proximity and more) and suggest concrete fixes, or build a screen, flow or component with those laws as design constraints. Use when asked to critique, audit, simplify or improve a design, to design or build a UI with good UX, or what a UX law says about a decision.
---

# UX laws

Use the established laws of UX as a lens, in two modes: **Review** a design and suggest fixes, or **Build** one with the laws as constraints. Both modes read the same catalogue, so there is one place that says what each law means and where it stops applying.

`SKILL_DIR` below means the directory containing this file.

## How to use a law

- **A law is a lens, not a verdict.** It names a specific way a design costs someone time, effort or trust. If you cannot state that cost for this design, do not cite the law.
- **Evidence beats a law.** A usability test, real analytics, or a constraint the user gives you outranks anything here. Say so when they disagree.
- **Several laws are widely misquoted** ("7 plus or minus 2 menu items", "fewer choices is always better"). Each entry in `references/laws.md` has a **Mind** line saying where the law stops applying. Read it before you cite the law.
- **Laws pull against each other** (Occam against Jakob, Fitts against density). When a fix trades one for another, say which you chose and why. The common tensions are at the end of `references/laws.md`.
- **These laws are not accessibility.** A design can satisfy all of them and still fail WCAG. Check contrast, keyboard use, labels and screen readers separately.
- **Never build or recommend manipulation.** Goal-gradient, Zeigarnik, peak-end and cognitive bias can be turned against the user: fake progress, invented scarcity, confirmshaming, hidden costs. Use them to help someone finish what they came to do.

## Pick a mode

Read the mode from the request or arguments:

- `/ux-laws review <screenshot, URL, file or description>`
- `/ux-laws build <brief>`
- `/ux-laws explain <law or decision>`

If no mode is stated:

- **Review** when the person hands you an existing design, or asks what is wrong with it or how to improve it.
- **Build** when they ask for a new screen, flow or component.
- **Explain** when they ask what a law means or how it applies to a decision.
- **Both** for "improve this page and change the code": Review first, then apply the fixes in order of severity.

Then read the files for the mode:

| Mode | Read |
|---|---|
| Review | `references/review.md`, `references/laws.md`, `references/surfaces.md` |
| Build | `references/build.md`, `references/laws.md`, `references/surfaces.md` |
| Explain | `references/laws.md`. Answer in plain language, use an example from the person's own context, and name where the law stops applying. |

`scripts/measure.js` measures objective signals (target sizes, option counts, type and color variety, label spacing) on a rendered page. Review and Build both use it when a browser tool is available.

## Rubric hook

Findings and builds are written to be graded. Every Review finding records its law, evidence and severity, and every Build records its law brief and acceptance checks, so a design rubric can score either without re-deriving them.

If the user supplies a design rubric, or the repo's `rubrics/` folder has one for design, use it like this:

- **After Review**: grade the design against the rubric and put the tier beside the findings.
- **During Build**: grade what you built, name the lowest-scoring criterion, improve it, and grade again. Stop when the target tier is reached or the remaining gap needs a decision from the user, and say which.

With no rubric, report no tier. Do not invent a tier scale here.

## What not to do

- Do not dump the catalogue. A review that cites twenty laws has reviewed nothing; prioritize.
- Do not put law names in the interface or its copy. Users should never see "Hick's Law".
- Do not redesign what the person did not ask about. Review a screen, fix that screen.
