import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[1]


class WorkflowBundleTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.target = Path(directory.name)
        subprocess.run(["git", "init", "--quiet", str(self.target)], check=True)

    def install(self, code=0):
        result = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "install_workflow.py"), str(self.target)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return result

    def cli(self, *args, cwd=None, env=None):
        return subprocess.run(
            [sys.executable, "-m", "sunai", *args], cwd=cwd or self.target,
            env=env, capture_output=True, text=True,
        )

    def test_cli_init_uses_the_worktree_and_preserves_project_instructions(self):
        guides = self.target / "AGENTS.md"
        guides.write_text("# Existing project instructions\n")
        subfolder = self.target / "src"
        subfolder.mkdir()
        result = self.cli("init", cwd=subfolder)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.target / ".agents/skills/sunai-workflow/SKILL.md").is_file())
        self.assertTrue((self.target / ".sunai/rules/stages.json").is_file())
        self.assertTrue((self.target / ".sunai/templates/AGENTS.md").is_file())
        self.assertIn(".sunai/templates/AGENTS.md", result.stdout)
        self.assertEqual(guides.read_text(), "# Existing project instructions\n")
        rerun = self.cli("init", str(self.target))
        self.assertEqual(rerun.returncode, 0, rerun.stderr)
        self.assertIn("Installed 0 file(s)", rerun.stdout)

    def test_cli_init_reports_conflicts_before_writing(self):
        guides = self.target / ".sunai/rules/core.md"
        guides.parent.mkdir(parents=True)
        guides.write_text("# Local rule\n")
        result = self.cli("init")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(".sunai/rules/core.md", result.stderr)
        self.assertEqual(guides.read_text(), "# Local rule\n")
        self.assertFalse((self.target / ".agents").exists())

    def test_cli_demo_uses_a_disposable_repository(self):
        with tempfile.TemporaryDirectory() as outside:
            env = dict(os.environ, GIT_DIR=str(self.target / ".git"),
                       GIT_WORK_TREE=str(self.target))
            result = self.cli("demo", cwd=outside, env=env)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertFalse(list(Path(outside).iterdir()))
        self.assertIn("Reviewed commit: audit passed.", result.stderr)
        self.assertIn("Edited file: audit blocked.", result.stderr)
        final_audit = result.stdout[result.stdout.rfind("\n{"):]
        self.assertTrue(json.loads(final_audit)["complete"])
        self.assertEqual(set(self.target.iterdir()), {self.target / ".git"})
        head = subprocess.run(["git", "-C", str(self.target), "rev-parse", "--verify", "HEAD"],
                              capture_output=True)
        self.assertNotEqual(head.returncode, 0, head.stdout)

    def test_installed_entry_links_and_own_rules(self):
        user_rules = self.target / "AGENTS.md"
        user_rules.write_text("# Existing project rules\n")
        self.install()
        root_skill = self.target / ".agents/skills/sunai-workflow/SKILL.md"
        links = re.findall(r"\]\((\.\./sunai-[a-z-]+/SKILL\.md)\)",
                           root_skill.read_text())
        installed = set(root_skill.parent.parent.glob("sunai-*/SKILL.md"))
        self.assertGreater(len(links), 1)
        self.assertEqual({(root_skill.parent / link).resolve() for link in links},
                         {path.resolve() for path in installed if path != root_skill})
        for folder in ("rules", "templates"):
            for original in (REPO / folder).rglob("*.md"):
                destination = self.target / ".sunai" / original.relative_to(REPO)
                self.assertEqual(destination.read_bytes(), original.read_bytes())
        self.assertEqual(user_rules.read_text(), "# Existing project rules\n")
        self.assertIn("Installed 0 file(s)", self.install().stdout)

    def test_installer_preflights_conflicts_before_writing(self):
        local_rule = self.target / ".sunai/rules/core.md"
        local_rule.parent.mkdir(parents=True)
        local_rule.write_text("# Local convention\n")
        failure = self.install(code=1)
        self.assertIn(".sunai/rules/core.md", failure.stderr)
        self.assertEqual(local_rule.read_text(), "# Local convention\n")
        self.assertFalse((self.target / ".agents").exists())

    def test_validator_checks_titled_and_reference_link_targets(self):
        script = runpy.run_path(str(REPO / "scripts/validate_bundle.py"))
        readme = self.target / "README.md"
        readme.write_text(
            '[inline](./missing-one.md "Title")\n\n'
            '[reference][sample]\n\n[sample]: ./missing-two.md\n'
        )
        errors = script["validate_links"]([readme], root=self.target)
        self.assertEqual(len(errors), 2)
        self.assertTrue(any("missing-one.md" in error for error in errors))
        self.assertTrue(any("missing-two.md" in error for error in errors))

    def test_published_bundle_passes_validation_command(self):
        result = subprocess.run(
            [sys.executable, str(REPO / "scripts/validate_bundle.py")],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("Validated", result.stdout)

    def test_installed_context_lists_only_the_selected_phase(self):
        self.install()
        self.assertTrue((self.target / ".sunai/rules/stages.json").is_file())
        env = dict(os.environ, PYTHONPATH=str(REPO / "src"))
        command = [sys.executable, "-m", "sunai", "context", "implement", "--show"]
        result = subprocess.run(command, cwd=self.target, env=env, text=True,
                                capture_output=True, check=True)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["phase"], "implement")
        files = {item["path"]: item for item in payload["files"]}
        self.assertIn(".sunai/rules/testing.md", files)
        self.assertIn(".agents/skills/sunai-tdd-implement/SKILL.md", files)
        self.assertNotIn(".sunai/rules/git.md", files)
        self.assertTrue(all(item["text"] and len(item["sha256"]) == 64 for item in files.values()))
        private_file = self.target / ".git/private-context"
        private_file.write_text("private fixture")
        testing = self.target / ".sunai/rules/testing.md"
        testing.unlink()
        testing.symlink_to(private_file)
        result = subprocess.run(command, cwd=self.target, env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("private fixture", result.stdout)

    def test_traceability_rejects_uncovered_requirements(self):
        script = runpy.run_path(str(REPO / "scripts/check_traceability.py"))
        matrix = {
            "requirements": ["input", "failure"],
            "scenarios": [{"id": "empty", "covers": ["input"], "verification": "test_empty"}],
        }
        with self.assertRaisesRegex(ValueError, "without scenarios: failure"):
            script["check"](matrix)
        matrix["scenarios"].append({"id": "denied", "covers": ["failure"], "verification": "test_denied"})
        self.assertEqual(script["check"](matrix), (2, 2))

    def test_github_receipt_requires_push_run_on_exact_commit(self):
        script = runpy.run_path(str(REPO / "scripts/github_ci_receipt.py"))
        commit = "a" * 40
        data = {"event": "pull_request", "headSha": commit,
                "url": "https://github.com/example/project/actions/runs/42",
                "jobs": [{"name": "checks", "conclusion": "success"}]}
        with patch("subprocess.run") as run:
            run.return_value.stdout = json.dumps(data)
            with self.assertRaisesRegex(ValueError, "push-triggered"):
                script["receipt"]("example/project", "42", commit)
            data["event"] = "push"
            run.return_value.stdout = json.dumps(data)
            self.assertEqual(script["receipt"]("example/project", "42", commit)["checks"],
                             {"checks": "success"})


if __name__ == "__main__":
    unittest.main()
