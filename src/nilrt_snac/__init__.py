"""nilrt-snac."""

import logging
import pathlib
from enum import IntEnum

__all__ = ["Errors", "SNACError", "SNAC_DATA_DIR", "logger"]

SNAC_DATA_DIR = pathlib.Path(__file__).resolve().parents[3] / "share" / "nilrt-snac"

logger = logging.getLogger(__package__)
logger.addHandler(logging.NullHandler())


class Errors(IntEnum):
    """The exit codes of nilrt-snac."""

    EX_OK = 0
    EX_ERROR = 1
    EX_USAGE = 2
    EX_BAD_ENVIRONMENT = 128
    EX_CHECK_FAILURE = 129


class SNACError(Exception):
    """An error to report to the user, with the exit code that nilrt-snac exits with."""

    def __init__(self, message, return_code=Errors.EX_ERROR):
        """Create the error.

        Args:
            message: The message to report.
            return_code: The exit code, one of ``Errors``.
        """
        super().__init__(message)
        self.return_code = return_code
