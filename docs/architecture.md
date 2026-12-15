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
| `roles/<name>/` | One role per measure: `defaults/`, `tasks/`, `meta/main.yml`, `meta/argument_specs.yml` and its README. |
| `playbooks/baseline.yml` | The roles in order. Users run it as `zxxdev.baseline.baseline`; so do the tests. |
| `extensions/molecule/default/` | The scenario: `inventory/hosts.yml` (the three machines and their images), `create.yml`, `converge.yml`, `destroy.yml`, `images/Dockerfile` and the Testinfra tests in `tests/`. |
| `tests/unit/` | pytest tests that run a role against the local machine with the facts it reads replaced, to try systems the matrix does not have. |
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

## How the test machines run systemd

`create.yml` builds one image per machine from `images/Dockerfile`, on top of the official image
pinned by digest in the inventory, adding Python, sudo and systemd. It starts the container with a
private cgroup namespace and `--security-opt writable-cgroups=true`, so systemd can manage its own
cgroup without the container being privileged, and with `/run` and `/run/lock` in memory. Ansible
and Testinfra then reach each machine with `docker exec` (the `community.docker.docker`
connection): no SSH server is needed to test.

## How the collection is found

Ansible finds a collection by its folder, `ansible_collections/<namespace>/<name>`. `check.sh`
links the checkout as `.ansible/collections/ansible_collections/zxxdev/baseline`, next to the
pinned collections, and points `ANSIBLE_COLLECTIONS_PATH` there. The unit tests build the same link
in a temporary folder. Both always test the working tree, never an installed copy.
