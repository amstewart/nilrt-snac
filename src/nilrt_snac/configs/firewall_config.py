"""The firewall module: installs firewalld, and sets up its zones and policies."""

import argparse
import pathlib
import subprocess
import time

from nilrt_snac import logger
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.log import run_with_logging
from nilrt_snac.opkg import opkg_helper

__all__ = ["FirewallConfig"]

# Policy that ni-firewall-dropins ships and opens declared services in.
DROPINS_POLICY = "ni-dropins"
DROPINS_OPEN_D = pathlib.Path("/etc/ni/firewall/open.d")
DROPINS_INGRESS_ZONES = {"public", "work"}

# Always-on NI services that the ni-firewalld-servicedefs postinst opens in the
# default zone (CORE_NI_SERVICES in its recipe). In SNAC mode they must only be
# reachable through the WireGuard tunnel, but that postinst reopens them in
# "public" whenever the package is installed or upgraded.
CORE_NI_SERVICES = ["ni-service-locator", "ni-mxs", "ni-logos-xt", "http", "https", "mdns"]

# Outbound policies that must not allow unencrypted HTTP.
HTTPS_ONLY_POLICIES = ["public-out", "work-out"]


def cmd(*args: str):
    "Syntactic sugar for firewall-cmd -q."
    run_with_logging("firewall-cmd", "-q", *args, check=True)


def offlinecmd(*args: str):
    "Syntactic sugar for firewall-offline-cmd -q."
    run_with_logging("firewall-offline-cmd", "-q", *args, check=True)


def check_target(policy: str, expected: str = "REJECT") -> bool:
    "Verifies firewall-cmd --policy=POLICY --get-target matches what is expected."
    actual: str = subprocess.getoutput(f"firewall-cmd --permanent --policy={policy} --get-target")
    if expected == actual:
        return True
    logger.error(f"ERROR: policy {policy} target: expected {expected}, observed {actual}")
    return False


def check_service(scope: str, service: str, expected: str = "yes") -> bool:
    """Verifies whether a zone or policy enables a service.

    Checks that firewall-cmd (--policy=POLICY/--zone=ZONE/etc.) --query-service=SERVICE
    matches what is expected.
    """
    actual: str = subprocess.getoutput(
        f"firewall-cmd --permanent {scope} --query-service={service}"
    )
    if expected == actual:
        return True
    logger.error(f"ERROR: {scope} service {service}: expected {expected}, observed {actual}")
    return False


def check_service_info(service: str, query: str, expected: str) -> bool:
    """Verifies a setting of a service definition.

    Checks that firewall-cmd --service=SERVICE (--get-ports/--get-description/etc.)
    matches what is expected.
    """
    actual: str = subprocess.getoutput(f"firewall-cmd --permanent --service={service} {query}")
    if expected == actual:
        return True
    logger.error(f"ERROR: service {service} {query}: expected {expected}, observed {actual}")
    return False


def declared_dropin_services(open_d: pathlib.Path = DROPINS_OPEN_D) -> list:
    """Returns the services declared by NI firewall drop-in markers.

    Parses the markers the same way ni-firewall-apply does: one service per
    line, '#' starts a comment, whitespace is ignored, and a marker without
    service lines declares the service named after the file, minus any leading
    "NN-" prefix and trailing ".conf" suffix.
    """
    services: list = []
    if not open_d.is_dir():
        return services
    for marker in sorted(open_d.iterdir()):
        if marker.name.startswith(".") or not marker.is_file():
            continue
        declared = [
            "".join(line.split("#", 1)[0].split()) for line in marker.read_text().splitlines()
        ]
        declared = [svc for svc in declared if svc]
        if not declared:
            name = marker.name.removesuffix(".conf")
            if len(name) > 3 and name[:2].isdigit() and name[2] == "-":
                name = name[3:]
            declared = [name]
        for svc in declared:
            if svc not in services:
                services.append(svc)
    return services


