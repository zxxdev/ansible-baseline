# Architecture

How the collection is laid out, and what happens to a change before it reaches `main`. The
decisions behind it are in [adr/](adr/README.md).

## Layout

```mermaid
flowchart LR
  accTitle: The parts of the repository
  accDescr: The playbook applies the roles. The Molecule scenario runs the playbook on three containers and checks them with Testinfra; the unit tests run a role against the local machine. Both write JUnit reports that roadmap-badges reads with the catalogue.
  playbook["playbooks/baseline.yml"] --> roles["roles/*"]
  molecule["extensions/molecule/default"] --> playbook
  molecule --> testinfra["Testinfra tests"]
  unit["tests/unit"] --> roles
  testinfra --> reports["reports/*.xml<br/>JUnit"]
  unit --> reports
  catalogue["progress.yml"] --> badges["roadmap-badges"]
  reports --> badges
```

| Path | What it holds |
| --- | --- |
| `galaxy.yml`, `meta/runtime.yml` | The collection's identity and the ansible-core version it is tested with. `galaxy.yml` lists what goes in the archive. |
| `roles/<name>/` | One role per measure: `defaults/`, `vars/` (with one file per distribution family where they differ), `tasks/`, `templates/`, `meta/main.yml`, `meta/argument_specs.yml` and its README. |
| `playbooks/baseline.yml` | The roles in order. Users run it as `zxxdev.baseline.baseline`; so do the tests. |
| `extensions/molecule/default/` | The scenario: `inventory/hosts.yml` (the three machines, their images and how each starts), `create.yml`, `prepare.yml`, `converge.yml`, `destroy.yml`, `images/Dockerfile` and the Testinfra tests in `tests/`. |
| `tests/unit/` | pytest tests that run a role against the local machine in a dry run, with the facts or variables it reads replaced, to try systems the matrix does not have and inventories that must be refused. |
| `scripts/` | `check.sh` (every check) and `install-tools.sh` (uv, pinned). |

## What happens to a change

```mermaid
sequenceDiagram
  accTitle: The checks a pull request goes through
  accDescr: CI installs uv, the locked tools and the pinned collections, lints, builds the archive, runs the unit tests and the Molecule scenario, then computes the progress figure.
  participant PR as Pull request
  participant CI as CI (ubuntu-24.04)
  participant D as Docker
  PR->>CI: push
  CI->>CI: uv (SHA-256), uv sync --locked, pinned collections
  CI->>CI: ShellCheck, yamllint, ansible-lint
  CI->>CI: build the archive and check its contents
  CI->>CI: unit tests (pytest)
  CI->>D: build and start Debian, Ubuntu, Rocky with systemd
  CI->>D: apply the playbook, then again (no change allowed)
  CI->>D: Testinfra on each machine
  CI->>D: remove the machines
  CI->>PR: pass or fail, and the progress in the job summary
```

## The order of the roles

A mistake in users, ssh or firewall does not show as a failed task but as a server nobody can
reach, so the playbook applies them in an order that keeps SSH open at every step
([ADR 0005](adr/0005-keys-only-in-an-order-that-keeps-ssh-open.md)):

```mermaid
flowchart LR
  accTitle: The order of the roles
  accDescr: preflight and the checks of each role stop before any change. users creates the administrators; ssh writes and checks the configuration without reloading sshd; firewall loads its rules with the SSH port open; sshd reloads; updates configures security updates.
  preflight["preflight<br/>distribution, systemd"] --> users["users<br/>accounts, keys, sudo"]
  users --> ssh["ssh<br/>written, checked with sshd -T"]
  ssh --> firewall["firewall<br/>loaded, SSH port open"]
  firewall --> reload["sshd reloads"]
  reload --> updates["updates<br/>security only"]
```

Each role checks its own input before it changes anything, and the ssh role also checks that the
account Ansible logs in as will still be allowed in. sshd takes the new configuration right after
the firewall, in a handler the playbook runs there, so a configuration it would refuse never
reaches it, the firewall already has the port open, and a failure in updates cannot leave them
apart.

## How the test machines run systemd

`create.yml` builds one image per machine from `images/Dockerfile`, on top of the official image
pinned by digest in the inventory, adding Python, sudo and systemd. It starts the container with a
private cgroup namespace and `--security-opt writable-cgroups=true`, so systemd can manage its own
cgroup without the container being privileged, and with `/run` and `/run/lock` in memory. Ansible
and Testinfra then reach each machine with `docker exec` (the `community.docker.docker`
connection), so a broken SSH setup cannot hide the test results. Each container also gets the
`NET_ADMIN` capability for its own network, so its firewall rules filter real traffic
([ADR 0004](adr/0004-one-firewall-in-its-own-nftables-table.md)).

`prepare.yml` gives each machine the state a real server could be in before the baseline: an SSH
server already running (Ubuntu from its socket, on a port the baseline moves to 2222), firewalld
running on Rocky Linux, a file that turns passwords on, another program's nftables table, and
root and a user not on the list with a valid key. The tests then check from outside, over SSH
and with plain connections from the machine running Molecule, that only what should get in does.

## How the collection is found

Ansible finds a collection by its folder, `ansible_collections/<namespace>/<name>`. `check.sh`
links the checkout as `.ansible/collections/ansible_collections/zxxdev/baseline`, next to the
pinned collections, and points `ANSIBLE_COLLECTIONS_PATH` there, and `ANSIBLE_HOME` to `.ansible`,
so Molecule and ansible-lint keep their cache there too and never copy the collection to
`~/.ansible`. The unit tests build the same link in a temporary folder. Both always test the
working tree, never an installed copy.
