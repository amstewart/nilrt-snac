"""Helpers that the config modules share."""

import grp
import os
import pathlib
import pwd
import shlex
import stat
from typing import Dict, Optional

from nilrt_snac.log import run_with_logging

__all__ = [
    "check_group_ownership",
    "check_owner",
    "check_permissions",
    "cmd",
    "get_distro",
    "read_os_release",
]

OS_RELEASE_PATH = pathlib.Path("/etc/os-release")


def check_group_ownership(path: str, group: str) -> bool:
    "Checks if the group ownership of a file or directory matches the specified group."
    stat_info = os.stat(path)
    gid = stat_info.st_gid
    group_info = grp.getgrgid(gid)

    return group_info.gr_name == group


def check_owner(path: str, owner: str) -> bool:
    "Checks if the owner of a file or directory matches the specified owner."
    uid = os.stat(path).st_uid
    try:
        return pwd.getpwuid(uid).pw_name == owner
    except KeyError:
        # The UID has no user name, so it can't be the owner.
        return False


def check_permissions(path: str, expected_mode: int) -> bool:
    "Checks if the permissions of a file or directory match the expected mode."
    stat_info = os.stat(path)
    return stat.S_IMODE(stat_info.st_mode) == expected_mode


def cmd(*args: str):
    "Syntactic sugar for running shell commands with proper logging."
    run_with_logging(*args, check=True)


def read_os_release(path: Optional[pathlib.Path] = None) -> Dict[str, str]:
    """Parse an os-release(5) file into a dict.

    Args:
        path: The file to read. Defaults to /etc/os-release.

    Returns:
        The file's fields, with shell quoting removed, or an empty dict if the
        file does not exist.
    """
    if path is None:
        path = OS_RELEASE_PATH
    fields: Dict[str, str] = {}
    if not path.exists():
        return fields
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            try:
                tokens = shlex.split(value)
            except ValueError:
                continue
            # An unquoted value with spaces is invalid; keep all of it rather than the first
            # word, so that a check on it fails instead of seeing a truncated value.
            fields[key.strip()] = " ".join(tokens)
    return fields


def get_distro() -> Optional[str]:
    """Return the ID field of /etc/os-release, or None if it is not set."""
    return read_os_release().get("ID")
