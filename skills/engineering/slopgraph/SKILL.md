---
name: slopgraph
description: Graph-based audit for spaghetti code and AI slop in a repository or a pull request. A zero-dependency script builds a small module and function graph and ranks leads. Claude then reads only the cited lines and tries to refute each lead before reporting it. Use this whenever someone wants to assess code structure or code quality, find dependency cycles, god modules, tangled layers, copy-pasted or near-duplicate functions, pointless wrapper layers, single-impl traits, dead code, unwrap/error swallowing or lint silencing, judge whether AI-generated code made a repo worse, review a PR or branch for slop, or set up a CI gate against these regressions. Use it even if they never say "graph". Rust is supported today; TypeScript and Python adapters are planned.
compatibility: Python 3.11+ (standard library only) and git. No build of the target project is needed.
---

# slopgraph

Reading a whole repo to judge its structure is slow and unfocused. Most of the signal for spaghetti and slop is structural, so this skill splits the job in two:

- **Tier 1 (script, deterministic).** `scripts/slopgraph.py` parses the code and builds a crate, subsystem, and file graph plus a thin function layer. It scores everything as percentiles of the repo's own distribution, so the scale calibrates itself, and writes a compact `map.md` of ranked leads. On tokio (56k LOC) this takes about 4 seconds and produces about 14 KB.
- **Tier 2 (you).** Read the map, open only the lines each lead cites, and **grill every lead**: prosecute it, defend it as strongly as you can, then rule. Tier 1 is tuned to over-flag. Your job is to kill the false positives, so only findings that survive their own best defense reach the user.

Spaghetti (structure: cycles, layering, hubs, hotspots, hidden coupling) and slop (local quality: duplicates, wrappers, dead code, swallowing, silencers) are reported separately, because they have different owners and different fixes.

`SKILL_DIR` below means the directory containing this file. All output goes to `<repo>/.slopgraph/`.

## 1. Pick the mode

| The user wants | Run |
| - | - |
| A whole-repo audit, or "set this up on my repo" | `python3 SKILL_DIR/scripts/slopgraph.py init <repo>` |
| A review of a PR, branch, or commit | `python3 SKILL_DIR/scripts/slopgraph.py diff <repo> --base-ref <base>` (e.g. `origin/main`, `HEAD~1`) |
| One area ("is the runtime module a mess?") | `scan`, then work only the leads whose paths match |
| A CI gate | Read `references/ci.md` and adapt `assets/slopgraph-ci.yml` |

`init` writes `map.md`, `graph.json`, a `baseline.json` snapshot, a `config.json` holding the defaults, and an empty `accepted.json`. The team can commit the last two. Later `scan` runs show health deltas against that baseline.

If the script reports no supported language, say so plainly. Offer a manual pass (map imports with grep, then apply the same grilling) or building an adapter (`references/ir.md` defines the contract).

## 2. Read the map, not the graph

Read `.slopgraph/map.md`. It contains the health counts, the crate graph, subsystem sizes and cycles, a "Start here" list, and the top leads per kind, each with a **standing defense** (the generic counter-argument for that kind) and sometimes a **specific defense** the script found.

Do not load `graph.json` into context, since it runs to megabytes. If you need one number from it, query it with a short `python3 -c` or `jq`.

Choose the leads to work:
- Start with "Start here", then follow the user's emphasis (structure vs slop).
- For a full audit, aim for about 10 leads across both tiers. For a diff, take every blocking finding plus the leads in changed files.
- Leads with no specific defense are the most likely to be real, so prefer them.
- Say how many leads you did not examine. Silence reads as "clean".

## 3. Grill each lead

This is the core of the skill. For every lead, in order:

