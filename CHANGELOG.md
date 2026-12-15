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
