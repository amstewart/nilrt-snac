import argparse
import pathlib
import textwrap

from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import ConfigFile
from nilrt_snac.log import run_with_logging

from nilrt_snac import logger
from nilrt_snac.opkg import OPKG_SNAC_CONF, opkg_helper

__all__ = ["OPKGConfig"]


class OPKGConfig(BaseConfig):
    def __init__(self):
        super().__init__("opkg")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        print("Configuring opkg...")
        snac_config_file = ConfigFile(OPKG_SNAC_CONF)
        snac_config_file.chmod(0o644)
        dry_run: bool = args.dry_run

        if not snac_config_file.contains_exact("option autoremove 1"):
            snac_config_file.add(
                textwrap.dedent(
                    """
                    # NILRT SNAC configuration opkg runparts. Do not hand-edit.
                    option autoremove 1
                    """
                )
            )

        if pathlib.Path("/etc/opkg/NI-dist.conf").exists():
            logger.debug("Removing unsupported package feeds...")
            if not dry_run:
                run_with_logging("rm", "-fv", "/etc/opkg/NI-dist.conf", check=True)

        snac_config_file.save(dry_run)
        self._opkg_helper.update()

    def verify(self, args: argparse.Namespace) -> bool:
        print("Verifying opkg configuration...")
        snac_config_file = ConfigFile(OPKG_SNAC_CONF)
        valid = True
        if not snac_config_file.exists():
            valid = False
            logger.error(f"MISSING: {OPKG_SNAC_CONF} not found")
        elif not snac_config_file.contains_exact("option autoremove 1"):
            valid = False
            logger.error(f"MISSING: 'option autoremove 1' not found in {snac_config_file.path}")
        if pathlib.Path("/etc/opkg/NI-dist.conf").exists():
            valid = False
            logger.error("UNSUPPORTED: /etc/opkg/NI-dist.conf found")
        return valid
