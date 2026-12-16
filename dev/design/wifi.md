# SNAC Wi-Fi: Keeping Wi-Fi Drivers Unloaded

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `wifi` (6 of 20 in run order) |
| **Code** | [wifi_config.py](../../src/nilrt_snac/configs/wifi_config.py) |


## Summary

The `wifi` module stops the `cfg80211` and `mac80211` kernel modules, and every module that depends on them, from loading, and tries to unload them if they are loaded.
See the [overview](README.md) for what all modules share.


## Purpose

The file the module writes says "Do not allow WiFi connections".
Why SNAC forbids Wi-Fi isn't recorded.
The `configure` banner warns that a target reached over Wi-Fi loses its connection.


## Configure

1. Unless `/etc/modprobe.d/snac_blacklist.conf` has the exact line `install cfg80211 /bin/true`, append:
   ```text
   # Do not allow WiFi connections
   # We cannot use the blacklist keyword because they will still be loaded
   # when another module depends on them. This will prevent the modules from
   # being loaded along with any modules that depends on them.
   install cfg80211 /bin/true
   install mac80211 /bin/true
   ```
   As the comment says, `install` is used instead of `blacklist`, because a blacklisted module still loads as another module's dependency.
2. Save the file.
   Observed: it is created with mode 0600.
3. Run `rmmod cfg80211 mac80211`, ignoring its exit status.
   The two "is not currently loaded" errors are hidden; any other output, such as a module in use, is printed.


## Verify

`verify` fails (`MISSING:`) if `/etc/modprobe.d/snac_blacklist.conf` doesn't exist, or doesn't have the exact line `install cfg80211 /bin/true`.


## Idempotency and dry run

* The lines are added once.
  Observed: a second `configure` left the file unchanged.
* With `--dry-run`, the file isn't saved and `rmmod` doesn't run.


## Ordering and interactions

None.


## Tests

No tests cover this module.


## Known limitations

* `verify` doesn't check the `mac80211` line, or that the modules are unloaded.
* `rmmod` can't unload a module that is in use, for example by a loaded Wi-Fi driver; it stays loaded until the next boot.


## Open questions

* Why does SNAC forbid Wi-Fi?
  The reason isn't recorded.
* Should `verify` check `lsmod` for the modules?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-08-06 | Keep the Wi-Fi modules from loading, with `install ... /bin/true` rather than `blacklist` (#2, #13) | 1.0.0 |
| 2024-08-09 | Also unload them if they are loaded (fd7b3ca) | 1.0.0 |
| 2026-10-29 | Hide the expected `rmmod` errors (5f7f068) | Unreleased |
