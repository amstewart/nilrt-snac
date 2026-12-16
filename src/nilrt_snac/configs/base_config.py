"""The base class of the config modules."""

import argparse
from abc import ABC, abstractmethod

__all__ = ["BaseConfig"]


class BaseConfig(ABC):
    """A config module, which configures and verifies one subsystem of the target.

    Attributes:
        name: The key that enables or disables the module in the [modules] section of
            /etc/snac/snac.conf.
    """

    def __init__(self, name: str):
        """Create the module.

        Args:
            name: The key that enables or disables the module in /etc/snac/snac.conf.
        """
        self.name = name

    @abstractmethod
    def configure(self, args: argparse.Namespace) -> None:
        """Put the subsystem into its SNAC configuration.

        It must be safe to run again, and must not change the system if args.dry_run is set.

        Args:
            args: The parsed command line.
        """
        raise NotImplementedError

    @abstractmethod
    def verify(self, args: argparse.Namespace) -> bool:
        """Check that the subsystem is in its SNAC configuration, without changing the system.

        It logs each failed check, and goes on to the next.

        Args:
            args: The parsed command line.

        Returns:
            True if every check passed.
        """
        raise NotImplementedError
