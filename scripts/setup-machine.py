#!/usr/bin/env python3
"""New-machine setup. Run via setup.sh so Python, Node and PATH are ready."""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import shared_skills

ROOT = Path(__file__).resolve().parents[1]
BASE = Path.home() / ".local/share/my-skills"
AGY_RELEASES = "https://antigravity-cli-auto-updater-974169037036.us-central1.run.app/manifests"
NPM_CLIS = {"pi": "@earendil-works/pi-coding-agent", "codex": "@openai/codex"}


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise ValueError(f"Expected a stable release, got {value!r}")
    return tuple(map(int, value.split(".")))


def installed(exe):
    if not exe.exists():
        return None
    output = subprocess.check_output([exe, "--version"], text=True, timeout=30).strip()
    value = output.removeprefix("codex-cli ").removeprefix("v")
    version(value)
    return value


def needs_update(exe, release):
    wanted = version(release)
    current = installed(exe)
    if current and version(current) >= wanted:
        print(f"[OK] {exe.name} {current} (latest: {release})")
        return False
    print(f"[INSTALL] {exe.name} {release}", flush=True)
    return True


def install_npm_clis(base):
    packages = []
    expected = {}
    for name, package in NPM_CLIS.items():
        release = json.loads(subprocess.check_output(
            ["npm", "view", package + "@latest", "version", "--json"], text=True, timeout=90
        ))
        exe = base / "bin" / name
        if needs_update(exe, release):
            packages.append(f"{package}@{release}")
            expected[exe] = release
    if packages:
        subprocess.run(["npm", "install", "--global", "--prefix", base, "--ignore-scripts",
                        "--include=optional", "--no-audit", "--no-fund", *packages], check=True)
    for exe, release in expected.items():
        if installed(exe) != release:
            raise ValueError(f"{exe} did not report the requested version {release}")


def download(url, dest):
    subprocess.run(["curl", "-qfsSL", "--proto", "=https", "--connect-timeout", "15",
                    "--max-time", "600", "--retry", "2", "-o", dest, url], check=True)


def install_agy(base):
    # Same platform manifest and SHA-512 as Google's installer. Don't run a
    # downloaded shell script or let it change the user's primary agy install.
    arch = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "amd64"}[platform.machine()]
    target = f"{platform.system().lower()}_{arch}"
    exe = base / "bin/agy"
    with tempfile.TemporaryDirectory(dir=base) as temp:
        manifest = Path(temp) / "release.json"
        download(f"{AGY_RELEASES}/{target}.json", manifest)
        info = json.loads(manifest.read_text())
        if not needs_update(exe, info["version"]):
            return
        url = info["url"]
        if not url.startswith("https://storage.googleapis.com/antigravity-public/"):
            raise ValueError("Unexpected Antigravity release host or bucket")
        payload = Path(temp) / "release"
        download(url, payload)
        with payload.open("rb") as stream:
            if hashlib.file_digest(stream, "sha512").hexdigest() != info["sha512"]:
                raise ValueError("Antigravity release SHA-512 mismatch")
        staged = Path(temp) / "agy"
        if url.split("?")[0].endswith(".tar.gz"):
            with tarfile.open(payload, "r:gz") as archive:
                member = archive.getmember("antigravity")
                if not member.isfile():
                    raise ValueError("Invalid Antigravity executable")
                with archive.extractfile(member) as src, staged.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
        else:
            payload.rename(staged)
        staged.chmod(0o755)
        if installed(staged) != info["version"]:
            raise ValueError("Antigravity executable version mismatch")
        staged.replace(exe)


def configure_path(home):
    shell = Path(os.environ.get("SHELL", "")).name
    line = 'export PATH="$HOME/.local/share/my-skills/bin:$HOME/.local/share/my-skills/node/bin:$PATH"'
    if shell not in {"bash", "zsh"} or os.environ.get("MY_SKILLS_NO_PROFILE") == "1":
        print(f"[PATH] Add to your shell configuration: {line}")
        return
    profile = home / (".zshrc" if shell == "zsh" else ".bashrc")
    if profile.is_symlink() or (profile.exists() and not profile.is_file()):
        print(f"[PATH] Not modifying {profile}; add manually: {line}")
        return
    if not profile.exists() or line not in profile.read_text().splitlines():
        with profile.open("a") as file:
            file.write(f"\n# my_skills: Pi, Codex and Antigravity CLI\n{line}\n")
        print(f"[PATH] Added command directory to {profile}")
    print(f"[PATH] Open a new terminal, or run: {line}")


def main():
    if len(sys.argv) != 1:
        raise ValueError("Use ./setup.sh [--dry-run]")
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    os.environ["npm_config_ignore_scripts"] = "true"
    skills = shared_skills.select(ROOT, BASE / "sources")
    install_npm_clis(BASE)
    install_agy(BASE)
    subprocess.run([sys.executable, "-B", ROOT / "scripts/install-pi-packages.py", "--agent", "pi"],
                   cwd=BASE, check=True)
    shared_skills.sync(skills, Path.home() / ".agents/skills", BASE / "skills.json")
    configure_path(Path.home())
    print("[LOGIN] Start pi and use /login; run codex login; start agy and sign in.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, tarfile.TarError) as error:
        sys.exit(f"setup: {error}")
