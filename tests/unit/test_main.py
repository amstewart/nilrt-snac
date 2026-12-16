"""Tests for main(), the nilrt-snac entry point."""

import logging
import os
from unittest.mock import Mock

import pytest

from nilrt_snac import Errors, SNACError, _logging, _pre_reqs
from nilrt_snac import __main__ as snac_main
from nilrt_snac.opkg import opkg_helper


class _FakeConfig:
    name = "fake"

    def __init__(self):
        self.calls = []

    def configure(self, args):
        self.calls.append("configure")

    def verify(self, args):
        self.calls.append("verify")
        return True


@pytest.fixture
def fake_config(monkeypatch):
    """Run main() with a single fake config module, and none of the system checks but root."""
    config = _FakeConfig()
    monkeypatch.setattr(snac_main, "CONFIGS", [config])
    monkeypatch.setattr(snac_main, "_get_enabled_modules", lambda: {})
    monkeypatch.setattr(_pre_reqs, "_check_runmode", lambda: None)
    monkeypatch.setattr(_pre_reqs, "_check_os_supported", lambda force=False: None)
    # main() sets the dry run mode of the opkg_helper singleton; restore it afterwards.
    monkeypatch.setattr(opkg_helper, "_dry_run", False, raising=False)
    monkeypatch.setattr(opkg_helper, "_run", Mock(return_value=""))
    return config


@pytest.fixture
def log_dir(tmp_path, monkeypatch):
    """Point the audit log at tmp_path; as on a target, only root can create its directory."""
    log_dir = tmp_path / "nilrt-snac"

    def create_log_directory():
        if os.geteuid() != 0:
            raise SNACError(
                f"Cannot create log directory {log_dir}: Permission denied. "
                "Root privileges required.",
                Errors.EX_USAGE,
            )
        log_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(_logging, "LOG_DIR", log_dir)
    monkeypatch.setattr(_logging, "_create_log_directory", create_log_directory)
    return log_dir


def _set_euid(monkeypatch, euid: int) -> None:
    monkeypatch.setattr(os, "geteuid", lambda: euid)


@pytest.mark.parametrize(
    "argv",
    [
        ["configure", "-y"],
        ["configure", "-y", "--no-log"],
        ["verify", "--log"],
        ["verify"],
    ],
)
def test_main_as_non_root_fails_without_opening_log(
    monkeypatch, caplog, fake_config, log_dir, argv
):
    _set_euid(monkeypatch, 500)

    assert snac_main.main(["nilrt-snac", *argv]) == Errors.EX_BAD_ENVIRONMENT
    assert "This script must be run as root." in caplog.messages
    assert not log_dir.exists()
    assert fake_config.calls == []


def test_main_reports_error_opening_log(monkeypatch, caplog, fake_config, log_dir):
    _set_euid(monkeypatch, 0)
    error = SNACError(f"Failed to create log directory {log_dir}: boom", Errors.EX_ERROR)
    monkeypatch.setattr(_logging, "_create_log_directory", Mock(side_effect=error))

    assert snac_main.main(["nilrt-snac", "verify", "--log"]) == Errors.EX_ERROR
    assert str(error) in caplog.messages
    assert fake_config.calls == []


@pytest.mark.parametrize(
    "argv",
    [
        ["configure", "-y"],
        ["verify", "--log"],
    ],
)
def test_main_as_root_writes_log(monkeypatch, capsys, fake_config, log_dir, argv):
    _set_euid(monkeypatch, 0)

    assert snac_main.main(["nilrt-snac", *argv]) == Errors.EX_OK
    (log_path,) = log_dir.glob(f"{argv[0]}-*.log")
    assert "Exit code: 0" in log_path.read_text()
    assert fake_config.calls == [argv[0]]
    # The root check logs at debug level only.
    assert "Checking EUID" not in capsys.readouterr().out


@pytest.mark.parametrize(
    "argv, notice",
    [
        (["configure", "-y"], "dry-run: No log is written."),
        (["configure", "-y", "--no-log"], None),
        (["verify", "--log"], "--log is ignored with --dry-run; no log is written."),
        (["verify"], None),
    ],
    ids=["configure", "configure-no-log", "verify-log", "verify"],
)
@pytest.mark.parametrize("euid", [0, 500], ids=["root", "user"])
def test_main_dry_run_writes_no_log(
    monkeypatch, caplog, fake_config, log_dir, argv, notice, euid
):
    _set_euid(monkeypatch, euid)
    caplog.set_level(logging.INFO, logger="nilrt_snac")

    assert snac_main.main(["nilrt-snac", "--dry-run", *argv]) == Errors.EX_OK
    notices = [m for m in caplog.messages if "log is written" in m]
    assert notices == ([notice] if notice else [])
    assert not log_dir.exists()
    assert fake_config.calls == [argv[0]]
    opkg_helper._run.assert_not_called()


def test_configure_reboot_notice(monkeypatch, capsys, fake_config):
    _set_euid(monkeypatch, 0)

    assert snac_main.main(["nilrt-snac", "configure", "-y", "--no-log"]) == Errors.EX_OK
    out = capsys.readouterr().out
    assert "!! A reboot is now required to affect your system configuration. !!" in out
    # configure doesn't change the root password, so don't say that it is empty.
    assert "password" not in out
