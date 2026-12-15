"""The updates role: what the update tools will install by themselves, read as they read it.

Debian and Ubuntu are checked through apt-config, which prints the values APT ends up with after
every file of apt.conf.d; Rocky Linux through dnf-automatic's configuration file, its only one.
"""

from __future__ import annotations

import configparser

from helpers import apt_config, control, variables

# The security archive of each distribution, as unattended-upgrades reads the patterns.
SECURITY_ONLY = {
    "debian": ["origin=Debian,codename=${distro_codename}-security,label=Debian-Security"],
    "ubuntu": [
        "origin=${distro_id},archive=${distro_codename}-security",
        "origin=UbuntuESMApps,archive=${distro_codename}-apps-security",
        "origin=UbuntuESM,archive=${distro_codename}-infra-security",
    ],
}


def distribution(host) -> str:
    return variables(host)["test_expected_distribution"]


def dnf_automatic(host) -> configparser.SectionProxy:
    config = configparser.ConfigParser()
    config.read_string(host.file("/etc/dnf/automatic.conf").content_string)
    return config["commands"]


@control("updates.security-only")
def test_only_security_updates_install_by_themselves(host):
    if distribution(host) == "rocky":
        commands = dnf_automatic(host)
        timer = host.service("dnf-automatic.timer")

        assert commands["upgrade_type"] == "security"
        assert commands.getboolean("apply_updates")
    else:
        timer = host.service("apt-daily-upgrade.timer")

        assert apt_config(host, "Unattended-Upgrade::Origins-Pattern") == SECURITY_ONLY[distribution(host)]
        assert apt_config(host, "Unattended-Upgrade::Allowed-Origins") == []
        assert apt_config(host, "APT::Periodic::Update-Package-Lists") == ["1"]
        assert apt_config(host, "APT::Periodic::Unattended-Upgrade") == ["1"]
        assert host.service("apt-daily.timer").is_enabled
    assert timer.is_enabled
    assert timer.is_running


@control("updates.security-only")
def test_the_repositories_say_which_updates_are_security_fixes(host):
    # "Security only" selects nothing if the repositories do not mark the security updates.
    if distribution(host) == "rocky":
        # Every security advisory the repositories publish, installed or not.
        advisories = host.run("dnf --quiet updateinfo list --security --all")

        assert advisories.rc == 0, advisories.stderr
        assert advisories.stdout.strip() != ""
    else:
        policy = host.run("apt-cache policy")
        release = "l=Debian-Security" if distribution(host) == "debian" else "a=resolute-security"

        assert policy.rc == 0, policy.stderr
        assert release in policy.stdout


@control("updates.no-reboot")
def test_no_automatic_reboot(host):
    if distribution(host) == "rocky":
        assert dnf_automatic(host)["reboot"] == "never"
    else:
        assert apt_config(host, "Unattended-Upgrade::Automatic-Reboot") == ["false"]
