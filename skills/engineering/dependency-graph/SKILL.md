---
name: "dependency-graph"
description: "Draw a codebase's real imports as layered cards, say what each file does, and block new tangles. Use for a dependency graph, architecture map, circular imports, or avoiding spaghetti code."
---

# Dependency graph

The spec graph shows what is planned. This one shows what the code does: every module as a card in a layer, with a plain summary of what it does, and every import as a line down to what it needs.

One rule keeps code untangled: **a module may reach down or sideways, never up, and never in a circle.** An import that breaks it is a tangle. `depgraph.json` at the repo root holds the layers and the tangles that already exist; everything else is read from the source, so the picture can't drift. Never edit the generated page.

`SKILL_DIR` is the folder holding this file. It needs `scripts/dep_graph.py`, `scripts/imports.py`, `assets/page.html` and `assets/Shupp.otf`. If they are missing, only this file was installed. Look for the folder in the repo at `.claude/skills/dependency-graph`, then in the `shuppel/housefund` repository at the same path, and otherwise ask the person for it. Don't rebuild the tool from memory.

Python 3.9 or later and git, nothing else. Reads Rust, TypeScript, JavaScript and Python.

## Commands

Run from the repo root, or pass `--repo PATH` before the command.

| Command | What it does |
| - | - |
| `python3 SKILL_DIR/scripts/dep_graph.py show store` | What a module does and needs, what needs it, and how far a change reaches |
| `… check` | Exits 1 on a new tangle, a file with no layer, or a known tangle that is now fixed. Also names files with no summary, without failing |
| `… render [-o FILE]` | Writes the page, `depgraph.html` by default |
| `… init` | Drafts `depgraph.json` when there is none |
| `… baseline` | Rewrites the known tangles from today's code |

## While writing code

1. Before adding an import between modules, run `show` on both ends. If the import would climb, choose a cure below first.
2. Give each new file a layer in `depgraph.json`, by what it does, not by what makes the check pass.
3. Open each new file with a comment that says what it does (see Summaries). When a change alters what a file does, fix that comment too.
4. Run `check` before committing. Fix what it reports.
5. When you fix a known tangle, delete its line from `known`, so it can't come back unseen.

Never run `baseline`, add to `known`, or move a module to another layer to silence a failure. Those change the rule, so the person decides. Say which import, why it seems needed, and the cure you would try.

## Cures, smallest first

- **A shared type or helper lives too high.** Move it down to the lowest layer that uses it. This is the usual one, and it often clears several tangles at once: the page groups them by what they pull on.
- **A low module calls up to announce something.** Let the caller above do it, or pass the function in.
- **Two modules need each other.** Move the part they share into a third, below both. If they are never used apart, make them one module.

## Summaries

Each file's summary is the first two sentences of its own opening comment: `//!` in Rust, `//` or `/* */` in scripts, the docstring in Python. A blank line ends it, and a leading feature id such as `F12:` is dropped. A folder shows the comment in its `mod`, `lib`, `index` or `__init__` file. Nothing else stores summaries, so they can't disagree with the code.

Write for someone who knows the product but not the code. Say what the file does for the app, with a verb first, in one sentence. Leave out library names, acronyms and how it works; those go after a blank line.

- Weak: `SQLite storage: schema, idempotent migrations, settings.`
- Good: `Holds the database's main tables and updates them safely on each start.`

Read the file before you write its summary. Never guess from the name.

## Setting up a repo

1. Run `init`. It drafts one graph per language, with layers guessed from the imports and named `layer 0`, `layer 1` and so on.
2. Rewrite the draft. Read each file's opening comment, then name four to eight layers for what they do, listed top to bottom. Files in one big loop all land in one drafted layer; split them by the direction they should have.
3. Leave out build output and declaration-only files with `skip`. Give code that never imports each other, such as a server and its screens, a graph each.
4. Run `baseline`, then show the person the layers and the tangles. The layers are their call.
5. Offer to write the missing summaries. They are edits to source files, so in a shared repo ask first, and keep them in their own commit.
6. Ignore `depgraph.html` in git, and add `check` to whatever already runs before a merge, if they want it to block.

```json
{
  "name": "app",
  "graphs": [{
    "name": "server",
    "roots": ["server/src/"],
    "skip": ["server/src/generated/*"],
    "layers": [
      {"name": "handlers", "note": "Answers the screens", "files": ["server/src/handlers/"]},
      {"name": "storage", "note": "The database", "files": ["server/src/store.rs", "server/src/db_*.rs"]}
    ],
    "known": ["server/src/store.rs -> server/src/handlers/"]
  }]
}
```

The first pattern that matches a file wins. A pattern ending in `/` makes the whole folder one module, which suits a Rust folder whose `mod.rs` re-exports its files.

## The page

One tab per graph. Coral dashed lines are tangles; a coral dot marks a module that starts one. Structural lines leave out any import already implied by a longer path. The filter menu shows every line, or only tangles. Hovering a module shows its summary. Picking one lights its direct lines, keeps what it reaches, and lists the file and line of each import. The side panel has two views: every file's summary by layer, and an overview of the tangles grouped by what they pull on, the lines between layers, and the modules a change spreads furthest from. Search finds modules by name or by what their summary says.

Show the page as an artifact or attach the file, whichever the session allows.

## Reporting

Give modules, lines and tangles per graph, then the one move that would clear the most, with the files it touches. Don't recite the graph.

## Limits

It reads text, not types. It misses Rust macros, `#[path]` modules, `src/bin` crates that use `crate::`, renamed crates, aliases set only in a bundler's config or inherited through `extends`, Python imports made at run time, and calls over HTTP. It finds a workspace package's entry in `src/index` or `index`. An import it can't resolve is dropped, never guessed. For duplicates, dead code or hotspots, use slopgraph.