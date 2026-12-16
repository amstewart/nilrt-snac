"""Test AIDE configuration and verification."""

import argparse
import hashlib
import pathlib
import subprocess
from unittest.mock import patch

import pytest

from nilrt_snac.configs import aide_config
from nilrt_snac.configs.aide_config import AIDEConfig

# The package's /etc/cron.d/aide-check.
CRON_D_AIDE_CHECK = """\
# Daily AIDE file-integrity check.
SHELL=/bin/sh
PATH=/usr/sbin:/usr/bin:/sbin:/bin
0 0 * * * root /usr/sbin/aide-check
"""


@pytest.fixture
def aide(tmp_path: pathlib.Path):
    """An AIDEConfig whose paths describe a correctly configured system under tmp_path."""
    config = AIDEConfig()

    config.config_path = tmp_path / "aide.conf"
    config.config_path.write_text("/etc NORMAL\n")

    config.check_script_path = tmp_path / "aide-check"
    config.check_script_path.write_text("#!/bin/sh\n")
    config.check_script_path.chmod(0o755)

    config.cron_job_path = tmp_path / "cron.d-aide-check"
    config.cron_job_path.write_text(CRON_D_AIDE_CHECK)

    init_d = tmp_path / "init.d"
    init_d.mkdir()
    (init_d / "aide-init").write_text("#!/bin/sh\n")
    (init_d / "aide-init").chmod(0o755)
    config.rc_path = tmp_path / "rc5.d"
    config.rc_path.mkdir()
    (config.rc_path / "S99aide-init").symlink_to("../init.d/aide-init")

    config.db_path = tmp_path / "aide.db.gz"
    config.db_path.write_bytes(b"baseline")
    config.db_checksum_path = tmp_path / "aide.db.gz.sha256"
    config.db_checksum_path.write_text(hashlib.sha256(b"baseline").hexdigest() + "\n")

    with patch.object(
        config._opkg_helper, "is_installed", side_effect=lambda pkg: pkg == "aide"
    ), patch.object(config, "_cron_disabled_in_ni_rt_ini", return_value=False), patch.object(
        config, "_crond_is_running", return_value=True
    ):
        yield config


def _verify(config: AIDEConfig) -> bool:
    return config.verify(argparse.Namespace())


def _completed(returncode: int = 0, stdout: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout)


def test_configure_installs_aide_and_rebuilds_baseline():
    config = AIDEConfig()
    with patch.object(config._opkg_helper, "install") as install, patch.object(
        aide_config.subprocess, "run", return_value=_completed()
    ) as run:
        config.configure(argparse.Namespace(dry_run=False))
    install.assert_called_once_with("aide")
    run.assert_called_once()
    assert run.call_args.args[0] == ["/etc/init.d/aide-init", "reinit"]
    # The rebuild runs in the background; it must not hold a pipe open to us.
    for stream in ("stdin", "stdout", "stderr"):
        assert run.call_args.kwargs[stream] == subprocess.DEVNULL


def test_configure_dry_run_does_not_rebuild_baseline():
    config = AIDEConfig()
    with patch.object(config._opkg_helper, "install"), patch.object(
        aide_config.subprocess, "run"
    ) as run:
        config.configure(argparse.Namespace(dry_run=True))
    run.assert_not_called()


@pytest.mark.parametrize("outcome", [_completed(returncode=1), FileNotFoundError("aide-init")])
def test_configure_rebuild_failure_warns(outcome, caplog):
    config = AIDEConfig()
    with patch.object(config._opkg_helper, "install"), patch.object(
        aide_config.subprocess, "run", side_effect=[outcome]
    ):
        config.configure(argparse.Namespace(dry_run=False))
    assert "aide-init" in caplog.text
    assert "WARNING" in caplog.text


def test_verify_valid(aide):
    assert _verify(aide) is True


def test_verify_not_installed(aide, caplog):
    with patch.object(aide._opkg_helper, "is_installed", return_value=False):
        assert _verify(aide) is False
    assert "aide not installed" in caplog.text


