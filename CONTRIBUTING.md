# Contributing

Bug reports and suggestions are very welcome: please
[open an issue](https://github.com/zxxdev/ansible-baseline/issues/new/choose).
For security problems, follow [SECURITY.md](SECURITY.md) instead.

## How changes are made

Every change follows the same path, including my own:

1. An issue describes the change and its acceptance criteria.
2. Work happens on a branch named `<type>/<issue>-<summary>`, for example `feat/4-ssh`.
3. Commits follow [Conventional Commits](https://www.conventionalcommits.org/):
   `feat`, `fix`, `docs`, `refactor`, `test`, `build`, `ci`, `chore`.
4. A pull request closes the issue. CI must be green before it is merged.
5. Pull requests are rebase-merged, so every commit of the branch lands on `main`: each one must
   make sense on its own.

## Running the checks

Requirements: Linux on x86-64 for the install script (on other systems, install the uv version it
names by hand), `curl`, Bash, and Docker 28 or later for Molecule. ShellCheck is optional locally;
CI runs it. uv installs Python and everything else into `.venv/`, and the collections go in
`.ansible/`; both are ignored by Git.

```bash
./scripts/install-tools.sh ~/.local/bin   # uv, pinned by checksum
./scripts/check.sh                        # every check, in the order CI runs them
./scripts/check.sh unit                   # one step: setup, shell, yaml, lint, build, unit
                                          # or molecule
```

Test reports (JUnit) are written to `reports/`. To keep the test machines up and look inside them:

```bash
export PATH="$PWD/.venv/bin:$PATH" ANSIBLE_HOME="$PWD/.ansible" ANSIBLE_COLLECTIONS_PATH="$PWD/.ansible/collections"
molecule converge                         # create and apply, without destroying
docker exec -it ansible-baseline-debian-13 bash
molecule destroy
```

## Adding a role

- One role per measure in `roles/<name>/`, with `defaults/main.yml`, `tasks/main.yml`,
  `meta/main.yml`, `meta/argument_specs.yml` and a `README.md`. Every variable starts with the
  role's name (ansible-lint checks it) and is described in the argument specification. The one
  exception is a setting two roles must agree on, such as `baseline_ssh_port` (sshd and the
  firewall) or `baseline_admins`: it starts with `baseline_`, has the same default in every role
  that reads it (a unit test checks it), and its line carries `# noqa: var-naming[no-role-prefix]`.
- Differences between distributions go in variables chosen by `ansible_facts['os_family']`, not in
  copies of the tasks.
- Add it to [playbooks/baseline.yml](playbooks/baseline.yml) in the position that keeps the host
  reachable, and to the `manifest` list of [galaxy.yml](galaxy.yml) if it brings a new kind of file.
- A task that runs a command says when it counts as a change (`changed_when`), or Molecule's
  second run will report it.
- Test what the machine looks like afterwards (Testinfra, in
  `extensions/molecule/default/tests/`), not what Ansible reported. Logic that the three machines
  cannot exercise, such as a refused value, goes in `tests/unit/`.

## Linking a test to what it proves

[progress.yml](progress.yml) is the catalogue of controls, and CI turns the test reports into a
progress figure with [roadmap-badges](https://github.com/zxxdev/roadmap-badges). A test is linked
to a control by a tag in its name, `@<control id>`:

- In Testinfra, decorate the test with `@control("<id>")` from `tests/helpers.py`; its name gets
  the tag after the machine, as in `test_x[ansible://debian-13-@access.admin-user]`.
- In a parametrised unit test, end the case's `id` with the tag.
- A test without one is listed in the control by `name` and `classname` (the test module).

Every new Testinfra test also joins the list of its machine under `platforms`. A control is done
only when all its tests pass, and a skipped test leaves it not done: a test that applies to one
distribution checks which distribution it is on instead of skipping.
Never remove a control to raise the figure: give it `dropped:` and the reason instead.

## Raising a version

Only releases at least 7 days old, and the pull request says where each checksum or digest came
from.

- **Actions and Python tools:** Dependabot opens the pull requests, 7 days after each release.
  To raise a tool by hand, change its version in `pyproject.toml` and run `uv lock`; uv refuses
  anything newer than 7 days ([ADR 0002](docs/adr/0002-tools-locked-with-uv.md)).
- **uv** is pinned in [scripts/install-tools.sh](scripts/install-tools.sh): raise the version and
  its SHA-256 together, from the `.sha256` file of the release on GitHub.
- **Collections** are pinned in [collections/requirements.yml](collections/requirements.yml),
  including the ones `community.docker` depends on.
- **Test images** are pinned by tag and digest in the
  [Molecule inventory](extensions/molecule/default/inventory/hosts.yml). Take the digest from the
  official image (`docker image inspect --format '{{index .RepoDigests 0}}' <image:tag>`) and
  change tag and digest together ([ADR 0003](docs/adr/0003-test-machines-are-systemd-containers.md)).
