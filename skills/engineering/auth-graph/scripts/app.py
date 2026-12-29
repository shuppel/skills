"""Finds the places in app code that a person has to read: roles, guards and routes."""

import re
from collections import Counter
from pathlib import Path

LIST = r"(?:['\"`][\w:.-]+['\"`]\s*(?:::\s*\w+\s*)?(?:,\s*)?)+"
ROLE_TESTS = [
    rf"\brole\b['\")\]]*\s*(?:::\s*\w+\s*)?(?P<op>===?|=|!==?|<>|\bnot\s+in\b|\bin\b)\s*(?:any\s*)?[\(\[]*\s*(?:array\s*\[)?(?P<names>{LIST})",
    rf"\bselect\s+[\w.]*\brole\b[^;]*?\)\s*(?P<op>=|\bin\b|<>)\s*\(?\s*(?P<names>{LIST})",
    rf"\b(?!create|drop|alter)\w*(?:[rR]ole|ROLE)s?\w*\(\s*(?:[^()'\"`]*,\s*)?\[?\s*(?P<names>{LIST})",
    rf"\[\s*(?P<names>{LIST})\]\s*\.includes\(\s*[\w.?!]*role\b",
]
ROLE_DECLARED = re.compile(
    r"\b(?:enum|type|const|class)\s+(\w*[rR]ole\w*)\b(?:\s+as\s+enum)?[^{=(\n]*[=({:]+(?P<body>[^;})]{1,600})", re.S)

# Words that follow `role` in chat messages and page markup, where they grant nothing.
NOT_ACCESS = {"assistant", "system", "tool", "function", "button", "dialog", "alert", "status", "tab",
              "tablist", "tabpanel", "menu", "menuitem", "img", "list", "listitem", "listbox", "option",
              "navigation", "main", "region", "group", "presentation", "none", "switch", "checkbox",
              "combobox", "search", "link", "heading", "progressbar", "separator", "tooltip", "log",
              "banner", "radio", "radiogroup", "slider", "textbox", "article", "grid", "row", "cell"}

GUARD = re.compile(
    r"\b(?:require|ensure|assert|verify|check|with|only|use)_?(?:auth\w*|admin|roles?|user|session|login|"
    r"permissions?|owner|access)\b|\bis_?(?:admin|owner|authenticated|staff|superuser)\b|"
    r"\bhas_?(?:role|permission|access)\b|\bgetServerSession\b|\bcurrentUser\b|\bcurrent_user\b|"
    r"\bauth\.(?:getUser|getClaims|getSession|protect)\b|\bjwtVerify\b|\bverifyIdToken\b|"
    r"\b(?:clerk|auth)Middleware\b|@login_required|\bpermission_classes\b|\bcanActivate\b|\bUseGuards\b",
    re.I)

ROUTES = [
    re.compile(r"(?<!@)\b\w*(?:app|router|server|route)s?\.(get|post|put|patch|delete|all)\(\s*['\"`](/[^'\"`]*)", re.I),
    re.compile(r"@\w+\.(get|post|put|patch|delete|route)\(\s*['\"](/[^'\"]*)", re.I),
    re.compile(r"#\[(get|post|put|patch|delete)\(\s*\"(/[^\"]*)"),
    re.compile(r"\.()route\(\s*\"(/[^\"]*)"),
    re.compile(r"\b()(?:HandleFunc|Handle)\(\s*\"([^\"]*/[^\"]*)"),
]
NAMED = [
    ("RPC", re.compile(r"\b(\w+)\s*:\s*\w*[pP]rocedure\b")),
    ("CONVEX", re.compile(r"\bexport\s+const\s+(\w+)\s*=\s*(?:query|mutation|action|httpAction)\(")),
    ("ANY", re.compile(r"\b(?:re_)?path\(\s*r?['\"]([^'\"]*)['\"]\s*,")),
]
FILE_METHOD = re.compile(r"\bexport\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE)\b")
ACTION = re.compile(r"\bexport\s+(?:default\s+)?(?:async\s+function\s+(\w+)|const\s+(\w+)\s*=\s*async)")
CLIENT_TABLE = re.compile(r"(?<!storage)(?<!Array)(?<!Buffer)\s*\.from\(\s*['\"](\w+)['\"]\s*\)")


