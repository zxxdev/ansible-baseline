# zxxdev.baseline.users

Creates the administrators, each with its SSH public keys and sudo, and gives nobody a password.

Before any change it checks the list, and stops if it is empty, if a name is not a valid account
name or is root, if a name appears twice, or if an administrator has no valid public key. Then,
for each administrator:

1. An account with `/bin/bash` and a locked password: the only way in is a key, and a password
   set here would change at every run anyway.
2. `~/.ssh/authorized_keys` with exactly the keys listed. A key removed from the list stops
   working at the next run; one added by hand is removed.
3. A line in `/etc/sudoers.d/zxxdev-baseline-admins`, which `visudo` checks before it replaces
   the old file. sudo asks no password, because there is none
   ([ADR 0005](../../docs/adr/0005-keys-only-in-an-order-that-keeps-ssh-open.md)).

It installs sudo where it is missing: sudo-rs on Ubuntu 26.04, which is what Ubuntu uses, and
sudo on Debian and Rocky Linux. It never deletes an account: someone taken out of the list keeps
the account but loses sudo here and, through the [ssh](../ssh) role, SSH.

## Variables

| Variable | Default | What it is |
| --- | --- | --- |
| `baseline_admins` | `[]` | The administrators: a list of `name` and `ssh_keys`, each key one line of a `.pub` file. Must not be empty. The ssh role reads the same variable. |

## Example

```yaml
- name: Administrators
  hosts: servers
  become: true
  roles:
    - role: zxxdev.baseline.users
      vars:
        baseline_admins:
          - name: alice
            ssh_keys:
              - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAA... alice@laptop
```
