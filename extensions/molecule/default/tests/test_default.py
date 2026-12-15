"""What every test machine must be before any role's own tests mean anything.

Molecule runs these after the converge and the idempotence steps have passed, once per machine
of the inventory; each test name ends with the machine, as in ``[ansible://debian-13]``. A
machine whose converge or second run failed has no results here at all.
"""

from __future__ import annotations


def test_is_the_distribution_of_the_matrix(host):
    expected = host.ansible.get_variables()

    assert host.system_info.distribution == expected["test_expected_distribution"]
    assert host.system_info.release.split(".")[0] == expected["test_expected_major_version"]


def test_systemd_is_process_1(host):
    assert host.file("/proc/1/comm").content_string.strip() == "systemd"


def test_no_systemd_unit_has_failed(host):
    # The roles enable services; a unit failing before them would hide whether theirs work.
    failed = host.run("systemctl list-units --failed --plain --no-legend --no-pager")

    assert failed.rc == 0
    assert failed.stdout.strip() == ""


def test_python_for_ansible_is_present(host):
    assert host.exists("python3")
