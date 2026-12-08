"""Validate the SunAI bundle's discoverable skills and local Markdown links."""

from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
INLINE_LINK = re.compile(r"""\]\(\s*(?:<([^>\n]+)>|([^\s)]+))(?:\s+["'][^\n]*?["'])?\s*\)""")
REFERENCE_LINK = re.compile(r"^ {0,3}\[[^\]\n]+\]:[ \t]*(?:<([^>\n]+)>|([^\s]+))", re.MULTILINE)


def validate_skills(skills):
    problems = []
    for skill in skills:
        name = skill.parent.name
        lines = skill.read_text(encoding="utf-8").splitlines()
        if len(lines) < 4 or not (
            lines[0] == "---" and lines[3] == "---"
            and lines[1] == f"name: {name}"
            and lines[2].startswith("description: ")
            and lines[2][len("description: "):].strip()
            and SKILL_NAME.fullmatch(name)
        ):
            problems.append(f"{skill.relative_to(ROOT)} has invalid front matter")
    if not (ROOT / "skills/sunai-workflow/SKILL.md").is_file():
        problems.append("the entry skill is missing")
    return problems


def validate_links(files, root=ROOT):
    problems = []
    for file in files:
        content = file.read_text(encoding="utf-8")
        targets = INLINE_LINK.findall(content) + REFERENCE_LINK.findall(content)
        for angle, bare in targets:
            link = angle or bare
            parsed = urlsplit(link)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            target = (file.parent / unquote(parsed.path)).resolve()
            if not target.is_relative_to(root) or not target.exists():
                problems.append(f"{file.relative_to(root)} links outside the bundle or to a missing file: {link}")
    return problems


def main():
    skills = sorted(ROOT.glob("skills/*/SKILL.md"))
    markdown = [*ROOT.glob("*.md")]
    for folder in ("docs", "examples", "rules", "skills", "templates"):
        markdown.extend((ROOT / folder).rglob("*.md"))
    problems = validate_skills(skills) + validate_links(sorted(markdown))
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"Validated {len(skills)} skills and the local links in {len(markdown)} Markdown files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
