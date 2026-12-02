# Adapter contract (adding TypeScript, Python, ...)

`slopgraph.py` is language-neutral. Everything language-specific lives in an adapter module next to it, registered in `ADAPTERS`. An adapter exposes two functions:

```python
def detect(repo: str) -> bool        # e.g. tsconfig.json / package.json, pyproject.toml / setup.py
def build(repo: str, config: dict) -> dict   # the IR below
```

Adapters should be stdlib-only (Python's `ast` is ideal for Python). For TypeScript, a small tokenizer in the style of `lang_rust.py` is enough: the core needs imports, function spans, and body tokens, not types.

## IR

```python
{
  "language": "rust",
  "crates": [{"name", "dir", "aux": bool}],           # packages/workspaces; aux = test/bench/example-only
  "crate_edges": [{"src", "dst", "dev": bool}],       # package -> package deps inside the repo
  "files": [{
      "path", "lang", "module",                       # module = '::'-joined logical path, root segment = package
      "crate", "kind",                                # kind: lib|bin|test|bench|example|build|orphan
      "is_test": bool, "loc": int,
      "allow": {"dead_code": 2, ...}                  # lint silencers by name (see analogs below)
  }],
  "edges": [{"src", "dst", "refs": int, "lines": [int]}],  # file -> file, resolved internal references only
  "ext_refs": {path: {"extpkg": count}},
  "fns": [{
      "id",                                           # stable: "<path>::<Owner>::<name>[#n]"
      "file", "name", "owner", "trait", "in_trait_def": bool, "vis",
      "line", "end", "len", "params": int, "has_self": bool,
      "is_test": bool, "attrs": [str], "module",
      "cc": int, "depth": int, "ntok": int,
      "swallow": {"unwrap", "expect", "let_underscore", "ok_discard", "stub", "lock_unwrap", "clone"},
      "shingles": set[int],                           # 5-token shingles of the normalized body (stable hash, e.g. crc32)
      "fp": str,                                      # hash of the full normalized body
      "wrapper": None | {"callee", "receiver", "kind", "nargs"}  # kind: alias|self_alias|field_delegate|trait_delegate
  }],
  "traits": [{"name", "file", "line", "vis", "is_test"}],     # interfaces / ABCs / protocols
  "impls":  [{"trait", "type", "file", "line", "is_test", "blanket": bool}],
  "items":  [{"kind", "name", "file", "line", "vis", "is_test", "owner", "attrs"}],
  "ident_counts": Counter,                            # every identifier token in the repo (for dead-code)
  "doc_ident_counts": Counter                         # identifiers inside doc comments / docstrings
}
```

Rules that keep the core honest:
- **Resolve or drop.** Only emit an edge when the import resolves to a file in the repo. Never guess.
- **Test code is data, not product.** Mark it `is_test`. The core excludes it from graph metrics and slop leads but counts its identifiers as references.
- **Normalize like the Rust adapter.** Rename lowercase value-position identifiers by position. Keep member, method, and module names. Collapse literals.
- **Stable ids and hashes.** Use crc32 or sha1, never Python's salted `hash()`, so baselines from different runs compare.

## Language analogs

| Concept | Rust | TypeScript | Python |
| - | - | - | - |
| module | `mod` tree | file (barrel `index.ts` = facade) | file/package (`__init__.py` = facade) |
| edge | `use`, `crate::` paths | relative imports, `tsconfig` `paths` | `import` / `from . import` |
| trait / impl | `trait` / `impl X for Y` | `interface` / `implements`, abstract class | `ABC`/`Protocol` / subclass |
| swallow | `unwrap`, `let _ =`, `.ok();` | empty `catch {}`, `catch (e) {}` with no rethrow, `as any`, `!` non-null | `except: pass`, bare `except Exception`, `contextlib.suppress(Exception)` |
| stub | `todo!()` | `throw new Error("not implemented")` | `raise NotImplementedError`, `pass` bodies |
| silencer | `allow(dead_code)` | `// @ts-ignore`, `eslint-disable` | `# type: ignore`, `# noqa`, `# pylint: disable` |
| test code | `cfg(test)`, `tests/` | `*.test.ts`, `__tests__/` | `test_*.py`, `tests/`, `conftest.py` |
