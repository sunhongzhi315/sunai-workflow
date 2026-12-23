from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile


class WorkflowError(Exception):
    """An unmet workflow requirement."""


def digest_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def git_result(*args, cwd=None):
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=cwd, capture_output=True)


def git(*args, cwd=None):
    result = git_result(*args, cwd=cwd)
    if result.returncode:
        detail = (result.stderr or result.stdout).decode(errors="replace").strip()
        raise WorkflowError(detail or f"git {args[0]} returned exit code {result.returncode}")
    return result.stdout


def command_environment():
    return dict(os.environ, GIT_NO_REPLACE_OBJECTS="1")


def object_digest(algorithm, size):
    # Git hashes a typed, length-prefixed object. Use raw working copy bytes.
    return hashlib.new(algorithm, f"blob {size}\0".encode())


def fingerprint(entries):
    snapshot = hashlib.sha256()
    for name, mode, oid in entries:
        snapshot.update(mode + b" " + oid + b" " + name + b"\0")
    return snapshot.hexdigest()


class Repository:
    def __init__(self):
        self.root = Path(os.fsdecode(git("rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()
        location = self.git("rev-parse", "--path-format=absolute", "--git-path", "sunai")
        self.runtime = Path(os.fsdecode(location.removesuffix(b"\n")))

    def git(self, *args):
        return git(*args, cwd=self.root)

    def git_result(self, *args):
        return git_result(*args, cwd=self.root)

    def commit(self, ref):
        return self.git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()

    def tree_entries(self, commit):
        entries = []
        for entry in self.git("ls-tree", "-rz", "--full-tree", commit).split(b"\0")[:-1]:
            metadata, name = entry.split(b"\t", 1)
            mode, kind, oid = metadata.split()
            if kind != b"blob":
                raise WorkflowError("submodules require a separate workflow in their own repository")
            entries.append((name, mode, oid))
        return sorted(entries)

    def index_entries(self):
        entries = []
        for entry in self.git("ls-files", "--stage", "-z").split(b"\0")[:-1]:
            metadata, name = entry.split(b"\t", 1)
            mode, oid, stage = metadata.split()
            if stage != b"0":
                raise WorkflowError("resolve index conflicts before recording evidence")
            if mode == b"160000":
                raise WorkflowError("submodules require a separate workflow in their own repository")
            entries.append((name, mode, oid))
        return entries

    def committed_snapshot(self, commit):
        return fingerprint(self.tree_entries(commit))

    def working_entries(self):
        """Read Git-visible working files without staging anything."""
        paths = {name for name, _, _ in self.index_entries()}
        untracked = self.git("ls-files", "--others", "--exclude-standard", "-z")
        paths.update(untracked.split(b"\0")[:-1])
        entries = []
        object_format = self.git("rev-parse", "--show-object-format").decode().strip()
        for name in sorted(paths):
            path = self.root / os.fsdecode(name)
            if not path.parent.resolve().is_relative_to(self.root):
                raise WorkflowError(f"path traverses a directory outside the repository: {path}")
            try:
                mode = path.lstat().st_mode
            except (FileNotFoundError, NotADirectoryError):
                continue  # An unstaged deletion is absent from the candidate.
            if stat.S_ISDIR(mode) and not name.endswith(b"/"):
                continue  # A tracked file can be replaced by a directory of new files.
            if stat.S_ISLNK(mode):
                file_mode = b"120000"
                target = os.fsencode(path.readlink())
                blob = object_digest(object_format, len(target))
                blob.update(target)
            elif stat.S_ISREG(mode):
                file_mode = b"100755" if mode & stat.S_IXUSR else b"100644"
                with path.open("rb") as file:
                    blob = object_digest(object_format, os.fstat(file.fileno()).st_size)
                    for chunk in iter(lambda: file.read(128 * 1024), b""):
                        blob.update(chunk)
            else:
                raise WorkflowError(f"unsupported Git candidate path: {path}")
            entries.append((name, file_mode, blob.hexdigest().encode()))

        return entries

    def snapshot(self):
        return fingerprint(self.working_entries())

    def specification(self, name):
        relative = Path(name)
        path = self.root / relative
        if (relative.is_absolute() or ".." in relative.parts or not relative.parts
                or relative.parts[0] == ".git" or path.resolve() != self.root / relative
                or not path.is_file() or not path.read_bytes().strip()):
            raise WorkflowError(f"expected a nonempty repository-relative spec file: {name}")
        visible = self.git("ls-files", "--cached", "--others", "--exclude-standard",
                           "-z", "--", f":(literal){relative.as_posix()}")
        if os.fsencode(relative.as_posix()) not in visible.split(b"\0"):
            raise WorkflowError(f"spec file must be visible to Git: {name}")
        return digest_file(path)


class Run:
    def __init__(self, repo, change):
        self.directory = repo.runtime / change
        self.state_path = self.directory / "state.json"

    @contextmanager
    def lock(self):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.directory / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def load(self):
        if not self.state_path.exists():
            raise WorkflowError("change not found in this worktree; run sunai start")
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        if state.get("version") != 1:
            raise WorkflowError("unsupported workflow state version")
        return state

    def save(self, state):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                                         dir=self.directory) as temp:
            temporary_path = Path(temp.name)
            try:
                json.dump(state, temp, indent=2)
                temp.write("\n")
                temp.flush()
                os.replace(temporary_path, self.state_path)
            finally:
                temporary_path.unlink(missing_ok=True)

    def save_receipt(self, kind, data):
        with tempfile.NamedTemporaryFile(prefix=f"{kind}-", suffix=".json",
                                         dir=self.directory, delete=False) as file:
            file.write(data)
            path = Path(file.name)
        return {"log": path.name, "log_hash": digest_file(path)}
