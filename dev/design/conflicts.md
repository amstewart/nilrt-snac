# SNAC conflicts: Blocking Forbidden Packages

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `conflicts` (3 of 20 in run order) |
| **Code** | [conflicts_config.py](../../src/nilrt_snac/configs/conflicts_config.py) |


## Summary

The `conflicts` module installs the `nilrt-snac-conflicts` meta-package, whose `Conflicts:` field keeps opkg from installing packages that SNAC forbids.
See the [overview](README.md) for what all modules share, and for how the package is built and installed ([The nilrt-snac-conflicts meta-IPK](README.md#the-nilrt-snac-conflicts-meta-ipk)).


## Purpose

The package conflicts with packages that SNAC forbids, so that opkg refuses to install them again, for example as dependencies of other packages.
Its [control file](../../src/nilrt-snac-conflicts/control) lists them:

```text
Conflicts: ni-auth (<< 27.1.0), niacctbase-sudo
```

The removed `niauth` module was the only installer of the package, so `configure` stopped installing it, and `verify` didn't check for it.
The module restores that (c07b111, #107).
The commit records that the conflicts are historic, and that neither package is in the NILRT 12.0 feeds.


## Configure

1. If `nilrt-snac-conflicts` is installed, do nothing.
   The module checks the package name itself, because `opkg_helper.install()` only checks the string it is given, which is the IPK's path.
2. Otherwise, install `$(datarootdir)/nilrt-snac/nilrt-snac-conflicts.ipk` (`SNAC_DATA_DIR`) with `opkg install`, through `run_with_logging()`.
3. If opkg fails, raise a `SNACError` with exit code 1, instead of a traceback:

   ```text
   Failed to install nilrt-snac-conflicts (opkg exit code <code>); see the opkg output above for the cause. If opkg reports that it conflicts with installed packages, remove those packages, then run 'nilrt-snac configure' again.
   ```

   The commit names installed conflicting packages as the usual cause.
   `configure` stops there, and keeps the changes that `ntp` and `opkg` made.

The module doesn't list the conflicts itself, so that the control file stays the only list of them.
It doesn't remove the conflicting packages, as the `niauth` module did.


## Verify

`verify` fails (`MISSING:`) if `nilrt-snac-conflicts` isn't installed.


## Idempotency and dry run

* The IPK is installed only if the package isn't installed, so a second `configure` does nothing.
* With `--dry-run`, the install is only logged.


## Ordering and interactions

* `conflicts` runs right after [`opkg`](opkg.md), before the modules that install packages, so that opkg refuses forbidden packages from then on.
  Only [`ntp`](ntp.md) and `opkg` run before it.
* [`sudo`](sudo.md): the IPK conflicts with `niacctbase-sudo`, which the removed `niauth` module removed.
* [`graphical`](graphical.md) and [`console`](console.md) remove packages that the IPK doesn't list, so opkg can still reinstall them.
* `conflicts = disabled` in `/etc/snac/snac.conf` skips the module in both `configure` and `verify`.


## Tests

[test_conflicts_config.py](../../tests/unit/test_conflicts_config.py) covers installing the IPK when the package is missing, skipping it when installed, `--dry-run`, the error when opkg refuses, the `Conflicts:` list in the control file, both `verify` results, the run order, and the module's name in `snac.conf`.


## Known limitations

* The IPK lists only `ni-auth (<< 27.1.0)` and `niacctbase-sudo`; it doesn't cover the packages that `graphical` and `console` remove.
* `verify` checks only that the package is installed, not its version or its `Conflicts:` list.
* If a conflicting package is installed, the user must remove it; the module only reports opkg's failure.


## Open questions

* Should the IPK also list the packages that [`graphical`](graphical.md) and [`console`](console.md) remove?
  To be decided (raised in #107).


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-07-24 | Ship the `nilrt-snac-conflicts` meta-IPK (#5) | 0.1.1 |
| 2026-12-16 | Install it again from a `conflicts` module that runs right after `opkg`, and fail `verify` if it isn't installed (c07b111, #107) | Unreleased |
| 2026-12-16 | Keep the control file the only list of conflicts, and don't remove conflicting packages; fail with an error that points to the opkg output instead (c07b111, #107) | Unreleased |
