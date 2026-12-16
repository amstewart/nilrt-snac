# SNAC tmux: Locking Idle Login Sessions

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `tmux` (11 of 20 in run order) |
| **Code** | [tmux_config.py](../../src/nilrt_snac/configs/tmux_config.py) |


## Summary

The `tmux` module runs interactive login shells inside tmux, and has tmux lock a session after 15 minutes without input.
See the [overview](README.md) for what all modules share.


## Purpose

The module was added to "set lock time to 15 minutes of inactivity" and to "switch shell to tmux on login so inactivity lock can be used" (6279d70, #17).
Where the 15-minute lock comes from isn't recorded.


## Configure

1. Install `tmux`, unless it is installed.
2. If `/usr/share/tmux/conf.d/snac.conf` doesn't exist, create it (mode 0644) with a header comment and `set -g lock-after-time 900`.
3. If `/etc/profile.d/tmux.sh` doesn't exist, create it (mode 0644) with a header comment and:
   ```sh
   if [ "$PS1" ]; then
       parent=$(ps -o ppid= -p $$)
       name=$(ps -o comm= -p $parent)
       case "$name" in (sshd|login) exec tmux ;; esac
   fi
   ```
   An interactive shell started by `sshd` or `login` is replaced by tmux.

Observed on a stock 12.0 image: the `tmux` package's `/etc/tmux.conf` sets `lock-command vlock`, binds `X` to `lock-session`, and sources `/usr/share/tmux/conf.d/*`, which is how the SNAC setting takes effect.
`tmux` pulls in `vlock`, which asks for the user's password to unlock.


## Verify

`verify` fails (`MISSING:`) if:

* `tmux` isn't installed;
* `/usr/share/tmux/conf.d/snac.conf` doesn't exist, or doesn't have the exact line `set -g lock-after-time 900`;
* `/etc/profile.d/tmux.sh` doesn't exist, or doesn't contain `exec tmux`.


## Idempotency and dry run

* Content goes only into a file that doesn't exist; an existing file keeps its content.
  Both files are still saved on every run, with mode 0644.
  Observed: a second `configure` left the content of both files unchanged.
* With `--dry-run`, the install is only logged and the files aren't saved.


## Ordering and interactions

* [`ssh`](ssh.md) sets `TMOUT=600` in `/etc/profile.d/tmout.sh`, which ends idle shells after 10 minutes.
  How that timeout and the 15-minute tmux lock are meant to work together isn't recorded.


## Tests

No tests cover this module.


## Known limitations

* Only shells whose parent is `sshd` or `login` start tmux.
  A command run over SSH, such as `ssh target sh`, gets no tmux and no lock.
* Because the module only creates missing files, a hand-edited file that still passes `verify` is kept, whatever else it contains.


## Open questions

* Where does the 15-minute lock come from?
* How should the lock interact with the `TMOUT` shell timeout from [`ssh`](ssh.md)?


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-09-06 | Run login shells in tmux, locked after 15 minutes idle (#17) | 1.0.0 |
| 2024-09-20 | Make the tmux files world-readable (ffcaeff) | 1.0.0 |
