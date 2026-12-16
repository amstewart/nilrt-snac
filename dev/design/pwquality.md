# SNAC pwquality: Password Complexity and History

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `pwquality` (12 of 20 in run order) |
| **Code** | [pwquality_config.py](../../src/nilrt_snac/configs/pwquality_config.py) |


## Summary

The `pwquality` module makes PAM check new passwords for complexity with `pam_pwquality`, and stops users from reusing their last 5 passwords.
See the [overview](README.md) for what all modules share.


## Purpose

The module was added to remember 5 passwords and to enforce password complexity, using the installed `pwquality.conf` for the rules (6a09d4b).
Where those choices come from isn't recorded.


## Configure

1. Install `libpwquality`, unless it is installed.
2. Create an empty `/etc/security/opasswd` (mode 0600), if it doesn't exist.
   `pam_unix` stores the old passwords there for `remember`; without the file, non-root users can't change their passwords (ff6ccd6).
3. Unless `/etc/pam.d/common-password` contains `remember=5`, append ` remember=5` to each line that matches `password.*pam_unix.so`.
4. Unless the file has a line that matches `password.*requisite.*pam_pwquality.so.*retry=3`, insert this before the line that contains `here are the per-package modules`:
   ```text
   # check for password complexity
   password	requisite	pam_pwquality.so retry=3
   ```
   The check goes before `pam_unix`: placed at the end of the stack, it let a password change succeed even when the new password failed the check (fface07).
5. Save `common-password`.

Observed on a stock 12.0 image, after `configure`:

```text
# check for password complexity
password	requisite	pam_pwquality.so retry=3
# here are the per-package modules (the "Primary" block)
password	[success=1 default=ignore]	pam_unix.so nullok sha512 remember=5
```

The complexity rules are those of `libpwquality`'s `/etc/security/pwquality.conf`; SNAC doesn't change them.


## Verify

`verify` fails (`MISSING:`) if:

* `libpwquality` isn't installed;
* `common-password` doesn't contain `remember=5`;
* `common-password` has no line that matches `password.*requisite.*pam_pwquality.so.*retry=3`.


## Idempotency and dry run

* Both edits are guarded, so they are made once.
  Observed: a second `configure` left `common-password` and `opasswd` unchanged.
* With `--dry-run`, the install is only logged and no file is saved.


## Ordering and interactions

* [`faillock`](faillock.md)'s package edits `common-auth`, not `common-password`.


## Tests

No tests cover this module.


## Known limitations

* The `pam_pwquality` line is inserted relative to a comment in NILRT's `common-password`.
  If that comment is missing, `configure` silently adds nothing, and `verify` fails.
* The checks search the whole file, so a comment that contains `remember=5` passes, and `verify` doesn't check that `pam_pwquality` comes before `pam_unix`.
* `verify` doesn't check that `/etc/security/opasswd` exists.
* By default `pam_pwquality` only warns root, rather than refusing a weak password (`enforce_for_root`, pam_pwquality(8)); SNAC doesn't change that.


## Open questions

* Where do the history of 5 and the 3 retries come from?
* Should SNAC set the complexity rules in `pwquality.conf`, rather than rely on the package defaults?
  To be decided.


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-08-20 | Remember 5 passwords, and check complexity with `pam_pwquality` (6a09d4b) | 1.0.0 |
| 2024-09-18 | Install `libpwquality` (3a6de1e) | 1.0.0 |
| 2024-10-02 | Run `pam_pwquality` before `pam_unix` (fface07) | 1.0.0 |
| 2024-10-24 | Create `/etc/security/opasswd` (#35) | 1.0.0 |
