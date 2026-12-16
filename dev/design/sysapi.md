# SNAC SysAPI: NI System API over SSH

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `sysapi` (10 of 20 in run order) |
| **Code** | [sysapi_config.py](../../src/nilrt_snac/configs/sysapi_config.py) |


## Summary

The `sysapi` module installs `ni-sysapi-sshcli`.
See the [overview](README.md) for what all modules share.


## Purpose

"System API requires this package in order to communicate from a host to a target over ssh" (2b91668).
Under SNAC, inbound SSH is allowed both on the plain network and through the tunnel ([firewall.md](firewall.md)).


## Configure

Install `ni-sysapi-sshcli`, unless it is installed.

Observed: a stock 12.0 image already has `ni-sysapi-sshcli` installed, with an sshd drop-in at `/etc/ssh/sshd_config.d/ni-sysapi.conf`, so `configure` changes nothing.


## Verify

`verify` fails (`MISSING:`) if `ni-sysapi-sshcli` isn't installed.


## Idempotency and dry run

* Installing a package that is installed does nothing.
* With `--dry-run`, the install is only logged.


## Ordering and interactions

* The [firewall](firewall.md) allows inbound `ssh` in `public-in` and `work-in`.


## Tests

No tests cover this module.


## Known limitations

* `verify` doesn't check the package's sshd configuration.


## Open questions

* NILRT 12.0 images include `ni-sysapi-sshcli`; is the module still needed?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-11-12 | Install `ni-sysapi-sshcli`, so that System API can reach the target over SSH (#43) | 1.0.0 |
