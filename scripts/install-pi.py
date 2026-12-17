#!/usr/bin/env python3
"""Install the pinned Pi CLI when missing or older, without downgrading Pi."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


PI_PACKAGE = "@earendil-works/pi-coding-agent"
VERSION_SUFFIX = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
VERSION_PATTERN = rf"[0-9]+\.[0-9]+\.[0-9]+(?:-{VERSION_SUFFIX})?(?:\+{VERSION_SUFFIX})?"


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def should_manage_pi(agent: str | None, dest: str | None) -> bool:
    if dest:
        return False
    requested = {name.strip() for name in (agent or "").split(",") if name.strip()}
    return not requested or "pi" in requested


def load_pinned_version() -> str:
    manifest_path = repo_root() / "pi-packages.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ValueError(f"Missing Pi package manifest: {manifest_path}") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in {manifest_path}: {error}") from error

    version = str(manifest.get("piVersion", "")).strip() if isinstance(manifest, dict) else ""
    if not re.fullmatch(VERSION_PATTERN, version):
        raise ValueError("pi-packages.json must contain a valid piVersion")
    return version


def get_pi_version(pi: str) -> str | None:
    try:
        result = subprocess.run([pi, "--version"], capture_output=True, text=True, check=False)
    except (OSError, UnicodeError):
        return None
    if result.returncode != 0:
        return None
    # Don't mistake a dependency version in a diagnostic for the Pi version.
    output = result.stdout.strip() or result.stderr.strip()
    match = re.fullmatch(rf"(?:[Pp]i\s+)?v?({VERSION_PATTERN})", output)
    return match.group(1) if match else None


def version_key(version: str) -> tuple:
    # Build metadata has no precedence; releases sort after their prereleases.
    release, _, prerelease = version.partition("+")[0].partition("-")
    identifiers = tuple(
        (0, int(part)) if part.isdigit() else (1, part) for part in prerelease.split(".")
    )
    return tuple(map(int, release.split("."))), not prerelease, identifiers


def ensure_pi(version: str, dry_run: bool) -> int:
    pi = shutil.which("pi")
    current_version = get_pi_version(pi) if pi else None
    if pi and current_version is None:
        print(
            f"Cannot determine Pi CLI version from {pi} --version; refusing to overwrite it.",
            file=sys.stderr,
        )
        return 1
    if current_version == version:
        print(f"[OK] Pi CLI {version} is installed")
        return 0
    if current_version and version_key(current_version) > version_key(version):
        print(f"[SKIP] Keeping Pi CLI {current_version}; newer than pinned {version} (no downgrade)")
        return 0

    npm = shutil.which("npm")
    if not npm:
        print(
            "npm is required to install Pi. Install Node.js 22.19 or newer and retry.",
            file=sys.stderr,
        )
        return 1

    package_spec = f"{PI_PACKAGE}@{version}"
    if dry_run:
        action = "install" if current_version is None else f"upgrade Pi {current_version} to"
        print(
            f"[DRY] npm install --global --ignore-scripts {package_spec} "
            f"({action} {version})"
        )
        return 0

    if current_version is None:
        print(f"[INSTALL] Pi CLI {version}")
    else:
        print(f"[INSTALL] Upgrade Pi CLI {current_version} -> {version}")
    subprocess.run(
        [npm, "install", "--global", "--ignore-scripts", package_spec],
        check=True,
    )

    installed_pi = shutil.which("pi")
    installed_version = get_pi_version(installed_pi) if installed_pi else None
    if installed_version != version:
        print(
            f"Pi installation did not produce expected version {version}; found {installed_version or 'none'}",
            file=sys.stderr,
        )
        return 1
    print(f"[OK] Pi CLI {version} installed")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install the pinned Pi CLI if missing or older.",
        add_help=True,
    )
    parser.add_argument("--agent", help="Comma-separated harness targets from bootstrap.sh")
    parser.add_argument("--dest", help="Explicit skill destination; skips Pi installation")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--list", action="store_true")
    args, _unknown = parser.parse_known_args()

    if not should_manage_pi(args.agent, args.dest):
        print("[SKIP] Pi CLI was not requested")
        return 0

    try:
        version = load_pinned_version()
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1

    if args.list:
        print(f"pi\tnpm:{PI_PACKAGE}@{version}")
        return 0
    return ensure_pi(version, args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
