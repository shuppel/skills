# Lead kinds: what each measures and how to grill it

Each section gives what the script computes, what to check when grilling, the usual false positives, and the typical fix. Read only the section for the kind in front of you.

## Contents
- Spaghetti: CYC, SCC, HUB, HOT, CPX, CHG
- Slop: DUP, WRP, TRT, DEAD, ORPH, SWL, ALW
- Diff-only findings

---

## Spaghetti

### CYC: subsystem cycle
**Computed:** files are grouped into subsystems (crate plus top-level module, e.g. `tokio::runtime`). Edges are resolved `use` and path references. A reference to `facade::Item` is followed through `pub use` re-exports to the file that defines `Item`, so `mod.rs` facades don't hide cycles. Parent-to-child edges are excluded, because a parent declaring its children is containment. Strongly connected components of size 2 or more are cycles. Each cycle is layered with a greedy feedback-arc ordering (sinks to the bottom, sources to the top). Edges that point from a lower layer back up are **back edges**. Removing all of them would make the subsystems acyclic. Back edges that start in the bottom third of the layering ("foundations reaching up") are listed first, because a utility or shim module depending on the framework above it is the clearest layering bug. Edges into the top layer are often the framework's intended plug-in direction.
**Grill:**
- Open the cheapest back edges with `show`. Each `where` entry points at the exact referencing line.
- For each one, ask whether it is a type-only import (struct in a signature), a re-export, or a real call into higher-level behavior.
- Count how many back edges are real. One real upward call is a layering bug. Fifteen type imports is a vocabulary problem, usually fixed by moving the shared types down.
**False positives:** runtime and framework crates are often deliberately interdependent. Re-exports that make a public path stable look like dependencies.
**Fix:** move the shared type or helper down to the lower layer, or invert the dependency with a trait or callback the lower layer owns.

### SCC: file cycle
**Computed:** the same as CYC, at file level. Sibling-only cycles (every file in one module) and cycles where every back edge has 1 or 2 refs get specific defenses.
**Grill:** is the cycle between siblings sharing private types (local, cheap), or across modules (architectural)? Big SCCs (10+ files) usually have one or two hub files pulling everything in. Find them by looking at which files recur in the back edges.
**False positives:** `mod.rs` plus its children exchanging private types.
**Fix:** extract the shared types into their own file that both sides import.

### HUB: god-module candidate
**Computed:** fan-in at p90 or above, fan-out at p90 or above, LOC at p75 or above, and at least 5 each way.
**Grill:** is this a facade (`mod.rs` re-exporting with little logic) or a file doing several jobs? Skim its `use` list and function names. Clusters of imports that serve disjoint functions are the seams to split along.
**False positives:** facades, preludes, and the crate's central type (e.g. a `Handle`).
**Fix:** split along the import clusters, so each new file gets a coherent subset of the dependencies.

### HOT: hotspot
**Computed:** `pct(churn) * mean(pct(sum cyclomatic), pct(fan in+out), pct(LOC))`, with churn as commits touching the file in the last `churn_months`. Without git, the churn factor is 1. The cited line is the file's most complex function.
**Grill:** run `git log --oneline -15 -- <file>`. Do the commits say "fix", "revert", or "handle edge case" (pain), or "add feature" (growth)? Look at the cited function. Is the branching essential or accumulated special cases?
**False positives:** active feature work, and mechanical churn such as renames or lint sweeps.
**Fix:** usually not a rewrite. Extract the most-edited function or the special-case branch that keeps changing.

### CPX: complex function
**Computed:** cyclomatic approximation (`if`, `while`, `for`, `loop`, match arms, `&&`, `||`) at the repo's p95 or above and at least 10. Ranked by complexity times (1 + the file's hotspot score).
**Grill:** are the branches distinct states of a state machine (fine, often unavoidable in poll code) or near-identical blocks with small variations (slop)? Is nesting depth driven by error handling that `?` could flatten?
**Fix:** named helper per state, or a table-driven approach for repeated variations.

### CHG: hidden coupling
**Computed:** two files changed together in at least `cochange_min` commits, covering at least 50% of the less-churned file's commits, with no import edge either way.
**Grill:** read the two files' module docs. Is there a shared concept (a protocol, a format, two implementations of one algorithm) without a shared home? Parallel implementations, such as a `time` and a `time_alt` module, often show up here and in DUP at the same time.
**False positives:** platform variants (unix/windows), and encode/decode pairs with an intentional mirror structure.
**Fix:** a shared module or trait for the common concept, or a test that pins the two in sync.

---

## Slop

### DUP: near-duplicate functions
**Computed:** function bodies of at least `dup_min_tokens` tokens are normalized. Lowercase identifiers in value position (locals, params, match captures) are renamed by position, and literals are collapsed, while method, field, path, and macro names keep their spelling. The script then compares 5-token shingles. Pairs with Jaccard at or above `dup_threshold` are clustered. "Identical after renaming locals" means the normalized bodies match exactly.
**Grill:**
- `show` prints each member. Diff them mentally. What actually differs?
- If only types or field names differ, it is extractable (generic helper, macro, or shared private fn).
- If the differences are semantic (different error handling, different ordering), the duplication may be honest. Then the question becomes whether a bug fix to one would need to be made to the other. If yes, it is still a risk.
- AI-slop signature: one copy has comments or variable names that look regenerated, or one copy has `unwrap()` where the other propagates errors.
**False positives:** the same trait method implemented per type (often fine, sometimes macro-worthy), platform alternatives (same name and owner in files whose paths say `unix`, `windows`, `stub`, `loom`, and so on; the script demotes these), and per-type impls kept separate on purpose to avoid generic bloat.
**Strong signal:** "member files changed together in N commits" means fixes are already being applied to every copy by hand.
**Fix:** extract it, and name which copy becomes canonical.

