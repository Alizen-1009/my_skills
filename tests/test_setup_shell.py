from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


SETUP = Path(__file__).resolve().parents[1] / "setup.sh"
PYTHON = '''
[ "$1" = -B ]
if [ "$2" = -c ]; then exit 0; fi
[ "$2" = scripts/setup-machine.py ] && [ -f "$2" ]
printf '%s\\n' "$PWD" "$PATH" "$0" "$*"
'''


class SetupShellTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "test repo"
        self.home = self.root / "test home"
        self.tools = self.root / "tools"
        self.base = self.home / ".local/share/my-skills"
        self.log = self.root / "calls"
        self.home.mkdir()
        self.tools.mkdir()
        (self.repo / "scripts").mkdir(parents=True)
        (self.repo / "scripts/setup-machine.py").touch()
        self.setup = self.repo / "setup.sh"
        shutil.copy2(SETUP, self.setup)
        # Deliberately exclude host runtimes, downloaders and package managers.
        for name in ("bash", "dirname", "mkdir", "mktemp", "rm", "ln", "mv"):
            (self.tools / name).symlink_to(shutil.which(name))
        self.env = dict(HOME=str(self.home), PATH=str(self.tools), LOG=str(self.log),
                        TOOLS=str(self.tools), OS="Darwin", ARCH="arm64")
        self.tool("uname", 'case "$1" in -s) printf "%s" "$OS" ;; -m) printf "%s" "$ARCH" ;; esac')
        self.tool("getconf", '[ "$1" = GNU_LIBC_VERSION ]')
        for name in ("git", "curl", "tar", "sha256sum"):
            self.tool(name, 'printf "%s\\n" "$0" >> "$LOG"; exit 1')

    def tool(self, name, body):
        path = self.tools / name
        path.write_text("#!/bin/sh\nset -eu\n" + body + "\n", encoding="utf-8")
        path.chmod(0o755)

    def invoke(self, *args, status=0):
        result = subprocess.run([str(self.setup), *args], cwd=self.root, env=self.env,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def test_offline_preview_help_and_rejected_arguments_do_nothing(self):
        for name in ("python3", "node", "npm", "uv", "uname"):
            self.tool(name, 'printf "%s\\n" "$0" >> "$LOG"; exit 1')
        plan = self.invoke("--dry-run").stdout
        for term in ("3.12", "24.15.0", "SHA256", "Pi", "Codex", "npm", "agy",
                     "upstream", "~/.agents/skills", "unmanaged", "settings", "manually"):
            self.assertIn(term, plan)
        self.assertIn("--dry-run", self.invoke("--help").stdout)
        for args in [("",), ("--unknown",), ("--dry-run", "extra"), ("--help", "extra")]:
            self.invoke(*args, status=2)
        self.assertFalse(self.log.exists())
        self.assertEqual(list(self.home.iterdir()), [])

    def test_reuse_at_node_threshold_and_forward_from_repo_root(self):
        self.tool("python3", PYTHON)
        self.tool("node", 'printf "v24.15.0\\n"')
        self.tool("npm", '[ "$1" = --version ]')
        output = self.invoke().stdout.splitlines()
        self.assertEqual(output, [str(self.repo), f"{self.base}/bin:{self.base}/node/bin:{self.tools}",
                                  str(self.tools / "python3"), "-B scripts/setup-machine.py"])
        self.assertFalse(self.log.exists())
        self.assertFalse((self.base / "bin").exists())
        self.assertFalse((self.base / "node").exists())

    def test_upgrades_node_via_nvm_when_present(self):
        self.tool("python3", PYTHON)
        self.tool("node", 'printf "v24.12.0\\n"')
        self.tool("npm", '[ "$1" = --version ]')
        nvm_dir = self.home / ".nvm"
        nvm_dir.mkdir()
        nvm_bin = self.root / "nvm-node/bin"
        nvm_bin.mkdir(parents=True)
        for name, body in [("node", 'printf "v26.15.0\\n"'), ("npm", "exit 0")]:
            p = nvm_bin / name
            p.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
            p.chmod(0o755)
        (nvm_dir / "nvm.sh").write_text(
            f'nvm() {{\n'
            f'  printf "nvm %s\\n" "$*" >> "$LOG"\n'
            f'  if [ "$1" = install ]; then export PATH="{nvm_bin}:$PATH"; fi\n'
            f'}}\n',
            encoding="utf-8",
        )
        self.invoke()
        self.assertEqual(self.log.read_text().splitlines(), [
            "nvm install 26.15.0 --reinstall-packages-from=current",
            "nvm alias default 26.15.0",
        ])
        self.assertFalse((self.base / "node").exists())

    def test_bootstrap_both_runtimes_and_reuse_on_second_run(self):
        self.env.update(OS="Linux", ARCH="x86_64")
        self.tool("python3", "exit 1")
        self.tool("node", 'printf "v24.14.99\\n"')
        self.tool("npm", "exit 0")
        self.tool("managed", PYTHON)
        self.tool("new-node", 'printf "v26.15.0\\n"')
        self.tool("new-uv", '''
[ "$*" = 'python install 3.13' ]
ln -s "$TOOLS/managed" "$UV_PYTHON_BIN_DIR/python3.13"
''')
        self.tool("curl", '''
while [ "$1" != -o ]; do shift; done
printf '%s\\n' "$3" >> "$LOG"
printf '%s\\n' "${3##*/}" > "$2"
''')
        self.tool("sha256sum", '''
read -r archive
case "$archive" in
  uv-*) printf '%s  -\\n' aed32e5d7f83da8d91dc5cd266791282eb2c4d0393ae825d26786d1cf72ac55c ;;
  node-*) printf '%s  -\\n' a531f5c08156828506cb0db029ef0ed4c4411482a2961763bcb1408ff2dbc0c0 ;;
esac
''')
        self.tool("tar", '''
read -r archive < "$2"
dir="$4/${archive%.tar.gz}"
mkdir -p "$dir/bin"
case "$archive" in
  uv-*) ln -s "$TOOLS/new-uv" "$dir/uv" ;;
  node-*) ln -s "$TOOLS/new-node" "$dir/bin/node"; ln -s "$TOOLS/npm" "$dir/bin/npm" ;;
esac
''')
        for command in ("python3.13", "python3"):
            self.assertIn(str(self.base / "bin" / command), self.invoke().stdout.splitlines())
        self.assertTrue((self.base / "bin/python3").samefile(self.tools / "managed"))
        self.assertEqual(self.log.read_text().splitlines(), [
            "https://github.com/astral-sh/uv/releases/download/0.13.17/uv-x86_64-unknown-linux-gnu.tar.gz",
            "https://nodejs.org/dist/v26.15.0/node-v26.15.0-linux-x64.tar.gz",
        ])
        self.assertFalse(list(self.base.glob(".setup.*")))

    def test_existing_uv_can_locate_managed_python_without_bin_link(self):
        self.tool("node", 'printf "v25.0.0\\n"')
        self.tool("npm", "exit 0")
        self.tool("managed", PYTHON)
        self.tool("uv", '''
[ "$UV_PYTHON_BIN_DIR" = "$HOME/.local/share/my-skills/bin" ]
case "$*" in
  'python install 3.13') exit 0 ;;
  'python find --managed-python 3.13') printf '%s\\n' "$TOOLS/managed" ;;
  *) exit 1 ;;
esac
''')
        python = self.base / "bin/python3.13"
        self.assertIn(str(python), self.invoke().stdout.splitlines())
        self.assertTrue(python.samefile(self.tools / "managed"))
        self.assertFalse(self.log.exists())

    def test_missing_npm_bad_shasum_stops_before_tar(self):
        self.tool("python3", PYTHON)
        self.tool("node", 'printf "v26.15.0\\n"')
        (self.tools / "sha256sum").unlink()
        self.tool("shasum", '[ "$*" = "-a 256" ]; printf "bad  -\\n"')
        self.tool("curl", 'while [ "$1" != -o ]; do shift; done; printf bad > "$2"')
        self.assertIn("SHA256 mismatch: node-v26.15.0-darwin-arm64", self.invoke(status=1).stderr)
        self.assertFalse(self.log.exists())
        self.assertFalse((self.base / "node").exists())
        self.assertFalse(list(self.base.glob(".setup.*")))

    def test_existing_directory_and_dangling_symlink_are_not_replaced(self):
        (self.base / "bin").mkdir(parents=True)
        uv = self.base / "bin/uv"
        uv.symlink_to("missing")
        self.assertIn(str(uv), self.invoke(status=1).stderr)
        self.assertTrue(uv.is_symlink())
        self.tool("python3", PYTHON)
        node = self.base / "node"
        node.mkdir()
        (node / "mine").touch()
        self.assertIn(str(node), self.invoke(status=1).stderr)
        self.assertTrue((node / "mine").exists())
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()
