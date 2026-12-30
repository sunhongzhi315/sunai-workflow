import json
import os
from pathlib import Path


SUFFIXES = {
    "source": (".c", ".cc", ".cpp", ".cs", ".go", ".h", ".hpp", ".java", ".js", ".jsx",
               ".kt", ".php", ".py", ".rb", ".rs", ".sh", ".swift", ".ts", ".tsx"),
    "config": (".conf", ".ini", ".json", ".toml", ".yaml", ".yml"),
    "schema": (".ddl", ".sql"),
    "docs": (".adoc", ".md", ".mdx", ".rst", ".txt"),
}


def worktree_file(root, name):
    relative = Path(name)
    if (not relative.parts or relative.is_absolute() or ".." in relative.parts
            or relative.parts[0].casefold() == ".git"):
        return None
    path = root / relative
    try:
        if path.resolve() == path and path.is_file():
            return path
    except (OSError, RuntimeError, ValueError):
        return None
    return None


def read_nodes(path, root):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return []
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
        return []
    project = data.get("project", {})
    if not isinstance(project, dict) or project.get("repositoryRoot", str(root)) != str(root):
        return []
    return data["nodes"]


def lookup(repo, index_name, kind, terms):
    index = worktree_file(repo.root, index_name)
    query = {term.strip().casefold() for term in terms if term.strip()}
    fallback = {"status": "fallback", "paths": []}
    if index is None or not query:
        return fallback
    nodes = read_nodes(index, repo.root)
    if not nodes:
        return fallback

    entries = repo.git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    visible = {os.fsdecode(name) for name in entries.split(b"\0") if name}
    matches_by_path = {}
    for node in nodes:
        if not isinstance(node, dict):
            continue
        name = node.get("filePath")
        if (not isinstance(name, str) or not name.isprintable() or name not in visible
                or not name.casefold().endswith(SUFFIXES[kind])):
            continue
        tags = node.get("tags")
        labels = [name, node.get("name"), node.get("summary")]
        if isinstance(tags, list):
            labels.extend(tags)
        text = " ".join(label for label in labels if isinstance(label, str)).casefold()
        found = {term for term in query if term in text}
        if found:
            matches_by_path.setdefault(name, set()).update(found)

    paths = []
    for name in sorted(matches_by_path, key=lambda name: (-len(matches_by_path[name]), name)):
        path = worktree_file(repo.root, name)
        if path is not None and path != index:
            paths.append(name)
            if len(paths) == 5:
                break
    return {"status": "hints", "paths": paths} if paths else fallback