### WRP: pass-through wrapper / wrapper chain
**Computed:** a body that is a single call forwarding exactly the function's own parameters, optionally followed by `?`, `.await`, or `.into()`. Trait-impl delegation and `self.field.method()` forwarding (newtypes) are counted as context but are not leads. Constructors and std conversion idioms (`default`, `from`, `into`, ...) are excluded. A chain is a wrapper whose callee is another wrapper, resolved by unique name.
**Grill:** does the layer add anything: visibility narrowing, a stable public name over a private implementation, a feature gate, documentation, a type change, a test seam? Grep the callers. If every caller could call the target directly with no loss, it is slop. Chains are almost always slop: two layers that both add nothing.
**False positives:** public API aliases kept for compatibility (look for `#[deprecated]` or doc comments saying so), `#[inline]` shims over platform code, and feature-gated seams where the same function exists twice in one file (a real version and a stub). The script flags the last case as a specific defense.
**Fix:** inline it at the callers and delete the layer. For a public alias, deprecate it first.

### TRT: single-impl trait
**Computed:** a trait defined once in the workspace with exactly one non-test, non-blanket impl. Ambiguous names (several traits with one name, e.g. private `Sealed`) are skipped.
**Grill:** is the trait used as `dyn Trait` or as a generic bound somewhere it matters? Does a test implement it (test seam)? Is it public in a library (user extension point)? Is the impl for a type from another crate? Then it is an extension trait, which Rust requires for adding methods to foreign types, and the script notes it. A private trait with one impl on a local type and no generic use is ceremony.
**Fix:** replace it with inherent methods on the single type.

### DEAD: unreferenced item
**Computed:** a function, type, const, static, macro, or trait whose name appears nowhere else in the workspace (code, tests, examples, benches, doc comments). Trait-impl methods, `main`, and `#[no_mangle]`/`#[test]`/proc-macro items are excluded. Private items rank above public ones. Items carrying `#[allow(dead_code)]`, or living in a file with an inner `#![allow(dead_code/unused*)]`, rank highest, since a silenced dead-code warning is a classic slop pattern.
**Grill:** grep the bare name across the repo, including build scripts, strings, and other languages. For a public item in a library, check whether the docs list it as API. Unused public API is a needs-human question about the API surface, not slop by itself.
**Fix:** delete it, and remove the `allow` along with it.

### ORPH: orphan file
**Computed:** a `.rs` file under a crate that no `mod` declaration, `#[path]`, or `include!` reaches from any crate root.
**Grill:** check `build.rs`, macros that construct paths, and `include_str!`. If none of those reach it, it is never compiled.
**Fix:** delete it, or wire it in.

### SWL: error swallowing and panics
**Computed:** per-function counts of `.unwrap()`, `.expect(`, `let _ =`, `.ok();` (statement-level discard), and `todo!`/`unimplemented!`, in non-test code. Files are ranked by count times density percentile. `lock().unwrap()` is counted separately because the poison convention makes it common and usually acceptable.
**Grill:** for each unwrap in the cited functions, ask whether it can fail at runtime given the inputs. An invariant proven a few lines above is fine. One that depends on I/O, user input, or another thread is not. Each `let _ =` on a `Result` is a dropped error: is losing it really fine?
**Fix:** propagate with `?`, or replace with an `expect` that explains the invariant. Log any dropped errors that matter.

### ALW: lint silencers
**Computed:** files with at least `allow_min` `allow(dead_code)` / `allow(unused*)` attributes, counted per attribute including inside `cfg_attr`.
**Grill:** is each silencer tied to a specific `cfg` combination (e.g. `cfg_attr(not(feature = "x"), allow(dead_code))`), or a blanket on a module or item that hides unused code everywhere? Blanket silencers on new code are a strong AI-slop tell.
**Fix:** remove the silencer and delete what it was hiding, or scope it with `cfg_attr`.

---

## Diff-only findings

| kind | blocking by default | meaning |
| - | - | - |
| `new-cycle` | yes | the change created a file cycle or grew/created a subsystem cycle |
| `new-dup` | yes | a function in the change joins a duplicate cluster |
| `cycle-tangle` | no | a new edge inside a cycle that already existed |
| `new-wrapper` | no | a new pass-through function |
| `more-swallowing` | no | a changed function gained unwrap/expect/`let _`/stubs |
| `complexity-up` | no | cyclomatic +5 on an existing function, or a new function at 15 or more |
| `coupling-up` | no | a file's fan-out grew by 3 or more |
| `new-silencer` | no | new `allow(dead_code/unused*)` |
| `new-single-impl-trait`, `new-unreferenced`, `new-orphan` | no | new leads of those kinds in changed files |

Change the blocking set with `--fail-on` or `fail_on` in the config.