def firewall_views() -> list:
    """Returns the firewalld configurations to verify.

    They are (name, firewall-cmd option) pairs: the permanent one, and the
    runtime one while firewalld runs.

    A runtime change takes effect at once but is lost on reload; a permanent
    one takes effect only on reload. Both must be right.
    """
    views = [("permanent", ["--permanent"])]
    if firewalld_is_running():
        views.append(("runtime", []))
    return views


def check_core_services_not_public() -> bool:
    """Verifies that no always-on NI service is enabled in the public zone."""
    valid = True
    for view, option in firewall_views():
        command = " ".join(["firewall-cmd", *option, "--zone=public", "--list-services"])
        status, output = subprocess.getstatusoutput(command)
        if status != 0:
            # A failed query names no services; don't mistake it for a clean zone.
            logger.error(f"ERROR: could not list --zone=public services ({view}): {output}")
            valid = False
            continue
        enabled = output.split()
        for service in CORE_NI_SERVICES:
            if service in enabled:
                logger.error(
                    f"ERROR: --zone=public service {service} ({view}): expected no, "
                    "observed yes (re-run nilrt-snac configure)"
                )
                valid = False
    return valid


def allows_tcp_port(port_specs: list, port: int) -> bool:
    """Returns whether firewalld port specs include the given TCP port.

    The specs are those that firewall-cmd lists, such as '80/tcp' or '1-1024/tcp'.
    """
    for spec in port_specs:
        ports, _, protocol = spec.partition("/")
        if protocol != "tcp":
            continue
        low, _, high = ports.partition("-")
        try:
            if int(low) <= port <= int(high or low):
                return True
        except ValueError:
            continue
    return False


def check_http_egress_blocked() -> bool:
    """Verifies that no outbound SNAC policy allows unencrypted HTTP.

    The policies must allow it neither as the http service nor as a port that
    includes 80/tcp.
    """
    valid = True
    for view, option in firewall_views():
        for policy in HTTPS_ONLY_POLICIES:
            info = policy_info(option, policy)
            if info is None:
                logger.error(f"ERROR: could not query --policy={policy} ({view})")
                valid = False
                continue
            if "http" in info.get("services", []):
                logger.error(
                    f"ERROR: --policy={policy} service http ({view}): expected no, "
                    "observed yes (re-run nilrt-snac configure)"
                )
                valid = False
            if allows_tcp_port(info.get("ports", []), 80):
                logger.error(
                    f"ERROR: --policy={policy} port 80/tcp ({view}): expected no, "
                    f"observed yes in ports {' '.join(info['ports'])} (re-run nilrt-snac configure)"
                )
                valid = False
    return valid


def policy_info(option: list, policy: str = DROPINS_POLICY) -> dict:
    """Returns a policy's settings from 'firewall-cmd --info-policy'.

    The settings are a dict of lists, or None if firewalld does not know the
    policy.
    """
    command = " ".join(["firewall-cmd", *option, f"--info-policy={policy}"])
    status, output = subprocess.getstatusoutput(command)
    if status != 0:
        return None
    info = {}
    for line in output.splitlines()[1:]:
        key, separator, value = line.partition(":")
        if separator:
            info[key.strip()] = value.split()
    return info


