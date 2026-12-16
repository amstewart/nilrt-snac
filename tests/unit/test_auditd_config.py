"""Test auditd configuration."""

import argparse
import grp
import logging
import os
import pathlib
import pwd
from typing import Dict, Optional
from unittest.mock import patch

import pytest

from nilrt_snac.configs import auditd_config
from nilrt_snac.configs.auditd_config import AuditdConfig, is_valid_email
from nilrt_snac.configs.config_file import EqualsDelimitedConfigFile

HOSTNAME = "NI-cRIO-9030-01234567"
DEFAULT_EMAIL = f"root@{HOSTNAME}"


def _auditd_conf(action_mail_acct: Optional[str]) -> str:
    """An auditd.conf with the given action_mail_acct, or none if it is None."""
    lines = ["log_file = /var/log/audit/audit.log", "log_group = root"]
    if action_mail_acct is not None:
        lines.append(f"action_mail_acct = {action_mail_acct}")
    lines.append("space_left_action = SYSLOG")
    return "\n".join(lines) + "\n"


@pytest.fixture
def groups() -> Dict[str, int]:
    """The groups that grp.getgrnam() finds, by name."""
    return {"adm": os.getgid(), "sudo": os.getgid()}


@pytest.fixture
def cmd():
    with patch.object(auditd_config, "cmd") as cmd:
        yield cmd


@pytest.fixture
def auditd(tmp_path: pathlib.Path, groups: Dict[str, int], cmd):
    """An AuditdConfig for a system under tmp_path, where auditd is installed."""
    config = AuditdConfig()
    config.log_path = tmp_path / "log"
    config.log_path.mkdir()
    config.audit_config_path = tmp_path / "auditd.conf"
    # auditd's own default, which is not a valid address.
    config.audit_config_path.write_text(_auditd_conf("root"))
    config.audit_email_rule_path = tmp_path / "audit_email_alert.pl"
    config.audit_email_conf_path = tmp_path / "audit_email_alert.conf"
    config.init_log_permissions_path = tmp_path / "set_log_permissions.sh"

    def getgrnam(name: str) -> grp.struct_group:
        if name not in groups:
            raise KeyError(f"getgrnam(): name not found: {name!r}")
        return grp.struct_group((name, "x", groups[name], []))

    # Every owner resolves to the current user, so that save() can chown as a normal user.
    root = pwd.struct_passwd(("root", "x", os.getuid(), os.getgid(), "", "/root", "/bin/sh"))

    with patch.object(config._opkg_helper, "is_installed", return_value=True), patch.object(
        config._opkg_helper, "install"
    ), patch.object(auditd_config.socket, "gethostname", return_value=HOSTNAME), patch(
        "grp.getgrnam", side_effect=getgrnam
    ), patch(
        "pwd.getpwnam", return_value=root
    ), patch(
        "builtins.input", side_effect=AssertionError("unexpected prompt")
    ):
        yield config


def _configure(
    config: AuditdConfig,
    audit_email: Optional[str] = None,
    yes: bool = True,
    dry_run: bool = False,
) -> None:
    config.configure(argparse.Namespace(audit_email=audit_email, yes=yes, dry_run=dry_run))


def _action_mail_acct(config: AuditdConfig) -> str:
    return EqualsDelimitedConfigFile(config.audit_config_path).get("action_mail_acct")


def _alert_recipient_set_to(config: AuditdConfig, email: str) -> bool:
    return f"my $to = '{email}';" in config.audit_email_rule_path.read_text()


@pytest.mark.parametrize(
    "email",
    ["admin@example.com", "first.last+audit@mail.example.com", "root@NI-cRIO-9030-01234567"],
)
def test_is_valid_email(email):
    assert is_valid_email(email) is True


@pytest.mark.parametrize(
    "email",
    [
        None,
        "",
        " ",
        "root",
        "not-an-email",
        "a@b@c",
        "a b@c.d",
        "admin@example.com\n",
        "admin@example.com\nspace_left_action = IGNORE",
    ],
)
def test_is_valid_email_invalid(email):
    assert is_valid_email(email) is False


@pytest.mark.parametrize("yes", [True, False])
def test_configure_keeps_valid_audit_email_option(auditd, yes):
    auditd.audit_config_path.write_text(_auditd_conf("ops@example.com"))
    _configure(auditd, audit_email="admin@example.com", yes=yes)
    assert _action_mail_acct(auditd) == "admin@example.com"
    assert _alert_recipient_set_to(auditd, "admin@example.com")


@pytest.mark.parametrize("yes", [True, False])
def test_configure_keeps_valid_action_mail_acct(auditd, yes):
    auditd.audit_config_path.write_text(_auditd_conf("ops@example.com"))
    _configure(auditd, yes=yes)
    assert _action_mail_acct(auditd) == "ops@example.com"
    assert _alert_recipient_set_to(auditd, "ops@example.com")


@pytest.mark.parametrize("action_mail_acct", ["root", "", "not-an-email"])
def test_configure_unattended_defaults_invalid_action_mail_acct(auditd, caplog, action_mail_acct):
    auditd.audit_config_path.write_text(_auditd_conf(action_mail_acct))
    _configure(auditd)
    assert _action_mail_acct(auditd) == DEFAULT_EMAIL
    assert _alert_recipient_set_to(auditd, DEFAULT_EMAIL)
    assert "WARNING" not in caplog.text


