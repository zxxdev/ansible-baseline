"""The users, ssh and firewall roles stop before any change when their input would lock people out.

These run the role against the machine running pytest, in a dry run, with the variables of a
wrong inventory. A name ending in "@<item>" links the test to that item of progress.yml.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROLES = Path(__file__).resolve().parents[2] / "roles"

# A public key in the right format. It is not anyone's key: only its shape is checked here.
KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOnlyTheShapeOfAKeyIsCheckedHere000000000 test"
ALICE = {"name": "alice", "ssh_keys": [KEY]}


@pytest.mark.parametrize(
    ("role", "variables", "message"),
    [
        pytest.param(
            "users", {"baseline_admins": []}, "baseline_admins is empty",
            id="no-administrator-@access.ssh-allowed-users",
        ),
        pytest.param(
            "ssh", {"baseline_admins": [], "ssh_extra_allowed_users": []}, "Nobody would be allowed to log in",
            id="nobody-allowed-@access.ssh-allowed-users",
        ),
        pytest.param(
            "ssh", {"baseline_admins": [ALICE], "ssh_check_login_user": True, "ssh_login_user": "root"},
            "Ansible logs in as root, and after this change only alice may log in",
            id="ansible-logs-in-as-root-@access.no-lockout",
        ),
        pytest.param(
            "ssh", {"baseline_admins": [ALICE], "ssh_check_login_user": True, "ssh_login_user": "bob"},
            "Ansible logs in as bob, and after this change only alice may log in",
            id="ansible-logs-in-as-someone-not-listed-@access.no-lockout",
        ),
        pytest.param(
            "users", {"baseline_admins": [{"name": "root", "ssh_keys": [KEY]}]}, "'root' cannot be an administrator",
            id="root-as-administrator-@preflight.inventory",
        ),
        pytest.param(
            "users", {"baseline_admins": [{"name": "Alice Smith", "ssh_keys": [KEY]}]},
            "'Alice Smith' cannot be an administrator",
            id="name-that-is-not-an-account-@preflight.inventory",
        ),
        pytest.param(
            "users", {"baseline_admins": [ALICE, ALICE]}, "listed more than once",
            id="administrator-listed-twice-@preflight.inventory",
        ),
        pytest.param(
            "users", {"baseline_admins": [{"name": "alice", "ssh_keys": []}]}, "Not valid: no key at all",
            id="administrator-without-a-key-@preflight.inventory",
        ),
        pytest.param(
            "users", {"baseline_admins": [{"name": "alice", "ssh_keys": ["AAAAC3NzaC1 alice"]}]},
            "Not valid: AAAAC3NzaC1 alice",
            id="key-without-its-type-@preflight.inventory",
        ),
        pytest.param(
            "ssh", {"baseline_admins": [ALICE], "ssh_extra_allowed_users": ["root"]},
            "root is in ssh_extra_allowed_users",
            id="root-as-an-extra-user-@access.ssh-no-root",
        ),
        pytest.param(
            "ssh", {"baseline_admins": [ALICE], "baseline_ssh_port": 0}, "baseline_ssh_port is 0",
            id="ssh-port-0-@preflight.inventory",
        ),
        pytest.param(
            "firewall", {"firewall_allowed_tcp_ports": [443, 70000]}, "70000 is not a port",
            id="port-out-of-range-@preflight.inventory",
        ),
        pytest.param(
            "firewall", {"baseline_ssh_port": "ssh"}, "baseline_ssh_port",
            id="port-that-is-not-a-number-@preflight.inventory",
        ),
    ],
)  # fmt: skip
def test_the_role_stops_before_any_change(run_playbook, role, variables, message):
    result = run_playbook("roles.yml", {"test_role": role, **variables})

    assert result.returncode != 0
    assert message in result.output
    assert result.recap()["changed"] == 0


def defaults(role: str) -> dict:
    return yaml.safe_load((ROLES / role / "defaults" / "main.yml").read_text(encoding="utf-8"))


def test_the_shared_variables_have_the_same_default_in_every_role_that_reads_them():
    # baseline_ssh_port is one variable for sshd and the firewall; a default that differed would
    # open one port and listen on another when only one of the two roles runs.
    assert defaults("ssh")["baseline_ssh_port"] == defaults("firewall")["baseline_ssh_port"] == 22
    assert defaults("users")["baseline_admins"] == defaults("ssh")["baseline_admins"] == []
