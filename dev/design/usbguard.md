# SNAC USBGuard: Checking a User-Installed USBGuard

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `usbguard` (18 of 20 in run order) |
| **Code** | [usbguard_config.py](../../src/nilrt_snac/configs/usbguard_config.py) |


## Summary

The `usbguard` module only checks USBGuard, and only if the user installed it.
See the [overview](README.md) for what all modules share.


## Purpose

USBGuard controls which USB devices the target accepts.
SNAC doesn't install it: the user installs and configures it, and the module checks the result (#68).
Why USBGuard is optional isn't recorded.
The first, bash, implementation built it from source, but that step never worked and was commented out.


## Configure

If `usbguard` isn't installed, print "USBGuard configuration: Manual installation required".
Nothing else.

Observed: a stock 12.0 image doesn't have `usbguard`, and the 27.0 feeds provide it.


## Verify

If `usbguard` isn't installed, print that verification is skipped, and pass.
Otherwise, fail if:

* `/etc/usbguard/usbguard-daemon.conf` doesn't exist;
* it doesn't set `RuleFile`;
* the rule file doesn't exist, or is empty;
* the rule file isn't owned by root, isn't in group root, or doesn't have mode 0600.

`verify` stops at the first failure, and its messages don't use the standard prefixes.


## Idempotency and dry run

* `configure` changes nothing, so it is idempotent and ignores `--dry-run`.


## Ordering and interactions

None.


## Tests

No tests cover this module.


## Known limitations

* `verify` doesn't check that the USBGuard daemon runs or starts at boot, although the changelog says it verifies that USBGuard "is enabled" (#68).
* It stops at the first failure, so it reports at most one problem per run.


## Open questions

* Should SNAC install and configure USBGuard, now that the NILRT feeds provide it?
  To be decided.


## Decisions

| Date | Decision | From |
|---|---|---|
| 2025-08-05 | Check USBGuard only if the user installed it; don't install or configure it (#68) | 3.0.0 |
| 2025-09-03 | Require mode 0600 on the rule file (1e749a5) | 3.0.0 |
