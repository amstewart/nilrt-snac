"""The tmux module: runs login shells in tmux, which locks them when idle."""

import argparse
import textwrap

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import ConfigFile
from nilrt_snac.opkg import opkg_helper

__all__ = ["TmuxConfig"]


class TmuxConfig(BaseConfig):
    """Installs tmux, and starts it for SSH and console logins."""

    def __init__(self):
        """Create the tmux module."""
        super().__init__("tmux")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install tmux, make it lock after 15 idle minutes, and start it for logins."""
        print("Configuring tmux...")
        snac_config_file = ConfigFile("/usr/share/tmux/conf.d/snac.conf")
        snac_config_file.chmod(0o644)
        profile_file = ConfigFile("/etc/profile.d/tmux.sh")
        profile_file.chmod(0o644)
        dry_run: bool = args.dry_run
        self._opkg_helper.install("tmux")

        if not snac_config_file.exists():
            snac_config_file.add(textwrap.dedent("""
                    # NILRT SNAC configuration tmux-snac.conf. Do not hand-edit.
                    set -g lock-after-time 900
                    """))

        if not profile_file.exists():
            profile_file.add(textwrap.dedent("""
                    # NILRT SNAC configuration tmux.sh. Do not hand-edit.
                    if [ "$PS1" ]; then
                        parent=$(ps -o ppid= -p $$)
                        name=$(ps -o comm= -p $parent)
                        case "$name" in (sshd|login) exec tmux ;; esac
                    fi
                    """))

        snac_config_file.save(dry_run)
        profile_file.save(dry_run)

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that tmux is installed, locks when idle, and starts for logins."""
        print("Verifying tmux configuration...")
        snac_config_file = ConfigFile("/usr/share/tmux/conf.d/snac.conf")
        profile_file = ConfigFile("/etc/profile.d/tmux.sh")
        valid = True
        if not self._opkg_helper.is_installed("tmux"):
            valid = False
            logger.error("MISSING: tmux not installed")
        if not snac_config_file.exists():
            valid = False
            logger.error(f"MISSING: {snac_config_file.path} not found")
        elif not snac_config_file.contains_exact("set -g lock-after-time 900"):
            valid = False
            logger.error("MISSING: commands to inactivity lock")
        if not profile_file.exists():
            valid = False
            logger.error(f"MISSING: {profile_file.path} not found")
        elif not profile_file.contains("exec tmux"):
            valid = False
            logger.error("MISSING: command to replace shell with tmux")
        return valid
