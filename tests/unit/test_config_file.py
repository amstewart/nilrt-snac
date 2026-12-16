"""Test the config file helpers."""

import logging
import pathlib

import pytest

from nilrt_snac._configs._config_file import EqualsDelimitedConfigFile


def _set(tmp_path: pathlib.Path, text: str, key: str, value: str) -> str:
    path = tmp_path / "test.conf"
    path.write_text(text)
    config_file = EqualsDelimitedConfigFile(path)
    config_file.set(key, value)
    assert config_file.get(key) == value
    config_file.save(dry_run=False)
    return path.read_text()


@pytest.mark.parametrize(
    "text, expected",
    [
        ("a = 1\nkey = old\nb = 2\n", "a = 1\nkey = new\nb = 2\n"),
        ("a = 1\n  key\t=old\n", "a = 1\nkey = new\n"),
        ("key = old", "key = new"),
        ("key = old\nkey = older\n", "key = new\nkey = new\n"),
    ],
)
def test_set_replaces_existing_key(tmp_path, text, expected):
    assert _set(tmp_path, text, "key", "new") == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("a = 1\n", "a = 1\nkey = new\n"),
        ("a = 1", "a = 1\nkey = new\n"),
        ("", "key = new\n"),
        ("# key = old\nkeys = old\n", "# key = old\nkeys = old\nkey = new\n"),
    ],
)
def test_set_adds_missing_key(tmp_path, text, expected):
    assert _set(tmp_path, text, "key", "new") == expected


@pytest.mark.parametrize("dry_run", [False, True])
@pytest.mark.parametrize("log_contents", [True, False])
def test_save_logs_contents_only_if_asked(tmp_path, caplog, dry_run, log_contents):
    config_file = EqualsDelimitedConfigFile(tmp_path / "test.conf")
    config_file.set("password", "s3cret")
    with caplog.at_level(logging.DEBUG):
        config_file.save(dry_run=dry_run, log_contents=log_contents)
    assert ("s3cret" in caplog.text) == log_contents
