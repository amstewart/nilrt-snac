"""The cryptsetup module: installs cryptsetup, for disk encryption."""

import argparse

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.opkg import opkg_helper

__all__ = ["CryptSetupConfig"]


class CryptSetupConfig(BaseConfig):
    """Installs cryptsetup."""

    def __init__(self):
        """Create the cryptsetup module."""
        super().__init__("cryptsetup")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install cryptsetup."""
        print("Configuring cryptsetup...")

        self._opkg_helper.install("cryptsetup")

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that cryptsetup is installed."""
        print("Verifying cryptsetup configuration...")
        valid = True
        if not self._opkg_helper.is_installed("cryptsetup"):
            valid = False
            logger.error(f"MISSING: cryptsetup not installed")
        return valid
