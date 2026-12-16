"""Test reading the module switches in /etc/snac/snac.conf."""

import pathlib
import re

import pytest

from nilrt_snac import Errors, SNACError
from nilrt_snac.__main__ import _get_enabled_modules
from nilrt_snac._configs import CONFIGS

SNAC_CONF_EXAMPLE = pathlib.Path(__file__).resolve().parents[2] / "src" / "snac.conf"


def test_example_uncommented_disables_every_module(tmp_path):
    """Uncommenting every line of the example, as its header says to, disables every module."""
    lines = SNAC_CONF_EXAMPLE.read_text().splitlines()
    uncommented = [line[2:] if re.match(r"# \w+ = disabled\b", line) else line for line in lines]
    snac_conf = tmp_path / "snac.conf"
    snac_conf.write_text("\n".join(uncommented) + "\n")
    assert _get_enabled_modules(snac_conf) == {c.name: False for c in CONFIGS}


@pytest.mark.parametrize(
    "line, enabled",
    [
        ("ssh = disabled", False),
        ("ssh = disabled   # SSH server settings", False),
        ("ssh = enabled\t# SSH server settings", True),
    ],
)
def test_inline_comment_ignored(tmp_path, line, enabled):
    snac_conf = tmp_path / "snac.conf"
    snac_conf.write_text(f"[modules]\n{line}\n")
    assert _get_enabled_modules(snac_conf) == {"ssh": enabled}


def test_invalid_value_rejected(tmp_path):
    snac_conf = tmp_path / "snac.conf"
    snac_conf.write_text("[modules]\nssh = off  # SSH server settings\n")
    with pytest.raises(SNACError) as excinfo:
        _get_enabled_modules(snac_conf)
    assert excinfo.value.return_code == Errors.EX_USAGE
    assert "'off'" in str(excinfo.value)
