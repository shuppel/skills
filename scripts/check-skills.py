#!/usr/bin/env python3
"""Check that skills on disk, the plugin manifest and the READMEs agree.

Run from anywhere: python3 scripts/check-skills.py
Exits non-zero and lists every problem found. Standard library only.
"""

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILLS = REPO / "skills"


def frontmatter_value(text, key):
    """Return a top-level frontmatter value as written, or None if absent."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return None
    found = re.search(rf"^{key}:[ \t]*(.*)$", match.group(1), re.MULTILINE)
    return found.group(1).strip() if found else None


def skill_folders():
    return sorted(skill_md.parent for skill_md in SKILLS.glob("*/*/SKILL.md"))


def find_skills():
    """Map each skill's manifest path to its (bucket, name)."""
    skills = {}
    for folder in skill_folders():
        bucket = folder.parent.name
        skills[f"./skills/{bucket}/{folder.name}"] = (bucket, folder.name)
    return skills


def check_frontmatter():
    problems = []
    for folder in skill_folders():
        skill_md = folder / "SKILL.md"
        where = skill_md.relative_to(REPO)
        text = skill_md.read_text(encoding="utf-8")

        name = frontmatter_value(text, "name")
        if name is None:
            problems.append(f"{where}: no `name:` in frontmatter")
        elif name.strip("\"'") != folder.name:
            problems.append(f"{where}: name {name} does not match folder {folder.name}")
        if frontmatter_value(text, "description") is None:
            problems.append(f"{where}: no `description:` in frontmatter")
    return problems


def check_manifest(skills, listed):
    problems = [f"plugin.json: missing {path}" for path in sorted(set(skills) - listed)]
    problems += [f"plugin.json: lists {path}, which is not on disk" for path in sorted(listed - set(skills))]
    return problems


def check_readmes(skills):
    problems = []
    top_readme = (REPO / "README.md").read_text(encoding="utf-8")
    for path, (bucket, name) in sorted(skills.items()):
        if f"{path}/SKILL.md" not in top_readme:
            problems.append(f"README.md: no link to {path}/SKILL.md")

        bucket_readme = SKILLS / bucket / "README.md"
        if not bucket_readme.exists():
            problems.append(f"skills/{bucket}/README.md: missing")
        elif f"./{name}/SKILL.md" not in bucket_readme.read_text(encoding="utf-8"):
            problems.append(f"skills/{bucket}/README.md: no link to ./{name}/SKILL.md")
    return problems


def main():
    skills = find_skills()
    problems = check_frontmatter()

    try:
        manifest = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        print(f".claude-plugin/plugin.json: invalid JSON ({error})")
        return 1
    problems += check_manifest(skills, set(manifest.get("skills", [])))
    problems += check_readmes(skills)

    if problems:
        print("\n".join(problems))
        return 1
    print(f"ok: {len(skills)} skills, manifest and READMEs agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
