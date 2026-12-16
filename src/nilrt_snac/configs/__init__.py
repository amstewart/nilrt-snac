"""The config modules, and CONFIGS, which lists them in the order they run."""

from typing import List

from nilrt_snac.configs.aide_config import AIDEConfig
from nilrt_snac.configs.auditd_config import AuditdConfig
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.clamav_config import ClamAVConfig
from nilrt_snac.configs.conflicts_config import ConflictsConfig
from nilrt_snac.configs.console_config import ConsoleConfig
from nilrt_snac.configs.cryptsetup_config import CryptSetupConfig
from nilrt_snac.configs.faillock_config import FaillockConfig
from nilrt_snac.configs.firewall_config import FirewallConfig
from nilrt_snac.configs.graphical_config import GraphicalConfig
from nilrt_snac.configs.ntp_config import NTPConfig
from nilrt_snac.configs.opkg_config import OPKGConfig
from nilrt_snac.configs.pwquality_config import PWQualityConfig
from nilrt_snac.configs.ssh_config import SshConfig
from nilrt_snac.configs.sudo_config import SudoConfig
from nilrt_snac.configs.sysapi_config import SysAPIConfig
from nilrt_snac.configs.syslog_ng_config import SyslogConfig
from nilrt_snac.configs.tmux_config import TmuxConfig
from nilrt_snac.configs.usbguard_config import USBGuardConfig
from nilrt_snac.configs.wifi_config import WIFIConfig
from nilrt_snac.configs.wireguard_config import WireguardConfig

__all__ = ["CONFIGS"]

CONFIGS: List[BaseConfig] = [
    NTPConfig(),
    OPKGConfig(),
    # Before the modules that install packages, so that opkg refuses forbidden ones from then on.
    ConflictsConfig(),
    WireguardConfig(),
    CryptSetupConfig(),
    WIFIConfig(),
    FaillockConfig(),
    GraphicalConfig(),
    ConsoleConfig(),
    SysAPIConfig(),
    TmuxConfig(),
    PWQualityConfig(),
    SshConfig(),
    SudoConfig(),
    FirewallConfig(),
    AuditdConfig(),
    SyslogConfig(),
    USBGuardConfig(),
    ClamAVConfig(),
    # Last, so the AIDE baseline it rebuilds includes every other module's changes.
    AIDEConfig(),
]
