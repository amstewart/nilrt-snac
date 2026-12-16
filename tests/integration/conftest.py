"""Fixtures that the integration tests share."""

import subprocess as sp
from pathlib import Path

import pytest


class NilrtSnacCli:
    """Runs the nilrt-snac command that was installed with the tests."""

    def __init__(self):
        """Find the nilrt-snac command, in the sbin directory of the install prefix."""
        self.bin_path = Path(__file__).resolve().parents[4] / "sbin" / "nilrt-snac"
        print(f"bin_path={self.bin_path}")

    def run(self, argv: list | str, **kwargs):
        """Run nilrt-snac, and print its arguments, exit code and output.

        Args:
            argv: The arguments, as a list, or as a string to append to the command.
            **kwargs: Passed to subprocess.run(), except that stdout and stderr are captured.

        Returns:
            The completed process.
        """
        if isinstance(argv, list):
            argv.insert(0, str(self.bin_path))
        else:
            argv = f"{self.bin_path} {argv}"

        kwargs["encoding"] = kwargs.get("encoding", "utf-8")
        kwargs["stdout"] = sp.PIPE
        kwargs["stderr"] = sp.PIPE

        proc = sp.run(argv, **kwargs)

        print(f"<args>{proc.args}</args>")
        print(f"<returncode>{proc.returncode}</returncode>")
        print(f"<stdout>{proc.stdout}</stdout>")
        print(f"<stderr>{proc.stderr}</stderr>")

        return proc


@pytest.fixture(scope="module")
def nilrt_snac_cli():
    """Provide a NilrtSnacCli to run the installed nilrt-snac command."""
    yield NilrtSnacCli()
