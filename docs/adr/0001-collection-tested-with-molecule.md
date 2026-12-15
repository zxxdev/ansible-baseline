# 0001. Ship a collection, tested with Molecule's own playbooks and Docker

- **Status:** accepted
- **Date:** 2026-12-15

## Context

The project hardens Linux servers with several roles (access, firewall, updates, audit, a
Kubernetes node) that are meant to be used together, in a safe order. Each role has to be
tested on Debian, Ubuntu and Rocky Linux, twice per run to prove that the second run changes
nothing, and the result has to be checked on the machine itself, not taken from Ansible's own
"ok".

Molecule is the usual tool for that. Its current documentation describes an "ansible-native"
setup with the "default" driver, where the scenario's own `create.yml` and `destroy.yml`
playbooks start and remove the test machines, instead of the separate driver plugins
(`molecule-plugins[docker]`). Its examples use Podman; the test VM and GitHub's runners have
Docker.

## Options

1. **A collection, Molecule with the default driver and Docker.** The roles ship together as
   `zxxdev.baseline`, with a playbook that applies them in order. `create.yml` and `destroy.yml`
   use `community.docker`. One more collection to pin, but every step of the test is a playbook
   that can be read, and nothing depends on a driver plugin.
2. **The same with `molecule-plugins[docker]`.** Less YAML to write, but one more Python package
   whose driver hides how machines are created, on the path the documentation is moving away
   from.
3. **Separate roles, tested with Vagrant virtual machines.** Closest to a real server, kernel
   included, but each run boots three VMs: minutes instead of seconds for every change, and too
   heavy for the 6 GB test VM, which has no nested virtualisation.

## Decision

Option 1: one collection, `zxxdev.baseline`, with a Molecule scenario under
`extensions/molecule/default/` that builds and starts the containers itself, and Testinfra
(Molecule's `testinfra` verifier) to check each machine.

## Consequences

- One `molecule test` runs the playbook users run (`zxxdev.baseline.baseline`), on three
  distributions, twice, then checks the machines. CI and the test VM run the same command.
- Containers share the host's kernel. What only a kernel can prove (nftables actually filtering
  traffic, auditd rules, kernel parameters) needs more than this scenario:
  [ADR 0003](0003-test-machines-are-systemd-containers.md) says what is tested where.
- Molecule does not put the collection itself on Ansible's path. `scripts/check.sh` links the
  checkout as `.ansible/collections/ansible_collections/zxxdev/baseline`, so the tests always use
  the working tree, not an installed copy.
- If Molecule's default driver changes shape again, `create.yml` and `destroy.yml` are ordinary
  playbooks and keep working with `ansible-playbook`.
