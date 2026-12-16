"""The graphical module: removes the graphical UI."""

from argparse import Namespace

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.log import run_with_logging
from nilrt_snac.opkg import opkg_helper as opkg

__all__ = ["GraphicalConfig"]


class GraphicalConfig(BaseConfig):
    """Deconfigure X11, the embedded UI and other components only the graphical UI uses."""

    def __init__(self):
        """Create the graphical module."""
        super().__init__("graphical")

    def configure(self, args: Namespace) -> None:
        """Disable the embedded UI, and remove the X11 and NI graphical packages."""
        print("Deconfiguring the graphical UI...")
        if not args.dry_run:
            logger.debug("Disabling the embedded UI...")
            run_with_logging(
                "nirtcfg",
                "--set",
                "section=systemsettings,token=ui.enabled,value=False",
                check=True,
            )

        opkg.remove("packagegroup-ni-graphical", autoremove=True)
        opkg.remove("packagegroup-core-x11", autoremove=True)

    def verify(self, args: Namespace) -> bool:
        """Check that no graphical package is installed."""
        print("Verifying Graphical configuration...")
        valid = True
        for check_package in [
            "packagegroup-ni-graphical",
            "packagegroup-core-x11",
            "packagegroup-ni-xfce",
            "sysconfig-settings-ui",
        ]:
            if opkg.is_installed(check_package):
                valid = False
                logger.error(f"Found forbidden package installed: {check_package}")

        return valid
