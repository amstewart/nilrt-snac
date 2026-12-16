"""Checks that the system is one that nilrt-snac can run on."""

import os
import pathlib
import re
from typing import Optional, Tuple

from nilrt_snac import Errors, logger, SNACError
from nilrt_snac.common import read_os_release

__all__ = ["check_euid_root", "verify_prereqs"]

# SNAC changes the system based on assumptions about the state of a specific
# OS release, so only run on these versions unless the user passes --force.
SUPPORTED_OS_ID = "nilrt"
SUPPORTED_OS_NAME = "NI Linux RT"
MIN_OS_VERSION = (12, 0)  # inclusive
MAX_OS_VERSION = (13, 0)  # exclusive


def format_version(version: Tuple[int, ...]) -> str:
    return ".".join(str(v) for v in version)


def parse_version(version: str) -> Optional[Tuple[int, ...]]:
    # int() also accepts signs, underscores, whitespace and non-ASCII digits,
    # so match the expected format first, to fail closed on anything else.
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)*", version):
        return None
    parts = tuple(int(part) for part in version.split("."))
    # Pad so that, e.g., "12" compares equal to (12, 0).
    return parts + (0,) * (len(MIN_OS_VERSION) - len(parts))


def check_euid_root():
    """Raise a SNACError unless the effective UID is root (UID 0)."""
    logger.debug("Checking EUID")
    if os.geteuid() != 0:
        raise SNACError("This script must be run as root.", Errors.EX_BAD_ENVIRONMENT)


# Check that the script isn't executing within a safemode context
def check_runmode():
    safe_mode = pathlib.Path("/etc/natinst/safemode")
    if safe_mode.exists():
        raise SNACError("This script cannot be run in safe mode.", Errors.EX_BAD_ENVIRONMENT)


# Check that the script is running on a supported version of NI LinuxRT
def check_os_supported(force: bool = False):
    os_release = read_os_release()
    os_id = os_release.get("ID", "")
    version_id = os_release.get("VERSION_ID", "")
    version = parse_version(version_id)

    if (
        os_id == SUPPORTED_OS_ID
        and version is not None
        and MIN_OS_VERSION <= version < MAX_OS_VERSION
    ):
        return

    os_name = os_release.get("PRETTY_NAME") or f"{os_id or 'unknown'} {version_id}".strip()
    message = (
        f"Unsupported distribution: {os_name}. "
        f"This version of nilrt-snac supports {SUPPORTED_OS_NAME} "
        f">= {format_version(MIN_OS_VERSION)} and < {format_version(MAX_OS_VERSION)}."
    )
    if force:
        logger.warning(f"{message} Continuing anyway because --force was given.")
        return
    raise SNACError(
        f"{message} Running on an unsupported OS is unsafe; use --force to override.",
        Errors.EX_BAD_ENVIRONMENT,
    )


def verify_prereqs(dry_run: bool = False, force: bool = False):
    """Check that nilrt-snac can run on this system.

    Args:
        dry_run: Skip the checks for root and runmode, which only changing the system needs.
        force: Only warn, rather than fail, if the OS is not a supported NILRT version.

    Raises:
        SNACError: If a check fails.
    """
    if not dry_run:
        check_euid_root()
        check_runmode()
    check_os_supported(force)
