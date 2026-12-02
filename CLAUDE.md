Skills are organized into bucket folders under `skills/`:

- `engineering/`: working on code, and keeping an agent honest while it does
- `art-design/`: visual and motion work
- `productivity/`: general workflow tools, not tied to code or a domain
- `product/`: deciding what to build

File a skill by what it operates on, not by what it is named after. `code-like-art` sounds like art but reviews code, so it lives in `engineering/`. If a skill clearly fits none of the four, add a new bucket and say so in the pull request rather than stretching an existing one.

Every skill is a folder `skills/<bucket>/<skill-name>/` holding a `SKILL.md` plus any `scripts/`, `references/` or `assets/` it needs. The folder name must match the `name:` in the `SKILL.md` frontmatter.

Skills authored on claude.ai are imported by copying the whole synced folder unchanged. Do not edit an imported `SKILL.md` to fit this repo's conventions; fix it at the source and re-import.

Skills written directly in this repo (not imported), such as `prd-graph`, are edited here.

`slopgraph` is the one imported skill whose `scripts/` are now maintained in this repo: they were refined here with `code-like-art`, and its `SKILL.md` is still the imported copy. A plain re-import from claude.ai would overwrite the refined scripts, so re-upload them to claude.ai first, or re-import only `SKILL.md`.

Every skill must appear in three places, and `python3 scripts/check-skills.py` fails if any is missing or stale:

- the top-level `README.md`, linked to its `SKILL.md`
- its bucket's `README.md`, linked to its `SKILL.md`
- the `skills` array in `.claude-plugin/plugin.json`

`.claude-plugin/marketplace.json` is this repo's own Claude Code marketplace. Run `claude plugin validate .` after touching either manifest. Do not add `--strict`: it fails on two warnings that are expected here (no listing icon, and a maintainer `CLAUDE.md` at the plugin root).

To link every skill into the local harness skill directories (`~/.claude/skills`, `~/.agents/skills`), run `scripts/link-skills.sh`. Each entry is a symlink into this repo, so a `git pull` keeps installed skills current; re-run it after adding, removing or renaming a skill.