def check_dropins() -> bool:
    """Verifies the ni-dropins policy.

    The policy must be wired to the plain network and the WireGuard tunnel,
    and open every service declared by a drop-in marker.
    """
    valid = True
    declared = declared_dropin_services()
    for view, option in firewall_views():
        info = policy_info(option)
        if info is None:
            logger.error(f"MISSING: firewalld policy {DROPINS_POLICY} ({view})")
            valid = False
            continue

        target = info.get("target", [])
        if target != ["CONTINUE"]:
            logger.error(
                f"ERROR: policy {DROPINS_POLICY} target ({view}): expected CONTINUE, "
                f"observed {' '.join(target)}"
            )
            valid = False
        ingress = set(info.get("ingress-zones", []))
        if ingress != DROPINS_INGRESS_ZONES:
            logger.error(
                f"ERROR: policy {DROPINS_POLICY} ingress zones ({view}): expected "
                f"{sorted(DROPINS_INGRESS_ZONES)}, observed {sorted(ingress)}"
            )
            valid = False
        egress = info.get("egress-zones", [])
        if egress != ["HOST"]:
            logger.error(
                f"ERROR: policy {DROPINS_POLICY} egress zones ({view}): expected HOST, "
                f"observed {' '.join(egress)}"
            )
            valid = False

        enabled = info.get("services", [])
        for service in declared:
            if service not in enabled:
                logger.error(
                    f"MISSING: drop-in service {service} in policy {DROPINS_POLICY} ({view})"
                )
                valid = False
    return valid


