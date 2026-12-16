# SNAC auditd: System Auditing and Log Permissions

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `auditd` (16 of 20 in run order) |
| **Code** | [auditd_config.py](../../src/nilrt_snac/configs/auditd_config.py) |


## Summary

The `auditd` module installs and starts the Linux audit daemon, sets the address it mails, adds a template for email alerts, and restricts who can change `auditd.conf` and the logs in `/var/log`.
See the [overview](README.md) for what all modules share.


## Purpose

The module and [`syslog`](syslog.md) were added for the auditing and logging requirements of NIST SP 800-171 (60a14e7).
The commit that added it (f95420b) records two access rules:

* only System Maintainers (root) and Auditors (the `adm` group) can write the system logs in `/var/log`;
* only System Maintainers and the `sudo` group can write `/etc/audit/auditd.conf`.


## Configure

1. Install `auditd`, unless it is installed.
2. Create the `adm` and `sudo` groups with `groupadd`, if they don't exist.
3. Choose the audit email address:
   * start from `--audit-email`, or else from `action_mail_acct` in `/etc/audit/auditd.conf`;
   * if that is a valid address, keep it;
   * otherwise, if `-y` is given, use `root@<hostname>`, and warn if this replaces an invalid `--audit-email`;
   * otherwise, ask for one until the answer is valid.

   A valid address is the whole string `<name>@<domain>`, so a trailing newline is rejected (#103).
4. Set `action_mail_acct` in `auditd.conf` to the address: replace each `action_mail_acct` line, or append one if the file has none (#103).
5. Install `perl-module-net-smtp` and `audispd-plugins`, unless they are installed.
6. If `/etc/audit/audit_email_alert.pl` doesn't exist, create it (mode 0700) from a Perl template that sends a mail to the address through `Net::SMTP`.
   The template's SMTP server and credentials are placeholders, such as `smtp.yourisp.com`, for the user to fill in.
   If the script exists, replace the address in its `my $to = '...';` line, and keep the rest, such as the SMTP settings that the user filled in.
   If it has no such line, leave it unchanged, and warn that its alerts don't go to the address (#103).
   The script's contents aren't logged when it is saved, since it may contain the SMTP password.
7. If `/etc/audit/plugins.d/audit_email_alert.conf` doesn't exist, create it (`root:sudo`, mode 0600), as an audit dispatcher plugin that runs the script:
   ```text
   active = yes
   direction = out
   path = /etc/audit/audit_email_alert.pl
   type = always
   ```
8. Save `auditd.conf` as `root:sudo` with mode 0660.
9. Register `auditd` with `update-rc.d auditd defaults`, if `/etc/rc2.d/S20auditd` doesn't exist, and restart it.
10. If `/etc/init.d/set_log_permissions.sh` doesn't exist, create it (mode 0700) and register it to run at boot with `update-rc.d set_log_permissions.sh start 3 S .`.
    At each boot it runs:
    ```sh
    chmod 770 /var/log
    chown root:adm /var/log
    setfacl -d -m g:adm:rwx /var/log
    setfacl -d -m o::0 /var/log
    ```
    The script makes the permissions persist across reboots (6526f36).
    `configure` doesn't run it, so `/var/log` changes at the next boot.

Observed on a stock 12.0 image: `auditd` isn't installed, and `/var/log` is `0755 root:root`.
After `configure` and a reboot, `/var/log` is `0770 root:adm`, with default ACLs that give `adm` `rwx` and others nothing.


## Verify

`verify` fails if:

* `auditd` isn't installed (nothing is logged for this);
* `/etc/audit/auditd.conf` doesn't exist (`MISSING:`);
* its `action_mail_acct` isn't a valid address (`MISSING:`);
* it isn't owned by root, isn't in group `sudo`, or doesn't have mode 0660 (`ERROR:`);
* `/var/log` isn't owned by root, isn't in group `adm`, or doesn't have mode 0770 (`ERROR:`).

It doesn't check that `auditd` runs, the email script or plugin, the boot script, or the ACLs.
The `/var/log` checks fail until the target has rebooted after `configure`.


## Idempotency and dry run

* The plugin and the boot script are created only if they don't exist.
  The email script is created if it doesn't exist; otherwise only its recipient is rewritten.
  `action_mail_acct` is rewritten on every run.
  A valid address is kept, so a second `configure` without `--audit-email` writes the same address again.
* Every run restarts `auditd`.
* With `--dry-run`, the installs are only logged, no file is saved, and no service is changed.
  A missing group isn't created; the module logs the groups it would create, and skips setting the `root:sudo` owner, since the `sudo` group may not exist yet (#106).
  Without `-y`, the email prompt still appears if there is no valid address.


## Ordering and interactions

* `auditd` runs after [`firewall`](firewall.md) and before [`syslog`](syslog.md).
* Making `/var/log` group-writable makes logrotate skip the files in it, unless its configuration has a `su` directive; [`syslog`](syslog.md) adds `su root adm` for that (3d1aa8a).
* The [firewall](firewall.md)'s outbound policies don't allow SMTP, so the email script can't reach a mail server without a firewall change.
* The CLI's audit log in `/var/log/nilrt-snac` uses the `adm` group too, but doesn't depend on this module: the group exists on a stock 12.0 image (observed).


## Tests

[test_auditd_config.py](../../tests/unit/test_auditd_config.py) covers address validation, the choice of address, adding a missing `action_mail_acct`, creating missing groups with and without `--dry-run`, updating the recipient of an existing email script, and that the script isn't logged.
It doesn't cover `verify`.


## Known limitations

* The email script is a template with placeholder credentials, for the user to fill in.
* An existing email script without a `my $to = '...';` line keeps its recipient; `configure` only warns.
* `verify` doesn't log a message when `auditd` isn't installed.
* `is_valid_email()` only checks for `<name>@<domain>`, from a limited set of characters; `root@localhost` passes.


## Open questions

* How is the email alert meant to work?
  The plugin passes no arguments, but the script mails its first argument, and the firewall blocks SMTP.
  To be decided.
* Should `verify` check that `auditd` runs, and that the `/var/log` ACLs are set?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2025-01-21 | Install auditd; restrict `/var/log` to root and `adm`, and `auditd.conf` to root and `sudo` (f95420b) | 2.0.0 |
| 2025-02-06 | Use `root@<hostname>` when `-y` is given without an address (e21be97) | 2.0.0 |
| 2025-02-07 | Use `perl-module-net-smtp` for the email template (1fdb50f) | 2.0.0 |
| 2025-02-28 | Reapply the `/var/log` permissions at every boot (6526f36) | 2.0.0 |
| 2026-12-16 | A valid address from `--audit-email` or `auditd.conf` takes precedence over the `root@<hostname>` default (#103) | Unreleased |
| 2026-12-16 | Under `--dry-run`, log the groups that would be created instead of running `groupadd` (ffef848, #106) | Unreleased |
| 2026-12-16 | Update only the recipient of an existing email script, keeping the user's SMTP settings, and don't log the script, which may contain the SMTP password (1b83af8, #103) | Unreleased |
