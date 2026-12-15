"""Tests for the SNAC firewall's HTTP egress rules."""

import argparse
import subprocess
from unittest.mock import patch

import pytest

from nilrt_snac._configs import _firewall_config


def _configure_offline_commands():
    """Runs configure() with firewalld mocked out; returns the firewall-offline-cmd calls."""
    config = _firewall_config._FirewallConfig()
    calls = []
    with (
        patch.object(config._opkg_helper, "install"),
        patch.object(_firewall_config, "_offlinecmd", side_effect=lambda *a: calls.append(a)),
        patch.object(_firewall_config, "_cmd"),
        patch.object(
            _firewall_config,
            "run_with_logging",
            side_effect=lambda *a, **k: subprocess.CompletedProcess(a, 0),
        ),
        patch.object(_firewall_config, "_firewalld_is_running", return_value=True),
    ):
        config.configure(argparse.Namespace(dry_run=False))
    return calls


@pytest.mark.parametrize("policy", ["public-out", "work-out"])
def test_configure_allows_only_https_web_egress(policy):
    policy_args = [
        arg
        for args in _configure_offline_commands()
        if args[0] == f"--policy={policy}"
        for arg in args[1:]
    ]
    assert "--add-service=https" in policy_args
    assert "--add-service=http" not in policy_args


def _check_http_egress_with(permanent="dns https", runtime="dns https", running=True):
    """Runs _check_http_egress_blocked() with every policy listing the given
    services; an output of None makes that configuration's query fail.
    """
    commands = []

    def getstatusoutput(cmd):
        commands.append(cmd)
        output = permanent if "--permanent" in cmd else runtime
        if output is None:
            return 1, "Error: DBUS_ERROR: Failed to get services"
        return 0, output

    with (
        patch.object(_firewall_config.subprocess, "getstatusoutput", side_effect=getstatusoutput),
        patch.object(_firewall_config, "_firewalld_is_running", return_value=running),
    ):
        result = _firewall_config._check_http_egress_blocked()
    return result, commands


def test_check_http_egress_blocked_passes_on_https_only():
    result, commands = _check_http_egress_with()
    assert result
    assert commands == [
        "firewall-cmd --permanent --policy=public-out --list-services",
        "firewall-cmd --permanent --policy=work-out --list-services",
        "firewall-cmd --policy=public-out --list-services",
        "firewall-cmd --policy=work-out --list-services",
    ]


@pytest.mark.parametrize("view", ["permanent", "runtime"])
def test_check_http_egress_blocked_fails_when_http_allowed(view, caplog):
    result, _ = _check_http_egress_with(**{view: "dns http https"})
    assert not result
    for policy in _firewall_config.HTTPS_ONLY_POLICIES:
        assert any(f"--policy={policy} service http ({view}):" in m for m in caplog.messages)
    other = "runtime" if view == "permanent" else "permanent"
    assert not any(f"({other})" in m for m in caplog.messages)


@pytest.mark.parametrize("view", ["permanent", "runtime"])
def test_check_http_egress_blocked_fails_when_query_fails(view, caplog):
    result, _ = _check_http_egress_with(**{view: None})
    assert not result
    assert any(
        f"could not list --policy=public-out services ({view}): Error: DBUS_ERROR" in m
        for m in caplog.messages
    )


def test_check_http_egress_blocked_only_permanent_when_firewalld_stopped():
    result, commands = _check_http_egress_with(runtime="http", running=False)
    assert result
    assert all("--permanent" in command for command in commands)
