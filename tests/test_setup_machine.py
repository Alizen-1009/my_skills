from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    machine = import_module("setup-machine")
    skills = import_module("shared_skills")
finally:
    sys.path.pop(0)


class MachineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        (self.home / "bin").mkdir()
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def test_installs_only_needed_exact_npm_versions_into_private_prefix(self):
        with (patch.object(machine, "installed", side_effect=["1.12.0", None, "0.178.0"]),
              patch.object(subprocess, "check_output", side_effect=['"1.10.0"', '"0.178.0"']),
              patch.object(subprocess, "run") as run):
            machine.install_npm_clis(self.home)
        args = run.call_args.args[0]
        self.assertIn("@openai/codex@0.178.0", args)
        self.assertFalse(any("pi-coding-agent" in str(s) for s in args))
        self.assertEqual(args[args.index("--prefix") + 1], self.home)
        self.assertIn("--ignore-scripts", args)

    def test_unexpected_registry_tag_is_not_installed(self):
        with (patch.object(subprocess, "check_output", return_value='"1.11.0-beta.1"'),
              patch.object(subprocess, "run") as run, self.assertRaises(ValueError)):
            machine.install_npm_clis(self.home)
        run.assert_not_called()

    def test_agy_checks_hash_and_version_before_replacement(self):
        archive = self.home / "test.tar.gz"
        with tarfile.open(archive, "w:gz") as package:
            member = tarfile.TarInfo("antigravity")
            member.size = 3
            package.addfile(member, io.BytesIO(b"new"))
        info = {"version": "1.5.32", "sha512": "wrong",
                "url": "https://storage.googleapis.com/antigravity-public/test.tar.gz"}
        exe = self.home / "bin/agy"
        exe.write_bytes(b"old")

        def download(url, dest):
            if url.endswith(".json"):
                dest.write_text(json.dumps(info))
            else:
                shutil.copyfile(archive, dest)

        with (patch.object(machine, "download", side_effect=download),
              patch.object(machine, "installed", side_effect=["1.5.20", "1.5.20", "1.5.32"])):
            with self.assertRaisesRegex(ValueError, "SHA-512"):
                machine.install_agy(self.home)
            self.assertEqual(exe.read_bytes(), b"old")
            info["sha512"] = hashlib.sha512(archive.read_bytes()).hexdigest()
            machine.install_agy(self.home)
        self.assertEqual(exe.read_bytes(), b"new")
        self.assertTrue(os.access(exe, os.X_OK))

    def test_path_setup_is_idempotent_and_optional(self):
        rc = self.home / ".zshrc"
        rc.write_text("# keep me\n")
        with patch.dict(os.environ, {"SHELL": "/bin/zsh", "MY_SKILLS_NO_PROFILE": "1"}):
            machine.configure_path(self.home)
            self.assertEqual(rc.read_text(), "# keep me\n")
            os.environ.pop("MY_SKILLS_NO_PROFILE")
            machine.configure_path(self.home)
            machine.configure_path(self.home)
        self.assertTrue(rc.read_text().startswith("# keep me\n"))
        self.assertEqual(rc.read_text().count("export PATH="), 1)

    def test_real_local_git_resolution_and_non_destructive_skill_refresh(self):
        remote = self.home / "remote"
        source = remote / "skills/example"
        source.mkdir(parents=True)
        md = source / "SKILL.md"
        md.write_text("one")
        extra = remote / "skills/surprise"
        extra.mkdir()
        (extra / "SKILL.md").touch()

        def git(*args):
            return skills.git("-c", "user.name=Test", "-c", "user.email=test@example.org", *args, cwd=remote)

        git("init", "--quiet")
        git("add", ".")
        git("commit", "-qm", "one")
        git("tag", "v1.9.0")
        entry = dict(id="example", kind="git-submodule", path="external/example", repo=str(remote),
                     setup_ref="HEAD", include=["example"])
        (self.home / "skill-sources.json").write_text(json.dumps({"sources": [entry]}))
        dest = self.home / ".agents/skills"
        state = self.home / "state.json"
        copied = dest / "example/SKILL.md"

        def refresh():
            selected = skills.select(self.home, self.home / "cache")
            skills.sync(selected, dest, state)

        refresh()
        self.assertFalse((dest / "surprise").exists())
        self.assertFalse((self.home / "external").exists())
        self.assertEqual(copied.read_text(), "one")
        before = copied.stat().st_ino
        refresh()
        self.assertEqual(copied.stat().st_ino, before)
        md.write_text("two")
        git("commit", "-qam", "two")
        git("tag", "-a", "v1.10.0", "-m", "stable")
        git("tag", "v1.11.0-rc.1")
        self.assertEqual(skills.resolve(dict(entry, setup_ref="stable-tag"), self.home),
                         (git("rev-parse", "HEAD"), "v1.10.0"))
        refresh()
        self.assertEqual(copied.read_text(), "two")
        copied.write_text("hand edited")
        refresh()
        self.assertEqual(copied.read_text(), "hand edited")
        state.unlink()
        refresh()
        self.assertEqual(copied.read_text(), "hand edited")
        (source / "link").symlink_to(self.home / "state.json")
        git("add", ".")
        git("commit", "-qm", "link")
        with self.assertRaisesRegex(ValueError, "links"):
            refresh()
        md.unlink()
        git("commit", "-qam", "removed")
        with self.assertRaisesRegex(ValueError, "missing"):
            refresh()
        self.assertEqual(copied.read_text(), "hand edited")

    def test_only_explicitly_allowlisted_sources_can_follow_head(self):
        with self.assertRaisesRegex(ValueError, "allowlist"):
            skills.resolve({"id": "example", "setup_ref": "HEAD"}, self.home)

    def test_new_machine_leaves_risky_sources_on_repository_gitlinks(self):
        root = SCRIPTS.parent
        entries = json.loads((root / "skill-sources.json").read_text())["sources"]
        for entry in entries:
            if entry.get("setup_ref"):
                self.assertTrue(entry.get("include"))
            if entry["id"] in ("mattpocock-skills", "supervisor-skills"):
                with patch.object(skills, "git", return_value="a" * 40) as git:
                    self.assertEqual(skills.resolve(entry, root), ("a" * 40, "pinned"))
                    git.assert_called_once_with("rev-parse", "HEAD:" + entry["path"], cwd=root)