def words(names):
    return [n for n in re.findall(r"['\"`]([\w:.-]+)['\"`]", names) if n.lower() not in NOT_ACCESS]


def roles_tested(text, allowing=False):
    """Role names a piece of code compares against; with `allowing`, leaves out "is not" tests."""
    found = []
    for test in ROLE_TESTS:
        for match in re.finditer(test, text, re.I | re.S):
            operator = (match.groupdict().get("op") or "=").lower()
            if allowing and (operator[0] in "!<" or operator.startswith("not")):
                continue
            found += [(name, match.start("names")) for name in words(match["names"])]
    return found


def role_words(repo):
    """Every role-like name in the code, with each place it appears."""
    found = {}
    for path in repo.code() + repo.matching("*.sql", "*.prisma"):
        text = repo.read(path)
        places = roles_tested(text)
        for declared in ROLE_DECLARED.finditer(text):
            body = declared["body"]
            names = words(body) or re.findall(r"^\s*([A-Z]\w*)\b(?!\s*[:(])", body, re.M)
            places += [(name, declared.start()) for name in names]
        for name, offset in places:
            spot = repo.spot(path, offset)
            if spot not in found.setdefault(name, []):
                found[name].append(spot)
    return found


def guards(repo):
    found = {}
    for path in repo.code():
        for match in GUARD.finditer(repo.read(path)):
            found.setdefault(match[0], []).append(repo.spot(path, match.start()))
    return found


def routes(repo):
    """Every way in from outside that has a recognizable shape, with its place."""
    found = []
    for path in repo.code():
        text = repo.read(path)
        folder = _folder_route(path)
        if folder is not None:
            found += [(f"{m[1]} {folder}", repo.spot(path, m.start())) for m in FILE_METHOD.finditer(text)]
        elif "/pages/api/" in f"/{path}":
            address = re.sub(r"(/index)?\.\w+$", "", f"/{path}".split("/pages", 1)[1])
            default = re.search(r"\bexport\s+default\b", text)
            found += [(f"ANY {address}", repo.spot(path, default.start()))] if default else []
        elif re.search(r"(^|/)supabase/functions/[^_/][^/]*/index\.ts$", path):
            start = re.search(r"\b(?:Deno\.)?serve\(|\bexport\s+default\b", text)
            found += [(f"ANY /functions/v1/{path.split('/')[-2]}", repo.spot(path, start.start()))] if start else []
        elif re.match(r"\s*(?:/\*.*?\*/\s*|//[^\n]*\n\s*)*['\"]use server['\"]", text, re.S):
            found += [(f"ACTION {m[1] or m[2]}", repo.spot(path, m.start())) for m in ACTION.finditer(text)]

        for shape in ROUTES:
            for match in shape.finditer(text):
                method = match[1].upper().replace("ROUTE", "") or "ANY"
                found.append((f"{method} {match[2]}", repo.spot(path, match.start(2))))
        for label, shape in NAMED:
            found += [(f"{label} {m[1]}", repo.spot(path, m.start())) for m in shape.finditer(text)]
    return _told_apart(found)


def _told_apart(found):
    """Gives routes that share a name their file, then a number, so none can stand in for another."""
    shared = {name for name, count in Counter(name for name, _ in found).items() if count > 1}
    named = [(f"{name} ({spot['path']})" if name in shared else name, spot) for name, spot in found]
    seen, unique = Counter(), []
    for name, spot in named:
        seen[name] += 1
        unique.append((f"{name} #{seen[name]}" if seen[name] > 1 else name, spot))
    return unique


def _folder_route(path):
    """The address of a Next.js or SvelteKit route file, or None for any other file."""
    match = re.search(r"(?:^|/)(?:app|routes)(/.*)?/\+?(?:route|server)\.[jt]s$", path)
    if not match:
        return None
    return re.sub(r"/\([^/]+\)", "", match[1] or "") or "/"


def client_tables(repo):
    """Tables that browser-style database calls name, with the first place each appears."""
    found = {}
    for path in repo.code():
        if Path(path).suffix in {".py", ".rs", ".go", ".java", ".php"}:
            continue
        for match in CLIENT_TABLE.finditer(repo.read(path)):
            found.setdefault(match[1], repo.spot(path, match.start(1)))
    return found
