import hashlib
import json
import re

from .repository import WorkflowError

PHASES = ("discover", "requirements", "design", "implement", "review", "local-complete", "delivery")
RULE = re.compile(r"[a-z0-9-]+\.md")
SKILL = re.compile(r"sunai-[a-z0-9-]+")


def load_context(repo, phase, include_text=False):
    installed = repo.root / ".sunai/rules/stages.json"
    if installed.is_file():
        manifest = installed
        rules = manifest.parent
        skills = repo.root / ".agents/skills"
    else:
        manifest = repo.root / "rules/stages.json"
        rules = manifest.parent
        skills = repo.root / "skills"

    def read(path):
        if path.resolve() != path or not path.is_file():
            raise WorkflowError(f"workflow bundle needs a regular file without symbolic links: {path.name}")
        return path.read_bytes()

    data = json.loads(read(manifest))
    entry = data.get(phase) if isinstance(data, dict) else None
    if not isinstance(entry, dict) or set(entry) != {"rules", "skills"}:
        raise WorkflowError(f"invalid context manifest for phase {phase}")

    paths = []
    for key, pattern in (("rules", RULE), ("skills", SKILL)):
        values = entry[key]
        if not isinstance(values, list) or not all(
                isinstance(value, str) and pattern.fullmatch(value) for value in values):
            raise WorkflowError(f"invalid {key} in context manifest for phase {phase}")
        if key == "rules":
            paths.extend(rules / value for value in values)
        else:
            paths.extend(skills / value / "SKILL.md" for value in values)
    result = []
    for path in paths:
        text = read(path)
        item = {"path": path.relative_to(repo.root).as_posix(),
                "sha256": hashlib.sha256(text).hexdigest()}
        if include_text:
            item["text"] = text.decode("utf-8")
        result.append(item)
    return {"phase": phase, "files": result}
