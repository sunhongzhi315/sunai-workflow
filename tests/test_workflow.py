import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "src"


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "--quiet")
        self.write(".gitignore", "__pycache__/\n")
        self.write("feature.py", "def answer():\n    return 0\n")
        self.git("add", ".gitignore", "feature.py")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--quiet", "-m", "baseline")
        self.write("design.md", "# Design\nThe example returns 42.\n")
        self.test_command = (sys.executable, "-m", "unittest", "-v", "test_feature")
        self.write("test_feature.py", """
import unittest
from feature import answer

class ExampleTest(unittest.TestCase):
    def test_answer(self):
        self.assertEqual(answer(), 42, "expected answer")
""")

    def write(self, name, value):
        (self.repo / name).write_text(value, encoding="utf-8")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True,
                              capture_output=True, text=True).stdout.strip()

    def cli(self, *args, code=0, cwd=None):
        env = dict(os.environ, PYTHONPATH=str(SOURCE))
        env.pop("GIT_DIR", None)
        result = subprocess.run([sys.executable, "-m", "sunai", *args],
                                cwd=cwd or self.repo, env=env, text=True,
                                capture_output=True)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return result

    def init(self, *options):
        self.cli("start", "example", "--spec", "design.md",
                 "--scenario", "answer", *options)

    def tdd(self, step, *options, code=0, command=None):
        return self.cli("tdd", "example", "answer", step, *options, "--",
                        *(command or self.test_command), code=code)

    def snapshot(self, command="status", code=0):
        return json.loads(self.cli(command, "example", code=code).stdout)

    def complete_tdd(self):
        self.tdd("red", "--expect", "AssertionError: 0 != 42")
        self.write("feature.py", "def answer():\n    return 42\n")
        self.tdd("green")
        self.tdd("refactor")

    def test_modes_and_risk_are_independent(self):
        base = ("classify", "--files", "4", "--modules", "1")
        self.assertEqual(json.loads(self.cli(*base).stdout)["mode"], "lite")
        self.assertEqual(json.loads(self.cli(*base, "--risk", "security").stdout),
                         {"mode": "lite", "gates": ["test", "security"]})
        self.assertEqual(json.loads(self.cli(*base, "--modules", "2").stdout)["mode"],
                         "delta")
        self.assertEqual(json.loads(self.cli(*base, "--contract").stdout)["mode"],
                         "full")
        self.assertEqual(json.loads(self.cli(*base, "--release").stdout)["mode"],
                         "full")

    def test_start_freezes_additional_design_artifacts(self):
        self.write("architecture.md", "# Boundary\nKeep the caller contract stable.\n")
        self.write("proposal.md", "# Proposal\nHandle empty input.\n")
        self.init("--modules", "2", "--artifact", "architecture.md", "--artifact",
                  "proposal.md", "--risk", "isolation")
        report = self.snapshot()
        self.assertEqual(report["mode"], "delta")
        self.assertEqual(report["gates"], ["test", "isolation"])
        self.assertEqual(set(report["artifacts"]), {"architecture.md", "proposal.md"})
        self.write("architecture.md", "# Changed boundary\n")
        pending = self.snapshot("audit", code=1)["pending"]
        self.assertTrue(any("architecture.md" in message for message in pending))
        self.cli("check", "example", "test", "--", *self.test_command, code=2)
        (self.repo / "proposal.md").unlink()
        pending = self.snapshot("audit", code=1)["pending"]
        self.assertTrue(any("proposal.md" in message for message in pending))

    def test_doctor_reports_worktree(self):
        status = json.loads(self.cli("doctor").stdout)
        self.assertEqual(status["root"], str(self.repo.resolve()))
        self.assertTrue(status["working_tree_dirty"])
        self.assertFalse((self.repo / ".git" / "sunai").exists())

    def test_scenario_review_and_checks_must_cover_final_candidate(self):
        self.init("--risk", "integration")
        self.assertFalse(self.snapshot("audit", code=1)["complete"])
        self.tdd("green", code=2)
        self.tdd("red", "--expect", "different failure", code=2)
        self.complete_tdd()
        self.cli("check", "example", "test", "--", *self.test_command)
        review = ("review", "example", "--by", "maintainer", "--note",
                  "Checked scope, acceptance and regression coverage.")
        self.cli(*review, "--candidate", "0" * 64, code=2)
        self.cli(*review, "--candidate", self.snapshot()["candidate"])
        self.assertIn("integration", " ".join(self.snapshot("audit", code=1)["pending"]))
        self.cli("check", "example", "integration", "--", *self.test_command)
        self.assertTrue(self.snapshot("audit")["complete"])
        prior_commit = json.loads(self.cli("audit", "example", "--commit", "HEAD", code=1).stdout)
        self.assertIn("commit", " ".join(prior_commit["pending"]))
        self.git("add", "feature.py", "test_feature.py", "design.md")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--quiet", "-m", "change")
        committed = json.loads(self.cli("audit", "example", "--commit", "HEAD").stdout)
        self.assertTrue(committed["complete"])
        self.assertEqual(committed["commit"], self.git("rev-parse", "HEAD"))
        self.write("feature.py", "def answer():\n    return 43\n")
        self.assertFalse(self.snapshot("audit", code=1)["complete"])
        self.write("feature.py", "def answer():\n    return 6 * 7\n")
        stale = self.snapshot("audit", code=1)["pending"]
        self.assertIn("refactor", " ".join(stale))
        self.tdd("refactor")
        self.cli("check", "example", "test", "--", *self.test_command)
        self.cli("check", "example", "integration", "--", *self.test_command)
        self.cli(*review, "--candidate", self.snapshot()["candidate"])
        self.assertTrue(self.snapshot("audit")["complete"])

    def test_rejects_interrupted_and_mutating_commands(self):
        self.init()
        killed = (sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGTERM)")
        self.tdd("red", "--expect", ".*", code=2, command=killed)
        mutate = (sys.executable, "-c", "from pathlib import Path; Path('extra').touch()")
        self.cli("check", "example", "test", "--", *mutate, code=2)
        self.assertIn("test", " ".join(self.snapshot()["pending"]))

    def test_wrong_command_tampered_log_and_changed_spec(self):
        self.init()
        self.tdd("red", "--expect", "AssertionError")
        self.write("feature.py", "def answer():\n    return 42\n")
        self.tdd("green", code=2, command=(sys.executable, "-m", "unittest"))
        self.tdd("green")
        self.tdd("refactor")
        self.cli("check", "example", "test", "--", *self.test_command)
        state_dir = self.repo / ".git" / "sunai" / "example"
        state = json.loads((state_dir / "state.json").read_text())
        (state_dir / state["checks"]["test"]["log"]).write_text("changed")
        self.assertIn("test", " ".join(self.snapshot("audit", code=1)["pending"]))
        self.write("design.md", "# Changed acceptance\n")
        self.assertIn("spec", " ".join(self.snapshot("audit", code=1)["pending"]))

    def test_docs_only_and_failed_rerun(self):
        self.cli("start", "example", "--kind", "docs", "--spec", "design.md")
        self.assertEqual(self.snapshot()["gates"], ["docs"])
        validate = (sys.executable, "-c",
                    "from pathlib import Path; assert Path('design.md').read_text()")
        self.cli("check", "example", "docs", "--", *validate)
        self.cli("review", "example", "--by", "maintainer", "--note", "Checked the text.",
                 "--candidate", self.snapshot()["candidate"])
        self.assertTrue(self.snapshot("audit")["complete"])
        slow = (sys.executable, "-c", "import time; time.sleep(60)")
        failure = self.cli("check", "example", "docs", "--timeout", "1", "--", *slow, code=2)
        self.assertIn("timed out", failure.stderr)
        self.assertIn("docs", " ".join(self.snapshot("audit", code=1)["pending"]))

    def test_runtime_is_worktree_local_and_untracked(self):
        self.init()
        self.assertNotIn("sunai", "\n".join(self.git("status", "--short").splitlines()))
        with tempfile.TemporaryDirectory() as nested:
            worktree = Path(nested) / "checkout"
            self.git("worktree", "add", "--quiet", "--detach", str(worktree))
            self.cli("status", "example", cwd=worktree, code=2)
            self.git("worktree", "remove", str(worktree))


if __name__ == "__main__":
    unittest.main()
