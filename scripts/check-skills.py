#!/usr/bin/env python3
"""Check that skills and rubrics on disk, the plugin manifest and the READMEs agree.

Run from anywhere: python3 scripts/check-skills.py
Exits non-zero and lists every problem found. Standard library only.
"""

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILLS = REPO / "skills"
RUBRICS = REPO / "rubrics"
TIERS = ["S", "A", "B", "C", "D", "F"]


def frontmatter_value(text, key):
    """Return a top-level frontmatter value as written, or None if absent."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return None
    found = re.search(rf"^{key}:[ \t]*(.*)$", match.group(1), re.MULTILINE)
    return found.group(1).strip() if found else None


def check_rubrics(problems):
    """Check each rubrics/<name>.md is well formed and listed in both READMEs."""
    if not RUBRICS.is_dir():
        return 0
    rubric_readme = RUBRICS / "README.md"
    if not rubric_readme.exists():
        problems.append("rubrics/README.md: missing")
    top_readme = (REPO / "README.md").read_text(encoding="utf-8")
    files = sorted(p for p in RUBRICS.glob("*.md") if p.name != "README.md")

    for path in files:
        rel = path.relative_to(REPO)
        text = path.read_text(encoding="utf-8")
        name = frontmatter_value(text, "name")
        if name is None:
            problems.append(f"{rel}: no `name:` in frontmatter")
        elif name.strip("\"'") != path.stem:
            problems.append(f"{rel}: name {name} does not match file name {path.stem}")
        if frontmatter_value(text, "description") is None:
            problems.append(f"{rel}: no `description:` in frontmatter")

        section = re.search(r"^## Criteria\n(.*?)(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
        if not section:
            problems.append(f"{rel}: no `## Criteria` section")
        else:
            criteria = re.split(r"^### ", section.group(1), flags=re.MULTILINE)[1:]
            if not criteria:
                problems.append(f"{rel}: no criteria (`### ` headings) under `## Criteria`")
            if criteria and not any(c.splitlines()[0].rstrip().endswith("(core)") for c in criteria):
                problems.append(f"{rel}: no criterion marked `(core)`")
            for criterion in criteria:
                title = criterion.splitlines()[0].strip()
                found = re.findall(r"^- \*\*([SABCDF])\*\* \S", criterion, re.MULTILINE)
                if found != TIERS:
                    problems.append(f"{rel}: criterion '{title}' needs tiers {' '.join(TIERS)} in order, found {' '.join(found) or 'none'}")

        if f"./rubrics/{path.name}" not in top_readme:
            problems.append(f"README.md: no link to ./rubrics/{path.name}")
        if rubric_readme.exists() and f"./{path.name}" not in rubric_readme.read_text(encoding="utf-8"):
            problems.append(f"rubrics/README.md: no link to ./{path.name}")
    return len(files)


def main():
    problems = []
    on_disk = {}

    for skill_md in sorted(SKILLS.glob("*/*/SKILL.md")):
        folder = skill_md.parent
        bucket = folder.parent.name
        on_disk[f"./skills/{bucket}/{folder.name}"] = (bucket, folder.name)

        text = skill_md.read_text(encoding="utf-8")
        name = frontmatter_value(text, "name")
        if name is None:
            problems.append(f"{skill_md.relative_to(REPO)}: no `name:` in frontmatter")
        elif name.strip("\"'") != folder.name:
            problems.append(f"{skill_md.relative_to(REPO)}: name {name} does not match folder {folder.name}")
        if frontmatter_value(text, "description") is None:
            problems.append(f"{skill_md.relative_to(REPO)}: no `description:` in frontmatter")

    try:
        manifest = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        print(f".claude-plugin/plugin.json: invalid JSON ({error})")
        return 1
    listed = set(manifest.get("skills", []))
    for path in sorted(set(on_disk) - listed):
        problems.append(f"plugin.json: missing {path}")
    for path in sorted(listed - set(on_disk)):
        problems.append(f"plugin.json: lists {path}, which is not on disk")

    top_readme = (REPO / "README.md").read_text(encoding="utf-8")
    for path, (bucket, name) in sorted(on_disk.items()):
        if f"{path}/SKILL.md" not in top_readme:
            problems.append(f"README.md: no link to {path}/SKILL.md")
        bucket_readme = SKILLS / bucket / "README.md"
        if not bucket_readme.exists():
            problems.append(f"skills/{bucket}/README.md: missing")
        elif f"./{name}/SKILL.md" not in bucket_readme.read_text(encoding="utf-8"):
            problems.append(f"skills/{bucket}/README.md: no link to ./{name}/SKILL.md")

    rubric_count = check_rubrics(problems)

    if problems:
        print("\n".join(problems))
        return 1
    print(f"ok: {len(on_disk)} skills and {rubric_count} rubrics, manifest and READMEs agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
