import argparse
import subprocess

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.log import run_with_logging
from nilrt_snac.opkg import opkg_helper as opkg

__all__ = ["ConsoleConfig"]


class ConsoleConfig(BaseConfig):
    def __init__(self):
        super().__init__("console")

    def configure(self, args: argparse.Namespace) -> None:
        print("Deconfiguring console access...")

        if not args.dry_run:
            logger.debug("Disabling console access...")
            run_with_logging(
                "nirtcfg",
                "--set",
                "section=systemsettings,token=consoleout.enabled,value=False",
                check=True,
            )

        opkg.remove("sysconfig-settings-console", force_depends=True)

    def verify(self, args: argparse.Namespace) -> bool:
        print("Verifying console access configuration...")
        valid = True
        result = subprocess.run(
            ["nirtcfg", "--get", "section=systemsettings,token=consoleout.enabled"],
            check=True,
            stdout=subprocess.PIPE,
        )
        if result.stdout.decode().strip() != "False":
            valid = False
            logger.error("FOUND: console access not diabled")
        if opkg.is_installed("sysconfig-settings-console"):
            valid = False
            logger.error("FOUND: sysconfig-settings-console still installed.")
        return valid
