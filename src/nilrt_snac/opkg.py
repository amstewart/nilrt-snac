"""Class to help with managing opkg install/uninstall."""

import subprocess
from typing import List

from nilrt_snac import logger
from nilrt_snac.common import get_distro
from nilrt_snac.log import run_with_logging

__all__ = ["OPKG_SNAC_CONF", "OpkgHelper", "opkg_helper"]

OPKG_SNAC_CONF = "/etc/opkg/snac.conf"


class OpkgHelper:
    """Installs and removes packages with opkg, and keeps track of which are installed.

    Call ``set_dry_run()`` before ``install()`` or ``remove()``.
    """

    def __init__(self) -> None:
        """Read the list of installed packages, on NILRT only."""
        self._installed_packages: List[str] = []
        # This runs before the prereqs are checked
        if get_distro() != "nilrt":
            logger.warning("Not running on nilrt, can't get list of installed packages.")
            return

        packages = self._run(["list-installed"])

        for line in packages.split("\n"):
            pkg = line.split(" - ")
            if len(pkg) > 1:
                self._installed_packages.append(pkg[0])

    def _run(self, command: List[str]) -> str:
        """Run opkg and return its output.

        Args:
            command: The opkg arguments.

        Returns:
            The standard output of opkg.

        Raises:
            RuntimeError: If opkg fails.
        """
        result = subprocess.run(["opkg"] + command, stdout=subprocess.PIPE)

        if result.returncode != 0:
            raise RuntimeError(
                f"Command 'opkg {' '.join(command)}' failed with return code {result.returncode}"
            )

        return result.stdout.decode()

    def set_dry_run(self, dry_run: bool) -> None:
        """Set whether ``install()`` and ``remove()`` only log the packages, without running opkg.

        Args:
            dry_run: True to leave the system unchanged.
        """
        self._dry_run = dry_run

    def install(self, package: str, force_reinstall: bool = False) -> None:
        """Install a package, unless it is already installed.

        Args:
            package: The name of the package.
            force_reinstall: Pass --force-reinstall to opkg.
        """
        if not self.is_installed(package):
            logger.info(f"Installing IPK: {package}")
            cmd = ["opkg", "install"]
            if force_reinstall:
                cmd.append("--force-reinstall")
            cmd.append(package)
            if not self._dry_run:
                run_with_logging(*cmd, check=True)
            self._installed_packages.append(package)
        else:
            logger.debug(f"{package} already installed")

    def remove(
        self,
        package: str,
        autoremove: bool = False,
        ignore_installed=False,
        force_essential: bool = False,
        force_depends: bool = False,
    ) -> None:
        """Remove (de-install) a package from the system.

        Args:
            package: The name of the package.
            autoremove: Also remove the packages that were installed only as its dependencies.
            ignore_installed: Run opkg even if the package isn't listed as installed, ignore
                whether opkg fails, and leave the list of installed packages unchanged.
            force_essential: Remove the package even if it is essential.
            force_depends: Remove the package even if other packages depend on it.
        """
        logger.info(f"Removing IPK: {package}")

        # Bail out if the package is not installed.
        if not ignore_installed and not self.is_installed(package):
            logger.debug(f"{package} already uninstalled")
            return

        cmd = ["opkg", "remove"]

        if autoremove:
            cmd.append("--autoremove")
        if force_essential:
            cmd.append("--force-removal-of-essential-packages")
        if force_depends:
            cmd.append("--force-depends")

        cmd.append(package)
        if not self._dry_run:
            run_with_logging(*cmd, check=(not ignore_installed))
        if not ignore_installed:
            self._installed_packages.remove(package)

    def is_installed(self, package: str) -> bool:
        """Return whether a package is installed.

        Args:
            package: The name of the package.

        Returns:
            True if the package is in the list of installed packages.
        """
        return package in self._installed_packages

    def update(self) -> None:
        """Refresh the package lists from the feeds, unless this is a dry run."""
        if self._dry_run:
            logger.info("dry-run: Skipping opkg update")
            return
        self._run(["update"])


opkg_helper = OpkgHelper()
