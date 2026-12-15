# Architecture decision records

Each record explains one decision: the problem, the options considered, what was chosen and what it
costs. New records copy [template.md](template.md) and take the next number.

| # | Decision | Status |
| --- | --- | --- |
| [0001](0001-collection-tested-with-molecule.md) | Ship a collection, tested with Molecule's own playbooks and Docker | accepted |
| [0002](0002-tools-locked-with-uv.md) | Lock the Python tools with uv, seven days behind their releases | accepted |
| [0003](0003-test-machines-are-systemd-containers.md) | Test in containers that boot systemd, without `--privileged` | accepted |
