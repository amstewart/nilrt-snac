"""The pwquality module: enforces password quality and a password history."""

import argparse
import textwrap

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import ConfigFile
from nilrt_snac.opkg import opkg_helper

__all__ = ["PWQualityConfig"]


class PWQualityConfig(BaseConfig):
    """Configures PAM to check password quality and remember earlier passwords."""

    def __init__(self):
        """Create the pwquality module."""
        super().__init__("pwquality")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install libpwquality, and make PAM use it and remember 5 passwords."""
        print("Configuring Password quality...")
        opasswd_file = ConfigFile("/etc/security/opasswd")  # contains password history
        config_file = ConfigFile("/etc/pam.d/common-password")
        dry_run: bool = args.dry_run
        self._opkg_helper.install("libpwquality")

        if not opasswd_file.exists():
            opasswd_file.save(dry_run)
        if not config_file.contains("remember=5"):
            config_file.update(r"(password.*pam_unix.so.*)", r"\1 remember=5")
        if not config_file.contains("password.*requisite.*pam_pwquality.so.*retry=3"):
            config_file.update(
                r"(.*here are the per-package modules.*)",
                textwrap.dedent(r"""
                    # check for password complexity
                    password	requisite	pam_pwquality.so retry=3
                    \1"""),
            )

        config_file.save(dry_run)

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that libpwquality is installed, and PAM uses it and remembers 5 passwords."""
        print("Verifying Password quality...")
        config_file = ConfigFile("/etc/pam.d/common-password")
        valid = True
        if not self._opkg_helper.is_installed("libpwquality"):
            valid = False
            logger.error("MISSING: libpwquality not installed")
        if not config_file.contains("remember=5"):
            valid = False
            logger.error("MISSING: 'remember=5' for pam_unix.so configuration")
        if not config_file.contains("password.*requisite.*pam_pwquality.so.*retry=3"):
            valid = False
            logger.error("MISSING: entry to add quality check")
        return valid
