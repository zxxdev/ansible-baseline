# Changelog

Notable changes to the `zxxdev.baseline` collection. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `preflight` role: stops the play, before anything changes, on a host that is not Debian 13,
  Ubuntu 26.04 or Rocky Linux 10, newer releases included until they are tested, or that does
  not run systemd.
- `zxxdev.baseline.baseline` playbook, which applies the roles in a safe order.
- Molecule scenario that tests the playbook on Debian 13, Ubuntu 26.04 and Rocky Linux 10
  containers running systemd, twice, and checks the machines with Testinfra.
- `users` role: the administrators in `baseline_admins`, each with exactly its SSH keys, a locked
  password and sudo without a password, in a sudoers file checked by `visudo`.
- `ssh` role: keys only, no root, only the listed users, on `baseline_ssh_port`; checks sshd's
  effective configuration and stops if the account Ansible logs in as would be locked out.
- `firewall` role: nftables in a table of its own, loaded at boot by a unit of its own; drops
  incoming traffic except SSH, the ports listed and what IPv6 needs. Stops and masks firewalld
  and ufw.
- `updates` role: security updates only, with unattended-upgrades or dnf-automatic, and no
  automatic reboot.
- Dependency on `community.general` (14.x), for the SELinux port label and `automatic.conf`.
