# zxxdev.baseline.ssh

Lets only the listed accounts log in over SSH, with a key: never root, never with a password.
Then checks that sshd will really run with those settings, whatever other files say.

Before any change it stops if nobody would be allowed in, or, on an SSH connection, if the
account Ansible logs in as is root or not on the list: the next run could not get in. Then:

1. Installs the SSH server, and creates host keys if there are none (Rocky Linux makes them only
   when sshd first starts).
2. Turns off socket activation (Ubuntu's default), so the port lives in `sshd_config` alone.
3. Writes `/etc/ssh/sshd_config.d/00-zxxdev-baseline.conf`, checked with `sshd -t` first. sshd
   keeps the first value it reads, and this file is read before the others, such as the
   `50-cloud-init.conf` that turns passwords on in cloud images.
4. Runs `sshd -T`, which prints the configuration sshd would run with after every file, and stops
   unless it shows each setting below, exactly the allowed users and only the SSH port.
5. sshd takes the new settings in a handler, which the playbook runs right after the
   [firewall](../firewall) role has opened the port: a reload, which keeps open sessions (a
   restart, once, when it used to start from its socket). If nothing listens on the SSH port at
   the end of the role, as after a run that failed before its handler, sshd is reloaded too.

| Setting | Value |
| --- | --- |
| `Port` | `baseline_ssh_port` |
| `PubkeyAuthentication`, `AuthenticationMethods` | `yes`, `publickey` |
| `PasswordAuthentication`, `KbdInteractiveAuthentication`, `PermitEmptyPasswords` | `no` |
| `PermitRootLogin` | `no` |
| `AllowUsers` | the names in `baseline_admins`, then `ssh_extra_allowed_users` |

With SELinux on (Rocky Linux) and a port other than 22, it labels the port for sshd with
`community.general.seport`. The test containers have no SELinux, so that step is not tested yet.

## Variables

| Variable | Default | What it is |
| --- | --- | --- |
| `baseline_ssh_port` | `22` | The port sshd listens on. The firewall role opens this same port, so set it once for both. |
| `baseline_admins` | `[]` | The administrators, as for the [users](../users) role. |
| `ssh_extra_allowed_users` | `[]` | Other accounts that may log in with a key, such as a deploy user. They get no sudo here. |

## Example

`baseline_admins` goes in the inventory, as in the [Quick start](../../README.md#quick-start).

```yaml
- name: SSH for the administrators and a deploy user
  hosts: servers
  become: true
  roles:
    - role: zxxdev.baseline.ssh
      vars:
        baseline_ssh_port: 2222
        ssh_extra_allowed_users: [deploy]
```

## Before running it on a server

Run it with `--check --diff` first, and keep your session open until a new one works: a reload
keeps it open. If Ansible logs in as root today, log in as one of the administrators instead, or
the role stops.
