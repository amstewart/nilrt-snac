"""The auditd module: installs the audit daemon, and restricts access to the logs."""

import argparse
import grp
import pathlib
import re
import socket
import textwrap
from typing import List, Optional

from nilrt_snac import logger
from nilrt_snac.common import check_group_ownership, check_owner, check_permissions, cmd
from nilrt_snac.configs.base_config import BaseConfig
from nilrt_snac.configs.config_file import ConfigFile, EqualsDelimitedConfigFile
from nilrt_snac.opkg import opkg_helper

__all__ = ["AuditdConfig"]

# The recipient line of the audit_email_alert.pl template.
ALERT_RECIPIENT_RE = r"^([ \t]*my[ \t]+\$to[ \t]*=[ \t]*)'[^'\n]*'([ \t]*;)"


def ensure_groups_exist(groups: List[str], dry_run: bool) -> None:
    "Ensures the specified groups exist on the system."
    for group in groups:
        try:
            grp.getgrnam(group)
        except KeyError:
            if dry_run:
                logger.info(f"dry-run: Would create group {group}.")
                continue
            cmd("groupadd", group)
            logger.info(f"Group {group} created.")


def format_email_template_text(audit_email: str) -> str:
    return textwrap.dedent("""\
    #!/usr/bin/perl
    use strict;
    use warnings;
    use Net::SMTP;

    # Configuration
    my $smtp_server = 'smtp.yourisp.com';
    my $smtp_user = 'your_email@domain.com';
    my $smtp_pass = 'your_password';
    my $from = 'your_email@domain.com';
    my $to = '{audit_email}';
    my $subject = 'Audit Alert';
    my $body = "A critical audit event has been triggered: $ARGV[0]";

    # Create SMTP object
    my $smtp = Net::SMTP->new($smtp_server, Timeout => 60)
        or die "Could not connect to SMTP server: $!";

    # Authenticate
    $smtp->auth($smtp_user, $smtp_pass)
        or die "SMTP authentication failed: $!";

    # Send email
    $smtp->mail($from)
        or die "Error setting sender: $!";
    $smtp->to($to)
        or die "Error setting recipient: $!";
    $smtp->data()
        or die "Error starting data: $!";
    $smtp->datasend("To: $to\\n");
    $smtp->datasend("From: $from\\n");
    $smtp->datasend("Subject: $subject\\n");
    $smtp->datasend("\\n");
    $smtp->datasend("$body\\n");
    $smtp->dataend()
        or die "Error ending data: $!";
    $smtp->quit;
    """).format(audit_email=audit_email)


def is_valid_email(email: Optional[str]) -> bool:
    "Validates an email address."
    if not email:
        return False
    # fullmatch, because "$" in re.match() also matches before a trailing newline.
    email_regex = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+"
    return re.fullmatch(email_regex, email) is not None