def firewalld_is_running(timeout: float = 2) -> bool:
    try:
        result = subprocess.run(
            ["firewall-cmd", "--state"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False
    return result.returncode == 0 and result.stdout.strip() == "running"


def wait_for_firewalld() -> bool:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        remaining = deadline - time.monotonic()
        if firewalld_is_running(timeout=min(2, remaining)):
            return True
        time.sleep(min(1, max(0, deadline - time.monotonic())))
    return False


class FirewallConfig(BaseConfig):
    """Installs firewalld, and sets up its zones and policies for SNAC."""

    def __init__(self):
        """Create the firewall module."""
        super().__init__("firewall")
        self._opkg_helper = opkg_helper

    def configure(self, args: argparse.Namespace) -> None:
        """Install firewalld, reset its configuration, and set up the SNAC zones and policies."""
        print("Configuring firewall...")
        dry_run: bool = args.dry_run

        # nftables installed via deps
        self._opkg_helper.install("firewalld")
        self._opkg_helper.install("firewalld-offline-cmd")
        self._opkg_helper.install("firewalld-log-rotate")
        self._opkg_helper.install("ni-firewalld-servicedefs")
        self._opkg_helper.install("ni-firewall-dropins")

        if dry_run:
            return

        offlinecmd("--reset-to-defaults")

        offlinecmd("--zone=work", "--add-interface=wglv0")
        offlinecmd("--zone=work", "--remove-forward")
        offlinecmd("--zone=public", "--remove-forward")

        offlinecmd("--new-policy=work-in")
        offlinecmd("--policy=work-in", "--add-ingress-zone=work")
        offlinecmd("--policy=work-in", "--add-egress-zone=HOST")
        offlinecmd("--policy=work-in", "--add-protocol=icmp")
        offlinecmd("--policy=work-in", "--add-protocol=ipv6-icmp")
        offlinecmd(
            "--policy=work-in",
            "--add-service=ssh",
            "--add-service=mdns",
        )

        offlinecmd("--new-policy=work-out")
        offlinecmd("--policy=work-out", "--add-ingress-zone=HOST")
        offlinecmd("--policy=work-out", "--add-egress-zone=work")
        offlinecmd("--policy=work-out", "--add-protocol=icmp")
        offlinecmd("--policy=work-out", "--add-protocol=ipv6-icmp")
        offlinecmd(
            "--policy=work-out",
            "--add-service=ssh",
            "--add-service=https",
            "--add-service=syslog",
            "--add-service=ni-logos-xt",
        )
        offlinecmd("--policy=work-out", "--set-target=REJECT")

        offlinecmd("--new-policy=public-in")
        offlinecmd("--policy=public-in", "--add-ingress-zone=public")
        offlinecmd("--policy=public-in", "--add-egress-zone=HOST")
        offlinecmd("--policy=public-in", "--add-protocol=icmp")
        offlinecmd("--policy=public-in", "--add-protocol=ipv6-icmp")
        offlinecmd(
            "--policy=public-in",
            "--add-service=ssh",
            "--add-service=wireguard",
        )

        offlinecmd("--new-policy=public-out")
        offlinecmd("--policy=public-out", "--add-ingress-zone=HOST")
        offlinecmd("--policy=public-out", "--add-egress-zone=public")
        offlinecmd("--policy=public-out", "--add-protocol=icmp")
        offlinecmd("--policy=public-out", "--add-protocol=ipv6-icmp")
        offlinecmd(
            "--policy=public-out",
            "--add-service=dhcp",
            "--add-service=dhcpv6",
            "--add-service=https",
            "--add-service=wireguard",
            "--add-service=dns",
            "--add-service=ntp",
        )
        offlinecmd("--policy=public-out", "--set-target=REJECT")

        offlinecmd(
            "--policy=work-in",
            "--add-service=ni-labview-realtime",
            "--add-service=ni-labview-viserver",
            "--add-service=ni-logos-xt",
            "--add-service=ni-mxs",
            "--add-service=ni-orb-rpc-server",
            "--add-service=ni-service-locator",
        )
        offlinecmd(
            "--policy=work-in",
            # Temporary port add; see x-niroco-static-port.ini
            "--add-port=55184/tcp",
        )
        offlinecmd(
            "--policy=work-out",
            "--add-service=amqp",
            "--add-service=salt-master",
        )

        run_with_logging(
            "nirtcfg",
            "--set",
            "section=SystemSettings,token=firewall.enabled,value=True",
            check=True,
        )
        if not firewalld_is_running():
            run_with_logging("/etc/init.d/firewalld", "start", check=True)
            if not wait_for_firewalld():
                raise RuntimeError("firewalld did not become available after starting")

        cmd("--reload")

        # The reset above also emptied the ni-dropins policy. Reopen the
        # services that installed NI packages declare; they are reachable on
        # both the plain network and the WireGuard tunnel. Run it only after
        # the reload, so it sees the reset configuration rather than the
        # daemon's stale one.
        result = run_with_logging("ni-firewall-apply", check=False)
        if result.returncode != 0:
            logger.warning(
                "ni-firewall-apply failed; services declared by NI packages may not be open"
            )

    def verify(self, args: argparse.Namespace) -> bool:
        """Check that firewalld runs, with the SNAC zones, policies and services."""
        print("Verifying firewall configuration...")
        valid: bool = True

        try:
            # pidof prints nothing, which int() rejects, when firewalld isn't running.
            int(subprocess.getoutput("pidof -x /usr/sbin/firewalld"))
        except ValueError:
            logger.error(f"MISSING: running firewalld")
            valid = False

        try:
            cmd("--check-config")
        except FileNotFoundError:
            logger.error(f"MISSING: firewall-cmd")
            valid = False
        except subprocess.CalledProcessError as e:
            # firewall-cmd --check-config needs a running firewalld (exit 252 otherwise).
            logger.error(f"ERROR: firewall-cmd --check-config failed (exit {e.returncode})")
            valid = False

        firewall_enabled = subprocess.getoutput(
            "nirtcfg --get section=SystemSettings,token=firewall.enabled,value=false"
        )
        if firewall_enabled.strip().lower() != "true":
            logger.error("MISSING: SystemSettings firewall.enabled is not True")
            valid = False

        valid &= all(
            [
                check_target("work-in", "CONTINUE"),
                check_target("work-out"),
                check_target("public-in", "CONTINUE"),
                check_target("public-out"),
                check_service("--policy=work-in", "ni-labview-realtime"),
                check_service("--policy=work-in", "ni-orb-rpc-server"),
                check_service("--policy=public-in", "ni-labview-realtime", "no"),
                check_service("--zone=public", "ni-labview-realtime", "no"),
                check_service_info("ni-labview-realtime", "--get-ports", "3079/tcp"),
                check_service_info("ni-orb-rpc-server", "--get-ports", "43973/tcp"),
                check_dropins(),
                check_core_services_not_public(),
                check_http_egress_blocked(),
            ]
        )

        return valid
