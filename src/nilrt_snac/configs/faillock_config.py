"""The faillock module: installs the PAM plugin that locks accounts after failed logins."""

import argparse

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.opkg import opkg_helper

__all__ = ["FaillockConfig"]


class FaillockConfig(BaseConfig):
    """Installs the PAM faillock plugin."""

    def __init__(self):
        """Create the faillock module."""
        super().__init__("faillock")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install pam-plugin-faillock."""
        print("Configuring PAM faillock...")
        self._opkg_helper.install("pam-plugin-faillock")

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that pam-plugin-faillock is installed."""
        print("Verifying PAM faillock...")
        valid = True
        if not self._opkg_helper.is_installed("pam-plugin-faillock"):
            valid = False
            logger.error("MISSING: pam-plugin-faillock not installed")
        return valid
