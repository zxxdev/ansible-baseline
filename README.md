# ansible-baseline

An Ansible collection, in its early stages, that will take a fresh Debian, Ubuntu or Rocky Linux
server to a known, hardened state, with every control proved by a test on all three distributions.

```mermaid
flowchart LR
  accTitle: How a change is tested
  accDescr: A change to the roles is linted, then applied twice to Debian, Ubuntu and Rocky Linux containers that run systemd. The second run must change nothing, and Testinfra checks each machine. CI says pass or fail. The roles have not been run on a real server yet.
  change["Change to<br/>the roles"] --> lint["yamllint<br/>ansible-lint"]
  lint --> molecule["Debian · Ubuntu · Rocky containers<br/>applied twice, 2nd run: no change<br/>checked by Testinfra"]
  molecule --> result["Pass or fail<br/>in CI"]
  molecule -. not run yet .-> server["Real server"]
  classDef off stroke-dasharray:5 5
  classDef main stroke-width:3px
  class server off
  class result main
```

[![CI](https://github.com/zxxdev/ansible-baseline/actions/workflows/ci.yml/badge.svg)](https://github.com/zxxdev/ansible-baseline/actions/workflows/ci.yml)
[![CodeQL](https://github.com/zxxdev/ansible-baseline/actions/workflows/codeql.yml/badge.svg)](https://github.com/zxxdev/ansible-baseline/actions/workflows/codeql.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

> [!IMPORTANT]
> **Early stage: nothing is hardened yet.** Do not rely on it to protect a server: today it only
> checks that a host is one the collection is tested on.

**Status:** the test bench, CI and the `preflight` role are done. The hardening roles come next,
one at a time: users and sudo, SSH, the nftables firewall, security updates, audit
([catalogue](progress.yml)).

## Contents

- [Why it exists](#why-it-exists)
- [What is in it](#what-is-in-it)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Design decisions](#design-decisions)
- [What is tested, and what is not](#what-is-tested-and-what-is-not)
- [Development](#development)
- [Security](#security)
- [Limitations and roadmap](#limitations-and-roadmap)
- [Licence](#licence)

## Why it exists

Hardening a server by hand is a checklist that drifts: one machine gets a setting, the next one
forgets it, and nobody can say which servers are in which state. Written as Ansible, the same
state is applied to every server, can be applied again without fear, and can be reviewed before it
runs.

Mature collections for this already exist, and for production they would be the first to look at.
This one is smaller on purpose: each control it applies is explained, has a test that looks at the
machine to prove it, and is listed in a catalogue with the controls not yet done. It does not claim
compliance with CIS or any other benchmark.

## What is in it

| Part | What it does | Status |
| --- | --- | --- |
| [roles/preflight](roles/preflight) | Checks the host before any change: Debian 13, Ubuntu 26.04 or Rocky Linux 10, with systemd. Stops the play otherwise, also on a newer release that has not been tested | Done, with tests |
| Hardening roles | Users and sudo, SSH, nftables firewall, security updates, auditd and log forwarding, Kubernetes node | Planned, one at a time |
| [playbooks/baseline.yml](playbooks/baseline.yml) | Applies the roles in the order that keeps the host reachable | Only `preflight` so far |
| [extensions/molecule/default](extensions/molecule/default) | The test bench: the three distributions in containers that boot systemd | Done |
| [progress.yml](progress.yml) | The catalogue of controls, done and to do | CI reads it |

On a host it is not made for, `preflight` stops the play before anything changes (from a
unit-test run with the facts of a Fedora 43 host, trimmed):

```text
TASK [zxxdev.baseline.preflight : Check that the distribution is one the collection is tested on] ***
[ERROR]: Task failed: Action failed: Fedora is not supported. The collection is tested on: Debian, Rocky, Ubuntu.
```

## Quick start

No install needed: the
[latest CI run on main](https://github.com/zxxdev/ansible-baseline/actions/workflows/ci.yml?query=branch%3Amain)
shows every check, and its summary has the progress figure.

To try it on your own hosts (ansible-core 2.22, the only version tested), in a dry run that
changes nothing. The collection is not on Ansible Galaxy yet (that comes with version 1.0):

```bash
git clone https://github.com/zxxdev/ansible-baseline.git
mkdir -p ~/.ansible/collections/ansible_collections/zxxdev
ln -s "$PWD/ansible-baseline" ~/.ansible/collections/ansible_collections/zxxdev/baseline
ansible-playbook -i inventory.ini zxxdev.baseline.baseline --check --diff   # your own inventory
```

To run the whole test bench (Linux with Docker 28 or later):

```bash
cd ansible-baseline
./scripts/install-tools.sh ~/.local/bin   # uv, pinned by checksum
./scripts/check.sh                        # lint, build, unit tests, Molecule on three distributions
```

## How it works

```mermaid
flowchart TB
  accTitle: What one Molecule run does
  accDescr: Molecule builds three test images from official Debian, Ubuntu and Rocky Linux images pinned by digest, starts them with systemd, runs the baseline playbook twice, checks the machines with Testinfra and removes them.
  subgraph build["create.yml: build and start"]
    images["Official images,<br/>pinned by digest"] --> dockerfile["+ Python, sudo,<br/>systemd"]
    dockerfile --> start["Start, systemd as<br/>process 1, no --privileged"]
  end
  start --> converge["converge.yml:<br/>zxxdev.baseline.baseline"]
  converge --> idem["Same playbook again:<br/>must report no change"]
  idem --> testinfra["Testinfra:<br/>check each machine"]
  testinfra --> destroy["destroy.yml:<br/>remove the machines"]
```

- **Roles.** One role per measure, each with defaults that callers can override and an argument
  specification that Ansible checks before the role runs. Differences between distributions go in
  variables, not in copies of the tasks.
- **The playbook** `zxxdev.baseline.baseline` applies the roles in a safe order. The tests run this
  same playbook, not a copy.
- **Molecule** runs the scenario: it creates the machines, applies the playbook twice and calls
  Testinfra. Two kinds of tests feed the catalogue: unit tests of a role's logic (`tests/unit/`,
  against the machine running them, with the facts replaced) and Testinfra tests of the machines.

More detail in [docs/architecture.md](docs/architecture.md).

## Design decisions

| Decision | Why, in short |
| --- | --- |
| [A collection tested with Molecule's own playbooks](docs/adr/0001-collection-tested-with-molecule.md) | The roles ship and are tested together; every step of a test is a playbook that can be read. |
| [Python tools locked with uv](docs/adr/0002-tools-locked-with-uv.md) | Every package pinned with its hash, and nothing published in the last 7 days. |
| [Containers that boot systemd, without `--privileged`](docs/adr/0003-test-machines-are-systemd-containers.md) | Services run as on a server, from official images, and the container never controls the host. |

## What is tested, and what is not

On every change, CI runs [scripts/check.sh](scripts/check.sh):

| Check | What it proves |
| --- | --- |
| [ShellCheck](https://github.com/koalaman/shellcheck) | The scripts have no common shell mistakes. |
| [yamllint](https://github.com/adrienverge/yamllint), strict | Every YAML file is valid and consistently written. |
| [ansible-lint](https://github.com/ansible/ansible-lint), `production` profile | Ansible good practice: full module names, named tasks, no commands where a module exists. |
| Collection archive | The archive users would install has the roles and playbooks, and no tests or tooling. |
| Unit tests (pytest) | A role's logic, including cases the matrix does not have, such as an unsupported distribution. |
| Molecule on Debian 13, Ubuntu 26.04 and Rocky Linux 10 | The playbook applies cleanly, a second run changes nothing, and Testinfra finds each machine as expected. |

**Not proved**, because the test machines are containers that share the host's kernel:

- That firewall rules filter real traffic.
- That auditd receives kernel events.
- That kernel parameters take effect.

Those controls will say so in their tests and be checked in a virtual machine when their role is
written ([ADR 0003](docs/adr/0003-test-machines-are-systemd-containers.md)). The roles have only
been run on test machines, never on a real server.

[progress.yml](progress.yml) lists the controls. CI turns the test reports into a progress figure
with [roadmap-badges](https://github.com/zxxdev/roadmap-badges), shown in the job summary; the
progress badges will be published in a later version.

## Development

Requirements and the full list of commands are in [CONTRIBUTING.md](CONTRIBUTING.md).

```text
roles/<name>/                  defaults, tasks, meta (with argument_specs.yml) and README.md
playbooks/baseline.yml         the roles in order
extensions/molecule/default/   the test bench: inventory, create, converge,
                               destroy, Testinfra tests
tests/unit/                    pytest tests of the roles' logic
collections/requirements.yml   collections the tests need, pinned
scripts/check.sh               every check, the same locally and in CI
scripts/install-tools.sh       uv at a pinned version and its SHA-256
pyproject.toml, uv.lock        the Python tools, locked with their hashes
docs/                          architecture and decision records
progress.yml                   the catalogue of controls, for roadmap-badges
```

## Security

The roles will change how a server is reached (SSH, sudo, firewall). Run them with `--check
--diff` first, keep your current session open until a new one works, and try them on a machine
you can rebuild. Vulnerabilities are reported privately, as [SECURITY.md](SECURITY.md) explains.

## Limitations and roadmap

- Nothing is hardened yet: only the `preflight` checks exist.
- Tested only in containers, never on a real server, and only with ansible-core 2.22.
- The install script only knows Linux on x86-64.
- Next, each with its tests on the three distributions:
  1. Users and sudo, SSH, the nftables firewall and automatic security updates.
  2. auditd and log forwarding to Loki.
  3. A check for every control, with its badge.
  4. A role that prepares a Kubernetes node.
  5. Version 1.0 on Ansible Galaxy.

## Licence

[MIT](LICENSE).
