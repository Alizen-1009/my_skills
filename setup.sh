#!/usr/bin/env bash
set -euo pipefail

usage() { printf '%s\n' 'Usage: ./setup.sh [--dry-run | --help]' 'Set up Pi, Codex, Antigravity CLI and skills. --dry-run prints the offline plan.'; }
die() { printf 'setup: %s\n' "$*" >&2; exit 1; }
case "$#:${1-}" in
  0:) ;;
  1:--help) usage; exit 0 ;;
  1:--dry-run)
    printf '%s\n' \
      '[DRY] Reuse Python >=3.12 or install Python 3.13 via uv into ~/.local/share/my-skills/bin.' \
      '[DRY] Reuse Node >=24.15.0 with npm; if older/missing, upgrade via nvm or install verified Node 26.15.0 (SHA256).' \
      '[DRY] Run scripts/setup-machine.py: resolve latest Pi and Codex from npm, verify Antigravity CLI (agy), update in place when possible.' \
      '[DRY] Cache allowed upstream skill revisions under ~/.local/share/my-skills/sources; share ~/.agents/skills and preserve unmanaged files.' \
      '[DRY] Install pinned Pi packages, merge settings, append PATH to .bashrc/.zshrc only if private binaries were installed (unless MY_SKILLS_NO_PROFILE=1), then log in manually.'
    exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

CDPATH= cd -- "$(dirname "${BASH_SOURCE[0]}")"
base=${HOME:?}/.local/share/my-skills
bin=$base/bin
[[ ! -L $base && ! -L $bin ]] || die "Unexpected symlink at $base or $bin"
export PATH="$bin:$base/node/bin:$PATH"
for tool in git curl tar; do command -v "$tool" >/dev/null || die "Missing $tool"; done
sha=(sha256sum)
if ! command -v sha256sum >/dev/null; then
  command -v shasum >/dev/null || die 'Missing sha256sum or shasum'
  sha=(shasum -a 256)
fi

case "$(uname -s)-$(uname -m)" in
  Darwin-arm64|Darwin-aarch64)
    uv_target=aarch64-apple-darwin; node_target=darwin-arm64
    uv_sha=12d7e5283a4107716389940d8b7b9eff3e5e8152edf3cf51b26d3a7b6736b4ab
    node_sha=6de622de10ad1bd66a25d6d5d9cef09aafc9b9985a79e83dfa0d52f0c93be406 ;;
  Darwin-x86_64)
    uv_target=x86_64-apple-darwin; node_target=darwin-x64
    uv_sha=eb37547e938896bcaa35fb0d7e52b41cb5f62cf4e41f5ea5cc676216e8ef25ff
    node_sha=4cb7bb2d4757f21159359588d340a77df31c6055af4948e0891de910474f7f06 ;;
  Linux-arm64|Linux-aarch64)
    uv_target=aarch64-unknown-linux-gnu; node_target=linux-arm64
    uv_sha=2eefc2d3869caf3d37b709ac7c06b5edf41fedae286a0c0d98f62ee20f8980b4
    node_sha=7fee839b2ac4e5f1ed4cf56c2e484b317e9ca8e06b7829fa10ba465a98251e67 ;;
  Linux-x86_64)
    uv_target=x86_64-unknown-linux-gnu; node_target=linux-x64
    uv_sha=aed32e5d7f83da8d91dc5cd266791282eb2c4d0393ae825d26786d1cf72ac55c
    node_sha=a531f5c08156828506cb0db029ef0ed4c4411482a2961763bcb1408ff2dbc0c0 ;;
  *) die 'Requires macOS or glibc Linux on x86_64 or arm64' ;;
esac
if [[ $node_target == linux-* ]]; then
  getconf GNU_LIBC_VERSION >/dev/null 2>&1 || die 'Linux requires glibc'
fi

# Stage on the destination filesystem; only move the verified release into place.
install_release() (
  archive=${1##*/}; dest=$3
  [[ ! -e $dest && ! -L $dest ]] || die "Refusing to replace $dest"
  tmp=$(mktemp -d "$base/.setup.XXXXXXXX")
  trap 'rm -rf -- "$tmp"' EXIT
  curl -qfsSL --proto '=https' --connect-timeout 15 --max-time 600 --retry 2 -o "$tmp/archive" "$1"
  digest=$("${sha[@]}" < "$tmp/archive")
  [[ ${digest%% *} == "$2" ]] || die "SHA256 mismatch: $archive"
  tar -xzf "$tmp/archive" -C "$tmp"
  mv -n "$tmp/${archive%.tar.gz}${4:-}" "$dest"
)

mkdir -p "$base"
python=python3
if ! python3 -B -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
  mkdir -p "$bin"
  python=$bin/python3.13
  if [[ ! -e $python && ! -L $python ]]; then
    if ! command -v uv >/dev/null; then
      install_release "https://github.com/astral-sh/uv/releases/download/0.13.17/uv-$uv_target.tar.gz" "$uv_sha" "$bin/uv" /uv
    fi
    export UV_PYTHON_BIN_DIR="$bin"
    uv python install 3.13
    if [[ ! -e $python && ! -L $python ]]; then
      managed=$(uv python find --managed-python 3.13)
      [[ $managed == /* && -f $managed && -x $managed ]] || die 'uv did not locate Python 3.13'
      ln -s "$managed" "$python"
    fi
  fi
  "$python" -B -c 'import sys; sys.exit(sys.version_info[:2] != (3, 13))' || die "Invalid $python"
  if [[ ! -e $bin/python3 && ! -L $bin/python3 ]]; then ln -s python3.13 "$bin/python3"; fi
fi

node_ok() {
  local version
  version=$(node --version 2>/dev/null) && [[ $version =~ ^v([0-9]+)\.([0-9]+)\.[0-9]+$ ]] &&
    (( BASH_REMATCH[1] > 24 || (BASH_REMATCH[1] == 24 && BASH_REMATCH[2] >= 15) )) &&
    npm --version >/dev/null 2>&1
}
if ! node_ok; then
  nvm_sh=${NVM_DIR:-$HOME/.nvm}/nvm.sh
  if [[ -s $nvm_sh ]]; then
    reinstall=()
    if command -v node >/dev/null; then reinstall=(--reinstall-packages-from=current); fi
    set +u
    # shellcheck disable=SC1090
    . "$nvm_sh"
    if nvm install 26.15.0 "${reinstall[@]}"; then nvm alias default 26.15.0 || true; fi
    set -u
    hash -r
  fi
  if ! node_ok; then
    install_release "https://nodejs.org/dist/v26.15.0/node-v26.15.0-$node_target.tar.gz" "$node_sha" "$base/node"
    hash -r
    node_ok || die 'Node >=24.15.0 and npm required'
  fi
fi
exec "$python" -B scripts/setup-machine.py
