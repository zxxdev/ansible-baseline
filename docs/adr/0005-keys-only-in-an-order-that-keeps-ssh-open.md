# 0005. Keys only, applied in an order that keeps SSH open

- **Status:** accepted
- **Date:** 2026-12-15

## Context

The users, ssh and firewall roles change how a server is reached. A mistake there does not
show up as a failed task: it shows up as a server nobody can log in to, often found the next day.
The ways it happens are known:

- The list of allowed users is empty, or does not include the account Ansible logs in as.
- A sudoers file with a typo leaves everybody without sudo.
- sshd keeps the first value it reads for most settings, and images ship files that are read
  before the main configuration: Ubuntu's cloud images turn passwords on in `50-cloud-init.conf`.
  A setting written in the wrong place has no effect, and nothing says so.
- sshd reloads with a configuration it cannot parse and stops. Debian and Ubuntu check it before
  reloading; Rocky Linux sends the signal without checking.
- The firewall closes the old SSH port before sshd listens on the new one, or the other way
  round.
- Ubuntu starts sshd from a socket unit and takes the port from that unit, not from
  `sshd_config`: the firewall opens one port and sshd listens on another.

There is also the question of passwords. Keys are the only login; a password set by the role
would sit in the inventory, and its hash, which takes a random salt, would change at every run.
Without a password, sudo cannot ask for one.

## Options

1. **Administrators with a password for sudo.** What CIS benchmarks ask. The role would have to
   set and store a password per administrator, and every run would report a change.
2. **Administrators with keys only, and sudo without a password.** The key, with its passphrase on
   the administrator's machine, is the only secret; nothing secret goes in the inventory.
3. **Log in as root with a key.** One account fewer, but no name in the logs for who did what.

## Decision

Option 2, applied in a fixed order, each step checked before it takes effect:

1. **Check first.** The users role stops if `baseline_admins` is empty, a name is not an
   account name or root, or an administrator has no valid key. The ssh role stops if nobody
   would be allowed in, or if the account Ansible logs in as is root or not allowed. Nothing has
   changed yet when they stop.
2. **Users.** Each administrator gets an account with a locked password, exactly its listed keys,
   and a line in one sudoers file that `visudo` checks before it goes in place.
3. **SSH, written but not used.** One file, `00-zxxdev-baseline.conf`, read before the others,
   checked with `sshd -t`. Then `sshd -T`, which prints the configuration sshd would run with
   after reading every file, must show each setting, exactly the allowed users and only the SSH
   port; otherwise the role stops with what it found. On Ubuntu, socket activation is turned off,
   so the port lives in `sshd_config` alone.
4. **Firewall, loaded now**, with the SSH port already open (ADR 0004). The port is one variable,
   `baseline_ssh_port`, read by both roles.
5. **sshd takes the configuration right after the firewall**, in a handler the playbook runs
   there (`meta: flush_handlers`), before updates: a failure later in the play cannot leave the
   firewall open on a port sshd does not listen on yet. It is a reload, which keeps every open
   session; sshd is restarted instead only once, when it used to start from its socket. Should a
   run fail between the two, the next run finds nobody listening on the SSH port and reloads.

## Consequences

- A wrong inventory fails before any change, with a message that says what to fix. The unit tests
  try each refused case in a dry run.
- An administrator with sudo and no password means that whoever holds the key holds root. The
  key, and its passphrase, are what to protect; CIS's sudo password control is not adopted, for
  this reason.
- Someone taken out of `baseline_admins` loses SSH and sudo at the next run, but the account
  stays: the role never deletes accounts.
- `Match` blocks are only checked for one connection (an administrator, from localhost). A block
  that turned passwords on for some other address would pass the check.
- On Rocky Linux with SELinux on, a port other than 22 is labelled for sshd (`community.general`).
  The test containers run without SELinux, so that step is not tested yet.
- In a dry run (`--check`) the new file is not in place, so the `sshd -T` check is skipped there.
