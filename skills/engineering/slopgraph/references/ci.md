# Running slopgraph in CI

## Contents
- The two jobs
- Install the skill in the repo
- GitHub Actions
- Other CI systems
- Baseline strategies
- Cost and noise control

## The two jobs

| Job | Runs on | Cost | Blocks merge? |
| - | - | - | - |
| **gate** (tier 1 script) | every push and PR | seconds, no API calls | yes, on `fail_on` kinds (default `new-cycle,new-dup`) |
| **review** (tier 2 LLM) | once per PR (opened, ready for review, or a re-run on request) | one Claude run | no: posts a comment |

The gate is deterministic: the same code gives the same verdict. That is the only kind of check that should block a merge. The LLM review explains and grills the gate's findings and the leads in changed files. Its verdicts can differ between runs, so it advises and never blocks.

For per-commit coverage, the gate runs on `push` with `--base-ref ${{ github.event.before }}`, so each push is diffed against the previous one. The review job runs per PR. A per-commit LLM review mostly re-reads the same leads at full cost.

## Install the skill in the repo

Commit the skill folder at `.claude/skills/slopgraph/`. That lets the gate call `python3 .claude/skills/slopgraph/scripts/slopgraph.py` and lets Claude Code (and the Claude Code GitHub Action) invoke it as `/slopgraph`. Commit `.slopgraph/config.json` and `.slopgraph/accepted.json` too, so the team shares thresholds and dismissals. Add `.slopgraph/graph.json`, `.slopgraph/delta.*` and `.slopgraph/map.md` to `.gitignore`. Commit `baseline.json` only if you want trend lines in `map.md` (see Baseline strategies).

## GitHub Actions

`assets/slopgraph-ci.yml` is a ready workflow. Copy it to `.github/workflows/slopgraph.yml`. It needs:
- `fetch-depth: 0` on checkout, so the base ref and churn history exist.
- Python 3.11 or newer (preinstalled on `ubuntu-latest`).
- For the review job only: the Claude GitHub App installed, plus an `ANTHROPIC_API_KEY` (or `CLAUDE_CODE_OAUTH_TOKEN`) secret. Running `/install-github-app` in Claude Code sets both up.

How the review job works: it runs `anthropics/claude-code-action@v1` in automation mode with a prompt that invokes `/slopgraph` in diff mode and asks for the PR-comment report written to `.slopgraph/review.md`. A plain `gh pr comment --edit-last` step then posts it, updating the same comment on each run instead of stacking new ones. `--allowedTools` limits Claude to running the script, `git`, and reading files.

On public repositories, GitHub withholds secrets from PRs opened from forks, so the review job only runs for branches in the same repo. The gate needs no secrets and runs everywhere.

## Other CI systems

The gate is one command with no dependencies:

```sh
python3 .claude/skills/slopgraph/scripts/slopgraph.py diff . --base-ref "$BASE_SHA"
# exit 1 = blocking regression; .slopgraph/delta.md is ready to post as a comment
```

GitLab: use `$CI_MERGE_REQUEST_DIFF_BASE_SHA` and set `GIT_DEPTH: 0`. For the review tier, run Claude Code headless (`claude -p "/slopgraph ..."`) in a job that has an API key, and post `review.md` with the platform's comment API.

## Baseline strategies

1. **Base ref (default, recommended).** `diff --base-ref` checks out the base commit into a temporary worktree and scans it fresh. Nothing to store, always accurate. It costs one extra scan, a few seconds.
2. **Committed baseline.** `init` writes `.slopgraph/baseline.json`, and `diff` without `--base-ref` compares against it. Use this for trend tracking ("dup clusters 34 -> 29 since the cleanup started"). It runs a few MB on large repos, so refresh it deliberately (re-run `init` on main) rather than on every merge.
3. **CI cache/artifact.** Upload `graph.json` from main builds and download it in PR builds. Use this only if base checkouts are expensive in your setup.

## Cost and noise control

- Start with `fail_on: ["new-cycle"]` for the first week. Add `new-dup` once the team has seen a few duplicate findings and agrees they are real.
- When a blocking finding is accepted as intentional, record it with `accept`, commit `accepted.json`, and the gate stops flagging it.
- Cap the review with `--max-turns` in `claude_args` and a job `timeout-minutes`.
- Skip the review on draft PRs, and on PRs whose diff touches no source files (the gate prints `0 files changed`).
