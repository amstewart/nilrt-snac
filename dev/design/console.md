# SNAC Console: Turning Off Console Output

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `console` (9 of 20 in run order) |
| **Code** | [console_config.py](../../src/nilrt_snac/configs/console_config.py) |


## Summary

The `console` module turns off NILRT's console output setting, and removes the package that holds its UI elements.
See the [overview](README.md) for what all modules share.


## Purpose

Why SNAC turns off console output isn't recorded.
The first implementation (d789393) set `consoleout.enabled` to `False`, with the note that it "requires reboot to take effect".
NILRT later moved the console-out UI elements into `sysconfig-settings-console`, so the module removes that package too (def846f).


## Configure

1. Run `nirtcfg --set section=systemsettings,token=consoleout.enabled,value=False`.
2. Remove `sysconfig-settings-console` with `opkg remove --force-depends`, if it is installed.

Observed on a stock 12.0 image: `consoleout.enabled` is `True` and `sysconfig-settings-console` is installed; after `configure`, the setting is `False` and the package is gone.


## Verify

`verify` fails (`FOUND:`) if:

* `nirtcfg --get section=systemsettings,token=consoleout.enabled` doesn't print `False`;
* `sysconfig-settings-console` is installed.


## Idempotency and dry run

* `nirtcfg --set` runs on every run; removing a package that isn't installed does nothing.
* With `--dry-run`, `nirtcfg` doesn't run, and the removal is only logged.


## Ordering and interactions

* The setting takes effect after the reboot that `configure` asks for.


## Tests

No tests cover this module.


## Known limitations

* `verify` runs `nirtcfg` with `check=True`, so a failing or missing `nirtcfg` raises out of `verify` instead of failing the check.
* `--force-depends` removes the package even if other packages depend on it, and leaves them with a missing dependency.
* Nothing stops a later `opkg install` from bringing the package back as a dependency: the [conflicts IPK](README.md#the-nilrt-snac-conflicts-meta-ipk), which [`conflicts`](conflicts.md) installs, doesn't list it.


## Open questions

* Why does SNAC turn off console output?
  The reason isn't recorded.
* Why is `--force-depends` needed?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-05-02 | Turn off console output with `nirtcfg` (d789393) | 0.1.0 |
| 2024-11-18 | Also remove `sysconfig-settings-console` (def846f) | 1.0.0 |
