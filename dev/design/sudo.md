# SNAC sudo: No Cached Credentials

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `sudo` (14 of 20 in run order) |
| **Code** | [sudo_config.py](../../src/nilrt_snac/configs/sudo_config.py) |


## Summary

The `sudo` module makes sudo ask for the user's password every time, by setting `timestamp_timeout=0`.
See the [overview](README.md) for what all modules share.


## Purpose

"Require users to always enter their password when using sudo" (17c216d, #19).
Why SNAC requires it isn't recorded.


## Configure

If `/etc/sudoers.d/snac` doesn't exist, create it with:

```text
# NILRT SNAC configuration sudoers. Do not hand-edit.
Defaults timestamp_timeout=0
```

Observed on a stock 12.0 image: the file is created with mode 0600.
sudo applies it (`sudo -l` lists `timestamp_timeout=0`), but `visudo -c` reports "bad permissions, should be mode 0440".


## Verify

`verify` fails (`MISSING:`) if `/etc/sudoers.d/snac` doesn't exist, or doesn't have the exact line `Defaults timestamp_timeout=0`.


## Idempotency and dry run

* The file is created only if it doesn't exist; an existing file is left as it is.
  Observed: a second `configure` left it unchanged.
* With `--dry-run`, the file isn't saved.


## Ordering and interactions

* The removed `niauth` module also removed `niacctbase-sudo`.
  The [conflicts IPK](README.md#the-nilrt-snac-conflicts-meta-ipk) lists it, and [`conflicts`](conflicts.md) installs that IPK before this module runs, so opkg refuses to install `niacctbase-sudo` from then on (#107).
  If it is installed, opkg refuses the IPK, and `configure` stops at `conflicts` with an error that says to remove the conflicting packages.
  Observed: a stock 12.0 image doesn't have it.


## Tests

No tests cover this module.


## Known limitations

* `visudo -c` flags the file's mode, 0600, as wrong.
* A sudoers file that sudo reads after this one can set another timeout.
  `verify` checks only SNAC's file, not the setting that sudo applies.


## Open questions

* Should the file be created with mode 0440, as `visudo` expects?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-09-09 | Set `timestamp_timeout=0` in `/etc/sudoers.d/snac` (#19) | 1.0.0 |
