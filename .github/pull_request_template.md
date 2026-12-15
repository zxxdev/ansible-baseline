## What changes

<!-- One or two sentences. -->

## Why

<!-- The problem this solves, or the issue it closes. -->

## How it was tested

<!-- Checks run, tests added, and what a test would NOT catch (what a container cannot prove). -->

## Checklist

- [ ] `./scripts/check.sh` passes, and CI is green.
- [ ] Every new control has a test that looks at the machine and fails when the control is broken,
      linked in `progress.yml`.
- [ ] The second Molecule run changes nothing.
- [ ] Nothing here can lock the operator out without failing first with a clear message.
- [ ] No real host names, addresses, users or keys.
- [ ] Tool, collection or image versions raised here are at least 7 days old, with the source of
      their checksum or digest.
- [ ] README, role README, diagrams and ADRs updated if the design changed.

Closes #
