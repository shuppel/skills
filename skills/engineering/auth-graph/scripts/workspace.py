"""Splits a repo into its apps and shared packages, and works out which database each one uses."""

import fnmatch
import json
import posixpath
import re

from sources import CODE

MANIFESTS = {"package.json", "Cargo.toml", "pyproject.toml", "go.mod", "Gemfile", "composer.json",
             "pom.xml", "build.gradle", "build.gradle.kts", "mix.exs", "requirements.txt",
             "wrangler.toml", "Dockerfile"}
GENERIC = {"", "postgres", "mysql", "test", "db", "database", "app", "mydb", "dev", "development"}
IMPORT = re.compile(r"(?:from|import|require\(|mod)\s*\(?['\"](\.\.?/[^'\"]+)['\"]")
CONNECTION = re.compile(
    r"(?P<kind>postgres(?:ql)?|mysql|mongodb|redis)(?:\+\w+)?://(?:[^\s/@'\"]*@)?(?P<host>[\w.-]+(?::\d+)?)/(?P<name>[\w-]*)")


def folder_of(path):
    return posixpath.dirname(path) or "."


def inside(path, folder):
    return folder == "." or path == folder or path.startswith(folder + "/")


class Slice:
    """The part of a repo that belongs together, read through the same methods as the whole."""

    def __init__(self, repo, keep):
        self.repo, self.root = repo, repo.root
        self.paths = [p for p in repo.paths if keep(p)]
        self.every_path = [p for p in repo.every_path if keep(p)]
        self.read, self.spot = repo.read, repo.spot

    def code(self):
        kept = set(self.paths)
        return [p for p in self.repo.code() if p in kept]

    def matching(self, *patterns):
        return [p for p in self.paths if any(fnmatch.fnmatch(p, x) for x in patterns)]


class Workspace:
    """Folders with their own manifest, and the lines that prove one uses another."""

    def __init__(self, repo, listed=None):
        self.repo = repo
        self.folders = self._folders(listed)
        self.names = self._short_names({f: n for n, f in (listed or {}).items()})
        self.links = {folder: self._links_from(folder) for folder in self.folders}
        self.connections = self._connections()

    def _folders(self, listed):
        if listed:
            return sorted({".", *listed.values()})

        coded = {folder_of(p) for p in self.repo.code()}
        found = {"."}
        for path in self.repo.paths:
            folder, name = folder_of(path), posixpath.basename(path)
            if (name in MANIFESTS or name.endswith(".csproj")) and any(inside(c, folder) for c in coded):
                found.add(folder)
        return sorted(found)

    def _short_names(self, chosen):
        """The last part of each folder's path, or all of it where that would be unclear."""
        last = {f: posixpath.basename(f) for f in self.folders}
        return {f: chosen.get(f) or ("app" if f == "." else
                f if list(last.values()).count(last[f]) > 1 or last[f] == "app" else last[f]) for f in self.folders}

    def owner(self, path):
        return max((f for f in self.folders if inside(path, f)), key=lambda f: -1 if f == "." else len(f))

    def files(self, folder):
        return Slice(self.repo, lambda path: self.owner(path) == folder)

    def _manifest_name(self, folder):
        for file, pattern in (("package.json", None), ("Cargo.toml", r'^\s*name\s*=\s*"([^"]+)"'),
                              ("pyproject.toml", r'^\s*name\s*=\s*"([^"]+)"'), ("go.mod", r"^module\s+(\S+)")):
            path = posixpath.normpath(f"{folder}/{file}")
            if path not in self.repo.paths:
                continue
            text = self.repo.read(path)
            if pattern is None:
                try:
                    return json.loads(text).get("name")
                except (json.JSONDecodeError, AttributeError):
                    return None
            match = re.search(pattern, text, re.M)
            return match and match[1]
        return None

    def _links_from(self, folder):
        """Other folders this one depends on, each with the line that says so."""
        found, own = {}, self.files(folder)
        named = {f: self._manifest_name(f) for f in self.folders if f not in (folder, ".")}

        for path in own.matching("*package.json", "*Cargo.toml", "*pyproject.toml", "*go.mod"):
            text = own.read(path)
            for other, name in named.items():
                if not name:
                    continue
                shape = (rf'"{re.escape(name)}"\s*:' if path.endswith(".json") else
                         rf'^(?!\s*(?:name|module)\b).*(?<![\w/-]){re.escape(name)}(?![\w/-])')
                match = re.search(shape, text, re.M)
                if match:
                    found.setdefault(other, own.spot(path, match.start()))

        for path in own.code():
            for match in IMPORT.finditer(own.read(path)):
                target = posixpath.normpath(posixpath.join(folder_of(path), match[1]))
                other = self.owner(target)
                if other not in (folder, ".") and not target.startswith(".."):
                    found.setdefault(other, own.spot(path, match.start()))
        return found

    def uses(self, folder):
        """Every folder reached through links, nearest first, each with the first line of the way there."""
        reached, waiting = {}, [(f, s) for f, s in self.links[folder].items()]
        while waiting:
            other, spot = waiting.pop(0)
            if other not in reached and other != folder:
                reached[other] = spot
                waiting += [(f, spot) for f in self.links[other]]
        return reached

    def shared(self):
        return {f for links in self.links.values() for f in links}

    def apps(self):
        return [f for f in self.folders if f not in self.shared()]

    def _connections(self):
        """Database addresses written in env and compose files, by the folder they are for."""
        found = []
        for path in self.repo.matching("*.env*", "*compose*.y*ml"):
            text = self.repo.read(path)
            blocks = self._compose_services(path) if path.endswith("ml") else [(self.owner(path), 0, text)]
            for folder, start, block in blocks:
                for match in CONNECTION.finditer(block):
                    host, name = match["host"], match["name"]
                    if re.match(r"localhost|127\.0\.0\.1", host) and name in GENERIC:
                        continue
                    kind = "postgres" if match["kind"].startswith("postgres") else match["kind"]
                    found.append({"folder": folder, "kind": kind, "address": f"{host}/{name}",
                                  "name": name, "spot": self.repo.spot(path, start + match.start())})
        return found

    def _compose_services(self, path):
        text, blocks = self.repo.read(path), []
        section = re.search(r"^services:\s*\n(?P<body>(?:[ \t]+.*\n?|\s*\n)*)", text, re.M)
        if not section:
            return blocks
        for match in re.finditer(r"^(?P<indent> {2,4}|\t)[\w.-]+:\s*\n(?:(?P=indent)[ \t]+.*\n?|\s*\n)*",
                                 section["body"], re.M):
            built = re.search(r"(?:build|context):\s*['\"]?(\.[^\s'\"]*)", match[0])
            if built:
                folder = posixpath.normpath(posixpath.join(folder_of(path), built[1]))
                blocks.append((self.owner(folder + "/x"), section.start("body") + match.start(), match[0]))
        return blocks
