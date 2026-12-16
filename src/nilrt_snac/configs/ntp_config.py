"""The ntp module: makes NTP use the US military pool rather than the NI servers."""

import argparse
import re

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import ConfigFile
from nilrt_snac.log import run_with_logging
from nilrt_snac.opkg import opkg_helper

__all__ = ["NTPConfig"]

NI_NTP_SERVER_RE = re.escape("natinst.pool.ntp.org")


class NTPConfig(BaseConfig):
    """Configures ntpd to use 0.us.pool.ntp.mil rather than the NI servers."""

    def __init__(self):
        """Create the ntp module."""
        super().__init__("ntp")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install ntp, replace the NI servers with 0.us.pool.ntp.mil, and restart ntpd."""
        print("Configuring NTP...")
        config_file = ConfigFile("/etc/ntp.conf")
        dry_run: bool = args.dry_run
        self._opkg_helper.install("ntp")

        logger.debug("Switching ntp servers to US mil.")
        if config_file.contains(NI_NTP_SERVER_RE):
            config_file.update(rf"^.*{NI_NTP_SERVER_RE}.*$", "")

        if not config_file.contains_exact("server 0.us.pool.ntp.mil iburst maxpoll 16"):
            config_file.add("server 0.us.pool.ntp.mil iburst maxpoll 16")

        config_file.save(dry_run)
        if not dry_run:
            logger.debug("Restarting ntp service")
            run_with_logging("/etc/init.d/ntpd", "restart", check=False)

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that ntp is installed and uses 0.us.pool.ntp.mil, not the NI servers."""
        print("Verifying NTP configuration...")
        config_file = ConfigFile("/etc/ntp.conf")
        valid = True
        if not self._opkg_helper.is_installed("ntp"):
            valid = False
            logger.error("MISSING: ntp not installed")
        if not config_file.contains_exact("server 0.us.pool.ntp.mil iburst maxpoll 16"):
            valid = False
            logger.error("MISSING: designated ntp server and settings not found in config file")
        if config_file.contains(NI_NTP_SERVER_RE):
            valid = False
            logger.error("FOUND: NI ntp server in config file")
        return valid
