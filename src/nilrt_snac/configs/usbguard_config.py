"""The usbguard module: verifies USBGuard, if the user installed it."""

import argparse
import pathlib

from nilrt_snac import logger
from nilrt_snac.common import check_group_ownership, check_owner, check_permissions
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import EqualsDelimitedConfigFile
from nilrt_snac.opkg import opkg_helper

__all__ = ["USBGuardConfig"]


class USBGuardConfig(BaseConfig):
    """USBGuard configuration handler."""

    def __init__(self):
        """Create the usbguard module."""
        super().__init__("usbguard")
        self.config_file_path = "/etc/usbguard/usbguard-daemon.conf"
        self.package_name = "usbguard"
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Print a notice if USBGuard isn't installed, since the user must install it."""
        if not self._opkg_helper.is_installed(self.package_name):
            print("USBGuard configuration: Manual installation required")

    def verify(self, args: argparse.Namespace) -> bool:
        """Verify USBGuard configuration if the package is installed."""
        if self._opkg_helper.is_installed(self.package_name):
            print("Verifying usbguard configuration...")
            conf_file = EqualsDelimitedConfigFile(self.config_file_path)
            if not conf_file.exists():
                logger.error(f"USBGuard config file missing: {self.config_file_path}")
                return False
            # We make sure we get the RuleFile that does not have a comment
            rule_file_path = conf_file.get("RuleFile")
            if rule_file_path == "":
                logger.error(f"USBGuard RuleFile not specified in {self.config_file_path}")
                return False
            rules_file = pathlib.Path(rule_file_path)
            if not rules_file.exists():
                logger.error(f"USBGuard rules file missing: {rules_file}")
                return False
            if rules_file.stat().st_size == 0:
                logger.error(f"USBGuard rules file is empty: {rules_file}")
                return False
            # Check group ownership and permissions of rules.conf
            if not check_group_ownership(str(rules_file), "root"):
                logger.error(f"ERROR: {rules_file} is not owned by the 'root' group.")
                return False
            if not check_permissions(str(rules_file), 0o600):
                logger.error(f"ERROR: {rules_file} does not have 600 permissions.")
                return False
            if not check_owner(str(rules_file), "root"):
                logger.error(f"ERROR: {rules_file} is not owned by 'root'.")
                return False

            return True
        else:
            print("USBGuard is not installed; skipping verification.")
            return True
