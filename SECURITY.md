# Security policy

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's private reporting instead:
[Report a vulnerability](https://github.com/zxxdev/ansible-baseline/security/advisories/new).

Include the role involved, what an attacker could do on a server where it was applied, and how to
see it. I will acknowledge the report within a week and keep you updated until it is fixed.

## Scope

The roles have only been run on test machines. Reports about any of these are welcome:

- a role that leaves a server weaker than it says, opens access it should not, or turns off a
  protection without saying so;
- a role that can lock its operator out of a server (SSH, sudo or the firewall) without failing
  first with a clear message;
- a test that passes when the control it proves does not hold;
- a tool, collection, image or action that is not the one pinned in the repository.

## Using the roles

Hardening changes how a server is reached. Run the playbook with `--check --diff` first, keep your
current session open until you have opened a new one, and try it on a machine you can rebuild
before any other.