@pytest.mark.parametrize("content", [None, ""])
def test_verify_config_missing_or_empty(aide, content):
    if content is None:
        aide.config_path.unlink()
    else:
        aide.config_path.write_text(content)
    assert _verify(aide) is False


def test_verify_check_script_not_executable(aide):
    aide.check_script_path.chmod(0o644)
    assert _verify(aide) is False


def test_verify_check_script_is_directory(aide):
    aide.check_script_path.unlink()
    aide.check_script_path.mkdir()
    assert _verify(aide) is False


@pytest.mark.parametrize(
    "entry",
    [
        "0 0 * * * root /usr/sbin/aide-check",
        "30 2 * * 0\troot\t/usr/sbin/aide-check  ",
        "  @daily root /usr/sbin/aide-check",
        "@weekly root /usr/sbin/aide-check",
    ],
)
def test_verify_cron_entry_recognized(aide, entry):
    aide.cron_job_path.write_text(f"SHELL=/bin/sh\n{entry}\n")
    assert _verify(aide) is True


@pytest.mark.parametrize(
    "entry",
    [
        "# 0 0 * * * root /usr/sbin/aide-check",
        "#0 0 * * * root /usr/sbin/aide-check",
        "  #0 0 * * * root /usr/sbin/aide-check",
        "@reboot root /usr/sbin/aide-check",
        "0 0 * * * nobody /usr/sbin/aide-check",
        "0 0 * * * root /usr/sbin/aide-check | logger",
        "0 0 * * * root /bin/true /usr/sbin/aide-check",
        "0 0 * * root /usr/sbin/aide-check",
        "",
    ],
)
def test_verify_cron_entry_not_recognized(aide, caplog, entry):
    aide.cron_job_path.write_text(f"SHELL=/bin/sh\n{entry}\n")
    assert _verify(aide) is False
    assert "runs" in caplog.text


def test_verify_cron_job_missing(aide):
    aide.cron_job_path.unlink()
    assert _verify(aide) is False


def test_verify_cron_disabled_in_ni_rt_ini(aide, caplog):
    with patch.object(aide, "_cron_disabled_in_ni_rt_ini", return_value=True):
        assert _verify(aide) is False
    assert "disableCron" in caplog.text


def test_verify_crond_not_running(aide):
    with patch.object(aide, "_crond_is_running", return_value=False):
        assert _verify(aide) is False


def test_verify_aide_init_not_started_at_boot(aide):
    (aide.rc_path / "S99aide-init").rename(aide.rc_path / "K99aide-init")
    assert _verify(aide) is False


def test_verify_aide_init_link_dangling(aide):
    (aide.rc_path.parent / "init.d" / "aide-init").unlink()
    assert _verify(aide) is False


@pytest.mark.parametrize("missing", ["db_path", "db_checksum_path"])
def test_verify_baseline_missing(aide, missing):
    getattr(aide, missing).unlink()
    assert _verify(aide) is False


def test_verify_baseline_checksum_mismatch(aide, caplog):
    aide.db_path.write_bytes(b"tampered")
    assert _verify(aide) is False
    assert "does not match its checksum" in caplog.text


@pytest.mark.parametrize(
    "outcome, disabled",
    [
        (_completed(stdout="false\n"), False),
        (_completed(stdout="False\n"), False),
        (_completed(stdout="true\n"), True),
        (_completed(returncode=1), True),
        (FileNotFoundError("nirtcfg"), True),
    ],
)
def test_cron_disabled_in_ni_rt_ini(outcome, disabled):
    with patch.object(aide_config.subprocess, "run", side_effect=[outcome]):
        assert AIDEConfig()._cron_disabled_in_ni_rt_ini() is disabled


@pytest.mark.parametrize(
    "outcome, running",
    [
        (_completed(returncode=0), True),
        (_completed(returncode=1), False),
        (FileNotFoundError("pidof"), False),
    ],
)
def test_crond_is_running(outcome, running):
    with patch.object(aide_config.subprocess, "run", side_effect=[outcome]):
        assert AIDEConfig()._crond_is_running() is running
