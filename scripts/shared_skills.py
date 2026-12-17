"""Resolve the new-machine skill set without moving the repository's submodules."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path

installer = import_module("install-skills")


def git(*args, cwd):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True, timeout=300).strip()


def resolve(entry, root):
    ref = entry.get("setup_ref")
    if not ref:
        return git("rev-parse", "HEAD:" + entry["path"], cwd=root), "pinned"
    if not entry.get("include"):
        raise ValueError(f"{entry['id']}: tracking requires an explicit allowlist")
    if ref == "HEAD":
        result = git("ls-remote", "--exit-code", entry["repo"], "HEAD", cwd=root)
        return result.split()[0], ref
    if ref != "stable-tag":
        raise ValueError(f"Unsupported setup_ref: {ref}")
    tags = git("ls-remote", "--tags", entry["repo"], "v*", cwd=root)
    refs = {name: sha for sha, name in (row.split() for row in tags.splitlines())}
    stable = [name for name in refs if re.fullmatch(r"refs/tags/v\d+\.\d+\.\d+", name)]
    if not stable:
        raise ValueError(f"No stable release for {entry['id']}")
    tag = max(stable, key=lambda name: tuple(map(int, name.removeprefix("refs/tags/v").split("."))))
    return refs.get(tag + "^{}", refs[tag]), tag.removeprefix("refs/tags/")


def checkout(entry, root, cache):
    name = entry["id"]
    revision, label = resolve(entry, root)
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError(f"Invalid revision for {name}: {revision!r}")
    print(f"[SKILLS] {name} {label} {revision}", flush=True)
    # Retain the directory name: some repositories are themselves one skill.
    folder = Path(entry["path"]).name
    path = cache / revision / folder
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            git("init", "--quiet", cwd=temp)
            git("fetch", "--quiet", "--depth=1", "--no-tags", entry["repo"], revision, cwd=temp)
            git("checkout", "--quiet", "--detach", revision, cwd=temp)
            Path(temp).rename(path)
    if (path.is_symlink() or not (path / ".git").is_dir()
            or git("rev-parse", "HEAD", cwd=path) != revision
            or git("status", "--porcelain", "--ignored", cwd=path)):
        raise ValueError(f"Unexpected or modified checkout, inspect before retrying: {path}")
    return name, path.resolve()


def select(root, cache):
    entries = json.loads((root / "skill-sources.json").read_text())["sources"]
    upstream = [e for e in entries if e.get("enabled", True) and e["kind"] == "git-submodule"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        checkouts = dict(pool.map(lambda e: checkout(e, root, cache), upstream))
    sources = installer.load_sources(root, checkouts)
    for source in sources:
        if source.layer != "upstream":
            continue
        repo = checkouts[source.id]
        selected = installer.discover_skills(source)
        missing = source.include.difference(s.name for s in selected)
        if missing or not source.root.is_dir() or not source.root.resolve().is_relative_to(repo):
            raise ValueError(f"{source.id}: upstream layout changed; missing {sorted(missing)}")
        for skill in selected:
            # The normal copy installer follows supporting links. Never follow
            # them from a moving remote into arbitrary files on this machine.
            if (not skill.path.is_relative_to(repo) or ".git" in skill.path.relative_to(repo).parts
                    or any(p.is_symlink() for p in skill.path.rglob("*"))):
                raise ValueError(f"Review upstream links before installing {skill.name}")
    skills, warnings = installer.discover_sources(sources)
    if warnings or not skills:
        raise ValueError(f"Unexpected skill selection: {warnings}")
    return skills


def digest(folder):
    """Include paths and modes, and treat any user-added link as a local edit."""
    if folder.is_symlink() or not folder.is_dir():
        return None
    result = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            return None
        result.update(os.fsencode(path.relative_to(folder)) + b"\0")
        result.update(str(path.stat().st_mode).encode() + b"\0")
        if path.is_file():
            with path.open("rb") as file:
                result.update(hashlib.file_digest(file, "sha256").digest())
    return result.hexdigest()


def sync(skills, dest, state):
    """Publish complete copies. Only refresh untouched copies from our last run."""
    known = json.loads(state.read_text()) if state.exists() else {}
    if dest.is_symlink():
        raise ValueError(f"Refusing to manage a linked skill directory: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    changed = skipped = 0
    for skill in skills:
        target = dest / skill.name
        previous = known.get(skill.name)
        exists = target.exists() or target.is_symlink()
        if exists and (not previous or digest(target) != previous):
            print(f"[SKIP] Unmanaged or locally edited: {target}")
            skipped += 1
            continue
        with tempfile.TemporaryDirectory(dir=dest, prefix=".setup-") as temp:
            stage = Path(temp)
            installer.install_skill(skill, stage, "copy", False, False)
            incoming = stage / skill.name
            fingerprint = digest(incoming)
            if exists and fingerprint == previous:
                continue
            backup = stage / ".previous"
            if exists:
                target.rename(backup)
            try:
                incoming.rename(target)
            finally:
                if exists and not target.exists():
                    backup.rename(target)
            known[skill.name] = fingerprint
            with tempfile.NamedTemporaryFile(mode="w", dir=state.parent, delete=False) as pending:
                json.dump(known, pending, indent=2)
            Path(pending.name).replace(state)
            changed += 1
    print(f"[SKILLS] {len(skills)} selected, {changed} updated, {skipped} conflicts kept at {dest}")
