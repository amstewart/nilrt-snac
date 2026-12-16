# SNAC faillock: Locking Accounts After Failed Logins

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `faillock` (7 of 20 in run order) |
| **Code** | [faillock_config.py](../../src/nilrt_snac/configs/faillock_config.py) |


## Summary

The `faillock` module installs `pam-plugin-faillock`.
The package itself adds `pam_faillock` to the PAM stack; the module writes no configuration.
See the [overview](README.md) for what all modules share.


## Purpose

The bash implementation (e0a2ac1) described the result: "Any non-root account will get locked after 3 failed authentications within 15 minutes."
That policy comes from files that other packages own, not from nilrt-snac.


## Configure

Install `pam-plugin-faillock`, unless it is installed.

Observed on a stock 12.0 image:

* The package isn't installed, and `/etc/pam.d/common-auth` doesn't use `pam_faillock`.
* The package's postinst edits `/etc/pam.d/common-auth`: it adds `pam_faillock.so preauth` before `pam_unix.so`, `pam_faillock.so authfail` after it, and `pam_faillock.so authsucc` at the end.
* `/etc/security/faillock.conf`, from `libpam-runtime`, sets `deny = 3`, `fail_interval = 900` and `unlock_time = 0`.
  With `unlock_time = 0`, a locked account stays locked until an administrator resets it with `faillock --reset` (faillock.conf(5)).
  `even_deny_root` isn't set, so root is never locked.


## Verify

`verify` fails (`MISSING:`) if `pam-plugin-faillock` isn't installed.


## Idempotency and dry run

* Installing a package that is installed does nothing.
* With `--dry-run`, the install is only logged.


## Ordering and interactions

* [`pwquality`](pwquality.md) edits `common-password`, and this module's package edits `common-auth`; they don't touch the same file.


## Tests

No tests cover this module.


## Known limitations

* `verify` doesn't check `common-auth` or `faillock.conf`, so it passes if the PAM lines are removed or the policy is relaxed.
* The lockout policy depends on the defaults of packages outside nilrt-snac.


## Open questions

* Should SNAC own the policy, by writing `faillock.conf` and checking `common-auth`?
  To be decided.
* Where does the policy of 3 failures in 15 minutes, with no automatic unlock, come from?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-08-08 | Install `pam-plugin-faillock` (e0a2ac1) | 1.0.0 |
