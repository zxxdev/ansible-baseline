# zxxdev.baseline.preflight

Stops the play on a host the collection is not tested on, before any other role changes it.

It checks three things and fails on the first one that does not hold, with a message that says
what it found and what it expected:

1. The distribution is one of `preflight_supported_platforms` (Debian, Ubuntu and Rocky by
   default).
2. Its version is one of those listed for it (13, 26.04 and 10), or a point release of one:
   Debian 13.2 passes, Debian 14 and Ubuntu 26.10 do not, until they are tested and added.
3. systemd manages the services, because the other roles enable and reload services through it.

It changes nothing on the host. If the play runs with `gather_facts: false`, it reads only the
minimum facts it needs.

## Variables

| Variable | Default | What it is |
| --- | --- | --- |
| `preflight_supported_platforms` | `{Debian: ["13"], Ubuntu: ["26.04"], Rocky: ["10"]}` | Distribution, as Ansible names it, and the list of versions tested on it. A version matches its point releases ("13" matches 13.2; "26.04" does not match 26.10). Narrow it to stop the play on systems you do not want touched, or add a version you have tested. Ansible checks that it is a dictionary. |

## Example

```yaml
- name: Only Debian servers here
  hosts: web
  become: true
  roles:
    - role: zxxdev.baseline.preflight
      vars:
        preflight_supported_platforms:
          Debian: ["13"]
```
