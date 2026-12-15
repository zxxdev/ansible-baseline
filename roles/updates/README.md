# zxxdev.baseline.updates

Installs security updates by itself, and only those, and never reboots the machine. An update
that needs a reboot, such as a new kernel, waits for a reboot someone plans.

| | Debian 13 and Ubuntu 26.04 | Rocky Linux 10 |
| --- | --- | --- |
| Tool | unattended-upgrades | dnf-automatic |
| Runs from | `apt-daily.timer` and `apt-daily-upgrade.timer` | `dnf-automatic.timer` |
| Only security | Only the security archive in `Origins-Pattern`; the lists of the distribution's own files are emptied with `#clear` | `upgrade_type = security`: updates with a security advisory |
| No reboot | `Unattended-Upgrade::Automatic-Reboot "false"` | `reboot = never` |
| Where | `/etc/apt/apt.conf.d/60zxxdev-baseline-updates`, read after the distribution's files | `[commands]` of `/etc/dnf/automatic.conf`; the rest of the file stays |

Two traps it avoids:

- Debian's own `50unattended-upgrades` also allows the point releases of the main archive, not
  only security fixes. APT adds up list entries from every file, so the role empties the lists
  before it fills them.
- "Security only" selects nothing if the repositories do not mark which updates are security
  fixes. The tests check that they do: Rocky Linux publishes advisories, and Debian and Ubuntu
  have their security archive configured.

## Variables

None: the choices are the role.

## Example

```yaml
- name: Security updates
  hosts: servers
  become: true
  roles:
    - role: zxxdev.baseline.updates
```
