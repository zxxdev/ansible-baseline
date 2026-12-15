"""What the Testinfra tests share: the control each one proves, and how to reach a machine.

Testinfra runs commands inside a machine with ``docker exec``. To prove what the network sees,
some tests also connect from outside, from the machine running Molecule, to the container's
address on Docker's network: through its firewall, as a client would.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

import pytest

Test = TypeVar("Test", bound=Callable[..., object])


def control(item: str) -> Callable[[Test], Test]:
    """Links a test to an item of progress.yml.

    roadmap-badges links a test to an item when "@<item>" is in its name. Testinfra already adds
    the machine to the name; this adds the item after it, as in
    ``test_x[ansible://debian-13-@access.admin-user]``. The value goes to the control_item
    fixture of conftest.py, which the test does not need to take.
    """

    def decorate(test: Test) -> Test:
        test = pytest.mark.usefixtures("control_item")(test)
        return pytest.mark.parametrize("control_item", [item], ids=[f"@{item}"], indirect=True)(test)

    return decorate


def variables(host) -> dict:
    """The machine's inventory variables, as written in inventory/hosts.yml, not templated."""
    return host.ansible.get_variables()


def admin(host) -> str:
    return variables(host)["baseline_admins"][0]["name"]


def ssh_port(host) -> int:
    return int(variables(host).get("baseline_ssh_port", 22))


def address(host) -> str:
    """The container's IP address on Docker's network."""
    inspect = subprocess.run(
        ["docker", "inspect", "--format", "{{json .NetworkSettings.Networks}}", variables(host)["ansible_host"]],
        capture_output=True,
        text=True,
        check=True,
    )
    networks = json.loads(inspect.stdout)
    return next(network["IPAddress"] for network in networks.values() if network["IPAddress"])


def key_file() -> Path:
    """The private key prepare.yml made; its public half is the administrator's."""
    return Path(os.environ["MOLECULE_EPHEMERAL_DIRECTORY"]) / "test_key"


def ssh(host, user: str, *command: str, options: tuple[str, ...] = ()) -> subprocess.CompletedProcess[str]:
    """Logs in from outside the machine, with the test key, and runs a command."""
    return subprocess.run(
        [
            "ssh",
            "-F", "/dev/null",  # nothing from the user's own SSH configuration
            "-i", str(key_file()),
            "-p", str(ssh_port(host)),
            "-o", "BatchMode=yes",
            "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=/dev/null",
            "-o", "ConnectTimeout=10",
            "-o", "LogLevel=ERROR",
            *options,
            f"{user}@{address(host)}",
            *command,
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )  # fmt: skip


def first_bytes_from_outside(host, port: int, timeout: float = 3) -> bytes:
    """Connects to the machine from outside and returns the first bytes it sends.

    Raises TimeoutError if nothing answers, which is what a dropped packet looks like, and
    ConnectionRefusedError if the machine answers that nothing listens there.
    """
    with socket.create_connection((address(host), port), timeout=timeout) as connection:
        try:
            return connection.recv(64)
        except TimeoutError:
            return b""


def sshd_settings(host) -> list[str]:
    """The lines of ``sshd -T``: the configuration sshd runs with, after reading every file."""
    result = host.run(f"/usr/sbin/sshd -T -C user={admin(host)},host=localhost,addr=127.0.0.1")
    assert result.rc == 0, result.stderr
    return result.stdout.splitlines()


def apt_config(host, name: str) -> list[str]:
    """The values APT ends up with for a setting, after reading every file of apt.conf.d."""
    result = host.run(f"apt-config dump --format '%v%n' {name}")
    assert result.rc == 0, result.stderr
    return [line for line in result.stdout.splitlines() if line]
