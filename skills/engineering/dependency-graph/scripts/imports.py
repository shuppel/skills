"""Read imports from source text: Rust, TypeScript, JavaScript and Python, no build needed.

Every import resolves to a file in the repo or is dropped, so the graph can miss
a line but never invents one.
"""
import ast
import json
import posixpath
import re
import sys

RUST = (".rs",)
SCRIPT = (".ts", ".tsx", ".mts", ".js", ".jsx", ".mjs", ".cjs")
PYTHON = (".py",)
CODE = RUST + SCRIPT + PYTHON
MANIFESTS = ("Cargo.toml", "package.json", "tsconfig.json", "jsconfig.json")

RUST_NOISE = re.compile(
    r'//[^\n]*|/\*.*?\*/|b?r(?P<h>#*)".*?"(?P=h)|b?"(?:\\.|[^"\\])*"|b?\'(?:\\[^\']+|[^\'\\])\'', re.S)
SCRIPT_NOISE = re.compile(
    r'(?P<drop>//[^\n]*|/\*.*?\*/|`(?:\\.|[^`\\])*`)|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)

RUST_TEST = re.compile(r"#\[cfg\(test\)\]\s*(?:#\[[^\]]*\]\s*)*(?:pub\s+)?mod\s+\w+\s*\{")
RUST_USE = re.compile(r"\buse\s+([^;]+);")
RUST_PATH = re.compile(r"(?<![\w:])(\w+(?:::\w+)+)")

SCRIPT_IMPORT = re.compile(
    r"""\b(?:import|export)\s+(?P<type>type\s+(?!from\b))?[\w$*{][^'";]*?\bfrom\s*['"](?P<from>[^'"\n]+)['"]"""
    r"""|\b(?:import\s*\(?|require\s*\()\s*['"](?P<bare>[^'"\n]+)['"]""")


def blank(text):
    """Spaces in place of text, keeping its newlines so line numbers hold."""
    return re.sub(r"[^\n]", " ", text)


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


# ------------------------------------------------------------------- Rust

def without_tests(code):
    """Blank every `#[cfg(test)] mod … { }`: tests may reach anywhere."""
    while found := RUST_TEST.search(code):
        depth, end = 1, found.end()
        while depth and end < len(code):
            depth += {"{": 1, "}": -1}.get(code[end], 0)
            end += 1
        code = code[:found.start()] + blank(code[found.start():end]) + code[end:]
    return code


def use_paths(tree, prefix=()):
    """`a::{b, c::D as E}` → (a, b), (a, c, D)."""
    head, brace, rest = tree.partition("{")
    path = prefix + tuple(re.findall(r"\w+|\*", head.split(" as ")[0]))
    if not brace:
        yield path
        return

    depth, start = 0, 0
    inner = rest[:rest.rindex("}")]
    for i, char in enumerate(inner + ","):
        depth += {"{": 1, "}": -1}.get(char, 0)
        if char == "," and depth == 0:
            if inner[start:i].strip():
                yield from use_paths(inner[start:i], path)
            start = i + 1


class RustCrates:
    """Which file holds each module: (crate, module path) → file."""

    def __init__(self, files, read):
        self.home, self.files, self.names = {}, {}, set()
        manifests = {posixpath.dirname(f): read(f) for f in files if posixpath.basename(f) == "Cargo.toml"}
        for folder, manifest in manifests.items():
            package = re.search(r'\[package\][^\[]*?^name\s*=\s*"([^"]+)"', manifest, re.S | re.M)
            if package:
                self._add_crate(folder, package[1].replace("-", "_"), files)

    def _add_crate(self, folder, name, files):
        self.names.add(name)
        source = posixpath.join(folder, "src") + "/"
        # lib.rs sorts before main.rs, so a crate with both is known by its library.
        for file in sorted(f for f in files if f.startswith(source) and f.endswith(RUST)):
            path = tuple(file[len(source):-3].split("/"))
            if path[-1] in ("mod", "lib", "main"):
                path = path[:-1]
            self.home[file] = (name, path)
            self.files.setdefault((name, path), file)

    def resolve(self, file, path):
        crate, here = self.home[file]
        first, rest = path[0], path[1:]
        if first == "crate" and here[:1] == ("bin",):
            return None  # each file in src/bin is a crate of its own
        elif first == "crate":
            base = ()
        elif first in ("self", "super"):
            base = here
            while first == "super" or rest[:1] == ("super",):
                base = base[:-1]
                if first != "super":
                    rest = rest[1:]
                first = "self"
        elif (crate, here + (first,)) in self.files:
            base, rest = here, path
        elif first in self.names:
            crate, base = first, ()
        else:
            return None

        full = base + rest
        for end in range(len(full), -1, -1):
            if (crate, full[:end]) in self.files:
                return self.files[crate, full[:end]]
        return None

    def imports(self, file, text):
        if file not in self.home:
            return
        code = without_tests(RUST_NOISE.sub(lambda m: blank(m[0]), text))

        for use in RUST_USE.finditer(code):
            for path in use_paths(use[1]):
                if path and (target := self.resolve(file, path)):
                    yield target, line_of(code, use.start()), False

        body = RUST_USE.sub(lambda m: blank(m[0]), code)
        for found in RUST_PATH.finditer(body):
            if target := self.resolve(file, tuple(found[1].split("::"))):
                yield target, line_of(body, found.start()), False


# ------------------------------------------------- TypeScript and JavaScript

def loose_json(text):
    """tsconfig.json as people write it, with comments and trailing commas."""
    code = SCRIPT_NOISE.sub(lambda m: "" if m["drop"] else m[0], text)
    try:
        found = json.loads(re.sub(r",(?=\s*[}\]])", "", code))
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


class ScriptNames:
    """What an import that isn't a relative path stands for: a tsconfig alias or a workspace package."""

    def __init__(self, files, read):
        self.aliases, self.packages = {}, {}
        for file in files:
            folder, name = posixpath.split(file)
            if name in ("tsconfig.json", "jsconfig.json"):
                options = loose_json(read(file)).get("compilerOptions") or {}
                base = posixpath.join(folder, options.get("baseUrl", "."))
                self.aliases[folder] = [(alias, [posixpath.join(base, t) for t in targets])
                                        for alias, targets in (options.get("paths") or {}).items()]
            elif name == "package.json" and (package := loose_json(read(file)).get("name")):
                self.packages[package] = folder

    def paths(self, file, spec):
        """Every repo path the import could mean, likeliest first."""
        folder = posixpath.dirname(file)
        while folder not in self.aliases and folder:
            folder = posixpath.dirname(folder)
        for alias, targets in self.aliases.get(folder, []):
            before, star, after = alias.partition("*")
            if spec == alias:
                yield from targets
            elif star and spec.startswith(before) and spec.endswith(after):
                yield from (t.replace("*", spec[len(before):len(spec) - len(after)]) for t in targets)

        for package, home in self.packages.items():
            if spec == package or spec.startswith(package + "/"):
                inside = spec[len(package) + 1:] or "index"
                yield from (posixpath.join(home, "src", inside), posixpath.join(home, inside))


def resolve_script(file, spec, files, names):
    if spec.startswith("."):
        return script_file(posixpath.join(posixpath.dirname(file), spec), files)
    return next(filter(None, (script_file(path, files) for path in names.paths(file, spec))), None)


def script_file(path, files):
    path = posixpath.normpath(path)
    stem = re.sub(r"\.[mc]?jsx?$", "", path)
    candidates = [path, *(base + end for base in (stem, path) for end in SCRIPT),
                  *(f"{path}/index{end}" for end in SCRIPT)]
    return next((c for c in candidates if c in files and c.endswith(SCRIPT)), None)


def script_imports(file, text, files, names):
    code = SCRIPT_NOISE.sub(lambda m: blank(m[0]) if m["drop"] else m[0], text)
    for found in SCRIPT_IMPORT.finditer(code):
        if target := resolve_script(file, found["from"] or found["bare"], files, names):
            yield target, line_of(code, found.start()), bool(found["type"])


# ----------------------------------------------------------------- Python

def python_file(path, files):
    return next((c for c in (f"{path}.py", f"{path}/__init__.py") if c in files), None)


def python_roots(file, files):
    """Folders an absolute import may start from: those above the file that aren't packages themselves."""
    folder, above = posixpath.dirname(file), []
    while folder:
        above.append(folder)
        folder = posixpath.dirname(folder)
    return [r for r in ("", "src", *reversed(above)) if posixpath.join(r, "__init__.py") not in files]


def python_imports(file, text, files):
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return
    standard = getattr(sys, "stdlib_module_names", ())
    roots = python_roots(file, files)

    def resolve(dotted, bases):
        path = dotted.replace(".", "/")
        return next(filter(None, (python_file(posixpath.join(base, path), files) for base in bases)), None)

    typing_only = {inner for node in ast.walk(tree)
                   if isinstance(node, ast.If) and ast.unparse(node.test).endswith("TYPE_CHECKING")
                   for branch in node.body for inner in ast.walk(branch)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            wanted, bases = [(alias.name, "") for alias in node.names], roots
        elif isinstance(node, ast.ImportFrom):
            wanted, bases = [(node.module or "", alias.name) for alias in node.names], roots
            if node.level:
                bases = [posixpath.normpath(posixpath.join(posixpath.dirname(file), *[".."] * (node.level - 1)))]
        else:
            continue
        for module, name in wanted:
            if bases is roots and module.split(".")[0] in standard:
                continue
            inner = ".".join(filter(None, (module, name)))
            if target := (name and resolve(inner, bases)) or resolve(module, bases):
                yield target, node.lineno, node in typing_only


# ------------------------------------------------------------- summaries

SCRIPT_OPENING = re.compile(r"\s*(?:#![^\n]*\n\s*|['\"]use \w+['\"];?\s*)*(/\*.*?\*/|(?://[^\n]*(?:\n|$)[ \t]*)+)", re.S)
RUST_OPENING = re.compile(r"\s*((?://!?(?!/)[^\n]*(?:\n|$))+)")
BOILERPLATE = re.compile(r"copyright|spdx-|licensed under|eslint|@ts-|prettier-ignore|<reference|@generated", re.I)
FEATURE_ID = re.compile(r"^[A-Z]{1,4}-?\d+(?:\s*[+/,]\s*[A-Z]{1,4}-?\d+)*(?::\s*|\s+(?=[A-Z]))")


def opening_comment(file, text):
    if file.endswith(PYTHON):
        try:
            return ast.get_docstring(ast.parse(text)) or ""
        except (SyntaxError, ValueError):
            return ""
    pattern = RUST_OPENING if file.endswith(RUST) else SCRIPT_OPENING
    while found := pattern.match(text):
        comment = re.sub(r"^[ \t]*(?://[!/]?|/\*[*!]?|\*(?!/)) ?|\s*\*/\s*$", "", found[1], flags=re.M)
        if not BOILERPLATE.search(comment):
            return comment
        text = text[found.end():]
    return ""


def summary(file, text):
    """What a file says it does: the first two sentences of its opening comment."""
    lines = []
    for line in opening_comment(file, text).strip().splitlines():
        if not line.strip() or (lines and line.startswith("  ")):
            break
        if re.search(r"\w", line):
            lines.append(line.strip())
    said = FEATURE_ID.sub("", " ".join(lines)).replace("`", "")
    said = " ".join(re.split(r"(?<=[.!?])\s+(?=[\"'`(A-Z])", said)[:2])
    return said[:1].upper() + said[1:]


def read_imports(files, read):
    """Yield (file, imported file, line, types only) for every import inside the repo."""
    known = set(files)
    crates, names = RustCrates(files, read), ScriptNames(files, read)
    for file in files:
        if file.endswith(RUST):
            found = crates.imports(file, read(file))
        elif file.endswith(SCRIPT):
            found = script_imports(file, read(file), known, names)
        elif file.endswith(PYTHON):
            found = python_imports(file, read(file), known)
        else:
            continue
        for target, line, types_only in found:
            if target != file:
                yield file, target, line, types_only
