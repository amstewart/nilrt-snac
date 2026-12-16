"""Tests for the opkg helper."""

import logging
from unittest.mock import patch

import pytest

from nilrt_snac import opkg


@pytest.mark.parametrize("dry_run", [True, False])
def test_update_honors_dry_run(caplog, dry_run):
    helper = opkg.opkg_helper
    caplog.set_level(logging.INFO, logger="nilrt_snac")

    with patch.object(helper, "_dry_run", dry_run, create=True), patch.object(
        opkg.subprocess, "run"
    ) as run:
        run.return_value.returncode = 0
        run.return_value.stdout = b""
        helper.update()

    if dry_run:
        run.assert_not_called()
        assert caplog.messages == ["dry-run: Skipping opkg update"]
    else:
        run.assert_called_once_with(["opkg", "update"], stdout=opkg.subprocess.PIPE)
        assert caplog.messages == []
