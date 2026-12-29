import json
from pathlib import Path

from .repository import WorkflowError


def validate_go_command(command):
    if len(command) < 2 or Path(command[0]).name != "go" or command[1] != "test":
        raise WorkflowError("named Go evidence requires a direct go test command")
    json_enabled = False
    for argument in command[2:]:
        if argument in ("-args", "--args", "--"):
            break
        option, separator, value = argument.partition("=")
        if option in ("-json", "--json"):
            json_enabled = not separator or value in ("1", "t", "T", "true", "True", "TRUE")
    if not json_enabled:
        raise WorkflowError("enable -json before any test binary arguments")


def named_go_passes(log, required):
    started = set()
    test_results = {}
    package_results = {}
    with log.open(encoding="utf-8", errors="replace") as output:
        for line in output:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict) or not isinstance(event.get("Package"), str):
                continue
            package = event["Package"]
            action = event.get("Action")
            test = event.get("Test")
            if isinstance(test, str):
                name = f"{package}:{test}"
                if action == "run":
                    started.add(name)
                elif action in ("pass", "fail", "skip"):
                    test_results[name] = action
            elif action in ("pass", "fail", "skip"):
                package_results[package] = action
    missing = [name for name in required if name not in started or test_results.get(name) != "pass"
               or package_results.get(name.partition(":")[0]) != "pass"]
    if missing:
        raise WorkflowError("no passing Go test event for " + ", ".join(missing))
