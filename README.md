# ansible-baseline

An Ansible collection that takes a fresh Debian, Ubuntu or Rocky Linux server to a known,
hardened state, and checks each finished control with a test on all three distributions.

[![CI](https://github.com/zxxdev/ansible-baseline/actions/workflows/ci.yml/badge.svg)](https://github.com/zxxdev/ansible-baseline/actions/workflows/ci.yml)
[![CodeQL](https://github.com/zxxdev/ansible-baseline/actions/workflows/codeql.yml/badge.svg)](https://github.com/zxxdev/ansible-baseline/actions/workflows/codeql.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

> [!IMPORTANT]
> **Early stage: tested in containers only.** The roles have never run on a real server. Try it
> on a machine you can rebuild, with `--check --diff` first.

One Molecule run of this version applies the playbook twice; the second pass changes nothing
(summaries trimmed):

```text
# first run
PLAY RECAP *********************************************************************
debian-13      : ok=51   changed=14   unreachable=0    failed=0    skipped=10
rocky-10       : ok=48   changed=16   unreachable=0    failed=0    skipped=12
ubuntu-26.04   : ok=51   changed=15   unreachable=0    failed=0    skipped=10

# second run
PLAY RECAP *********************************************************************
debian-13      : ok=50   changed=0    unreachable=0    failed=0    skipped=10
rocky-10       : ok=47   changed=0    unreachable=0    failed=0    skipped=12
ubuntu-26.04   : ok=50   changed=0    unreachable=0    failed=0    skipped=10
```

**Status:** administrators and sudo, SSH with keys only, the nftables firewall and automatic
security updates are done, with their tests on the three distributions. Audit and log forwarding
come next ([catalogue](progress.yml)).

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
| [roles/preflight](roles/preflight) | Checks the host before any change: Debian 13, Ubuntu 26.04 or Rocky Linux 10, with systemd. Stops the play on anything else, even a newer release not yet tested | Done, with tests |
| [roles/users](roles/users) | The administrators, each with exactly its SSH keys, no password and sudo checked by `visudo` | Done, with tests |
| [roles/ssh](roles/ssh) | SSH with keys only, no root, only the listed users; checks what sshd will really run with | Done, with tests |
| [roles/firewall](roles/firewall) | nftables in a table of its own: drops what comes in except SSH and the ports listed | Done, with tests |
| [roles/updates](roles/updates) | Security updates only, installed by themselves, never an automatic reboot | Done, with tests |
| Next roles | auditd and log forwarding, Kubernetes node | Planned |
| [playbooks/baseline.yml](playbooks/baseline.yml) | Applies the roles in the order that keeps the host reachable | Done |
| [extensions/molecule/default](extensions/molecule/default) | The test bench: the three distributions in containers that boot systemd | Done |
| [progress.yml](progress.yml) | The catalogue of controls, done and to do | CI reads it |

## Quick start

No install needed: the
[latest CI run on main](https://github.com/zxxdev/ansible-baseline/actions/workflows/ci.yml?query=branch%3Amain)
shows every check, and its summary has the progress figure.

To try it on your own hosts, in a dry run that changes nothing. It needs ansible-core 2.22 (the
only version tested) and community.general 14, and it is installed from a clone: it is not on
Ansible Galaxy yet (that comes with version 1.0).

Your inventory names the administrators. Ansible must log in as one of them, not as root, or the
play stops before any change:

```yaml
# group_vars/all.yml
baseline_admins:
  - name: alice
    ssh_keys:
      - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAA... alice@laptop
```

```bash
git clone https://github.com/zxxdev/ansible-baseline.git
mkdir -p ~/.ansible/collections/ansible_collections/zxxdev
ln -s "$PWD/ansible-baseline" ~/.ansible/collections/ansible_collections/zxxdev/baseline
ansible-galaxy collection install 'community.general:>=14.1.0,<15.0.0'
# with your own inventory
ansible-playbook -i inventory.ini zxxdev.baseline.baseline --check --diff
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
  accDescr: Molecule builds three test images from official Debian, Ubuntu and Rocky Linux images pinned by digest, starts them with systemd, gives them the state of a real server, runs the baseline playbook twice, checks the machines with Testinfra and removes them.
  subgraph build["create.yml: build and start"]
    images["Official images,<br/>pinned by digest"] --> dockerfile["+ Python, sudo,<br/>systemd"]
    dockerfile --> start["Start, systemd as<br/>process 1, no --privileged"]
  end
  start --> prepare["prepare.yml: a server in use<br/>SSH and firewalld running,<br/>a file that turns passwords on,<br/>another program's nft table"]
  prepare --> converge["converge.yml:<br/>zxxdev.baseline.baseline"]
  converge --> idem["Same playbook again:<br/>must report no change"]
  idem --> testinfra["Testinfra:<br/>check each machine"]
  testinfra --> destroy["destroy.yml:<br/>remove the machines"]
```

- **Roles.** One role per measure, each with defaults that callers can override and an argument
  specification that Ansible checks before the role runs. Differences between distributions go in
  variables, not in copies of the tasks.
- **The playbook** `zxxdev.baseline.baseline` applies the roles in an order that keeps SSH open:
  every check first, then users, SSH written and checked but not reloaded, the firewall with the
  SSH port already open, sshd reloaded, then updates. The tests run this same playbook, not a
  copy.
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
| [One firewall, in an nftables table of its own](docs/adr/0004-one-firewall-in-its-own-nftables-table.md) | The same rules on every distribution, and Docker's or Kubernetes' rules are never touched. |
| [Keys only, in an order that keeps SSH open](docs/adr/0005-keys-only-in-an-order-that-keeps-ssh-open.md) | Nothing secret in the inventory, and a wrong inventory stops before it can lock anyone out. |

## What is tested, and what is not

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

On every change, CI runs [scripts/check.sh](scripts/check.sh):

| Check | What it proves |
| --- | --- |
| [ShellCheck](https://github.com/koalaman/shellcheck) | The scripts have no common shell mistakes. |
| [yamllint](https://github.com/adrienverge/yamllint), strict | Every YAML file is valid and consistently written. |
| [ansible-lint](https://github.com/ansible/ansible-lint), `production` profile | Ansible good practice: full module names, named tasks, no commands where a module exists. |
| Collection archive | The archive users would install has the roles and playbooks, and no tests or tooling. |
| Unit tests (pytest) | A role's logic, including cases the matrix does not have: an unsupported distribution, an inventory that must be refused before any change. |
| Molecule on Debian 13, Ubuntu 26.04 and Rocky Linux 10 | The playbook applies cleanly, a second run changes nothing, and Testinfra checks each machine from inside and from outside. |

**Proved on the test machines.** Testinfra checks what a client sees, not what Ansible reported:

- The administrator logs in with its key and gets sudo.
- root, a user not on the list and a password are refused.
- sshd's effective configuration holds although another file turns passwords on.
- SSH answers on its port; a service on a port not opened gets no answer.
- Another program's firewall table stays.
- Only security updates are allowed.

**Not proved yet**, because the test machines are containers that share the host's kernel:

- The firewall on each distribution's own kernel, and that it loads before the network at boot.
- Labelling a non-default SSH port for SELinux on Rocky Linux (the containers have no SELinux).
- That auditd receives kernel events, and that kernel parameters take effect.

Those will be checked in a virtual machine
([ADR 0003](docs/adr/0003-test-machines-are-systemd-containers.md),
[ADR 0004](docs/adr/0004-one-firewall-in-its-own-nftables-table.md)).

[progress.yml](progress.yml) lists the controls. CI turns the test reports into a progress figure
with [roadmap-badges](https://github.com/zxxdev/roadmap-badges), shown in the job summary; the
progress badges will be published in a later version.

## Development

Requirements and the full list of commands are in [CONTRIBUTING.md](CONTRIBUTING.md).

```text
roles/<name>/                  defaults, vars, tasks, templates, meta (with
                               argument_specs.yml) and README.md
playbooks/baseline.yml         the roles in order
extensions/molecule/default/   the test bench: inventory, create, prepare,
                               converge, destroy, Testinfra tests
tests/unit/                    pytest tests of the roles' logic
collections/requirements.yml   collections the roles and tests need, pinned
scripts/check.sh               every check, the same locally and in CI
scripts/install-tools.sh       uv at a pinned version and its SHA-256
pyproject.toml, uv.lock        the Python tools, locked with their hashes
docs/                          architecture and decision records
progress.yml                   the catalogue of controls, for roadmap-badges
```

## Security

The roles change how a server is reached (SSH, sudo, firewall). They stop before any change on
an inventory that would lock you out, but run them with `--check --diff` first, keep your current
session open until a new one works. Administrators use
sudo without a password, so whoever holds an administrator's key holds root
([ADR 0005](docs/adr/0005-keys-only-in-an-order-that-keeps-ssh-open.md)). Vulnerabilities are
reported privately, as [SECURITY.md](SECURITY.md) explains.

## Limitations and roadmap

- Tested only in containers, never on a real server, and only with ansible-core 2.22.
- The firewall replaces firewalld on Rocky Linux and ufw on Ubuntu: `firewall-cmd` stops working.
- The SSH check reads sshd's configuration for one connection; a `Match` block for other
  addresses is not checked.
- The firewall drops DHCPv6 replies: a server that takes its IPv6 address from DHCPv6 needs
  `firewall_allowed_udp_ports: [546]`.
- A dry run (`--check`) on a server the baseline has not touched yet is not tested.
- The install script only knows Linux on x86-64.
- Next, each with its tests on the three distributions:
  1. auditd, a persistent journal and log forwarding to Loki.
  2. A check for every control, with its badge, and a virtual machine for what containers cannot
     prove.
  3. A role that prepares a Kubernetes node.
  4. Version 1.0 on Ansible Galaxy.

## Licence

[MIT](LICENSE).
