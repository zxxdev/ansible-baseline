"""Who can get in: the users and ssh roles, checked on the machine and by logging in from outside.

prepare.yml gave root and mallory the same key as the administrator, and added a file that
turns SSH passwords on, so these tests prove that the baseline wins over them.
"""

from __future__ import annotations

from helpers import admin, control, key_file, ssh, sshd_settings

# What the server answers when it accepts nothing but a key: the methods it would take.
ONLY_KEYS = "Permission denied (publickey)"


@control("access.admin-user")
def test_admin_has_its_key_and_only_it(host):
    account = host.user(admin(host))
    keys = host.file(f"{account.home}/.ssh/authorized_keys")

    assert account.exists
    assert keys.content_string == key_file().with_suffix(".pub").read_text(encoding="utf-8")
    assert (keys.user, keys.mode) == (account.name, 0o600)
    assert host.file(f"{account.home}/.ssh").mode == 0o700


@control("access.admin-user")
def test_admin_logs_in_with_its_key_and_uses_sudo(host):
    result = ssh(host, admin(host), "sudo", "-n", "id", "-u")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "0"


@control("access.no-passwords")
def test_admin_has_no_usable_password(host):
    # "!" marks a locked password in /etc/shadow (Rocky Linux writes "!!").
    assert host.user(admin(host)).password.startswith("!")


@control("access.no-passwords")
def test_logging_in_with_a_password_is_not_offered(host):
    # The client asks for passwords only; the server says which methods it would take.
    result = ssh(
        host,
        admin(host),
        "true",
        options=("-o", "PubkeyAuthentication=no", "-o", "PreferredAuthentications=password,keyboard-interactive"),
    )

    assert result.returncode != 0
    assert ONLY_KEYS in result.stderr


@control("access.sudo-validated")
def test_the_sudoers_file_passes_visudo(host):
    # The role's own file, with the visudo of the sudo in use (sudo-rs on Ubuntu). Not the whole
    # configuration: on Ubuntu 26.04 sudo-rs's visudo rejects /etc/sudoers itself, which the
    # package ships readable by everyone (0644), and that file is not the role's.
    sudoers = host.file("/etc/sudoers.d/zxxdev-baseline-admins")
    check = host.run(f"/usr/sbin/visudo -c -f {sudoers.path}")

    assert check.rc == 0, check.stdout + check.stderr
    assert (sudoers.user, sudoers.group, sudoers.mode) == ("root", "root", 0o440)
    assert sudoers.contains(f"^{admin(host)} ALL=(ALL:ALL) NOPASSWD: ALL$")


@control("access.ssh-no-root")
def test_root_cannot_log_in_even_with_a_valid_key(host):
    result = ssh(host, "root", "true")

    assert "permitrootlogin no" in sshd_settings(host)
    assert result.returncode != 0
    assert ONLY_KEYS in result.stderr


@control("access.ssh-allowed-users")
def test_only_the_listed_users_may_log_in(host):
    # mallory exists and holds a valid key, but is not on the list.
    result = ssh(host, "mallory", "true")
    allowed = [line for line in sshd_settings(host) if line.startswith("allowusers ")]

    assert allowed == [f"allowusers {admin(host)}"]
    assert result.returncode != 0
    assert ONLY_KEYS in result.stderr


@control("access.ssh-effective-config")
def test_the_settings_hold_whatever_other_files_say(host):
    # The file prepare.yml added is still there, and it still loses.
    cloud_init = host.file("/etc/ssh/sshd_config.d/50-cloud-init.conf")
    settings = sshd_settings(host)

    assert cloud_init.contains("^PasswordAuthentication yes$")
    for line in (
        "pubkeyauthentication yes",
        "authenticationmethods publickey",
        "passwordauthentication no",
        "kbdinteractiveauthentication no",
        "permitemptypasswords no",
    ):
        assert line in settings


@control("access.ssh-validated")
def test_the_ssh_configuration_is_valid(host):
    dropin = host.file("/etc/ssh/sshd_config.d/00-zxxdev-baseline.conf")
    check = host.run("/usr/sbin/sshd -t")

    assert check.rc == 0, check.stderr
    assert (dropin.user, dropin.mode) == ("root", 0o600)