@pytest.mark.parametrize("missing", [None, ""])
def test_configure_unattended_defaults_missing_action_mail_acct(auditd, missing):
    with patch.object(EqualsDelimitedConfigFile, "get", return_value=missing):
        _configure(auditd)
    assert _alert_recipient_set_to(auditd, DEFAULT_EMAIL)


@pytest.mark.parametrize(
    "audit_email, expected", [(None, DEFAULT_EMAIL), ("admin@example.com",) * 2]
)
def test_configure_adds_missing_action_mail_acct(auditd, audit_email, expected):
    auditd.audit_config_path.write_text(_auditd_conf(None))
    _configure(auditd, audit_email=audit_email)
    assert _action_mail_acct(auditd) == expected
    assert _alert_recipient_set_to(auditd, expected)


@pytest.mark.parametrize("action_mail_acct", ["root", "ops@example.com"])
def test_configure_unattended_invalid_audit_email_option_warns(auditd, caplog, action_mail_acct):
    auditd.audit_config_path.write_text(_auditd_conf(action_mail_acct))
    _configure(auditd, audit_email="not-an-email")
    assert _action_mail_acct(auditd) == DEFAULT_EMAIL
    assert _alert_recipient_set_to(auditd, DEFAULT_EMAIL)
    warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert len(warnings) == 1
    assert "not-an-email" in warnings[0]
    assert DEFAULT_EMAIL in warnings[0]


@pytest.mark.parametrize("audit_email", ["not-an-email", None])
def test_configure_prompts_for_invalid_address(auditd, audit_email):
    answers = ["", "still-not-an-email", "admin@example.com"]
    with patch("builtins.input", side_effect=answers) as prompt:
        _configure(auditd, audit_email=audit_email, yes=False)
    assert prompt.call_count == len(answers)
    assert _action_mail_acct(auditd) == "admin@example.com"
    assert _alert_recipient_set_to(auditd, "admin@example.com")


def test_configure_prompts_for_missing_action_mail_acct(auditd):
    with patch.object(EqualsDelimitedConfigFile, "get", return_value=None), patch(
        "builtins.input", side_effect=["admin@example.com"]
    ) as prompt:
        _configure(auditd, yes=False)
    prompt.assert_called_once()
    assert _alert_recipient_set_to(auditd, "admin@example.com")


@pytest.mark.parametrize("missing", ["adm", "sudo"])
def test_configure_creates_missing_group(auditd, cmd, groups, missing):
    del groups[missing]

    def run(*args: str) -> None:
        if args[0] == "groupadd":
            groups[args[1]] = os.getgid()

    cmd.side_effect = run
    _configure(auditd)
    cmd.assert_any_call("groupadd", missing)


@pytest.mark.parametrize("missing", ["adm", "sudo"])
def test_configure_dry_run_does_not_create_missing_group(auditd, cmd, groups, caplog, missing):
    caplog.set_level(logging.INFO)
    del groups[missing]
    auditd_conf = auditd.audit_config_path.read_text()
    _configure(auditd, audit_email="admin@example.com", dry_run=True)
    cmd.assert_not_called()
    assert f"Would create group {missing}" in caplog.text
    assert auditd.audit_config_path.read_text() == auditd_conf
    assert not auditd.audit_email_rule_path.exists()
    assert not auditd.audit_email_conf_path.exists()


def _customized_alert_script(config: AuditdConfig, email: str) -> str:
    """The alert script for email, with SMTP settings filled in as a user would."""
    script = auditd_config.format_email_template_text(email)
    script = script.replace("smtp.yourisp.com", "smtp.example.com")
    config.audit_email_rule_path.write_text(script)
    return script


def test_configure_updates_recipient_of_existing_alert_script(auditd):
    old_script = _customized_alert_script(auditd, DEFAULT_EMAIL)
    _configure(auditd, audit_email="admin@example.com")
    assert _alert_recipient_set_to(auditd, "admin@example.com")
    new_script = auditd.audit_email_rule_path.read_text()
    assert new_script == old_script.replace(DEFAULT_EMAIL, "admin@example.com")
    assert "smtp.example.com" in new_script


def test_configure_dry_run_keeps_recipient_of_existing_alert_script(auditd):
    old_script = _customized_alert_script(auditd, DEFAULT_EMAIL)
    _configure(auditd, audit_email="admin@example.com", dry_run=True)
    assert auditd.audit_email_rule_path.read_text() == old_script


def test_configure_warns_when_alert_script_has_no_recipient(auditd, caplog):
    auditd.audit_email_rule_path.write_text("#!/usr/bin/perl\nmy $recipient = 'x@example.com';\n")
    _configure(auditd, audit_email="admin@example.com")
    assert "x@example.com" in auditd.audit_email_rule_path.read_text()
    warnings = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert len(warnings) == 1
    assert "admin@example.com" in warnings[0]


@pytest.mark.parametrize("dry_run", [False, True])
def test_configure_does_not_log_alert_script(auditd, caplog, dry_run):
    script = _customized_alert_script(auditd, DEFAULT_EMAIL).replace("your_password", "s3cret")
    auditd.audit_email_rule_path.write_text(script)
    with caplog.at_level(logging.DEBUG):
        _configure(auditd, audit_email="admin@example.com", dry_run=dry_run)
    assert "s3cret" not in caplog.text
