"""Test the nilrt-snac-conflicts configuration and verification."""

import argparse
import pathlib
import subprocess
from unittest.mock import patch

import pytest

from nilrt_snac import Errors, SNACError
from nilrt_snac import opkg
from nilrt_snac.__main__ import _get_enabled_modules
from nilrt_snac._configs import CONFIGS
from nilrt_snac._configs._conflicts_config import IPK_PATH, _ConflictsConfig

CONTROL_PATH = pathlib.Path(__file__).resolve().parents[2] / "src" / "nilrt-snac-conflicts" / "control"
# The packages that SNAC forbids.
CONFLICTS = ("ni-auth (<< 27.1.0)", "niacctbase-sudo")


@pytest.fixture
def helper():
    """An OpkgHelper with no installed packages, whatever the host has installed."""
    with patch.object(opkg, "get_distro", return_value="debian"):
        helper = opkg.OpkgHelper()
    helper.set_dry_run(False)
    return helper


@pytest.fixture
def conflicts(helper):
    config = _ConflictsConfig()
    config._opkg_helper = helper
    return config


@pytest.fixture
def run_with_logging():
    with patch.object(opkg, "run_with_logging") as run:
        yield run


def _configure(config: _ConflictsConfig, dry_run: bool = False) -> None:
    config._opkg_helper.set_dry_run(dry_run)
    config.configure(argparse.Namespace(dry_run=dry_run))


def test_configure_installs_ipk_when_missing(conflicts, run_with_logging):
    _configure(conflicts)
    run_with_logging.assert_called_once_with("opkg", "install", str(IPK_PATH), check=True)


def test_configure_skips_when_installed(conflicts, run_with_logging):
    conflicts._opkg_helper._installed_packages.append("nilrt-snac-conflicts")
    _configure(conflicts)
    run_with_logging.assert_not_called()


def test_configure_dry_run_does_not_install(conflicts, run_with_logging):
    _configure(conflicts, dry_run=True)
    run_with_logging.assert_not_called()


def test_configure_opkg_refusal_raises_snacerror(conflicts, run_with_logging):
    run_with_logging.side_effect = subprocess.CalledProcessError(255, ["opkg", "install"])
    with pytest.raises(SNACError) as excinfo:
        _configure(conflicts)
    assert excinfo.value.return_code == Errors.EX_ERROR
    assert "exit code 255" in str(excinfo.value)
    assert "see the opkg output above" in str(excinfo.value)
    assert "If opkg reports that it conflicts" in str(excinfo.value)


def test_control_file_lists_conflicts():
    fields = dict(
        line.split(":", 1) for line in CONTROL_PATH.read_text().splitlines() if ":" in line
    )
    assert tuple(c.strip() for c in fields["Conflicts"].split(",")) == CONFLICTS


def test_verify_installed(conflicts):
    conflicts._opkg_helper._installed_packages.append("nilrt-snac-conflicts")
    assert conflicts.verify(argparse.Namespace()) is True


def test_verify_missing(conflicts, caplog):
    assert conflicts.verify(argparse.Namespace()) is False
    assert "MISSING: nilrt-snac-conflicts not installed" in caplog.text


def test_runs_right_after_opkg():
    names = [c.name for c in CONFIGS]
    assert names.index("conflicts") == names.index("opkg") + 1


def test_module_name_accepted_in_snac_conf(tmp_path):
    snac_conf = tmp_path / "snac.conf"
    snac_conf.write_text("[modules]\nconflicts = disabled\n")
    assert _get_enabled_modules(snac_conf) == {"conflicts": False}
