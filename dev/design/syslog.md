# SNAC syslog: Persistent Logs and Log Rotation

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `syslog` (17 of 20 in run order) |
| **Code** | [syslog_ng_config.py](../../src/nilrt_snac/configs/syslog_ng_config.py) |


## Summary

The `syslog` module makes sure `syslog-ng` is installed, keeps the logs across reboots, and lets logrotate rotate the logs in the group-writable `/var/log`.
See the [overview](README.md) for what all modules share.


## Purpose

The module and [`auditd`](auditd.md) were added for the auditing and logging requirements of NIST SP 800-171 (60a14e7).
The `su` directive was added because logrotate skips every file in `/var/log` once [`auditd`](auditd.md) makes it group-writable, with this error (3d1aa8a):

```text
error: skipping "/var/log/..." because parent directory has insecure
permissions (It's world writable or writable by group which is not
"root") Set "su" directive in config file to tell logrotate which
user/group should be used for rotation.
```


## Configure

1. Install `syslog-ng`, unless it is installed.
2. If `/etc/logrotate.conf` exists and doesn't contain `su root adm`, insert `su root adm` before its `include /etc/logrotate.d` line.
3. If `/etc/logrotate-dmesg.conf` exists and doesn't contain `su root adm`, insert `su root adm` before its `/var/log/dmesg` stanza.

   A missing file, or a file without that line or stanza, is left unchanged, and `verify` then fails.
4. Run `nirtcfg --set section=SystemSettings,token=PersistentLogs.enabled,value=True`.
5. Restart the logger with `/etc/init.d/syslog restart`.

Observed on a stock 12.0 image: `syslog-ng` is installed and `PersistentLogs.enabled` is already `True`, so only the logrotate edits change anything.


## Verify

`verify` fails if:

* `syslog-ng` isn't installed (logged without a standard prefix);
* `/etc/syslog-ng/syslog-ng.conf` isn't owned by root (`ERROR:`);
* `/etc/logrotate.conf` or `/etc/logrotate-dmesg.conf` doesn't exist, or doesn't contain `su root adm` (`MISSING:`).

It doesn't check `PersistentLogs.enabled`, or that `syslog-ng` runs.


## Idempotency and dry run

* Each `su` directive is added once.
  Observed: a second `configure` left both logrotate files unchanged.
* Every run restarts the logger.
* With `--dry-run`, the install is only logged, no file is saved, and neither `nirtcfg` nor the restart runs.


## Ordering and interactions

* `syslog` runs after [`auditd`](auditd.md), whose boot script makes `/var/log` `0770 root:adm`.
* The [firewall](firewall.md)'s `work-out` policy allows outbound `syslog` through the tunnel (#64), but the module doesn't configure a remote log server.


## Tests

No tests cover this module.


## Known limitations

* `verify` raises, instead of failing the check, if `syslog-ng.conf` doesn't exist.
* The checks search the whole file, so a comment that contains `su root adm` passes.
* `syslog-ng.conf` keeps its default ownership, `root:root`; the module checks it but doesn't set it (72be745).


## Open questions

* Should `verify` check `PersistentLogs.enabled`?
* Is a remote log server part of SNAC, given that the firewall allows `syslog` out through the tunnel?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2025-02-10 | Install syslog-ng and turn on persistent logs (60a14e7) | 2.0.0 |
| 2025-02-28 | Keep `syslog-ng.conf` at its default `root:root` ownership (72be745) | 2.0.0 |
| 2026-03-26 | Add `su root adm` to the logrotate configuration (#87) | 3.1.1 |
