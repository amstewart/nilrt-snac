from typing import List

from nilrt_snac.configs.aide_config import _AIDEConfig
from nilrt_snac.configs.auditd_config import _AuditdConfig
from nilrt_snac.configs.base_config import _BaseConfig
from nilrt_snac.configs.clamav_config import _ClamAVConfig
from nilrt_snac.configs.conflicts_config import _ConflictsConfig
from nilrt_snac.configs.console_config import _ConsoleConfig
from nilrt_snac.configs.cryptsetup_config import _CryptSetupConfig
from nilrt_snac.configs.faillock_config import _FaillockConfig
from nilrt_snac.configs.firewall_config import _FirewallConfig
from nilrt_snac.configs.graphical_config import _GraphicalConfig
from nilrt_snac.configs.ntp_config import _NTPConfig
from nilrt_snac.configs.opkg_config import _OPKGConfig
from nilrt_snac.configs.pwquality_config import _PWQualityConfig
from nilrt_snac.configs.ssh_config import _SshConfig
from nilrt_snac.configs.sudo_config import _SudoConfig
from nilrt_snac.configs.sysapi_config import _SysAPIConfig
from nilrt_snac.configs.syslog_ng_config import _SyslogConfig
from nilrt_snac.configs.tmux_config import _TmuxConfig
from nilrt_snac.configs.wifi_config import _WIFIConfig
from nilrt_snac.configs.wireguard_config import _WireguardConfig
from nilrt_snac.configs.usbguard_config import _USBGuardConfig

CONFIGS: List[_BaseConfig] = [
    _NTPConfig(),
    _OPKGConfig(),
    # Before the modules that install packages, so that opkg refuses forbidden ones from then on.
    _ConflictsConfig(),
    _WireguardConfig(),
    _CryptSetupConfig(),
    _WIFIConfig(),
    _FaillockConfig(),
    _GraphicalConfig(),
    _ConsoleConfig(),
    _SysAPIConfig(),
    _TmuxConfig(),
    _PWQualityConfig(),
    _SshConfig(),
    _SudoConfig(),
    _FirewallConfig(),
    _AuditdConfig(),
    _SyslogConfig(),
    _USBGuardConfig(),
    _ClamAVConfig(),
    # Last, so the AIDE baseline it rebuilds includes every other module's changes.
    _AIDEConfig(),
]
