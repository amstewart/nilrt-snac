"""Tests for the nilrt-snac version lookup."""
import importlib.metadata
from unittest.mock import patch

import pytest

from nilrt_snac import Errors
from nilrt_snac.__main__ import _get_version, main


@pytest.fixture
def installed_version(tmp_path, monkeypatch):
    """Install nilrt-snac metadata with the given version, as `make install` does."""

    def install(version: str):
        dist_info = tmp_path / f"nilrt_snac-{version}.dist-info"
        dist_info.mkdir()
        (dist_info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: nilrt-snac\nVersion: {version}\n"
        )
        monkeypatch.syspath_prepend(str(tmp_path))

    return install


@pytest.fixture
def no_metadata():
    """Make it look like nilrt-snac has no installed metadata."""
    error = importlib.metadata.PackageNotFoundError("nilrt-snac")
    with patch.object(importlib.metadata, "version", side_effect=error) as version:
        yield version


def test_version_from_metadata(installed_version):
    installed_version("3.2.0.post61+g07cdfbb88")

    assert _get_version() == "3.2.0.post61+g07cdfbb88"


def test_version_without_metadata(no_metadata):
    assert _get_version() == "unknown"
    no_metadata.assert_called_once_with("nilrt-snac")


def test_version_option_prints_version(installed_version, capsys):
    installed_version("3.2.0")

    assert main(["nilrt-snac", "--version"]) == Errors.EX_OK
    assert capsys.readouterr().out.splitlines()[0] == "nilrt-snac 3.2.0"


def test_version_option_without_metadata(no_metadata, capsys):
    assert main(["nilrt-snac", "--version"]) == Errors.EX_OK
    assert capsys.readouterr().out.splitlines()[0] == "nilrt-snac unknown"
