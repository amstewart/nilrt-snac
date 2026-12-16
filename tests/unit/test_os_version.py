"""Tests for the supported OS and OS version check."""

from unittest.mock import patch

import pytest

from nilrt_snac import common, Errors, pre_reqs, SNACError
from nilrt_snac.__main__ import parse_args
from nilrt_snac.pre_reqs import check_os_supported, verify_prereqs


def _nilrt_os_release(version_id: str) -> str:
    return (
        'NAME="NI Linux Real-Time"\n'
        f'VERSION="{version_id} (scarthgap)"\n'
        "ID=nilrt\n"
        f"VERSION_ID={version_id}\n"
        f'PRETTY_NAME="NI Linux Real-Time {version_id} (scarthgap)"\n'
    )


DEBIAN_OS_RELEASE = (
    'PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"\n' 'VERSION_ID="12"\n' "ID=debian\n"
)


@pytest.fixture
def os_release(tmp_path):
    """Point the OS check at a temporary os-release file with the given content."""
    path = tmp_path / "os-release"

    def write(content: str):
        path.write_text(content)

    with patch.object(common, "OS_RELEASE_PATH", path):
        yield write


def test_read_os_release_strips_quotes(os_release):
    os_release(_nilrt_os_release("12.0") + "# comment\n\nVARIANT_ID='runmode'\n")
    fields = common.read_os_release()
    assert fields["ID"] == "nilrt"
    assert fields["VERSION_ID"] == "12.0"
    assert fields["PRETTY_NAME"] == "NI Linux Real-Time 12.0 (scarthgap)"
    assert fields["VARIANT_ID"] == "runmode"
    assert common.get_distro() == "nilrt"


def test_read_os_release_keeps_unquoted_words(os_release):
    os_release('VERSION_ID=12.0 rc1\nEMPTY=\nQUOTED_EMPTY=""\n')
    fields = common.read_os_release()
    assert fields["VERSION_ID"] == "12.0 rc1"
    assert fields["EMPTY"] == ""
    assert fields["QUOTED_EMPTY"] == ""


def test_read_os_release_missing_file(tmp_path):
    with patch.object(common, "OS_RELEASE_PATH", tmp_path / "missing"):
        assert common.read_os_release() == {}
        assert common.get_distro() is None


@pytest.mark.parametrize("version_id", ["12", "12.0", "12.1", "12.10", "12.0.1"])
def test_supported_version_passes(os_release, version_id):
    os_release(_nilrt_os_release(version_id))
    check_os_supported()


@pytest.mark.parametrize(
    "version_id",
    [
        "11.7",
        "11",
        "13",
        "13.0",
        "13.1",
        "12.0rc1",
        "",
        # Malformed versions, including ones that int() would accept.
        "12.1_0",
        "12.1.-1",
        "12.0 rc1",
        "12.+1",
        "+12.0",
        "12.\u0661",
        "12..0",
        "12.0.",
    ],
)
def test_unsupported_version_fails(os_release, version_id):
    os_release(_nilrt_os_release(version_id))
    with pytest.raises(SNACError, match="Unsupported distribution") as e:
        check_os_supported()
    assert e.value.return_code == Errors.EX_BAD_ENVIRONMENT


@pytest.mark.parametrize(
    "content", [DEBIAN_OS_RELEASE, "ID=nilrt\n", ""], ids=["debian", "no-version", "empty"]
)
def test_unsupported_os_fails(os_release, content):
    os_release(content)
    with pytest.raises(SNACError, match="Unsupported distribution") as e:
        check_os_supported()
    assert e.value.return_code == Errors.EX_BAD_ENVIRONMENT


def test_force_overrides_check(os_release, caplog):
    os_release(DEBIAN_OS_RELEASE)
    check_os_supported(force=True)
    assert "Unsupported distribution" in caplog.text
    assert "--force" in caplog.text


@pytest.fixture
def mock_env_checks():
    """Stub out the root and safemode checks so they pass on any host."""
    with (
        patch.object(pre_reqs, "check_euid_root") as euid,
        patch.object(pre_reqs, "check_runmode") as runmode,
    ):
        yield euid, runmode


@pytest.mark.parametrize("dry_run", [True, False])
def test_verify_prereqs_checks_os(os_release, mock_env_checks, dry_run):
    os_release(_nilrt_os_release("11.7"))
    with pytest.raises(SNACError, match="Unsupported distribution"):
        verify_prereqs(dry_run=dry_run)


@pytest.mark.parametrize("dry_run", [True, False])
def test_verify_prereqs_force_skips_os_check_only(os_release, mock_env_checks, dry_run):
    os_release(_nilrt_os_release("11.7"))
    verify_prereqs(dry_run=dry_run, force=True)
    for check in mock_env_checks:
        assert check.call_count == (0 if dry_run else 1)


@pytest.mark.parametrize("cmd", ["configure", "verify"])
def test_force_argument(cmd):
    assert parse_args([cmd]).force is False
    assert parse_args([cmd, "--force"]).force is True
