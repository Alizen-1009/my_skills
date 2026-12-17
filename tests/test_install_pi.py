from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import call, patch


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "install-pi.py"
SPEC = importlib.util.spec_from_file_location("install_pi", SCRIPT_PATH)
assert SPEC and SPEC.loader
install_pi = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = install_pi
SPEC.loader.exec_module(install_pi)

PI = "/usr/local/bin/pi"
NPM = "/usr/local/bin/npm"
PIN = "1.10.0"
PACKAGE = f"@earendil-works/pi-coding-agent@{PIN}"
PROBE = call([PI, "--version"], capture_output=True, text=True, check=False)
INSTALL = call([NPM, "install", "--global", "--ignore-scripts", PACKAGE], check=True)


def version_result(output: str, status: int = 0) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([PI, "--version"], status, stdout=output, stderr="")


class TargetSelectionTest(unittest.TestCase):
    def test_manages_pi_by_default_or_when_explicitly_requested(self) -> None:
        self.assertTrue(install_pi.should_manage_pi(None, None))
        self.assertTrue(install_pi.should_manage_pi("pi,codex", None))

    def test_skips_pi_for_other_agents_or_explicit_skill_destination(self) -> None:
        self.assertFalse(install_pi.should_manage_pi("codex", None))
        self.assertFalse(install_pi.should_manage_pi(None, "/tmp/skills"))


class InstallPiTest(unittest.TestCase):
    def run_cli(self, *args: str, pin: str = PIN, paths: tuple = (), results: tuple = ()) -> int:
        with (
            patch.object(sys, "argv", [str(SCRIPT_PATH), *args]),
            patch.object(Path, "read_text", return_value=json.dumps({"piVersion": pin})) as self.read,
            patch.object(install_pi.shutil, "which", side_effect=paths) as self.which,
            patch.object(install_pi.subprocess, "run", side_effect=results) as self.run,
            redirect_stdout(io.StringIO()) as self.stdout,
            redirect_stderr(io.StringIO()) as self.stderr,
        ):
            return install_pi.main()

    def test_list_prints_manifest_pin_without_probing_or_installing(self) -> None:
        self.assertEqual(self.run_cli("--list", "--agent", "pi,codex", pin="1.11.2"), 0)
        self.assertEqual(self.stdout.getvalue(), "pi\tnpm:@earendil-works/pi-coding-agent@1.11.2\n")
        self.which.assert_not_called()
        self.run.assert_not_called()

    def test_dest_and_other_agents_skip_even_manifest_lookup(self) -> None:
        for args in (("--agent", "pi", "--dest", "/tmp/skills"), ("--agent", "codex")):
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args), 0)
                self.read.assert_not_called()
                self.which.assert_not_called()
                self.run.assert_not_called()

    def test_rejects_non_exact_pin(self) -> None:
        self.assertNotEqual(self.run_cli(pin="^1.10.0"), 0)
        self.assertIn("piVersion", self.stderr.getvalue())
        self.which.assert_not_called()
        self.run.assert_not_called()

    def test_installs_missing_pi_and_verifies_it_on_path(self) -> None:
        result = self.run_cli(paths=(None, NPM, PI), results=(None, version_result(PIN)))
        self.assertEqual(result, 0)
        self.assertEqual(self.which.call_args_list, [call("pi"), call("npm"), call("pi")])
        self.assertEqual(self.run.call_args_list, [INSTALL, PROBE])

    def test_dry_run_only_reports_missing_pi_install(self) -> None:
        self.assertEqual(self.run_cli("--dry-run", paths=(None, NPM)), 0)
        self.assertIn(f"npm install --global --ignore-scripts {PACKAGE}", self.stdout.getvalue())
        self.run.assert_not_called()

    def test_dry_run_only_probes_older_pi_and_reports_upgrade(self) -> None:
        result = self.run_cli("--dry-run", paths=(PI, NPM), results=(version_result("1.9.0"),))
        self.assertEqual(result, 0)
        self.assertIn(f"npm install --global --ignore-scripts {PACKAGE}", self.stdout.getvalue())
        self.assertEqual(self.run.call_args_list, [PROBE])

    def test_matching_version_only_probes_pi(self) -> None:
        self.assertEqual(self.run_cli(paths=(PI,), results=(version_result(PIN + "\n"),)), 0)
        self.assertEqual(self.run.call_args_list, [PROBE])

    def test_upgrades_older_pi_numerically_and_verifies_exact_pin(self) -> None:
        result = self.run_cli(
            paths=(PI, NPM, PI),
            results=(version_result("pi v1.9.12"), None, version_result(PIN)),
        )
        self.assertEqual(result, 0)
        self.assertEqual(self.run.call_args_list, [PROBE, INSTALL, PROBE])

    def test_fails_if_install_does_not_produce_exact_pin_on_path(self) -> None:
        result = self.run_cli(paths=(None, NPM, PI), results=(None, version_result("1.11.0")))
        self.assertNotEqual(result, 0)
        self.assertIn(PIN, self.stderr.getvalue())
        self.assertIn("1.11.0", self.stderr.getvalue())
        self.assertEqual(self.run.call_args_list, [INSTALL, PROBE])

    def test_unknown_or_failed_version_probe_never_overwrites_existing_pi(self) -> None:
        for probe in (
            version_result("unknown"),
            version_result("requires library 0.2.0"),
            version_result("1.9.0", status=1),
            OSError("cannot execute"),
        ):
            for args in ((), ("--dry-run",)):
                with self.subTest(probe=probe, args=args):
                    self.assertNotEqual(self.run_cli(*args, paths=(PI,), results=(probe,)), 0)
                    self.assertIn("--version", self.stderr.getvalue())
                    self.assertIn(PI, self.stderr.getvalue())
                    self.assertEqual(self.run.call_args_list, [PROBE])

    def test_prerelease_numbers_are_compared_numerically(self) -> None:
        result = self.run_cli(
            pin="1.10.0-rc.9", paths=(PI,), results=(version_result("1.10.0-rc.10"),)
        )
        self.assertEqual(result, 0)
        self.assertIn("newer", self.stdout.getvalue())
        self.assertEqual(self.run.call_args_list, [PROBE])

    def test_newer_pi_is_kept_even_in_dry_run(self) -> None:
        for args in ((), ("--dry-run",)):
            with self.subTest(args=args):
                result = self.run_cli(*args, pin="1.9.12", paths=(PI,), results=(version_result(PIN),))
                self.assertEqual(result, 0)
                self.assertIn("newer", self.stdout.getvalue())
                self.assertIn(PIN, self.stdout.getvalue())
                self.assertIn("1.9.12", self.stdout.getvalue())
                self.assertEqual(self.run.call_args_list, [PROBE])


if __name__ == "__main__":
    unittest.main()
