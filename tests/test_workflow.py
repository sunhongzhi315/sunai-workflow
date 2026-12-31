import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "src"
HOOK_INSTALLER = SOURCE.parent / "scripts/install_hooks.py"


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

    def test_storage_contract_binds_review_to_write_sample_and_frozen_plan(self):
        self.write(".gitignore", "__pycache__/\n.local/\n")
        (self.repo / ".local").mkdir()
        self.write("storage.json", '{"create":{"key":"string","count":"integer"}}')
        self.cli("start", "example", "--spec", "design.md", "--kind", "docs")
        self.cli("decision", "example", "storage-shape", "--question", "Which fields are stored?")
        self.cli("decision", "example", "storage-shape", "--answer", "Store key and count")
        self.cli("start", "example", "--kind", "docs", "--spec", "design.md",
                 "--storage-contract", "storage.json", "--restart-reason", "Approved the store shape")
        status = self.snapshot()
        self.assertEqual(status["decisions"]["storage-shape"]["answer"], "Store key and count")
        self.assertIn("storage.json", status["artifacts"])
        self.assertIn("check storage: validate the current write sample", status["pending"])
        self.write(".local/sample.json", '{"create":{"key":"demo","count":1}}')
        self.cli("storage-check", "example", "--sample", ".local/sample.json")
        self.cli("check", "example", "docs", "--", sys.executable, "-c", "pass")
        report = self.snapshot()
        approval = {"candidate": report["candidate"], "storage_evidence": report["storage_evidence"],
                    "by": "Reviewer", "note": "Checked the saved fields", "decision": "pass", "blocking": []}
        self.write(".local/review.json", json.dumps(approval))
        self.cli("review", "example", "--report", ".local/review.json")
        self.assertTrue(self.snapshot("audit")["complete"])

        self.write(".local/sample.json", '{"create":{"key":"demo","count":2}}')
        stale = self.snapshot("audit", code=1)
        self.assertIsNone(stale["storage_evidence"])
        self.cli("storage-check", "example", "--sample", ".local/sample.json")
        changed = self.snapshot("audit", code=1)
        self.assertNotEqual(changed["storage_evidence"], approval["storage_evidence"])
        self.assertIn("review: review the current storage evidence", changed["pending"])
        self.cli("review", "example", "--report", ".local/review.json", code=2)
        self.write("storage.json", '{"create":{"key":"string"}}')
        self.assertTrue(any("artifact changed" in item for item in self.snapshot("audit", code=1)["pending"]))

    def test_storage_contract_rejects_mismatches_and_nonprivate_samples(self):
        self.write(".gitignore", "__pycache__/\n.local/\n")
        (self.repo / ".local").mkdir()
        self.write("storage.json", '{"create":{"rows":[{"count":"integer","stage":"literal:saved"}]},'
                   '"clear":{"rows":[]}}')
        self.init("--storage-contract", "storage.json")
        valid = '{"create":{"rows":[{"count":1,"stage":"saved"}]},"clear":{"rows":[]}}'
        invalid = (
            valid.replace('"count":1', '"count":true'),
            valid.replace('"count":1', '"count":1.0'),
            valid.replace('"count":1', '"count":1,"count":2'),
            valid.replace('"count":1', '"count":1,"unexpected":"SAMPLE_VALUE"'),
            valid.replace('"count":1,', ''),
            valid.replace('"saved"', '"SAMPLE_VALUE"'),
            valid.replace('"clear":{"rows":[]}', '"other":{"rows":[]}'),
        )
        self.write("sample.json", valid)
        self.cli("storage-check", "example", "--sample", "sample.json", code=2)
        for raw in invalid:
            with self.subTest(raw=raw):
                self.write(".local/sample.json", raw)
                rejected = self.cli("storage-check", "example", "--sample", ".local/sample.json", code=2)
                self.assertNotIn("SAMPLE_VALUE", rejected.stdout + rejected.stderr)
        sample = self.repo / ".local/sample.json"
        sample.unlink()
        sample.symlink_to("../sample.json")
        self.cli("storage-check", "example", "--sample", ".local/sample.json", code=2)
        sample.unlink()
        os.link(self.repo / "sample.json", sample)
        self.cli("storage-check", "example", "--sample", ".local/sample.json", code=2)
        sample.unlink()
        self.write(".local/sample.json", valid)
        self.cli("storage-check", "example", "--sample", ".local/sample.json")
        self.assertIsNotNone(self.snapshot()["storage_evidence"])

    def test_lookup_ranks_distinct_terms_by_file_and_kind(self):
        files = ["settings.toml", "defaults.yaml", "a.json", "b.ini", "c.conf", "d.yml",
                 "feature.py", "tables.sql", "guide.md"]
        for name in files:
            self.write(name, "content stays private")
        self.write("index.json", json.dumps({"nodes": [
            *({"filePath": path, "summary": "Cache index-only-text"} for path in files),
            {"filePath": "settings.toml", "tags": ["缓存"]},
            {"filePath": "defaults.yaml", "name": "cache"},
            {"filePath": "defaults.yaml", "tags": ["Cache", "CACHE"]},
        ]}))
        before = self.git("status", "--porcelain")
        expected = {
            "config": ["settings.toml", "a.json", "b.ini", "c.conf", "d.yml"],
            "source": ["feature.py"],
            "schema": ["tables.sql"],
            "docs": ["guide.md"],
        }
        for kind, paths in expected.items():
            with self.subTest(kind=kind):
                result = self.cli("lookup", "--index", "index.json", "--kind", kind,
                                  "cache", "CACHE", "缓存")
                self.assertEqual(json.loads(result.stdout), {"status": "hints", "paths": paths})
                self.assertNotIn("index-only-text", result.stdout + result.stderr)
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertFalse((self.repo / ".git/sunai").exists())

    def test_lookup_falls_back_and_keeps_paths_inside_the_worktree(self):
        def lookup(index="index.json"):
            return json.loads(self.cli("lookup", "--index", index, "--kind", "config", "cache").stdout)

        fallback = {"status": "fallback", "paths": []}
        self.assertEqual(lookup(), fallback)
        self.write("index.json", "invalid JSON")
        self.assertEqual(lookup(), fallback)
        with tempfile.TemporaryDirectory() as outside:
            foreign = Path(outside)
            (foreign / "external.toml").write_text("content stays private")
            (self.repo / "linked").symlink_to(foreign, target_is_directory=True)
            (self.repo / "linked.toml").symlink_to(foreign / "external.toml")
            (self.repo / "local-link.toml").symlink_to("fixed.toml")
            self.write("removed.toml", "")
            self.git("add", "removed.toml")
            (self.repo / "removed.toml").unlink()
            self.write(".gitignore", "ignored.toml\n")
            self.write("ignored.toml", "")
            self.write("fixed.toml", "")
            nodes = [{"filePath": path, "name": "cache"} for path in (
                str(foreign / "external.toml"), "../external.toml", "linked/external.toml",
                "linked.toml", "local-link.toml", "removed.toml", "ignored.toml",
                "index.json", "fixed.toml",
            )]
            index = {"nodes": [None, *nodes], "project": {"repositoryRoot": str(foreign)}}
            self.write("index.json", json.dumps(index))
            self.assertEqual(lookup(), fallback)
            index.pop("project")
            self.write("index.json", json.dumps(index))
            (foreign / "index.json").write_text(json.dumps(index))
            (self.repo / "linked-index.json").symlink_to(foreign / "index.json")
            self.assertEqual(lookup("linked-index.json"), fallback)
            self.assertEqual(lookup(), {"status": "hints", "paths": ["fixed.toml"]})
            (self.repo / "fixed.toml").unlink()
            self.assertEqual(lookup(), fallback)

    def hook_environment(self, directory):
        launcher = directory / "sunai"
        launcher.write_text('#!/bin/sh\nexec "$SUNAI_TEST_PYTHON" -m sunai "$@"\n')
        launcher.chmod(0o755)
        env = dict(os.environ, PYTHONPATH=str(SOURCE), SUNAI_TEST_PYTHON=sys.executable)
        env["PATH"] = str(directory) + os.pathsep + env["PATH"]
        return env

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

    def test_scope_detects_deletions_new_files_and_literal_prefixes(self):
        self.init("--scope", "feature.py", "--scope", "design.md",
                  "--scope", "test_feature.py", "--scope", "notes/")
        (self.repo / "notes").mkdir()
        self.write("notes/example.md", "# Notes\n")
        self.write("notes-extra.md", "# Not in scope\n")
        (self.repo / ".gitignore").unlink()
        scope = json.loads(self.cli("scope", "example", code=1).stdout)
        self.assertIn("notes/example.md", scope["paths"])
        self.assertEqual(scope["outside"], [".gitignore", "notes-extra.md"])
        pending = self.snapshot("audit", code=1)["pending"]
        self.assertTrue(any("notes-extra.md" in item for item in pending))

    def test_verify_requires_frozen_policy_commands_and_reuses_intact_evidence(self):
        policy = {"test": {"commands": [list(self.test_command), [
            sys.executable, "-c", "assert True",
        ]], "timeout": 10}}
        self.write("checks.json", json.dumps(policy))
        self.init("--policy", "checks.json")
        self.complete_tdd()
        self.cli("check", "example", "test", "--", *self.test_command, code=2)
        self.cli("verify", "example")
        record = self.snapshot()["checks"]["test"]
        self.assertEqual(len(record["steps"]), 2)
        self.cli("verify", "example", "--reuse")
        self.assertEqual(self.snapshot()["checks"]["test"], record)
        log = self.repo / ".git/sunai/example" / record["steps"][0]["log"]
        log.write_text("changed")
        self.cli("verify", "example", "--reuse")
        self.assertNotEqual(self.snapshot()["checks"]["test"], record)
        self.write("checks.json", json.dumps({"test": {"commands": [["false"]]}}))
        self.cli("verify", "example", code=2)
        pending = self.snapshot("audit", code=1)["pending"]
        self.assertTrue(any("checks.json" in item for item in pending))

    def test_policy_receipt_invalidates_only_its_gate(self):
        self.write(".gitignore", "__pycache__/\n.receipts/\n")
        (self.repo / ".receipts").mkdir()
        receipt = ".receipts/test"
        self.write(receipt, "generation one")
        self.write(".receipts/lint-count", "0")
        test = "from pathlib import Path; assert Path('.receipts/test').is_file()"
        lint = ("from pathlib import Path; p = Path('.receipts/lint-count'); "
                "p.write_text(str(int(p.read_text()) + 1))")
        self.write("checks.json", json.dumps({
            "test": {"commands": [[sys.executable, "-c", test]], "receipt": receipt},
            "lint": {"commands": [[sys.executable, "-c", lint]]},
        }))
        self.init("--policy", "checks.json")
        self.complete_tdd()
        self.cli("verify", "example")
        before = self.snapshot()["checks"]
        self.cli("verify", "example", "--reuse")
        self.assertEqual(self.snapshot()["checks"], before)
        self.write(receipt, "revoked")
        pending = self.snapshot("audit", code=1)["pending"]
        self.assertIn("check test: run on the current candidate", pending)
        self.assertNotIn("check lint: run on the current candidate", pending)
        (self.repo / receipt).unlink()
        self.cli("verify", "example", "--gate", "test", "--reuse", code=2)
        self.assertNotIn("test", self.snapshot()["checks"])
        self.write(receipt, "generation two")
        result = self.cli("verify", "example", "--reuse")
        self.assertIn("lint: reused verified evidence", result.stdout)
        self.assertIn("test: passed", result.stdout)
        after = self.snapshot()["checks"]
        self.assertEqual(after["lint"], before["lint"])
        self.assertNotEqual(after["test"], before["test"])
        self.assertEqual((self.repo / ".receipts/lint-count").read_text(), "1")

    def test_policy_receipt_requires_an_ignored_regular_file_without_symlinks(self):
        self.write(".gitignore", "__pycache__/\n.receipts/\n")
        receipt = ".receipts/test"
        self.write("checks.json", json.dumps({
            "test": {"commands": [[sys.executable, "-c", "pass"]], "receipt": receipt},
        }))
        self.init("--policy", "checks.json")
        with tempfile.TemporaryDirectory() as external:
            outside = Path(external) / "test"
            outside.write_text("outside")
            receipts = self.repo / ".receipts"
            receipts.symlink_to(external, target_is_directory=True)
            self.cli("verify", "example", code=2)
            receipts.unlink()
            receipts.mkdir()
            (self.repo / receipt).symlink_to(outside)
            self.cli("verify", "example", code=2)
            (self.repo / receipt).unlink()
            os.mkfifo(self.repo / receipt)
            self.cli("verify", "example", code=2)
            (self.repo / receipt).unlink()
            self.write(receipt, "success")
            self.git("add", "-f", receipt)
            self.cli("verify", "example", code=2)
        self.assertNotIn("test", self.snapshot()["checks"])

    def test_native_git_hooks_block_and_accept_real_git_operations(self):
        self.init("--scope", "design.md", "--scope", "feature.py", "--scope", "test_feature.py")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        helper = Path(temp.name)
        env = self.hook_environment(helper)
        bare = helper / "remote.git"
        self.git("init", "--bare", str(bare))
        subprocess.run([sys.executable, str(HOOK_INSTALLER), str(self.repo),
                        "--change", "example"], check=True, capture_output=True)

        def guarded_git(*command):
            return subprocess.run(["git", "-c", "user.name=Test",
                                   "-c", "user.email=test@example.com", *command],
                                  cwd=self.repo, capture_output=True, text=True, env=env)

        self.write("unrelated.md", "# Outside scope\n")
        self.git("add", "unrelated.md")
        blocked_commit = guarded_git("commit", "-m", "out of scope")
        self.assertNotEqual(blocked_commit.returncode, 0)
        self.assertIn("path outside approved scope: unrelated.md", blocked_commit.stderr)
        self.git("reset", "HEAD", "--", "unrelated.md")
        (self.repo / "unrelated.md").unlink()

        blocked_push = guarded_git("push", str(bare), "HEAD:refs/heads/topic")
        self.assertNotEqual(blocked_push.returncode, 0)
        self.assertIn("push blocked", blocked_push.stderr)
        self.complete_tdd()
        self.cli("check", "example", "test", "--", *self.test_command)
        self.cli("review", "example", "--candidate", self.snapshot()["candidate"],
                 "--by", "reviewer", "--note", "Checked the target change.")
        self.git("add", "design.md", "feature.py", "test_feature.py")
        commit = guarded_git("commit", "-m", "audited change")
        self.assertEqual(commit.returncode, 0, commit.stderr)
        push = guarded_git("push", str(bare), "HEAD:refs/heads/topic")
        self.assertEqual(push.returncode, 0, push.stderr)
        self.assertEqual(self.git("-C", str(bare), "rev-parse", "refs/heads/topic"),
                         self.git("rev-parse", "HEAD"))

        self.write("feature.py", "def answer():\n    return 7 * 6\n")
        self.assertNotEqual(guarded_git("push", str(bare), "HEAD:refs/heads/another").returncode, 0)
        subprocess.run([sys.executable, str(HOOK_INSTALLER), str(self.repo), "--disable"],
                       check=True, capture_output=True)
        unguarded = guarded_git("push", str(bare), "HEAD:refs/heads/another")
        self.assertEqual(unguarded.returncode, 0, unguarded.stderr)

    def test_precommit_scope_ignores_intent_to_add_entries(self):
        self.init("--scope", "feature.py")
        self.write("feature.py", "def answer():\n    return 42\n")
        self.write("draft.md", "# Draft\n")
        self.git("add", "feature.py")
        self.git("add", "-N", "draft.md")
        self.cli("pre-commit", "example")
        staged = self.git("ls-tree", "--name-only", self.git("write-tree"))
        self.assertNotIn("draft.md", staged.splitlines())

    def test_audit_and_native_push_ignore_replacement_refs(self):
        self.write("outside.md", "# Not approved\n")
        self.git("add", "outside.md")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--quiet", "-m", "outside candidate")
        original = self.git("rev-parse", "HEAD")
        self.git("reset", "--hard", "HEAD^")

        self.cli("start", "example", "--kind", "docs", "--spec", "design.md")
        self.cli("check", "example", "docs", "--", sys.executable, "-c", "assert True")
        self.cli("review", "example", "--candidate", self.snapshot()["candidate"],
                 "--by", "reviewer", "--note", "Checked the intended change.")
        self.git("add", "design.md", "test_feature.py")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--quiet", "-m", "audited candidate")
        self.git("replace", original, "HEAD")
        mismatch = self.cli("audit", "example", "--commit", original, code=1)
        self.assertIn("commit does not contain the exact audited", mismatch.stdout)

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        helper = Path(temp.name)
        bare = helper / "remote.git"
        self.git("init", "--bare", str(bare))
        subprocess.run([sys.executable, str(HOOK_INSTALLER), str(self.repo),
                        "--change", "example"], check=True, capture_output=True)
        push = subprocess.run(["git", "push", str(bare), original + ":refs/heads/topic"],
                              cwd=self.repo, env=self.hook_environment(helper),
                              capture_output=True, text=True)
        self.assertNotEqual(push.returncode, 0, push.stderr)
        self.assertIn("commit does not contain the exact audited", push.stderr)

    def test_receipt_and_knowledge_are_required_and_bound_to_the_candidate(self):
        self.init("--require-review-receipt", "--require-knowledge")
        self.complete_tdd()
        self.cli("check", "example", "test", "--", *self.test_command)
        candidate = self.snapshot()["candidate"]
        self.cli("review", "example", "--candidate", candidate, "--by", "reviewer",
                 "--note", "Manual entry is not enough for this change.", code=2)
        private = self.repo / ".git/sunai/example"
        receipt = private / "input.json"
        payload = {"candidate": candidate, "by": "reviewer", "note": "Checked test coverage.",
                   "decision": "pass", "blocking": []}
        receipt.write_text(json.dumps(payload))
        self.cli("review", "example", "--report", str(receipt))
        self.assertIn("knowledge", " ".join(self.snapshot("audit", code=1)["pending"]))
        self.cli("knowledge", "example", "--none")
        finished = self.snapshot("audit")
        self.assertTrue(finished["complete"])
        archived = private / finished["review"]["receipt"]["log"]
        archived.write_text("changed")
        self.assertIn("receipt", " ".join(self.snapshot("audit", code=1)["pending"]))
        self.cli("review", "example", "--report", str(receipt))
        receipt.write_text(json.dumps(dict(payload, decision="block", blocking=["Regression"])))
        self.cli("review", "example", "--report", str(receipt), code=2)
        self.assertIsNone(self.snapshot("audit", code=1)["review"])
        self.write("feature.py", "def answer():\n    return 6 * 7\n")
        self.assertIn("knowledge", " ".join(self.snapshot("audit", code=1)["pending"]))

    def test_hook_install_preflights_existing_hook_and_isolates_worktrees(self):
        self.init()
        existing = self.repo / ".git/hooks/pre-push"
        existing.write_text("#!/bin/sh\nexit 0\n")
        existing.chmod(0o755)
        args = [sys.executable, str(HOOK_INSTALLER), str(self.repo), "--change", "example"]
        conflict = subprocess.run(args, capture_output=True, text=True)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertIn("existing pre-push hook", conflict.stderr)
        self.assertEqual(existing.read_text(), "#!/bin/sh\nexit 0\n")
        self.assertFalse((self.repo / ".git/hooks/pre-commit").exists())
        existing.unlink()
        subprocess.run(args, check=True, capture_output=True)
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory) / "linked"
            self.git("worktree", "add", "--quiet", "--detach", str(checkout))
            selection = Path(self.git("-C", str(checkout), "rev-parse", "--path-format=absolute",
                                      "--git-path", "sunai/hook-change"))
            self.assertFalse(selection.exists())
            self.git("-C", str(checkout), "-c", "user.name=Test", "-c",
                     "user.email=test@example.com", "commit", "--allow-empty", "-m", "sandbox")
            self.git("worktree", "remove", str(checkout))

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

    def test_decisions_guard_edits_and_restart_preserves_old_run(self):
        self.init("--scope", "feature.py", "--require-knowledge", "--risk", "isolation")
        base = self.git("rev-parse", "HEAD")
        self.cli("decision", "example", "behavior", "--question", "Keep the default result?")
        self.cli("guard-edit", "example", "feature.py", code=2)
        self.assertEqual(self.snapshot()["stage"], "requirements")
        self.cli("decision", "example", "behavior", "--answer", "Keep the agreed result.")
        self.cli("guard-edit", "example", "feature.py")
        self.cli("guard-edit", "example", "outside.py", code=2)
        self.tdd("red", "--expect", "AssertionError: 0 != 42")
        queue = json.loads(self.cli("scenario-plan", "example").stdout)
        self.assertEqual(queue, [{"scenario": "answer", "recorded": ["red"], "next": "green"}])
        self.assertEqual(json.loads(self.cli("metrics", "example").stdout)["scenario_steps"], 1)
        self.cli("scenario-reset", "example", "answer", "--reason", "Revise the test fixture.")
        self.assertEqual(json.loads(self.cli("scenario-plan", "example").stdout)[0]["next"], "red")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--allow-empty", "--quiet", "-m", "later commit")
        self.init("--restart-reason", "The specification has a new revision.")
        restarted = self.snapshot()
        self.assertEqual(restarted["base"], base)
        self.assertEqual(restarted["scope"], ["feature.py"])
        self.assertTrue(restarted["knowledge_required"])
        self.assertIn("isolation", restarted["gates"])
        records = json.loads(self.cli("history", "example").stdout)
        self.assertEqual({item["action"] for item in records}, {"scenario", "decision", "restart"})
        old = next(item for item in records if item["action"] == "scenario")
        archived = json.loads(Path(old["file"]).read_text())
        self.assertEqual(len(archived["state"]["scenarios"]["answer"]), 1)

    def test_delivery_receipts_are_independent_and_bound_to_exact_commit(self):
        base = self.git("rev-parse", "HEAD")
        self.cli("start", "example", "--kind", "docs", "--spec", "design.md",
                 "--require-ci", "linux checks")
        self.cli("check", "example", "docs", "--", sys.executable, "-c", "assert True")
        candidate = self.snapshot()["candidate"]
        self.cli("review", "example", "--candidate", candidate, "--by", "reviewer",
                 "--note", "Checked the documentation.")
        self.git("add", "design.md", "test_feature.py")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--quiet", "-m", "candidate")
        commit = self.git("rev-parse", "HEAD")
        args = ("audit", "example", "--commit", commit)
        self.assertTrue(json.loads(self.cli(*args).stdout)["complete"])
        self.assertFalse(json.loads(self.cli(*args, "--delivery", code=1).stdout)["complete"])
        receipt = self.repo / ".git/sunai/example/ci.json"
        payload = {"commit": base, "source": "https://example.com/runs/42",
                   "checks": {"linux checks": "success"}}
        receipt.write_text(json.dumps(payload))
        record = ("delivery", "example", "--commit", commit, "--report", str(receipt))
        self.cli(*record, code=2)
        payload["commit"] = commit
        payload["checks"]["linux checks"] = "cancelled"
        receipt.write_text(json.dumps(payload))
        self.cli(*record, code=1)
        self.assertIn("cancelled", self.cli(*args, "--delivery", code=1).stdout)
        payload["checks"]["linux checks"] = "success"
        receipt.write_text(json.dumps(payload))
        self.cli(*record)
        self.assertTrue(json.loads(self.cli(*args, "--delivery").stdout)["complete"])
        self.assertIn(commit, self.cli("render", "example", "--commit", commit).stdout)

    def test_scenario_revalidation_preserves_history_and_requires_current_evidence(self):
        self.init()
        self.cli("decision", "example", "result-type", "--question", "What type should callers receive?")
        self.cli("decision", "example", "result-type", "--answer", "An integer.")
        self.complete_tdd()
        original = self.snapshot()["scenarios"]["answer"]
        self.write("feature.py", "def answer():\n    return 6 * 7\n")
        planned = json.loads(self.cli("scenario-plan", "example").stdout)[0]
        receipt = self.repo / ".git/sunai/example/recheck.json"
        payload = {
            "scenario": "answer", "candidate": self.snapshot()["candidate"],
            "history_hash": planned["history_hash"], "decision": "pass", "blocking": [],
            "requirements_unchanged": True, "assertions_unchanged": True,
            "by": "reviewer", "implementer": "author", "note": "The assertions and requirements are unchanged.",
        }
        command = ("scenario-revalidate", "example", "answer", "--report", str(receipt))
        receipt.write_text(json.dumps(dict(payload, by="author")))
        self.cli(*command, code=2)
        receipt.write_text(json.dumps(dict(payload, history_hash="old")))
        self.cli(*command, code=2)
        receipt.write_text(json.dumps(dict(payload, assertions_unchanged=False)))
        self.cli(*command, code=2)
        receipt.write_text(json.dumps(payload))
        self.cli(*command)
        state = self.snapshot()
        self.assertEqual(state["scenarios"]["answer"], original)
        recheck = state["scenario_rechecks"]["answer"]
        self.assertEqual(recheck["command"], list(self.test_command))
        self.assertEqual(recheck["candidate"], payload["candidate"])
        self.assertIsNone(json.loads(self.cli("scenario-plan", "example").stdout)[0]["next"])
        (receipt.parent / recheck["log"]).write_text("edited")
        self.assertIn("rerun refactor", " ".join(self.snapshot("audit", code=1)["pending"]))
        self.write("feature.py", "def answer():\n    return 0\n")
        receipt.write_text(json.dumps(dict(payload, candidate=self.snapshot()["candidate"])))
        self.cli(*command, code=2)
        state = self.snapshot()
        self.assertEqual(state["scenarios"]["answer"], original)
        self.assertNotIn("answer", state["scenario_rechecks"])
        self.write("feature.py", "def answer():\n    return 6 * 7\n")
        receipt.write_text(json.dumps(payload))
        self.cli("decision", "example", "result-type", "--answer", "A string.")
        self.cli(*command, code=2)

    def test_tdd_can_record_a_real_failure_without_an_environment_fingerprint(self):
        self.init()
        runner = (
            "import sys\n"
            "from unittest.mock import patch\n"
            "from sunai.cli import main\n"
            "with patch('sunai.cli.environment_key', side_effect=PermissionError):\n"
            "    raise SystemExit(main(sys.argv[1:]))\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", runner, "tdd", "example", "answer", "red",
             "--expect", "AssertionError: 0 != 42", "--", *self.test_command],
            cwd=self.repo, env=dict(os.environ, PYTHONPATH=str(SOURCE)),
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        red = self.snapshot()["scenarios"]["answer"][0]
        self.assertNotIn("environment", red)
        self.assertEqual(red["exit_code"], 1)
        log = self.repo / ".git" / "sunai" / "example" / red["log"]
        self.assertIn("AssertionError: 0 != 42", log.read_text())

    def test_runtime_acceptance_requires_all_cases_for_the_audited_commit_and_environment(self):
        self.cli("start", "example", "--kind", "docs", "--spec", "design.md",
                 "--require-acceptance", "read-result", "--require-acceptance", "empty-input",
                 "--acceptance-environment", "staging")
        self.cli("decision", "example", "result-type", "--question", "What type should callers receive?")
        self.cli("decision", "example", "result-type", "--answer", "An integer.")
        self.cli("check", "example", "docs", "--", sys.executable, "-c", "assert True")
        candidate = self.snapshot()["candidate"]
        self.cli("review", "example", "--candidate", candidate, "--by", "reviewer",
                 "--note", "Checked the documentation.")
        self.git("add", "design.md", "test_feature.py")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--quiet", "-m", "candidate")
        commit = self.git("rev-parse", "HEAD")
        audit = ("audit", "example", "--commit", commit)
        self.cli(*audit)
        self.cli(*audit, "--acceptance", code=1)
        report = self.repo / ".git/sunai/example/acceptance.json"
        record = ("acceptance", "example", "--commit", commit, "--report", str(report))
        evidence = "https://example.com/runs/42"
        payload = {
            "commit": commit, "candidate": candidate, "environment": "staging",
            "requirements_hash": self.snapshot()["requirements_hash"],
            "artifact": "test-build-42",
            "cases": {"read-result": {"status": "pass", "evidence": evidence}},
        }
        for invalid in ({"commit": "elsewhere"}, {"environment": "production"}, {"candidate": "other"}):
            report.write_text(json.dumps(dict(payload, **invalid)))
            self.cli(*record, code=2)
        report.write_text(json.dumps(payload))
        self.cli(*record, code=1)
        pending = json.loads(self.cli(*audit, "--acceptance", code=1).stdout)["pending"]
        self.assertIn("acceptance case empty-input: missing", pending)
        payload["cases"]["empty-input"] = {"status": "blocked", "evidence": evidence}
        report.write_text(json.dumps(payload))
        self.cli(*record, code=1)
        payload["cases"]["empty-input"]["status"] = "pass"
        report.write_text(json.dumps(payload))
        self.cli(*record)
        self.cli(*audit, "--acceptance")
        self.cli("decision", "example", "result-type", "--answer", "A string.")
        self.cli("review", "example", "--candidate", candidate, "--by", "reviewer",
                 "--note", "Checked the revised decision.")
        self.cli(*record, code=2)
        payload["requirements_hash"] = self.snapshot()["requirements_hash"]
        report.write_text(json.dumps(payload))
        self.cli(*record)
        saved = self.snapshot()["acceptance"]["receipt"]
        (report.parent / saved["log"]).write_text("edited after import")
        self.cli(*audit, "--acceptance", code=1)

    def test_restart_cannot_drop_decisions_scope_or_configured_checks(self):
        policy = {"lint": {"commands": [[sys.executable, "-c", "assert True"]]}}
        self.write("checks.json", json.dumps(policy))
        self.init("--scope", "feature.py", "--policy", "checks.json")
        self.cli("decision", "example", "input", "--question", "Can callers pass an empty input?")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--allow-empty", "--quiet", "-m", "different base")
        restart = ("start", "example", "--spec", "design.md", "--scenario", "answer",
                   "--restart-reason", "Plan revision")
        self.cli(*restart, "--base", "HEAD", code=2)
        self.cli(*restart, "--scope", "outside.py", code=2)
        self.write("checks.json", json.dumps({"test": policy["lint"]}))
        self.cli(*restart, code=2)
        self.write("checks.json", json.dumps({"lint": {"commands": [["true"]]}}))
        self.cli(*restart, code=2)
        self.write("checks.json", json.dumps(policy))
        self.cli(*restart)
        restarted = self.snapshot()
        self.assertIn("lint", restarted["policy"]["gates"])
        self.assertEqual(restarted["stage"], "requirements")
        self.assertTrue(any("decision input" in item for item in restarted["pending"]))

    def test_merge_preview_checks_fixed_refs_without_changing_worktree(self):
        base = self.git("rev-parse", "HEAD")
        self.write("feature.py", "def answer():\n    return 1\n")
        self.git("add", "feature.py")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--quiet", "-m", "source")
        source = self.git("rev-parse", "HEAD")
        preview = ("merge-check", "--source", source, "--target")
        self.assertTrue(json.loads(self.cli(*preview, base).stdout)["clean"])
        self.git("checkout", "--quiet", "--detach", base)
        self.write("feature.py", "def answer():\n    return 2\n")
        self.git("add", "feature.py")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "--quiet", "-m", "target")
        target = self.git("rev-parse", "HEAD")
        status = self.git("status", "--porcelain")
        result = json.loads(self.cli(*preview, target, code=1).stdout)
        self.assertEqual(result["merge_bases"], [base])
        self.assertEqual(result["conflicts"], ["feature.py"])
        self.assertEqual(self.git("rev-parse", "HEAD"), target)
        self.assertEqual(self.git("status", "--porcelain"), status)
        self.git("config", "merge.renormalize", "true")
        self.assertIn("renormalization", self.cli(*preview, target, code=2).stderr)

    def test_characterization_approval_covers_only_the_approved_existing_scenarios(self):
        self.init("--scenario", "format", "--scenario", "new-result",
                  "--existing-scenario", "answer", "--existing-scenario", "format",
                  "--require-characterization-approval")
        self.cli("decision", "example", "base-type", "--question", "What did the base return?")
        self.cli("decision", "example", "base-type", "--answer", "An integer.")
        state = self.snapshot()
        approval = self.repo / ".git/sunai/example/approval.json"
        payload = {
            "base": state["base"], "candidate": state["candidate"],
            "requirements_hash": state["requirements_hash"], "by": "maintainer",
            "scenarios": {"answer": "The implementation at the base returns the same integer."},
        }
        command = (sys.executable, "-c", "from feature import answer; assert answer() == 0")
        forward = ("characterize", "example", "answer", "--approval", str(approval))
        approval.write_text(json.dumps(payload))
        self.cli(*forward, "--", *command, code=2)
        self.cli("check", "example", "test", "--", *command)
        self.cli("characterize", "example", "answer", "--by", "maintainer", "--note", "Checked.",
                 "--", *command, code=2)
        self.cli("characterize", "example", "format", "--approval", str(approval),
                 "--", *command, code=2)
        approval.write_text(json.dumps(dict(payload, scenarios={**payload["scenarios"],
                                                               "new-result": "A new behavior."})))
        self.cli(*forward, "--", *command, code=2)
        approval.write_text(json.dumps(payload))
        self.cli(*forward, "--", *command)
        saved = self.snapshot()
        self.assertEqual(list(saved["forward_checks"]), ["answer"])
        self.assertEqual(saved["scenarios"]["answer"], [])
        receipt = saved["forward_checks"]["answer"]["approval"]
        (approval.parent / receipt["log"]).write_text("edited")
        self.assertIn("scenario answer: run characterize", self.snapshot("audit", code=1)["pending"])
        self.cli("decision", "example", "base-type", "--answer", "A string.")
        self.cli(*forward, "--", *command, code=2)

    def test_check_accepts_named_go_passes_and_rejects_skipped_tests(self):
        go = shutil.which("go")
        if go is None:
            self.skipTest("Go is unavailable")
        self.write("go.mod", "module example.com/check\n\ngo 1.18\n")
        self.write("check_test.go", (
            "package check\n"
            "import \"testing\"\n"
            "func TestPassed(t *testing.T) {}\n"
            "func TestSkipped(t *testing.T) { t.Skip(\"fixture\") }\n"
        ))
        self.init()
        command = (go, "test", "-json", "./...")
        self.cli("check", "example", "test", "--require-go-test", "example.com/check:TestPassed",
                 "--", *command)
        saved = self.snapshot()["checks"]["test"]
        self.assertEqual(saved["go_tests"], ["example.com/check:TestPassed"])
        self.assertEqual(saved["command"], list(command))
        self.cli("check", "example", "test", "--require-go-test", "example.com/check:TestPassed",
                 "--", go, "test", "./...", "-args", "-json", code=2)
        self.assertEqual(self.snapshot()["checks"]["test"], saved)
        self.cli("check", "example", "test", "--require-go-test", "example.com/check:TestPassed",
                 "--", go, "test", "-json", "-json=false", "./...", code=2)
        self.assertEqual(self.snapshot()["checks"]["test"], saved)
        self.cli("check", "example", "test", "--require-go-test", "example.com/check:TestSkipped",
                 "--", *command, code=2)
        self.assertNotIn("test", self.snapshot()["checks"])

    def test_existing_scenario_keeps_forward_evidence_separate_from_tdd(self):
        self.init("--existing-scenario", "answer")
        self.tdd("red", "--expect", "AssertionError", code=2)
        forward = ("characterize", "example", "answer", "--by", "maintainer",
                   "--note", "Existing behavior was confirmed in the base implementation.", "--",
                   sys.executable, "-c", "from feature import answer; assert answer() == 0")
        self.cli(*forward)
        self.assertEqual(self.snapshot()["scenarios"]["answer"], [])
        self.assertEqual(json.loads(self.cli("scenario-plan", "example").stdout)[0]["recorded"],
                         ["forward"])
        self.write("feature.py", "def answer():\n    return 0 * 2\n")
        self.assertIn("characterize", " ".join(self.snapshot("audit", code=1)["pending"]))

    def test_legacy_characterization_survives_upgrade_until_a_decision_changes(self):
        self.init("--existing-scenario", "answer")
        self.cli("decision", "example", "result", "--question", "What does the base return?")
        self.cli("decision", "example", "result", "--answer", "An integer.")
        self.cli("characterize", "example", "answer", "--by", "maintainer",
                 "--note", "Checked the base.", "--",
                 sys.executable, "-c", "from feature import answer; assert answer() == 0")
        state_path = self.repo / ".git/sunai/example/state.json"
        legacy = json.loads(state_path.read_text())
        legacy["forward_checks"]["answer"].pop("requirements_hash")
        state_path.write_text(json.dumps(legacy))
        before = json.loads(self.cli("scenario-plan", "example").stdout)[0]
        self.assertIsNone(before["next"])
        self.cli("decision", "example", "result", "--answer", "A string.")
        self.assertNotIn("answer", self.snapshot()["forward_checks"])
        after = json.loads(self.cli("scenario-plan", "example").stdout)[0]
        self.assertEqual(after["next"], "characterize")


if __name__ == "__main__":
    unittest.main()
