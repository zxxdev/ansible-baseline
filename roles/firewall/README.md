# zxxdev.baseline.firewall

Drops what comes into the machine, except SSH and the ports listed, with nftables, in a table of
its own that no other program's rules depend on
([ADR 0004](../../docs/adr/0004-one-firewall-in-its-own-nftables-table.md)).

The table, `inet zxxdev_baseline`, accepts only:

- replies to connections already open, and their errors;
- what the machine sends to itself;
- the ICMPv6 messages IPv6 needs (neighbour discovery, router advertisements, path MTU);
- ping, unless `firewall_allow_ping` is false;
- the SSH port, `baseline_ssh_port`, and the ports in `firewall_allowed_tcp_ports` and
  `firewall_allowed_udp_ports`.

Everything else is dropped without an answer. Traffic that only passes through the machine
(forward), such as containers', and traffic that goes out are not filtered.

How it is applied:

1. `/etc/zxxdev-baseline/firewall.nft` is checked with `nft -c` before it replaces the old one.
   It replaces its own table in one step, never empty, and touches no other table: Docker's and
   Kubernetes' rules stay.
2. `zxxdev-baseline-firewall.service` loads it at boot, before the network comes up. The
   distribution's `nftables.service` is left alone.
3. The rules are loaded straight away, with the SSH port already open, before sshd moves to a new
   port.
4. At every run, the table in the kernel is compared with the one the unit last loaded: a rule
   added or removed by hand is undone by loading the file again.
5. firewalld (Rocky Linux) and ufw (Ubuntu) are stopped and masked, so one set of rules decides.

A drop in this table is final: an accept in another program's table does not let the packet
through.

## Variables

| Variable | Default | What it is |
| --- | --- | --- |
| `baseline_ssh_port` | `22` | The SSH port, the same variable as the [ssh](../ssh) role's. |
| `firewall_allowed_tcp_ports` | `[]` | TCP ports open to anyone, besides SSH. |
| `firewall_allowed_udp_ports` | `[]` | UDP ports open to anyone. |
| `firewall_allow_ping` | `true` | Answer ICMP and ICMPv6 echo requests. |

## Example

```yaml
- name: Web servers
  hosts: web
  become: true
  roles:
    - role: zxxdev.baseline.firewall
      vars:
        firewall_allowed_tcp_ports: [80, 443]
```
