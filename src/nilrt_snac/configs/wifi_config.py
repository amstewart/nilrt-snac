"""The wifi module: disables WiFi."""

import argparse
import textwrap

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import ConfigFile
from nilrt_snac.log import run_with_logging

__all__ = ["WIFIConfig"]


class WIFIConfig(BaseConfig):
    """Keeps the WiFi kernel modules from loading."""

    def __init__(self):
        """Create the wifi module."""
        super().__init__("wifi")

    def configure(self, args: argparse.Namespace) -> None:
        """Keep cfg80211 and mac80211 from loading, and unload them."""
        print("Disabling WiFi support...")
        config_file = ConfigFile("/etc/modprobe.d/snac_blacklist.conf")
        dry_run: bool = args.dry_run
        if not config_file.contains_exact("install cfg80211 /bin/true"):
            config_file.add(textwrap.dedent("""
                    # Do not allow WiFi connections
                    # We cannot use the blacklist keyword because they will still be loaded
                    # when another module depends on them. This will prevent the modules from
                    # being loaded along with any modules that depends on them.
                    install cfg80211 /bin/true
                    install mac80211 /bin/true
                    """))

        config_file.save(dry_run)
        if not dry_run:
            logger.debug("Removing any WiFi modules in memory")
            result = run_with_logging(
                "rmmod", "cfg80211", "mac80211", check=False, stream_output=False
            )
            expected_errors = {
                "rmmod: ERROR: Module cfg80211 is not currently loaded",
                "rmmod: ERROR: Module mac80211 is not currently loaded",
            }
            unexpected_output = "".join(
                line
                for line in result.stdout.splitlines(keepends=True)
                if line.strip() not in expected_errors
            )
            if unexpected_output:
                print(unexpected_output, end="")

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that the modprobe config keeps cfg80211 from loading."""
        print("Verifying WiFi support disabled...")
        config_file = ConfigFile("/etc/modprobe.d/snac_blacklist.conf")
        valid = True
        if not config_file.exists():
            valid = False
            logger.error(f"MISSING: {config_file.path} not found")
        if not config_file.contains_exact("install cfg80211 /bin/true"):
            valid = False
            logger.error(
                "MISSING: The line 'install cfg80211 /bin/true' was not found in "
                f"{config_file.path}. This command is required to prevent WiFi kernel modules from loading. "
                "Please ensure the file contains the necessary 'install' directives to fully disable WiFi support."
            )
        return valid
