"""Reads the repo's files and proves that a quoted line is really in one of them."""

import fnmatch
import os
import re
import subprocess
from pathlib import Path

CODE = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".py", ".rs", ".go",
        ".rb", ".php", ".java", ".kt", ".cs", ".ex", ".exs"}
TEXT = CODE | {".sql", ".prisma", ".json", ".toml", ".yml", ".yaml", ".rules", ".conf", ".txt",
               ".mod", ".graphql", ".tf", ".env", ".cnf"}
NAMED = {"Gemfile", "Dockerfile"}
ALWAYS_SKIP = ["*node_modules/*", "*/dist/*", "*/build/*", "*/target/*", "*/vendor/*", "*.min.js",
               "*package-lock.json", "*.test.*", "*.spec.*", "*_test.*", "*/test_*", "test_*",
               "tests/*", "*/tests/*", "*/__tests__/*", "authgraph.json", "*/skills/*"]
BIGGEST = 2_000_000

SECRETS = re.compile(
    r"(eyJ[\w-]{8,}\.[\w-]+(?:\.[\w-]+)?"
    r"|sb_secret_\w+"
    r"|(?<=://)[^\s:/@'\"]+:[^\s@'\"]+(?=@)"
    r"|(?i:(?<=password )|(?<=identified by )|(?<=password=)|(?<=pwd: ))['\"][^'\"]*['\"])")


def natural(path):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", path)]


def redact(text):
    return SECRETS.sub("[hidden]", text)


class Repo:
    def __init__(self, root, skip=()):
        self.root = Path(root).resolve()
        self.skip = ALWAYS_SKIP + list(skip)
        self.every_path = sorted(self._list(), key=natural)
        self.paths = [p for p in self.every_path if self._wanted(p)]
        self._text = {}

    def _list(self):
        listed = subprocess.run(
            ["git", "-C", str(self.root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True, text=True)
        if listed.returncode == 0:
            return [p for p in set(listed.stdout.split("\0")) if p and (self.root / p).is_file()]

        found = []
        for folder, inside, names in os.walk(self.root):
            inside[:] = [d for d in inside if d not in {".git", "node_modules", "target", "dist"}]
            found += [(Path(folder) / n).relative_to(self.root).as_posix() for n in names]
        return found

    def _wanted(self, path):
        name = Path(path)
        readable = name.suffix in TEXT or name.name in NAMED or name.name.startswith(".env")
        skipped = any(fnmatch.fnmatch(path, s + "*" if s.endswith("/") else s) for s in self.skip)
        return readable and not skipped and (self.root / path).stat().st_size < BIGGEST

    def read(self, path):
        if path not in self._text:
            full = (self.root / path).resolve()
            inside = full.is_relative_to(self.root) and full.is_file()
            self._text[path] = full.read_text("utf-8", "replace") if inside else ""
        return self._text[path]

    def code(self):
        return [p for p in self.paths if Path(p).suffix in CODE]

    def matching(self, *patterns):
        return [p for p in self.paths if any(fnmatch.fnmatch(p, x) for x in patterns)]

    def spot(self, path, offset, text=None):
        """Evidence for the place `offset` characters into a file."""
        whole = self.read(path)
        line = whole.count("\n", 0, offset) + 1
        shown = text if text is not None else whole.splitlines()[line - 1].strip()
        return {"path": path, "line": line, "text": redact(shown)[:900]}

    def prove(self, at, quote):
        """Evidence for a quote, or None when the file no longer says it.

        The line in `at` only chooses between repeats, so facts survive code moving around.
        """
        path, _, hint = str(at).partition(":")
        words = str(quote or "").split()
        if not words:
            return None

        found = [m.start() for m in re.finditer(r"\s+".join(map(re.escape, words)), self.read(path))]
        if not found:
            return None

        wanted = int(hint) if hint.isdigit() else 1
        lines = [self.spot(path, start, " ".join(words)) for start in found]
        return min(lines, key=lambda spot: abs(spot["line"] - wanted))
