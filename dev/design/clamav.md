# SNAC ClamAV: Checking a User-Installed ClamAV

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `clamav` (19 of 20 in run order) |
| **Code** | [clamav_config.py](../../src/nilrt_snac/configs/clamav_config.py) |


## Summary

The `clamav` module only checks the ClamAV antivirus, and only if the user installed it.
See the [overview](README.md) for what all modules share.


## Purpose

SNAC doesn't install ClamAV: the user installs and configures it, and the module checks the result (#77).
Why ClamAV is optional isn't recorded.


## Configure

If none of `clamav`, `clamav-daemon` and `clamav-freshclam` is installed, print "ClamAV configuration: Manual installation required".
Nothing else.

Observed: a stock 12.0 image doesn't have ClamAV, and the 27.0 feeds don't provide it.


## Verify

If none of the three packages is installed, print that verification is skipped, and pass.
Otherwise, fail if:

* `clamav-freshclam` is installed, and `/var/run/resolv.conf` is missing or empty, because freshclam needs DNS;
* `/etc/clamav/freshclam.conf` is missing or empty;
* `/var/lib/clamav/` doesn't exist, has no `.cvd` or `.cld` signature file, or has only empty ones.

If `clamav-daemon` is installed and `/etc/clamav/clamd.conf` is missing or empty, `verify` logs it at info level, but doesn't fail; the daemon is optional (4a839d9).
The failure messages don't use the standard prefixes.


## Idempotency and dry run

* `configure` changes nothing, so it is idempotent and ignores `--dry-run`.


## Ordering and interactions

* The [firewall](firewall.md)'s `public-out` policy allows `dns` and `https`.


## Tests

[test_clamav_config.py](../../tests/integration/test_clamav_config.py) covers `configure` and `verify` with and without the packages, and with missing or empty files.


## Known limitations

* `verify` doesn't check that signatures are recent, or that freshclam or a scan is scheduled.


## Open questions

* Where should users get ClamAV, given that the 27.0 feeds don't provide it?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2025-10-14 | Check ClamAV only if the user installed it (#77) | 3.1.0 |
| 2025-11-21 | Make `clamav-daemon` optional, and check DNS for freshclam (4a839d9) | 3.1.0 |
