# SNAC SSH: Keepalives and Idle Timeouts

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `ssh` (13 of 20 in run order) |
| **Code** | [ssh_config.py](../../src/nilrt_snac/configs/ssh_config.py) |


## Summary

The `ssh` module sets sshd to check every 15 seconds that a client is alive, and to drop it after 4 missed checks, and sets a 10-minute idle timeout (`TMOUT=600`) for shells.
See the [overview](README.md) for what all modules share.


## Purpose

The values' source isn't recorded.
The module started as a check only: `verify` checked `ClientAliveInterval 15`, `ClientAliveCountMax 4` (1e5a75b) and `TMOUT=600` (79db4d5), and `configure` did nothing.
A later change made `configure` set them, to fix `verify` failures (61450d8).

Observed: a stock 12.0 image already has `ClientAliveInterval 15` and `ClientAliveCountMax 4` in `/etc/ssh/sshd_config`, and `TMOUT=600` in `/etc/profile.d/tmout.sh`.


## Configure

1. In `/etc/ssh/sshd_config`, unless the file has the exact line `ClientAliveInterval 15`: replace every match of `ClientAliveInterval.*` with it, or append it if there is none.
2. Do the same for `ClientAliveCountMax 4`, and save the file.
3. In `/etc/profile.d/tmout.sh`, do the same for `TMOUT=600`, and save the file.

`configure` doesn't reload sshd; the new values apply after the reboot.

Observed on a stock 12.0 image: the files already have the values, so `configure` leaves them unchanged.


## Verify

`verify` fails (`MISSING:`) if:

* `/etc/ssh/sshd_config` doesn't exist, or doesn't have the exact line `ClientAliveInterval 15`, or else the exact line `ClientAliveCountMax 4`;
* `/etc/profile.d/tmout.sh` doesn't exist, or doesn't have the exact line `TMOUT=600`.

The `sshd_config` checks stop at the first failure.


## Idempotency and dry run

* Each value is written only when its exact line is missing.
* With `--dry-run`, no file is saved.


## Ordering and interactions

* [`tmux`](tmux.md) replaces login shells with tmux, which locks after 15 minutes; `TMOUT` ends an idle shell after 10.
  How the two are meant to work together isn't recorded.


## Tests

No tests cover this module.


## Known limitations

* `ConfigFile.add()` appends text without a newline.
  If both sshd lines are missing, they end up on one line, `ClientAliveInterval 15ClientAliveCountMax 4`, which isn't valid sshd configuration.
  Stock images already have both lines, so this doesn't happen there.
* The replacement matches the keyword anywhere in a line.
  If the only match is commented out, such as `#ClientAliveInterval 0`, the result keeps the `#`, so the setting stays off and `verify` fails.
  It also rewrites lines inside `Match` blocks.
* sshd uses the first value it reads for each keyword (sshd_config(5)).
  NILRT's `sshd_config` includes `/etc/ssh/sshd_config.d/*.conf` before these lines, so a drop-in there overrides them, and `verify` doesn't check the drop-ins.
* `TMOUT` is an ordinary shell variable, so a user can unset it.


## Open questions

* Where do the values 15, 4 and 600 come from?
* Should the module write an sshd drop-in, rather than edit the main file?
  To be decided.
* Should `TMOUT` be made read-only?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-10-31 | Check `ClientAliveInterval 15` and `ClientAliveCountMax 4` (1e5a75b) | 1.0.0 |
| 2024-11-11 | Check `TMOUT=600` (79db4d5) | 1.0.0 |
| 2025-03-10 | Have `configure` set the three values (61450d8) | 2.0.0 |
