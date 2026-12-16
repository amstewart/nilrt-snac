# SNAC AIDE: File Integrity Monitoring

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `aide` (20 of 20 in run order) |
| **Code** | [aide_config.py](../../src/nilrt_snac/configs/aide_config.py) |
| **Tracking** | AB#4008043 |


## Summary

The `aide` module makes sure the AIDE file integrity monitor is installed, and rebuilds its baseline after the other modules have changed the system.
`verify` checks that every part AIDE needs is in place, and that the baseline matches its stored checksum.
See the [overview](README.md) for what all modules share.


## Purpose

NI Linux RT base images include AIDE, which checks the system files against a baseline every day from a cron job, and rebuilds the baseline after opkg operations.
AIDE can satisfy the NIST SP 800-171 system monitoring control, but nilrt-snac didn't check that it was present and working (3b9819c, #102).


## Configure

1. Install `aide`, unless it is installed.
2. Run `/etc/init.d/aide-init reinit`, which rebuilds the baseline in the background, so that it includes the changes that the other modules made outside of opkg.
   A failure is logged as a warning, and `configure` continues.

`aide-init` rebuilds in a background process that inherits its stdout.
So the module runs it with its output discarded, rather than through `run_with_logging()`, which would wait for the whole scan; `aide-init` logs to syslog instead.

Observed on a stock 12.0 image: `aide` is installed, `/etc/cron.d/aide-check` runs `/usr/sbin/aide-check` as root at midnight, `aide-init` starts at boot from `/etc/rc5.d/S99aide-init`, and an opkg `post_invoke` hook re-baselines after each package operation.
During `configure`, syslog recorded re-baselines that listed files the modules had changed outside of opkg.


## Verify

`verify` fails if:

* `aide` isn't installed (`MISSING:`); it then stops checking;
* `/etc/aide.conf` is missing or empty (`MISSING:`);
* `/usr/sbin/aide-check` isn't an executable file (`MISSING:`);
* no uncommented line of `/etc/cron.d/aide-check` runs `/usr/sbin/aide-check` as root on a schedule (`MISSING:`);
* `nirtcfg` doesn't report `disableCron` in the `RTLog` section of `ni-rt.ini` as `false`; `/etc/init.d/crond` starts `crond` only then (`ERROR:`);
* `crond` isn't running (`MISSING:`);
* no executable `S*aide-init` link exists in `/etc/rc5.d`, NILRT's boot runlevel (`MISSING:`);
* the baseline `/var/lib/aide/aide.db.gz` or its checksum file is missing, or the baseline doesn't match the checksum (`MISSING:` or `ERROR:`); `aide-check` won't run without a matching checksum.

The cron check doesn't emulate cron, so it doesn't validate the schedule.
The aim is to catch a missing or disabled part of AIDE, not every way a crontab can go wrong (3b9819c).


## Idempotency and dry run

* Every run requests a new baseline.
* With `--dry-run`, the install is only logged and the baseline isn't rebuilt.


## Ordering and interactions

* `aide` runs last, so that the baseline it rebuilds includes every other module's changes (#102).
* With `aide` disabled in `snac.conf`, the opkg hook still re-baselines after package operations, but not after the file edits of the other modules, so the next `aide-check` reports them.


## Tests

[test_aide_config.py](../../tests/unit/test_aide_config.py) covers `configure`, the rebuild failure warning, and each `verify` check.


## Known limitations

* The rebuild runs in the background, so `configure` finishes before it does; a failure in the background shows only in syslog.


## Open questions

None recorded.


## Decisions

| Date | Decision | From |
|---|---|---|
| 2026-12-16 | Install and verify AIDE, and rebuild its baseline after the other modules (#102) | Unreleased |
