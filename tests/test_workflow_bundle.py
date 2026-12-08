from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest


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


if __name__ == "__main__":
    unittest.main()
