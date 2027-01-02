# Skills

An eloquent library of agent skills that I have used and created, organized by what they are for.

Each skill is a folder with a `SKILL.md` (plus any scripts or references it needs). They are small, they work on their own, and you can copy any of them and make it yours.

## Installation

Pick one route per agent. Installing both a plugin and copied files gives you every skill twice.

### Claude Code (plugin, updates itself)

```bash
claude plugin marketplace add shuppel/skills
claude plugin install shuppel-skills@shuppel
```

### Any other agent, or editable files (manual updates)

```bash
npx skills@latest add shuppel/skills -a <agent>  # omit -a to choose
```

To update, run `npx skills@latest update`, and re-run `add` to pick up new skills.

### One skill by hand

Copy a skill folder, such as `skills/engineering/slopgraph`, into your agent's skills directory (`~/.claude/skills/` for Claude Code, `~/.agents/skills/` for Codex and other Agent Skills compatible tools). Copy the whole folder: some skills carry scripts and references beside `SKILL.md`.

## Reference

Skills are grouped into four buckets under [`skills/`](./skills). When a skill could fit two, it is filed by what it operates on, not by what it is named after.

### Engineering

Skills for working on code and for keeping an agent honest while it does.

- **[slopgraph](./skills/engineering/slopgraph/SKILL.md)**: Audit a repo or pull request for spaghetti code and AI slop. A zero-dependency script ranks structural leads, then Claude reads only the cited lines and tries to refute each one before reporting it. Rust is supported today.
- **[auth-graph](./skills/engineering/auth-graph/SKILL.md)**: Draw who can reach what in a codebase: every app, its databases, and the roles, gates and routes inside. Each item must be proven by a quoted line of code. Checks that each database is locked for its type and explains the fixes in plain words. Needs only Python 3.9 or later.
- **[dependency-graph](./skills/engineering/dependency-graph/SKILL.md)**: Draw a codebase's real imports as layered cards, with a plain summary of what each file does. One rule keeps it untangled: a module may reach down or sideways, never up, and never in a circle. A check fails on any new tangle. Reads Rust, TypeScript, JavaScript and Python.
- **[code-like-art](./skills/engineering/code-like-art/SKILL.md)**: Review or refine code through four Japanese aesthetic principles: ma, kanso, shibui and mono no aware. Check mode scores and reports, refine mode rewrites while preserving behavior.
- **[eib2m](./skills/engineering/eib2m/SKILL.md)**: "Explain It Back To Me." A forced seven-section read-back after (or before) an agent does work, grounded in the actual diff, with a simplest-path check that can return OVERBUILT.

### Art & Design

Skills for what people see: visual work, motion, and the words on a page.

- **[diagram-it](./skills/art-design/diagram-it/SKILL.md)**: Draw a system as cards with icons, joined by labelled lines that say what moves between them: protocol, port, auth, data. For architecture, boundary, network, data flow and sign-in diagrams. Makes one page with an endless canvas, plus an SVG. Needs only Python 3.8 or later.
- **[motion-overlay-studio](./skills/art-design/motion-overlay-studio/SKILL.md)**: Configure a brand once, then make branded transparent video overlays (one-third panels, full-screen, transitions, pop-art, three.js 3D) as WebM or ProRes from a script or transcript. Needs the motion kit zip, which is not stored in this repo.
- **[copy-with-hooman](./skills/art-design/copy-with-hooman/SKILL.md)**: Get a page's long-form copy from a human, never the model. The agent plans the sections and asks for all the writing at once, on a page you type into, then sets your words exactly as written.
- **[show-dont-tell](./skills/art-design/show-dont-tell/SKILL.md)**: Put every word on a page on trial. Cut copy nobody would miss, and replace words with the symbol, component or real thing that says it better. Run it before asking anyone to write.

### Productivity

General workflow tools, not tied to code or to a domain.

- **[grill-me-mega-mode](./skills/productivity/grill-me-mega-mode/SKILL.md)**: Exhaustive interrogation of a problem. Builds a coverage map, asks in rounds, and holds all advice until every dimension is covered or you call it.
- **[apply-rubric](./skills/productivity/apply-rubric/SKILL.md)**: Grade work on an F to S tier rubric, then revise and re-grade until it reaches a target tier. Works for code, writing, design, PRDs or anything else.
- **[create-rubric](./skills/productivity/create-rubric/SKILL.md)**: Write a new F to S tier rubric for any kind of work. Picks the criteria, writes a descriptor for every tier, tests that the tiers can be told apart, and saves it in `rubrics/`.

### Product

Skills for deciding what to build.

- **[shopideas](./skills/product/shopideas/SKILL.md)**: Shop for feature ideas on a token budget you choose. Explores many different concepts, iterates privately against best-in-class products, and returns wireframes or a clickable prototype of the finalists.
- **[prd-graph](./skills/product/prd-graph/SKILL.md)**: Plan a program of many PRDs, such as 32 features of an AI harness or a whole AI-native product. Write one PRD per feature (problem statement, summary, shall and should requirements, open questions), then render all of them as one interactive graph of the dependencies between PRDs, with a drill-down into each PRD's requirements. A standard-library Python script does the rendering.

### Rubrics

Not skills: reference material that [apply-rubric](./skills/productivity/apply-rubric/SKILL.md) grades work against and [create-rubric](./skills/productivity/create-rubric/SKILL.md) writes more of. Each rubric describes what F, D, C, B, A and S look like for every criterion, so the work can be graded, and then improved until it climbs. See [`rubrics/`](./rubrics/README.md) for how they are built.

- **[general](./rubrics/general.md)**: Any work product no other rubric covers, and the fallback when none fits.
- **[code](./rubrics/code.md)**: Code, from a diff to a module: correctness, verification, design, readability, robustness, fit with the codebase.
- **[writing](./rubrics/writing.md)**: Prose such as essays, emails, READMEs and reports.
- **[design](./rubrics/design.md)**: Interfaces, pages, slides and graphics: task fit, hierarchy, usability, accessibility, visual craft, character.
- **[dejunk-ui](./rubrics/dejunk-ui.md)**: Interfaces, judged by what should not be on them: filler copy around the content, numbers the screen already shows, loose buttons that belong in a menu, and the cognitive load of the whole view.
- **[prd](./rubrics/prd.md)**: Product requirements documents: problem clarity, requirement quality, coverage, honesty about unknowns, traceability.

## Adding a skill

See [CLAUDE.md](./CLAUDE.md) for where a skill or a rubric goes and what has to be updated. After any change, run:

```bash
python3 scripts/check-skills.py
```

## License

[MIT](./LICENSE)
