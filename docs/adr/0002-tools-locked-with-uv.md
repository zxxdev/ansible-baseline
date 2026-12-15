# 0002. Lock the Python tools with uv, seven days behind their releases

- **Status:** accepted
- **Date:** 2026-12-15

## Context

The checks need ansible-core, ansible-lint, Molecule, Testinfra, pytest and yamllint, about forty
Python packages with their dependencies, plus two Ansible collections. Any of them runs code on
the machine that tests the roles. A package that is compromised is usually found and pulled
within days, and an unpinned install picks up whatever was published a minute ago.

## Options

1. **`pip install` from a `requirements.txt` with versions.** Simple, but only the packages
   listed are pinned, not their dependencies, and nothing checks what was downloaded.
2. **pip-tools or Poetry.** A full lock with hashes, but one more tool to install first, and no
   built-in way to refuse recent releases.
3. **uv.** One static binary installs Python and the tools from `uv.lock`, which pins every
   package with its hash. `exclude-newer = "7 days"` makes it refuse anything published in the
   last week, also when a dependency is raised.

## Decision

Option 3. `pyproject.toml` names the tools at exact versions, `uv.lock` pins everything with
hashes, and `uv sync --locked` installs exactly that or fails. uv itself is downloaded by
`scripts/install-tools.sh` at a pinned version and checked against its SHA-256 before it runs.
The collections are pinned to exact versions in `collections/requirements.yml`, and the test
images by digest ([ADR 0003](0003-test-machines-are-systemd-containers.md)).

## Consequences

- The same versions run in CI, in the test VM and on any laptop, and a new release cannot reach
  the checks for seven days.
- Dependabot raises the actions and the Python tools (it reads `uv.lock`), with the same
  seven-day wait. It cannot read the uv version in the install script, the collection versions
  or the image digests: those are raised by hand, as CONTRIBUTING.md explains.
- `ansible-galaxy` checks each collection archive against the checksum Galaxy publishes, but
  collections have no lock file with hashes of their own. Pinning the version is as far as it
  goes.
- The install script only knows Linux on x86-64, the CI runners and the test VM.
