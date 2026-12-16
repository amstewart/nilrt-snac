"""The aide module: installs AIDE, and rebuilds its baseline after the other modules."""

import argparse
import hashlib
import os
import pathlib
import re
import subprocess

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.opkg import opkg_helper

__all__ = ["AIDEConfig"]

# An uncommented cron entry that runs aide-check as root, on a time schedule or an "@"
# schedule other than @reboot. The fields of a time schedule aren't validated.
AIDE_CHECK_ENTRY_RE = re.compile(
    r"^[ \t]*(?!#)(?:@(?:yearly|annually|monthly|weekly|daily|midnight|hourly)|(?:\S+[ \t]+){4}\S+)"
    r"[ \t]+root[ \t]+/usr/sbin/aide-check[ \t]*$",
    re.MULTILINE,
)


class AIDEConfig(BaseConfig):
    """AIDE (Advanced Intrusion Detection Environment) configuration handler."""

    def __init__(self):
        """Create the aide module."""
        super().__init__("aide")
        self._opkg_helper = opkg_helper
        self.package_name = "aide"
        self.config_path = pathlib.Path("/etc/aide.conf")
        self.check_script_path = pathlib.Path("/usr/sbin/aide-check")
        self.cron_job_path = pathlib.Path("/etc/cron.d/aide-check")
        # NILRT boots into runlevel 5.
        self.rc_path = pathlib.Path("/etc/rc5.d")
        self.db_path = pathlib.Path("/var/lib/aide/aide.db.gz")
        self.db_checksum_path = pathlib.Path("/var/lib/aide/aide.db.gz.sha256")
        self.init_script_path = pathlib.Path("/etc/init.d/aide-init")

    def configure(self, args: argparse.Namespace) -> None:
        """Install AIDE, and rebuild its baseline so that it includes the other changes."""
        print("Configuring AIDE...")
        self._opkg_helper.install(self.package_name)
        if not args.dry_run:
            self._rebuild_baseline()

    def _rebuild_baseline(self) -> None:
        """Rebuild the AIDE baseline, so it includes the changes other modules made."""
        logger.info("Requesting an AIDE baseline rebuild")
        # Not run_with_logging(): aide-init rebuilds in a background process that
        # inherits stdout, so reading the output would wait for the whole scan.
        # aide-init logs to syslog instead.
        try:
            result = subprocess.run(
                [str(self.init_script_path), "reinit"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as e:
            logger.warning(f"Cannot run {self.init_script_path}: {e}")
            return
        if result.returncode != 0:
            logger.warning(
                f"{self.init_script_path} reinit failed (exit {result.returncode}); "
                "the AIDE baseline was not rebuilt"
            )

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that AIDE is installed, scheduled to run, and has a valid baseline."""
        print("Verifying AIDE configuration...")
        if not self._opkg_helper.is_installed(self.package_name):
            logger.error(f"MISSING: {self.package_name} not installed")
            return False

        valid = True
        if not self._is_non_empty_file(self.config_path):
            logger.error(f"MISSING: AIDE configuration {self.config_path} is missing or empty")
            valid = False
        if not (self.check_script_path.is_file() and os.access(self.check_script_path, os.X_OK)):
            logger.error(f"MISSING: executable {self.check_script_path}")
            valid = False
        if not self._aide_check_is_scheduled():
            logger.error(
                f"MISSING: no entry in {self.cron_job_path} runs {self.check_script_path} as root"
            )
            valid = False
        if self._cron_disabled_in_ni_rt_ini():
            logger.error("ERROR: crond is disabled by the RTLog disableCron token in ni-rt.ini")
            valid = False
        if not self._crond_is_running():
            logger.error("MISSING: running crond")
            valid = False
        if not self._aide_init_starts_at_boot():
            logger.error(
                f"MISSING: aide-init is not started at boot (no S*aide-init link in {self.rc_path})"
            )
            valid = False
        if not self._baseline_is_valid():
            valid = False
        return valid

    @staticmethod
    def _is_non_empty_file(path: pathlib.Path) -> bool:
        try:
            return path.is_file() and path.stat().st_size > 0
        except OSError:
            return False

    def _aide_check_is_scheduled(self) -> bool:
        """Whether the package's cron job still runs aide-check.

        This catches a job that was removed, commented out or changed to another command.
        It doesn't emulate cron, so it doesn't check that the schedule is valid.
        """
        try:
            text = self.cron_job_path.read_text(errors="replace")
        except OSError:
            return False
        return AIDE_CHECK_ENTRY_RE.search(text) is not None

    def _aide_init_starts_at_boot(self) -> bool:
        try:
            return any(
                re.fullmatch(r"S\d+aide-init", path.name) and os.access(path, os.X_OK)
                for path in self.rc_path.iterdir()
            )
        except OSError:
            return False

    def _cron_disabled_in_ni_rt_ini(self) -> bool:
        # Mirror /etc/init.d/crond, which starts crond only if this reads "false".
        try:
            result = subprocess.run(
                ["nirtcfg", "--get", "section=RTLog,token=disableCron,value=false"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
        except OSError:
            return True
        return result.stdout.strip().lower() != "false"

    def _crond_is_running(self) -> bool:
        try:
            result = subprocess.run(
                ["pidof", "/usr/sbin/crond"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            return False
        return result.returncode == 0

    def _baseline_is_valid(self) -> bool:
        reinit_hint = "run '/etc/init.d/aide-init reinit'"
        if not self.db_path.is_file():
            logger.error(
                f"MISSING: AIDE baseline {self.db_path}. It is built in the background at first "
                f"boot; wait for it to finish, or {reinit_hint}."
            )
            return False
        if not self.db_checksum_path.is_file():
            logger.error(
                f"MISSING: AIDE baseline checksum {self.db_checksum_path}; aide-check will not "
                f"run without it. To rebuild the baseline, {reinit_hint}."
            )
            return False

        try:
            expected = self.db_checksum_path.read_text().strip()
            sha256 = hashlib.sha256()
            with self.db_path.open("rb") as db:
                for chunk in iter(lambda: db.read(1024 * 1024), b""):
                    sha256.update(chunk)
        except (OSError, UnicodeDecodeError) as e:
            logger.error(f"ERROR: cannot read the AIDE baseline or its checksum: {e}")
            return False
        if sha256.hexdigest() != expected:
            logger.error(
                f"ERROR: AIDE baseline {self.db_path} does not match its checksum; aide-check "
                f"will not run. This may indicate tampering. Investigate, then {reinit_hint}."
            )
            return False
        return True
