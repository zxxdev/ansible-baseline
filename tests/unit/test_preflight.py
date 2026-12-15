"""The preflight role accepts the tested systems and stops on any other, changing nothing.

These run on the machine running pytest, with the facts the role reads replaced by extra
variables. The real distributions are covered by the Molecule scenario.
"""

from __future__ import annotations

import pytest


def host(distribution: str, version: str, service_manager: str = "systemd") -> dict[str, str]:
    """The facts the role reads, for a host that does not need to exist."""
    return {
        "preflight_distribution": distribution,
        "preflight_distribution_version": version,
        "preflight_service_manager": service_manager,
    }


@pytest.mark.parametrize(
    ("distribution", "version"),
    [("Debian", "13"), ("Debian", "13.2"), ("Ubuntu", "26.04"), ("Rocky", "10.3")],
)
def test_accepts_a_tested_version(run_playbook, distribution, version):
    result = run_playbook("preflight.yml", host(distribution, version))

    assert result.returncode == 0, result.output
    assert result.recap()["changed"] == 0


@pytest.mark.parametrize(
    ("distribution", "version", "tested"),
    [
        ("Ubuntu", "24.04", "26.04"),  # older
        ("Debian", "14.0", "13"),  # newer, not tested yet
        ("Ubuntu", "26.10", "26.04"),  # same major, not the LTS
        ("Rocky", "1.0", "10"),  # "10" must not match 1.0
    ],
)
def test_rejects_a_version_that_is_not_tested(run_playbook, distribution, version, tested):
    result = run_playbook("preflight.yml", host(distribution, version))

    assert result.returncode != 0
    assert f"{distribution} {version} is not a tested version. Tested: {tested}." in result.output
    assert result.recap()["changed"] == 0


def test_rejects_a_distribution_that_is_not_tested(run_playbook):
    result = run_playbook("preflight.yml", host("Fedora", "43"))

    assert result.returncode != 0
    assert "Fedora is not supported" in result.output
    assert "Debian, Rocky, Ubuntu" in result.output
    assert result.recap()["changed"] == 0


def test_rejects_a_host_without_systemd(run_playbook):
    result = run_playbook("preflight.yml", host("Debian", "13.2", service_manager="openrc"))

    assert result.returncode != 0
    assert "The service manager is openrc; the roles need systemd" in result.output


def test_the_supported_list_can_be_narrowed(run_playbook):
    result = run_playbook(
        "preflight.yml",
        {**host("Rocky", "10.3"), "preflight_supported_platforms": {"Debian": ["13"]}},
    )

    assert result.returncode != 0
    assert "Rocky is not supported. The collection is tested on: Debian." in result.output


def test_more_than_one_version_can_be_listed(run_playbook):
    result = run_playbook(
        "preflight.yml",
        {**host("Ubuntu", "24.04"), "preflight_supported_platforms": {"Ubuntu": ["24.04", "26.04"]}},
    )

    assert result.returncode == 0, result.output


def test_a_supported_list_of_the_wrong_type_is_refused(run_playbook):
    result = run_playbook(
        "preflight.yml",
        {**host("Debian", "13.2"), "preflight_supported_platforms": ["Debian"]},
    )

    assert result.returncode != 0
    assert "preflight_supported_platforms" in result.output
    assert "dict" in result.output


def test_versions_that_are_not_a_list_are_refused(run_playbook):
    result = run_playbook(
        "preflight.yml",
        {**host("Debian", "13.2"), "preflight_supported_platforms": {"Debian": "13"}},
    )

    assert result.returncode != 0
    assert "the versions must be a list" in result.output
