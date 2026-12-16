"""The wireguard module: sets up the wglv0 tunnel for legacy NI traffic."""

import argparse
import pathlib
import subprocess
import textwrap

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import ConfigFile, EqualsDelimitedConfigFile
from nilrt_snac.log import run_with_logging
from nilrt_snac.opkg import opkg_helper

__all__ = ["WireguardConfig"]

IFPLUGD_BLOCK = textwrap.dedent("""

    # This assignment block is managed by the nilrt-snac package.
    ARGS_wglv0="$ARGS --no-auto"
    # endblock
    """)
# Matches one managed ifplugd block and the blank lines before it. Relies on
# the MULTILINE flag that ConfigFile.update() applies.
IFPLUGD_BLOCK_RE = (
    r"(?:^\n)*# This assignment block is managed by the nilrt-snac package\.\n"
    r"ARGS_wglv0=[^\n]*\n"
    r"# endblock\n?"
)


class WireguardConfig(BaseConfig):
    """Sets up the wglv0 WireGuard interface and its keys."""

    def __init__(self):
        """Create the wireguard module."""
        super().__init__("wireguard")
        self._sysconnf_path = pathlib.Path("/etc/wireguard")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install wireguard-tools, set up the wglv0 keys and ifplugd, and start wglv0."""
        print("Installing wireguard-tools...")
        config_file = EqualsDelimitedConfigFile(self._sysconnf_path / "wglv0.conf")
        private_key = ConfigFile(self._sysconnf_path / "wglv0.privatekey")
        public_key = ConfigFile(self._sysconnf_path / "wglv0.publickey")
        ifplug_conf = ConfigFile("/etc/ifplugd/ifplugd.conf")
        dry_run: bool = args.dry_run

        self._opkg_helper.install("wireguard-tools")

        # Earlier versions appended a new managed block on every run. Keep only
        # the last one, which is the one ifplugd honors.
        ifplug_conf.update(rf"(?:{IFPLUGD_BLOCK_RE})(?=[\s\S]*{IFPLUGD_BLOCK_RE})", "")
        if not ifplug_conf.contains("^ARGS_wglv0="):
            ifplug_conf.add(IFPLUGD_BLOCK)

        # The PostUp hook in wglv0.conf loads the private key from its key file,
        # so that file must always be populated. Seed it from an inline
        # PrivateKey, if there is one, so that the hook doesn't replace it.
        if not private_key.exists():
            # WireGuard ignores everything after a '#', which never appears in
            # a base64 key.
            priv_key = config_file.get("PrivateKey").split("#", 1)[0].strip()
            if priv_key:
                logger.debug("Writing inline wireguard PrivateKey to key files....")
            else:
                logger.debug("Generating wireguard keypair....")
            if not dry_run:
                if not priv_key:
                    result = subprocess.run(["wg", "genkey"], stdout=subprocess.PIPE, check=True)
                    priv_key = result.stdout.decode().strip()
                private_key.add(priv_key)
                private_key.chmod(0o600)
                result = subprocess.run(
                    ["wg", "pubkey"], input=priv_key, text=True, stdout=subprocess.PIPE, check=True
                )
                pub_key = result.stdout.strip()
                public_key.add(pub_key)
                public_key.chmod(0o600)

        config_file.save(dry_run)
        private_key.save(dry_run)
        public_key.save(dry_run)
        ifplug_conf.save(dry_run)
        if not dry_run:
            logger.debug("Restating wireguard service")
            run_with_logging(
                "update-rc.d",
                "ni-wireguard-labview",
                "start",
                "03",
                "3",
                "4",
                "5",
                ".",
                "stop",
                "05",
                "0",
                "6",
                ".",
                check=True,
            )
            run_with_logging("/etc/init.d/ni-wireguard-labview", "restart", check=True)

    def verify(self, args: argparse.Namespace) -> bool:
        """Check wireguard-tools, the wglv0 config and keys, and the ifplugd setting."""
        print("Verifying wireguard configuration...")
        config_file = ConfigFile(self._sysconnf_path / "wglv0.conf")
        private_key = ConfigFile(self._sysconnf_path / "wglv0.privatekey")
        public_key = ConfigFile(self._sysconnf_path / "wglv0.publickey")
        ifplug_conf = ConfigFile("/etc/ifplugd/ifplugd.conf")
        valid = True
        if not self._opkg_helper.is_installed("wireguard-tools"):
            valid = False
            logger.error("MISSING: wireguard-tools not installed")
        if not config_file.exists():
            valid = False
            logger.error(f"MISSING: {config_file.path}")
        if not private_key.exists():
            valid = False
            logger.error(f"MISSING: {private_key.path}")
        if not public_key.exists():
            valid = False
            logger.error(f"MISSING: {public_key.path}")
        if not ifplug_conf.contains("^ARGS_wglv0="):
            valid = False
            logger.error(f"MISSING: 'ARGS_wglv0=' in {ifplug_conf.path}")
        return valid
