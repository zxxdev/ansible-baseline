# 0004. One firewall, in an nftables table of its own

- **Status:** accepted
- **Date:** 2026-12-15

## Context

The firewall role has to drop incoming traffic except SSH and the ports listed, on Debian,
Ubuntu and Rocky Linux. Three things get in the way:

- **Each distribution has its own tool.** Rocky Linux runs firewalld by default. Ubuntu ships ufw,
  usually off. Debian has neither, only nftables, and its `/etc/nftables.conf` starts with
  `flush ruleset`, which removes every rule loaded on the machine, Docker's included.
- **Other programs keep rules in the kernel.** Docker, and later Kubernetes (the node role of
  this collection), load their own tables. A firewall that replaces the whole ruleset breaks them
  at every run, and they break it back when they restart.
- **Two firewall managers fight.** With firewalld and our rules both loaded, a packet has to pass
  both, and each tool believes it is the only one.

The test machines are containers (ADR 0003): what can they prove about a firewall?

## Options

1. **Use each distribution's tool.** firewalld on Rocky, ufw on Debian and Ubuntu. Familiar to
   each distribution's administrators, but two sets of rules, two syntaxes and two sets of tests
   for the same three rules.
2. **Replace the whole ruleset with nftables.** One file everywhere, starting with
   `flush ruleset`, as most examples do. Simple, and it deletes Docker's and Kubernetes' rules.
3. **nftables, in a table of its own.** One file everywhere that defines only
   `table inet zxxdev_baseline`, loaded by a unit of its own; firewalld and ufw stopped and masked.

## Decision

Option 3. The rules file replaces its own table in one transaction (it creates the table, deletes
it and defines it again in one `nft -f`), so it never touches another table and the table is never
empty while it is replaced. `nft -c` checks it before it replaces the old one. A unit of the role,
`zxxdev-baseline-firewall.service`, loads it at boot, before the network comes up and after the
distribution's `nftables.service`, which is left alone. firewalld and ufw are stopped and masked:
when firewalld stops, it removes only its own table.

## Consequences

- The same rules and the same tests on the three distributions, and other programs' tables stay:
  the test scenario loads one before the baseline and checks it is still there after two runs.
- **A drop in this table is final.** nftables passes a packet through every table hooked to
  input, and an accept in one table does not save it from a drop in another. The table decides
  what reaches the machine; it does not filter traffic that only passes through it (forward), so
  containers keep their networking. The Kubernetes node role will have to open its ports here.
- Administrators used to firewalld on Rocky Linux lose it there. `firewall-cmd` stops working
  until someone unmasks firewalld, and the role masks it again at its next run.
- **What the containers prove.** Each test container gets the `NET_ADMIN` capability, which only
  covers its own network namespace, so its rules filter its own traffic and never the host's. The
  tests connect from the machine running Molecule, as a client would: SSH answers, and a service
  listening on a port that is not opened gets no answer at all (dropped, not refused). This
  amends ADR 0003, which expected real traffic to need a virtual machine.
- **What they do not prove.** The rules run on the host's kernel, not on each distribution's
  own, and a container's network exists before systemd starts, so that the unit loads before the
  network at boot is only set in the unit, not tested. Docker's test network has no IPv6: that
  neighbour discovery is allowed is read from the rules. A virtual machine test is still pending
  for those.