1. **Pull the evidence.** Run `python3 SKILL_DIR/scripts/slopgraph.py show <ID> --repo <repo>`. It prints the lead, both defenses, the question to answer, and only the cited lines. Widen by at most one hop when the verdict depends on it, such as grepping the callers of a wrapper or opening the target of a back edge. Never read whole files to "get context". That defeats the point of the map.
2. **Hypothesis.** One sentence naming the concrete harm. Example: "`loom` (a std shim at the bottom layer) re-exports `sync::AtomicWaker`, so the foundation depends on something built on top of it."
3. **Prosecute.** Point to the specific lines that show the harm, and name the cost: change amplification, a reader having to hold N files in mind, a bug fixed in one copy but not the other, a panic path in production.
4. **Defend.** State the standing defense and any specific defense. Then build the strongest defense you can from the code itself and actually go looking for it: a doc comment explaining the layer, a `cfg` that makes the duplicate a platform variant, a public API that downstream users rely on, a test that needs the seam.
5. **Rule.**
   - **confirmed**: you cite at least one line, and you can say exactly why the defense fails here.
   - **dismissed**: the defense holds. Record it with `python3 SKILL_DIR/scripts/slopgraph.py accept <ID> --reason "<one line>" --repo <repo>` so it never comes back. Only do this when you are working in the user's repo with their go-ahead. Otherwise list the reason in the report and suggest the command.
   - **needs-human**: the answer depends on intent you cannot see, such as public API policy or work planned for later. Phrase it as the question to ask.
6. **Fix (confirmed only).** Name the smallest change that removes the problem. Give its blast radius, using the fan-in from the map or a grep for callers.

Before reporting, re-check each confirmed finding against this test: if a senior maintainer of this repo read it, would they agree it is a problem, or roll their eyes? If the second is plausible, downgrade it.

What to look for per lead kind, with the common false positives, is in `references/lead-kinds.md`. Read the section for a kind the first time you grill a lead of that kind.

## 4. Report

Use this structure. Spaghetti and slop stay separate.

```
# slopgraph review: <repo> @ <sha>
<N> confirmed (<s> spaghetti, <l> slop), <d> dismissed, <h> need a human. Examined <x> of <y> leads.

## Spaghetti (structure)
### <title> (<ID>)
Where: <file:line>
Harm: <one or two sentences>
Defense considered: <the best defense> -> <why it fails here>
Fix: <smallest change> (blast radius: <callers/files>)

## AI slop (local quality)
...same shape...

## Dismissed
- <ID> <title>: <why the defense held>

## Needs a human
- <ID>: <the question>

## Not examined
<counts per kind still in the map>
```

For a diff or PR review, keep it short enough for a PR comment (under about 300 words). Lead with the blocking findings and say whether each is real or a false positive to `accept`, then add confirmed advisory findings in one line each.

A full audit is something people keep and share, so offer to turn it into a document. Don't leave it buried in the chat.

## 5. Diff and CI mode

`diff` scans the base ref in a temporary worktree and compares it with the working tree. It writes `delta.md` and `delta.json` and exits 1 when any finding kind in `fail_on` appears (default `new-cycle,new-dup`).

- **Gate only on the deterministic tier.** New cycles and new duplicates are reproducible facts, so they can block a merge. Your verdicts vary from run to run, so they go in a comment and never block.
- If a blocking finding is a false positive, say so and give the `accept` command. Never quietly wave it through.
- Run the script on every push (it costs seconds). Run the LLM pass once per PR, since per-commit LLM runs are costly and noisy. Wiring and options are in `references/ci.md`.

Advisory kinds: `cycle-tangle`, `new-wrapper`, `more-swallowing`, `complexity-up`, `coupling-up`, `new-silencer`, `new-single-impl-trait`, `new-unreferenced`, `new-orphan`.

## Calibration

- **Scale.** Every score is a percentile within the repo, so a "hotspot" means hot for this codebase. There are no absolute thresholds to tune per project.
- **Memory.** `accepted.json` stores refuted leads by a stable key. When the user disagrees with a verdict, record it there rather than arguing twice.
- **Knobs.** In `.slopgraph/config.json`: `exclude` (path regexes), `aux_crates`, `rust_test_cfgs` (cfgs that mean non-product code), `dup_min_tokens`, `dup_threshold`, `per_kind`, `cochange_min`, `allow_min`, `churn_months`, `fail_on`. If a whole kind is noisy for this repo, raise its threshold. Don't ignore it silently.

## Limits to state when relevant

The Rust parser reads tokens and brace structure, not types. Trait dispatch, macro-generated items, and `include!`-heavy code are partly invisible. Dead-code detection counts names, so it misses uses through macros, FFI, and downstream crates. Wrapper detection only sees bodies that forward the same parameters. Treat the map as a list of places worth reading, not as findings. That is why tier 2 exists.