class AuditdConfig(BaseConfig):
    """Installs and configures auditd, and restricts access to the logs."""

    def __init__(self):
        """Create the auditd module."""
        super().__init__("auditd")
        self._opkg_helper = opkg_helper
        self.log_path = pathlib.Path("/var/log")
        self.audit_config_path = pathlib.Path("/etc/audit/auditd.conf")
        self.audit_email_rule_path = pathlib.Path("/etc/audit/audit_email_alert.pl")
        self.audit_email_conf_path = pathlib.Path("/etc/audit/plugins.d/audit_email_alert.conf")
        self.init_log_permissions_path = pathlib.Path("/etc/init.d/set_log_permissions.sh")

    def configure(self, args: argparse.Namespace) -> None:
        """Install auditd, set up its email alerts, and restrict access to the logs."""
        print("Configuring auditd...")
        dry_run: bool = args.dry_run

        # Check if auditd is already installed
        if not self._opkg_helper.is_installed("auditd"):
            self._opkg_helper.install("auditd")

        # Ensure proper groups exist
        groups_required = ["adm", "sudo"]
        ensure_groups_exist(groups_required, dry_run)

        # Keep a valid address from --audit-email or auditd.conf. Otherwise, prompt for one, or
        # use a local default if -y skips the prompt.
        auditd_config_file = EqualsDelimitedConfigFile(self.audit_config_path)
        audit_email = args.audit_email
        unattended_bypass = args.yes
        if not audit_email:
            audit_email = auditd_config_file.get("action_mail_acct")
        if not is_valid_email(audit_email):
            if unattended_bypass:
                default_email = f"root@{socket.gethostname()}"
                if args.audit_email:
                    logger.warning(
                        f"--audit-email {args.audit_email!r} is not a valid email address; "
                        f"using {default_email} instead."
                    )
                audit_email = default_email
            else:
                while not is_valid_email(audit_email):
                    audit_email = input("Please enter your audit email address: ")

        if is_valid_email(audit_email):
            auditd_config_file.set("action_mail_acct", audit_email)

            # Install recommended SMTP package dependency
            if not self._opkg_helper.is_installed("perl-module-net-smtp"):
                self._opkg_helper.install("perl-module-net-smtp")

            # Install auditd plugin package to allow for watch scripts to be used
            if not self._opkg_helper.is_installed("audispd-plugins"):
                self._opkg_helper.install("audispd-plugins")

            # Create template audit rule script to send email alerts
            audit_email_rule_file = ConfigFile(self.audit_email_rule_path)
            if not audit_email_rule_file.exists():
                audit_email_rule_script = format_email_template_text(audit_email)
                audit_email_rule_file.add(audit_email_rule_script)
                audit_email_rule_file.chmod(0o700)
                audit_email_rule_file.save(dry_run, log_contents=False)
            elif audit_email_rule_file.contains(ALERT_RECIPIENT_RE):
                # Keep the SMTP settings that the user filled in; only update the recipient.
                # Don't log the script, which then contains the SMTP password.
                # is_valid_email() rejects quotes and backslashes, so the address is safe here.
                audit_email_rule_file.update(ALERT_RECIPIENT_RE, rf"\g<1>'{audit_email}'\g<2>")
                audit_email_rule_file.save(dry_run, log_contents=False)
            else:
                logger.warning(
                    f"{self.audit_email_rule_path} has no \"my $to = '...';\" line, so its "
                    f"alerts don't go to {audit_email}."
                )

            audit_email_conf_file = ConfigFile(self.audit_email_conf_path)
            if not audit_email_conf_file.exists():
                audit_email_config = textwrap.dedent("""\
                active = yes
                direction = out
                path = {audit_rule_script_path}
                type = always
                """).format(audit_rule_script_path=str(self.audit_email_rule_path))

                audit_email_conf_file.add(audit_email_config)
                # Under dry run, the sudo group may not exist yet, and save() ignores the owner.
                if not dry_run:
                    audit_email_conf_file.chown("root", "sudo")
                audit_email_conf_file.chmod(0o600)
                audit_email_conf_file.save(dry_run)

        # Set the appropriate permissions to allow only root and the 'sudo' group to read/write
        if not dry_run:
            auditd_config_file.chown("root", "sudo")
        auditd_config_file.chmod(0o660)
        auditd_config_file.save(dry_run)

        if not dry_run:
            # Enable and start auditd service
            if not pathlib.Path("/etc/rc2.d/S20auditd").exists():
                cmd("update-rc.d", "auditd", "defaults")
            cmd("/etc/init.d/auditd", "restart")

        # Set the appropriate permissions to allow only root and the 'adm' group to write/read
        init_log_permissions_file = ConfigFile(self.init_log_permissions_path)
        if not init_log_permissions_file.exists():
            init_log_permissions_script = textwrap.dedent("""\
            #!/bin/sh
            chmod 770 {log_path}
            chown root:adm {log_path}
            setfacl -d -m g:adm:rwx {log_path}
            setfacl -d -m o::0 {log_path}
            """).format(log_path=str(self.log_path))

            init_log_permissions_file.add(init_log_permissions_script)
            init_log_permissions_file.chmod(0o700)
            init_log_permissions_file.save(dry_run)

            if not dry_run:
                # Schedule the script to run at start
                cmd(*"update-rc.d set_log_permissions.sh start 3 S .".split())

    def verify(self, args: argparse.Namespace) -> bool:
        """Check auditd, its config and its permissions, and the permissions of /var/log."""
        print("Verifying auditd configuration...")
        valid: bool = True

        # Check if auditd is installed
        valid = valid and self._opkg_helper.is_installed("auditd")

        # Check if auditd config
        auditd_config_file = EqualsDelimitedConfigFile(self.audit_config_path)
        if not auditd_config_file.exists():
            valid = False
            logger.error(f"MISSING: {auditd_config_file.path} not found")
        else:
            if not is_valid_email(auditd_config_file.get("action_mail_acct")):
                valid = False
                logger.error("MISSING: expected action_mail_acct value")

            # Check group ownership and permissions of auditd.conf
            if not check_group_ownership(str(self.audit_config_path), "sudo"):
                logger.error(f"ERROR: {self.audit_config_path} is not owned by the 'sudo' group.")
                valid = False
            if not check_permissions(str(self.audit_config_path), 0o660):
                logger.error(f"ERROR: {self.audit_config_path} does not have 660 permissions.")
                valid = False
            if not check_owner(str(self.audit_config_path), "root"):
                logger.error(f"ERROR: {self.audit_config_path} is not owned by 'root'.")
                valid = False

        # Check group ownership and permissions of /var/log
        if not check_group_ownership(str(self.log_path), "adm"):
            logger.error(f"ERROR: {self.log_path} is not owned by the 'adm' group.")
            valid = False
        if not check_permissions(str(self.log_path), 0o770):
            logger.error(f"ERROR: {self.log_path} does not have 770 permissions.")
            valid = False
        if not check_owner(str(self.log_path), "root"):
            logger.error(f"ERROR: {self.log_path} is not owned by 'root'.")
            valid = False

        return valid
