from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys

from .repository import WorkflowError, command_environment, digest_file

IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9-]{0,79}")


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise WorkflowError("the check policy contains duplicate fields")
    return result


def load_policy(repo, path):
    expected = repo.specification(path)
    data = (repo.root / path).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise WorkflowError("the check policy changed while being read")
    gates = json.loads(data, object_pairs_hook=unique_fields)
    if not isinstance(gates, dict) or not gates:
        raise WorkflowError("the check policy must name at least one gate")
    for name, gate in gates.items():
        if not IDENTIFIER.fullmatch(name) or not isinstance(gate, dict):
            raise WorkflowError(f"invalid gate definition: {name}")
        if set(gate) - {"commands", "receipt", "timeout"}:
            raise WorkflowError(f"unknown fields in gate {name}")
        commands = gate.get("commands")
        if (not isinstance(commands, list) or not commands
                or any(not isinstance(argv, list) or not argv
                       or any(not isinstance(arg, str) or "\0" in arg for arg in argv)
                       or not argv[0].strip() for argv in commands)):
            raise WorkflowError(f"gate {name} must provide nonempty command argument arrays")
        timeout = gate.setdefault("timeout", 300)
        if type(timeout) is not int or timeout < 1:
            raise WorkflowError(f"gate {name} timeout must be a positive integer")
        if "receipt" in gate:
            receipt = gate["receipt"]
            if not isinstance(receipt, str) or not receipt.isprintable() or receipt.endswith("/"):
                raise WorkflowError(f"gate {name} receipt must name a repository-relative file")
            gate["receipt"] = normalize_scope(receipt)
    return {"path": path, "hash": expected, "gates": gates}


def normalize_scope(value):
    path = Path(value)
    if (not path.parts or path.is_absolute() or ".." in path.parts
            or path.parts[0] == ".git" or "\0" in value or "\\" in value):
        raise WorkflowError(f"scope must be a literal repository-relative path: {value}")
    return path.as_posix() + ("/" if value.endswith("/") else "")


def outside_scope(paths, allowed):
    return [path for path in paths if allowed and not any(
        path.startswith(rule) if rule.endswith("/") else path == rule for rule in allowed
    )]


def scope_report(repo, state, entries):
    before = {name: (mode, oid) for name, mode, oid in repo.tree_entries(state["base"])}
    after = {name: (mode, oid) for name, mode, oid in entries}
    paths = sorted(os.fsdecode(name) for name in before.keys() | after.keys()
                   if before.get(name) != after.get(name))
    allowed = state.get("scope", [])
    outside = outside_scope(paths, allowed)
    return {"base": state["base"], "allowed": allowed, "paths": paths, "outside": outside}


@contextmanager
def open_receipt(repo, receipt, *, single_link=False):
    if repo.git_result("check-ignore", "--quiet", "--", f"./{receipt}").returncode:
        raise WorkflowError(f"check receipt must be ignored by Git: {receipt}")
    parts = Path(receipt).parts
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as directories:
        directory = os.open(repo.root, directory_flags)
        directories.callback(os.close, directory)
        for part in parts[:-1]:
            directory = os.open(part, directory_flags, dir_fd=directory)
            directories.callback(os.close, directory)
        file = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                       dir_fd=directory)
        with os.fdopen(file, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise WorkflowError(f"check receipt must be a regular file: {receipt}")
            if single_link and before.st_nlink != 1:
                raise WorkflowError(f"check receipt must have one filesystem link: {receipt}")
            yield stream
            after = os.stat(parts[-1], dir_fd=directory, follow_symlinks=False)
            fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
            if any(getattr(before, field) != getattr(after, field) for field in fields):
                raise WorkflowError(f"check receipt changed while being read: {receipt}")


def receipt_digest(repo, receipt, *, single_link=False):
    with open_receipt(repo, receipt, single_link=single_link) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def environment_key(repo, commands):
    search = os.pathsep.join(str(repo.root / entry) for entry in os.get_exec_path())
    executables = {}
    for argv in commands:
        name = argv[0]
        if name in executables:
            continue
        candidate = str(repo.root / name) if "/" in name else name
        executable = shutil.which(candidate, path=search)
        if executable:
            executable = Path(executable).resolve()
            executables[name] = [str(executable), digest_file(executable)]
        else:
            raise WorkflowError(f"configured executable is unavailable: {name}")
    environment = [sys.version, sys.executable, tuple(os.uname()),
                   sorted(command_environment().items()), executables]
    return hashlib.sha256(json.dumps(environment, sort_keys=True).encode()).hexdigest()
