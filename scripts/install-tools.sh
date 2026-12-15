#!/usr/bin/env bash
# Installs uv, the only tool the checks need before Python: it installs Python itself and the
# exact versions of Ansible, Molecule and the linters from uv.lock. The download is checked
# against the SHA-256 written below before anything runs.
#
#   ./scripts/install-tools.sh <folder>    e.g. ./scripts/install-tools.sh ~/.local/bin
#
# Linux on x86-64 only (the CI runners). On other systems, install the same uv version by hand.
#
# To raise the version, change it here together with its SHA-256, taken from the release's
# .sha256 file, once the release is at least 7 days old; see CONTRIBUTING.md and docs/adr/0002.
set -euo pipefail

UV_VERSION=0.13.13
UV_SHA256=f5721ccf97321af0b405ca7d615a830a332848e3dfb293bcd93e95c829ab37a9

if [[ $# -ne 1 ]]; then
  echo "usage: $0 <folder to install the tools into>" >&2
  exit 2
fi
if [[ "$(uname -s)-$(uname -m)" != "Linux-x86_64" ]]; then
  echo "error: this script only knows the Linux x86-64 download; install uv ${UV_VERSION} by hand" >&2
  exit 1
fi

dest=$1
mkdir -p "$dest"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

file=uv-x86_64-unknown-linux-gnu.tar.gz
curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 -o "$work/$file" \
  "https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/${file}"
echo "$UV_SHA256  $work/$file" | sha256sum --check --quiet --strict

tar -xzf "$work/$file" -C "$work" --strip-components=1
install -m 0755 "$work/uv" "$dest/uv"

echo "Installed in $dest:"
"$dest/uv" --version
