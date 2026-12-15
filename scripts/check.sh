#!/usr/bin/env bash
# Runs the repository's checks: the same commands locally and in CI.
#
#   ./scripts/check.sh               all the checks, in the order CI runs them
#   ./scripts/check.sh <step>...     only those steps (setup runs first whenever it is needed)
#
# Steps:
#   setup      the tools from uv.lock, the pinned collections, and this collection on the path
#   shell      ShellCheck on the scripts (skipped with a notice if ShellCheck is missing)
#   yaml       yamllint, strict: a warning fails too
#   lint       ansible-lint with the production profile
#   build      builds the collection archive and checks what goes in it
#   unit       pytest on the roles' logic, against this machine; JUnit in reports/unit.xml
#   molecule   the roles on Debian, Ubuntu and Rocky Linux containers (needs Docker 28 or
#              later); JUnit in reports/molecule-default.xml
#
# Needs uv (scripts/install-tools.sh). Nothing is installed outside the repository: Python
# packages go in .venv/ and collections in .ansible/, both ignored by Git.
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo"

collections="$repo/.ansible/collections"
export ANSIBLE_COLLECTIONS_PATH="$collections"
# Molecule and ansible-lint keep a cache of collections in $ANSIBLE_HOME (~/.ansible by default)
# and put it first. Pointed here, it is the folder above: they find the pinned collections and
# the link to this checkout, and download nothing. In ~/.ansible, Molecule would copy this
# collection there, which the next lint would check instead of the working tree, and install
# the newest release of each dependency in galaxy.yml instead of the pinned one.
export ANSIBLE_HOME="$repo/.ansible"
export ANSIBLE_NOCOLOR=${ANSIBLE_NOCOLOR:-1}
export PATH="$repo/.venv/bin:$PATH"

step() { printf '\n== %s\n' "$*"; }

run_setup() {
  # Done once per set of pinned versions and checkout folder: the stamp is the hash of the files
  # that pin them and of the folder, which the collection link points to.
  local stamp_file="$repo/.ansible/setup.sha256" stamp
  stamp=$({ echo "$repo"; cat pyproject.toml uv.lock collections/requirements.yml; } | sha256sum | cut -d' ' -f1)
  if [[ -x .venv/bin/ansible && -f "$stamp_file" && "$(cat "$stamp_file")" == "$stamp" ]]; then
    echo "Tools and collections already match uv.lock and collections/requirements.yml."
    return 0
  fi

  step "Tools from uv.lock"
  if ! command -v uv > /dev/null; then
    echo "error: uv is not installed; run ./scripts/install-tools.sh <folder> first" >&2
    return 1
  fi
  # --locked: install exactly what uv.lock says, and fail if pyproject.toml no longer matches it.
  uv sync --locked
  ansible --version | sed -n 1p

  step "Collections from collections/requirements.yml"
  ansible-galaxy collection install --requirements-file collections/requirements.yml \
    --collections-path "$collections"

  # Ansible finds a collection by its folder, ansible_collections/<namespace>/<name>. A link to
  # the checkout makes the tests use the roles as they are in the working tree.
  mkdir -p "$collections/ansible_collections/zxxdev"
  ln -sfn "$repo" "$collections/ansible_collections/zxxdev/baseline"
  ansible-galaxy collection list zxxdev.baseline --collections-path "$collections"
  echo "$stamp" > "$stamp_file"
}

check_shell() {
  step "ShellCheck"
  if ! command -v shellcheck > /dev/null; then
    # In CI it must run: GitHub's Ubuntu runners include it, and if one stops doing so, the step
    # has to fail rather than pass without checking anything.
    if [[ "${CI:-}" == "true" ]]; then
      echo "error: shellcheck is not installed" >&2
      return 1
    fi
    echo "notice: shellcheck is not installed, skipping (CI runs it)"
    return 0
  fi
  shellcheck --version | sed -n 2p
  shellcheck scripts/*.sh
  echo "No findings."
}

check_yaml() {
  step "yamllint"
  yamllint --strict .
  echo "No findings."
}

check_lint() {
  step "ansible-lint"
  ansible-lint
}

check_build() {
  step "Collection archive"
  local out archive listing missing=() unexpected
  out=$(mktemp -d)
  # shellcheck disable=SC2064 # the folder is known now, and must go even if a check fails.
  trap "rm -rf '$out'" RETURN
  ansible-galaxy collection build --output-path "$out" .
  archive=$(find "$out" -name 'zxxdev-baseline-*.tar.gz')
  listing=$(tar -tzf "$archive")

  # What a user installs: the roles, the playbooks, the metadata and the docs.
  local expected=(
    MANIFEST.json FILES.json README.md LICENSE CHANGELOG.md meta/runtime.yml
    playbooks/baseline.yml roles/preflight/tasks/main.yml roles/preflight/meta/argument_specs.yml
    roles/users/tasks/main.yml roles/users/templates/sudoers.j2
    roles/ssh/tasks/main.yml roles/ssh/handlers/main.yml roles/ssh/templates/sshd_config.conf.j2
    roles/firewall/tasks/main.yml roles/firewall/templates/firewall.nft.j2
    roles/firewall/templates/zxxdev-baseline-firewall.service.j2
    roles/updates/tasks/main.yml roles/updates/tasks/RedHat.yml roles/updates/templates/apt.conf.j2
  )
  local name
  for name in "${expected[@]}"; do
    if ! grep -qx "$name" <<< "$listing"; then missing+=("$name"); fi
  done
  if ((${#missing[@]})); then
    echo "error: the archive lacks: ${missing[*]}" >&2
    return 1
  fi

  # What stays in the repository: tests, tooling and anything local.
  unexpected=$(grep -E '^(\.|tests/|extensions/|scripts/|docs/|collections/|reports/|pyproject\.toml|uv\.lock|progress\.yml)' <<< "$listing" || true)
  if [[ -n "$unexpected" ]]; then
    echo "error: the archive must not contain:" >&2
    echo "$unexpected" >&2
    return 1
  fi
  echo "$(basename "$archive"): $(wc -l <<< "$listing") entries, the expected ones and no tests or tooling."
}

check_unit() {
  step "Unit tests"
  # A report left by an earlier run must never count for this one.
  mkdir -p reports
  rm -f reports/unit.xml
  pytest --junitxml=reports/unit.xml -o junit_family=xunit2
}

check_molecule() {
  step "Molecule: Debian, Ubuntu and Rocky Linux"
  if ! docker info > /dev/null 2>&1; then
    echo "error: Docker is not running, or this user cannot use it" >&2
    return 1
  fi
  docker version --format 'Docker {{.Server.Version}}'
  # A report left by an earlier run must never count for this one: if converge or the second
  # run fails, Testinfra does not run and there must be no report at all.
  mkdir -p reports
  rm -f reports/molecule-default.xml
  molecule test
}

all=(shell yaml lint build unit molecule)
steps=("$@")
((${#steps[@]})) || steps=("${all[@]}")

# Everything but ShellCheck needs the tools and the collections; set them up once, first.
for s in "${steps[@]}"; do
  if [[ "$s" != shell ]]; then
    run_setup
    break
  fi
done

for s in "${steps[@]}"; do
  case "$s" in
    setup) ;;
    shell) check_shell ;;
    yaml) check_yaml ;;
    lint) check_lint ;;
    build) check_build ;;
    unit) check_unit ;;
    molecule) check_molecule ;;
    *)
      echo "error: unknown step '$s' (steps: setup ${all[*]})" >&2
      exit 2
      ;;
  esac
done
