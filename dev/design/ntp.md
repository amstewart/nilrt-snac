# SNAC NTP: US Military Time Servers

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `ntp` (1 of 20 in run order) |
| **Code** | [ntp_config.py](../../src/nilrt_snac/configs/ntp_config.py) |


## Summary

The `ntp` module installs `ntp` and points it at the `0.us.pool.ntp.mil` server, in place of NI's `natinst.pool.ntp.org` pool.
See the [overview](README.md) for what all modules share.


## Purpose

The reason for the change isn't recorded.
The first implementation (d789393) logged "Switching ntp servers to US mil.", and the module still does.
The SNAC firewall allows outbound `ntp` and `dns` on the plain network, but not through the WireGuard tunnel (#50, see [firewall.md](firewall.md)).


## Configure

1. Install `ntp`, unless it is installed.
2. In `/etc/ntp.conf`, replace each line that mentions `natinst.pool.ntp.org` with an empty line.
3. Append `server 0.us.pool.ntp.mil iburst maxpoll 16`, unless the file has that exact line.
4. Save the file.
5. Run `/etc/init.d/ntpd restart`, ignoring its exit status.

The module reads `/etc/ntp.conf` before it installs `ntp`.
On a target where `ntp` is already installed, it edits that file and keeps its other lines.
On a target without `ntp`, it starts from an empty file and overwrites the file that the package installs.

Observed on a stock 12.0 image, which doesn't include `ntp`:

* The package's `/etc/ntp.conf` sets `tinker panic 0`, `restrict` access rules for the default and loopback addresses, `driftfile /var/lib/ntp/drift`, and four `natinst.pool.ntp.org` servers.
* After `configure`, `/etc/ntp.conf` holds only the `server 0.us.pool.ntp.mil iburst maxpoll 16` line, with no trailing newline, and has mode 0600.


## Verify

`verify` fails if:

* `ntp` isn't installed (`MISSING:`);
* `/etc/ntp.conf` doesn't have the exact `server 0.us.pool.ntp.mil iburst maxpoll 16` line (`MISSING:`);
* `/etc/ntp.conf` still mentions `natinst.pool.ntp.org` (`FOUND:`).

It doesn't check that `ntpd` runs, or that the clock is synchronized.


## Idempotency and dry run

* The server line is added once.
  Observed: a second `configure` left `/etc/ntp.conf` unchanged.
* Every run restarts `ntpd`.
* With `--dry-run`, the install is only logged, the file isn't saved, and `ntpd` isn't restarted.


## Ordering and interactions

* `ntp` runs first, right after the CLI's `opkg update`.
  It installs `ntp` before the [`opkg`](opkg.md) module removes the `NI-dist` feed.
* The [firewall](firewall.md) allows outbound `ntp` and `dns` on `public-out` only, so the server must be reachable on the plain network.
* The audit log names its files with the local time, which may be wrong until NTP has synchronized the clock.


## Tests

No tests cover this module.


## Known limitations

* On a target without `ntp`, the package's default configuration, including its `restrict` access rules and drift file, is replaced by the single server line.
* The removed NI pool lines leave empty lines behind.
* The server is hard-coded; there is no way to choose another one.
* `verify` passes when `ntpd` isn't running.
  Observed: on the 12.0 VM, `ntpd` crashed at boot (signal 11) with both the SNAC configuration and the package default, and `verify` still passed.


## Open questions

* Why the US military pool, and should deployments outside the US government use another server?
  To be decided.
* Should `configure` read `/etc/ntp.conf` after installing `ntp`, so that the package's default lines are kept?
  To be decided.
* Should `verify` check that `ntpd` runs?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-05-02 | Replace the NI pool with `server 0.us.pool.ntp.mil iburst maxpoll 16` (d789393) | 0.1.0 |
| 2024-08-22 | Remove only the NI pool lines, rather than every `server` line as the bash implementation did (093a687) | 1.0.0 |
| 2024-12-16 | Allow outbound NTP on the plain network (3149d65, #50) | 1.0.0 |
| 2026-11-17 | Match the NI pool hostname literally, not as a regular expression (cc4da27) | Unreleased |
