"""The sysapi module: installs ni-sysapi-sshcli."""

import argparse

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.opkg import opkg_helper

__all__ = ["SysAPIConfig"]


class SysAPIConfig(BaseConfig):
    """Installs ni-sysapi-sshcli."""

    def __init__(self):
        """Create the sysapi module."""
        super().__init__("sysapi")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install ni-sysapi-sshcli."""
        print("Configuring SysAPI...")
        self._opkg_helper.install("ni-sysapi-sshcli")

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that ni-sysapi-sshcli is installed."""
        print("Verifying SysAPI configuration...")
        valid = True
        if not self._opkg_helper.is_installed("ni-sysapi-sshcli"):
            valid = False
            logger.error("MISSING: ni-sysapi-sshcli not installed")
        return valid
