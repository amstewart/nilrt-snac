# SNAC Graphical: Removing the Graphical UI

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `graphical` (8 of 20 in run order) |
| **Code** | [graphical_config.py](../../src/nilrt_snac/configs/graphical_config.py) |


## Summary

The `graphical` module turns off the embedded UI and removes the X11 and NI graphical package groups, with the packages that only they needed.
See the [overview](README.md) for what all modules share.


## Purpose

The module's docstring says it deconfigures "the X11, embedded UI, and other components that are useful only when using the graphical UI".
Why SNAC forbids the graphical UI isn't recorded.


## Configure

1. Run `nirtcfg --set section=systemsettings,token=ui.enabled,value=False`.
2. Remove `packagegroup-ni-graphical`, then `packagegroup-core-x11`, each with `opkg remove --autoremove`, if they are installed.

Observed on a stock 12.0 image: removing the two groups removed 338 packages, 194 of them not counting the `-lic` license packages.
They include the X server, XFCE, GTK and fonts, and also `packagegroup-ni-xfce` and `sysconfig-settings-ui`.


## Verify

`verify` fails if any of these packages is installed:

* `packagegroup-ni-graphical`
* `packagegroup-core-x11`
* `packagegroup-ni-xfce`
* `sysconfig-settings-ui`

It logs "Found forbidden package installed: <package>", without one of the standard prefixes.
It doesn't check `ui.enabled`.


## Idempotency and dry run

* Removing a package that isn't installed does nothing, apart from the "Removing IPK" log line.
  `nirtcfg --set` runs on every run.
* With `--dry-run`, `nirtcfg` doesn't run, and the removals are only logged.


## Ordering and interactions

* [`opkg`](opkg.md) runs earlier and turns on autoremove for every removal.
* [`conflicts`](conflicts.md) runs earlier too, but its IPK doesn't list the graphical packages.
* Each removal runs opkg's `post_invoke` hooks, including AIDE's re-baseline; [`aide`](aide.md) rebuilds the baseline again at the end.


## Tests

No tests cover this module.


## Known limitations

* `verify` doesn't check that `ui.enabled` is false.
* Nothing stops a later `opkg install` from bringing the packages back as dependencies: the [conflicts IPK](README.md#the-nilrt-snac-conflicts-meta-ipk), which [`conflicts`](conflicts.md) installs, lists only `ni-auth (<< 27.1.0)` and `niacctbase-sudo`.
* Autoremove also takes out packages the user installed that only these groups needed; the list depends on the image.


## Open questions

* Why does SNAC forbid the graphical UI?
  The reason isn't recorded.
* Should `verify` check `ui.enabled`?
* Should the conflicts IPK list the graphical packages (raised in #107)?
  The commit that added it (08aec82) named xserver as an example of a prohibited package.


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-05-02 | Remove the X11 stack: `packagegroup-core-x11` and `packagegroup-ni-xfce` (d789393) | 0.1.0 |
| 2024-11-18 | Also remove `packagegroup-ni-graphical`, and turn off the embedded UI (#44, #45) | 1.0.0 |
