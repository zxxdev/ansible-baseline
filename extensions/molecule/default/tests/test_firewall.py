"""The firewall role: the rules in the kernel, and what they let through from outside.

Each container has its own network namespace, so its rules filter its own traffic, and the
connections from the machine running Molecule cross them as a client's would. What a container
cannot show is the distribution's own kernel at boot: see docs/adr/0004.
"""

from __future__ import annotations

import json
import time

import pytest

from helpers import control, first_bytes_from_outside, ssh_port, sshd_settings, variables

TABLE = "inet zxxdev_baseline"
# A port nothing opens, for a service started by the test.
CLOSED_PORT = 8080


def input_chain(host) -> dict:
    """The input chain of the role's table, from nft's JSON output."""
    result = host.run(f"/usr/sbin/nft --json list chain {TABLE} input")
    assert result.rc == 0, result.stderr
    return next(entry["chain"] for entry in json.loads(result.stdout)["nftables"] if "chain" in entry)


def rules(host) -> str:
    result = host.run(f"/usr/sbin/nft list table {TABLE}")
    assert result.rc == 0, result.stderr
    return result.stdout


@control("firewall.default-deny")
def test_the_table_drops_what_comes_in_and_loads_at_boot(host):
    chain = input_chain(host)
    table = rules(host)
    unit = host.service("zxxdev-baseline-firewall")

    assert (chain["hook"], chain["policy"]) == ("input", "drop")
    assert "ct state established,related accept" in table
    assert 'iif "lo" accept' in table
    assert unit.is_enabled
    assert unit.is_running


@control("firewall.default-deny")
def test_a_port_not_opened_is_dropped_from_outside_and_open_inside(host):
    host.run_test(f"systemd-run --unit=baseline-test-listener python3 -m http.server {CLOSED_PORT}")
    try:
        probe = f"python3 -c 'import socket; socket.create_connection((\"127.0.0.1\", {CLOSED_PORT}), 2)'"
        for _ in range(20):
            if host.run(probe).rc == 0:
                break
            time.sleep(0.5)
        else:
            pytest.fail("the test service never started listening")

        # Dropped, so nothing answers at all; a "connection refused" would mean a reject.
        with pytest.raises(TimeoutError):
            first_bytes_from_outside(host, CLOSED_PORT)
    finally:
        host.run("systemctl stop baseline-test-listener")


@control("firewall.ssh-port")
def test_ssh_is_open_on_the_port_sshd_listens_on(host):
    port = ssh_port(host)

    # One variable: sshd listens on it, the rule opens it, and a client gets sshd's greeting.
    assert f"port {port}" in sshd_settings(host)
    assert f'tcp dport {port} accept comment "SSH"' in rules(host)
    assert first_bytes_from_outside(host, port).startswith(b"SSH-2.0-")


@control("firewall.ssh-port")
def test_sshd_opens_its_port_itself_and_only_that_one(host):
    # sshd runs as its own service, never from a socket unit that would keep the old port.
    socket_unit = "ssh.socket" if host.system_info.distribution in ("debian", "ubuntu") else "sshd.socket"
    port = ssh_port(host)
    listening_on_22 = host.run("python3 -c 'import socket; socket.create_connection((\"127.0.0.1\", 22), 2)'")

    assert not host.service(socket_unit).is_enabled
    assert not host.service(socket_unit).is_running
    if port != 22:
        assert listening_on_22.rc != 0, "something still listens on port 22"
        assert "ConnectionRefusedError" in listening_on_22.stderr


@control("firewall.own-table")
def test_another_programs_table_stays(host):
    # prepare.yml loaded it before the baseline, and two runs later it is unchanged.
    other = host.run("/usr/sbin/nft list table inet other_program")

    assert other.rc == 0, other.stderr
    assert "tcp dport 9 counter" in other.stdout


@control("firewall.one-manager")
def test_no_other_firewall_manager_runs(host):
    managers = [unit for unit in ("firewalld", "ufw") if host.service(unit).is_running]
    tables = host.run("/usr/sbin/nft list tables").stdout

    assert managers == []
    assert "firewalld" not in tables
    if variables(host)["test_expected_distribution"] == "rocky":
        # prepare.yml started firewalld here; it must be stopped and kept from starting again.
        assert host.run("systemctl is-enabled firewalld").stdout.strip() == "masked"


@control("firewall.ipv6")
def test_ipv6_neighbour_discovery_and_path_mtu_are_allowed(host):
    # Read from the rules: Docker's test network has no IPv6 to send them over.
    table = rules(host)

    for message in ("nd-neighbor-solicit", "nd-neighbor-advert", "nd-router-advert", "packet-too-big"):
        assert message in table
