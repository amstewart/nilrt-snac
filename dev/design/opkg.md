# SNAC opkg: Package Manager Settings and Feeds

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `opkg` (2 of 20 in run order) |
| **Code** | [opkg_config.py](../../src/nilrt_snac/configs/opkg_config.py) |


## Summary

The `opkg` module turns on opkg's `autoremove` option, removes the `NI-dist` package feed, and refreshes the package index.
See the [overview](README.md) for what all modules share.


## Purpose

The first implementation (d789393) logged "Removing unsupported package feeds..." before it removed `/etc/opkg/NI-dist.conf`.
Why that feed is unsupported, and why autoremove is turned on, isn't recorded.

Until 3.1.0 the module also removed the `extra` feed from `/etc/opkg/base-feeds.conf`.
It stopped, because NI fully supports that feed (#73).


## Configure

1. Unless `/etc/opkg/snac.conf` has the exact line `option autoremove 1`, append a `# NILRT SNAC configuration opkg runparts. Do not hand-edit.` comment and that line.
2. If `/etc/opkg/NI-dist.conf` exists, remove it with `rm -fv`.
3. Save `/etc/opkg/snac.conf` with mode 0644, so that normal users can run read-only opkg commands (#55).
4. Run `opkg update`, so that the package index matches the remaining feeds, unless `--dry-run` is given.

Observed: a stock 12.0 image has `/etc/opkg/NI-dist.conf`, which defines one feed, `NI-dist`.

With `option autoremove 1`, every later `opkg remove` also removes the packages that were installed only as dependencies of the removed ones.


## Verify

`verify` fails if:

* `/etc/opkg/snac.conf` doesn't exist, or doesn't have the exact line `option autoremove 1` (`MISSING:`);
* `/etc/opkg/NI-dist.conf` exists (`UNSUPPORTED:`).


## Idempotency and dry run

* The option is added once, and removing `NI-dist.conf` again does nothing.
  Observed: a second `configure` left `/etc/opkg/snac.conf` unchanged.
* With `--dry-run`, the file isn't saved, `NI-dist.conf` isn't removed, and `opkg update` is skipped and logged (#106).


## Ordering and interactions

* `opkg` runs second.
  The CLI has already run `opkg update` once; this module runs it again after it changes the feeds.
* [`conflicts`](conflicts.md) runs right after it, so that opkg refuses forbidden packages before the later modules install any (#107).
* [`ntp`](ntp.md) runs before it, so `ntp` is installed with the image's original feeds, including `NI-dist`.
  Every later module installs from the remaining feeds.
* Autoremove applies to the removals that [`graphical`](graphical.md) and [`console`](console.md) make, and to every removal the user makes later.


## Tests

No tests cover this module.


## Known limitations

* `verify` doesn't check which feeds are configured, apart from `NI-dist.conf`; a feed added under another file name isn't detected.


## Open questions

* Why is the `NI-dist` feed unsupported under SNAC?
* Why is autoremove turned on for every opkg operation, rather than passed to the removals that need it?
  [`graphical`](graphical.md) passes `--autoremove` itself.


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-05-02 | Turn on opkg autoremove and remove `/etc/opkg/NI-dist.conf` (d789393) | 0.1.0 |
| 2025-01-14 | Make `/etc/opkg/snac.conf` world-readable (#55) | 2.0.0 |
| 2025-09-19 | Keep the `extra` feed, which NI fully supports (#73) | 3.1.0 |
| 2026-12-16 | Skip `opkg update` under `--dry-run` (#106) | Unreleased |
