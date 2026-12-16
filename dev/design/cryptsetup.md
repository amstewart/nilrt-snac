# SNAC cryptsetup: Disk Encryption Tools

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `cryptsetup` (5 of 20 in run order) |
| **Code** | [cryptsetup_config.py](../../src/nilrt_snac/configs/cryptsetup_config.py) |


## Summary

The `cryptsetup` module installs the `cryptsetup` package, and does nothing else.
See the [overview](README.md) for what all modules share.


## Purpose

The first implementation (d789393) installed `cryptsetup`, and no reason is recorded.
`snac.conf.example` describes the module as "Disk encryption (cryptsetup)".
The module doesn't set up or check the encryption of any volume.


## Configure

Install `cryptsetup`, unless it is installed.

Observed: a stock 12.0 image already has `cryptsetup` installed, so `configure` changes nothing.
That image also has its own disk encryption support, such as the `ni-cryptdisks.sh` init script and an opkg hook that reseals LUKS volumes; the module doesn't interact with it.


## Verify

`verify` fails (`MISSING:`) if `cryptsetup` isn't installed.


## Idempotency and dry run

* Installing a package that is installed does nothing.
* With `--dry-run`, the install is only logged.


## Ordering and interactions

None.


## Tests

No tests cover this module.


## Known limitations

* The module provides the tool, not encryption: `verify` passes on a target whose volumes aren't encrypted.


## Open questions

* Why does SNAC install `cryptsetup` without setting up encryption?
  The reason isn't recorded.
* Should `verify` check that a volume is encrypted?
  To be decided.
* NILRT 12.0 images include `cryptsetup`; is the module still needed?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-05-02 | Install `cryptsetup` (d789393) | 0.1.0 |
