"""The conflicts module: installs the nilrt-snac-conflicts meta-package."""

import argparse
import subprocess

from nilrt_snac import Errors, logger, SNAC_DATA_DIR, SNACError
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.opkg import opkg_helper

__all__ = ["ConflictsConfig"]

PACKAGE = "nilrt-snac-conflicts"
IPK_PATH = SNAC_DATA_DIR / f"{PACKAGE}.ipk"


class ConflictsConfig(BaseConfig):
    """Install the nilrt-snac-conflicts meta-package.

    The package conflicts with packages that SNAC forbids, so that opkg refuses to install them
    again, for example as dependencies of other packages.
    """

    def __init__(self):
        """Create the conflicts module."""
        super().__init__("conflicts")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install the nilrt-snac-conflicts IPK, unless it is already installed."""
        print("Configuring package conflicts...")
        # Check the package name: install() only checks the string it is given, the IPK's path.
        if self._opkg_helper.is_installed(PACKAGE):
            logger.debug(f"{PACKAGE} already installed")
            return
        try:
            self._opkg_helper.install(str(IPK_PATH))
        except subprocess.CalledProcessError as e:
            raise SNACError(
                f"Failed to install {PACKAGE} (opkg exit code {e.returncode}); "
                "see the opkg output above for the cause. "
                "If opkg reports that it conflicts with installed packages, remove those "
                "packages, then run 'nilrt-snac configure' again.",
                Errors.EX_ERROR,
            ) from e

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that the nilrt-snac-conflicts package is installed."""
        print("Verifying package conflicts configuration...")
        if not self._opkg_helper.is_installed(PACKAGE):
            logger.error(f"MISSING: {PACKAGE} not installed")
            return False
        return True
