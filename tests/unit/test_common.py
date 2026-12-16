"""Test the file ownership checks."""

import grp
import os
import pwd
from unittest.mock import patch

from nilrt_snac._common import _check_owner


def _passwd(name: str, uid: int) -> pwd.struct_passwd:
    return pwd.struct_passwd((name, "x", uid, uid, "", "/", "/bin/sh"))


def test_check_owner_matches_user_name(tmp_path):
    path = tmp_path / "file"
    path.write_text("")
    uid = os.stat(path).st_uid
    # A group with the same number and another name must not affect the result.
    with patch("pwd.getpwuid", return_value=_passwd("alice", uid)), \
            patch("grp.getgrgid", return_value=grp.struct_group(("bob", "x", uid, []))):
        assert _check_owner(str(path), "alice") is True
        assert _check_owner(str(path), "bob") is False


def test_check_owner_unknown_uid(tmp_path):
    path = tmp_path / "file"
    path.write_text("")
    with patch("pwd.getpwuid", side_effect=KeyError("getpwuid(): uid not found")), \
            patch("grp.getgrgid", side_effect=KeyError("getgrgid(): gid not found")):
        assert _check_owner(str(path), "root") is False
