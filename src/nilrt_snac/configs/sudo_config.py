"""The sudo module: makes sudo ask for the password every time."""

import argparse
import textwrap

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import ConfigFile

__all__ = ["SudoConfig"]


class SudoConfig(BaseConfig):
    """Configures sudo not to cache credentials."""

    def __init__(self):
        """Create the sudo module."""
        super().__init__("sudo")

    def configure(self, args: argparse.Namespace) -> None:
        """Write /etc/sudoers.d/snac, which sets timestamp_timeout to 0."""
        print("Configuring sudo...")
        config_file = ConfigFile("/etc/sudoers.d/snac")
        dry_run: bool = args.dry_run
        if not config_file.exists():
            config_file.add(textwrap.dedent("""
                    # NILRT SNAC configuration sudoers. Do not hand-edit.
                    Defaults timestamp_timeout=0
                    """))
        config_file.save(dry_run)

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that /etc/sudoers.d/snac sets timestamp_timeout to 0."""
        print("Verifying sudo configuration...")
        config_file = ConfigFile("/etc/sudoers.d/snac")
        valid = True
        if not config_file.exists():
            valid = False
            logger.error(f"MISSING: {config_file.path} not found")
        elif not config_file.contains_exact("Defaults timestamp_timeout=0"):
            valid = False
            logger.error("MISSING: immediate timestamp_timeout")
        return valid
