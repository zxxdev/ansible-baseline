# 0003. Test in containers that boot systemd, without `--privileged`

- **Status:** accepted; amended by [0004](0004-one-firewall-in-its-own-nftables-table.md), which
  gives the containers `NET_ADMIN` for their own network and shows that their rules filter real
  traffic
- **Date:** 2026-12-15

## Context

The roles manage services (sshd, nftables, auditd, the update timers), so the test machines need
systemd running as process 1, as on a server. The official images of Debian, Ubuntu and Rocky
Linux do not include systemd or sudo, and a plain `docker run` mounts the cgroup filesystem read
only, so systemd stops at once ("Failed to create /init.scope control group").

The common fixes are images built by third parties that already have systemd, and running them
with `--privileged` and the host's `/sys/fs/cgroup`. The first means trusting someone else's
build; the second gives the container nearly full control of the machine running the tests.

## Options

1. **Third-party images with systemd, run privileged.** The least work, and what most tutorials
   do. Trusts another person's image, and a privileged container can reach the host's devices and
   kernel settings.
2. **Our own image from the official one, with `writable-cgroups`.** A short Dockerfile adds
   Python, sudo and systemd to the official image, pinned by digest. Docker 28 and later can let
   the container write only its own cgroup (`--security-opt writable-cgroups=true`, with a private
   cgroup namespace), which is all systemd needs.
3. **Virtual machines.** The real thing, kernel included, but slow and heavy (see ADR 0001).

## Decision

Option 2. `extensions/molecule/default/images/Dockerfile` builds each test machine from the
official image named, with its digest, in the inventory; `create.yml` starts it with a private
cgroup namespace, `writable-cgroups=true`, and `/run` and `/run/lock` in memory, never
privileged. Units that need hardware or a console, and `tmp.mount`, are masked.

## Consequences

- No third-party image and no privileged container. A test that needs more privileges has to ask
  for them in `create.yml`, where a reviewer sees it.
- Needs Docker 28 or later; `scripts/check.sh` prints the version. GitHub's Ubuntu 24.04 runners
  have Docker 28.
- **What a container proves and what it does not.** It proves that files, packages, users and
  services are as the roles say, that configuration is valid, and that a second run changes
  nothing. It does not prove what the kernel does: that nftables rules filter real traffic, that
  auditd receives kernel events, or that kernel parameters and modules take effect, since the
  container shares the host's kernel. Those controls say so in their tests, and are checked in a
  virtual machine when their role is written (firewall and audit, then the Kubernetes node).
- Building the images installs packages from each distribution's own repositories at that
  moment, so two runs a week apart may not test exactly the same packages. The base image is
  fixed; the packages on top are whatever the distribution ships that day, as on a real server
  that is updated.
