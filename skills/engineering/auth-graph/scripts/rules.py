"""Reads Firebase security rules: Firestore, Storage and Realtime Database."""

import re

VERBS = {"read": ["select"], "get": ["select"], "list": ["select"], "create": ["insert"],
         "update": ["update"], "delete": ["delete"], "write": ["insert", "update", "delete"]}
TOKEN = re.compile(
    r"(?P<comment>//[^\n]*|/\*.*?\*/)|match\s+(?P<path>/\S+)\s*\{"
    r"|function\s+(?P<function>\w+)\s*\([^)]*\)\s*\{(?P<body>[^}]*)\}"
    r"|allow\s+(?P<verbs>[\w\s,]+?)\s*(?::\s*if\s+(?P<condition>.*?))?;|(?P<open>\{)|(?P<close>\})", re.S)
TREE = re.compile(r'"\.(?P<verb>read|write)"\s*:\s*(?P<condition>"(?:[^"\\]|\\.)*"|true|false)'
                  r'|"(?P<path>[^"]+)"\s*:\s*\{|(?P<close>\})')


def read_rules(repo, path):
    """Returns the allow lines of one .rules file and the functions they call."""
    text, stack, allows, functions = repo.read(path), [], [], {}
    for token in TOKEN.finditer(text):
        if token["path"]:
            stack.append(token["path"])
        elif token["function"]:
            functions[token["function"]] = token["body"]
        elif token["open"]:
            stack.append("")
        elif token["close"]:
            del stack[-1:]
        elif token["verbs"]:
            verbs = [v for word in re.findall(r"\w+", token["verbs"]) for v in VERBS.get(word, [])]
            allows.append({"on": "".join(stack).replace("/databases/{database}/documents", "") or "/",
                           "verbs": sorted(set(verbs)), "condition": token["condition"] or "true",
                           "spot": repo.spot(path, token.start(), " ".join(token[0].split()))})
    return allows, functions


def read_tree(repo, path):
    """Returns the read and write lines of a Realtime Database rules file."""
    stack, allows = [], []
    for token in TREE.finditer(repo.read(path)):
        if token["path"]:
            stack.append(token["path"])
        elif token["close"]:
            del stack[-1:]
        else:
            condition = token["condition"].strip('"')
            if condition != "false":
                allows.append({"on": "/" + "/".join(stack[1:]), "verbs": VERBS[token["verb"]],
                               "condition": condition, "spot": repo.spot(path, token.start(), token[0])})
    return allows
