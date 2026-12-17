# SNAC Configuration: Overview

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Applies to** | nilrt-snac after 3.2.0, including the `[Unreleased]` changes; NI Linux RT 12.x |
| **Code** | [src/nilrt_snac/](../../src/nilrt_snac/) |


## Summary

SNAC is the Secured, Network-Attached Configuration of an NI Linux RT (NILRT) target.
It is a generally hardened configuration, which can help satisfy NIST SP 800-171.
It doesn't attempt to fully satisfy that or any other set of security requirements.
`nilrt-snac` is a root-only CLI that runs on the target.
`nilrt-snac configure` puts the target into SNAC, and `nilrt-snac verify` checks that it is still in it.

Each hardened area is a **config module**.
The modules run in a fixed order, and each one can be switched off in `/etc/snac/snac.conf`.
This document covers what the modules share; each module has its own document, listed in [Modules](#modules).

The descriptions here come from the code, the tests, the [changelog](../../CHANGELOG.md) and the git history.
Where those don't record why something is done, the doc says so under [Open questions](#open-questions).
Statements marked "observed" were checked on an NI Linux RT 12.0 (27.0.0d183) x64 QEMU VM, with `configure` run as root.


## Who runs it

* A system maintainer runs `configure` once, as root, while deploying the target.
  It needs the NI package feeds, or offline feeds that are served over HTTPS or through NI Hardware Manager's SSH connection (see [firewall.md](firewall.md)).
* A maintainer or auditor runs `verify` at any time afterwards.
  It also needs root.
* Users install the tool from the NILRT feeds (`opkg install nilrt-snac`) or from source ([README](../../README.md)).
* The changelog names three roles: System Maintainers (root), Auditors (the `adm` group) and Admins (the `sudo` group).


## CLI flow

[`__main__.py`](../../src/nilrt_snac/__main__.py) implements the CLI.

```mermaid
flowchart TD
    A["parse arguments"] --> B{"--version, or no command?"}
    B -- yes --> Z["print and exit"]
    B -- no --> C["if the audit log is enabled: check for root, then open the log"]
    C --> D["prerequisite checks"]
    D --> E{"command"}
    E -- configure --> F["warning banner and consent prompt"]
    F --> G["opkg update, unless --dry-run"]
    G --> H["read /etc/snac/snac.conf"]
    H --> I["configure each enabled module, in order"]
    I --> J["print the reboot notice"]
    E -- verify --> K["read /etc/snac/snac.conf"]
    K --> L["verify each enabled module, in order"]
    L --> M{"all passed?"}
    M -- no --> N["exit 129"]
```

1. **Import.**
   Importing [`opkg.py`](../../src/nilrt_snac/opkg.py) creates the `opkg_helper` singleton, which runs `opkg list-installed` on NILRT.
   Modules ask it whether a package is installed, and install and remove packages through it.
2. **Arguments.**
   `-v` turns on debug output, and `-n`/`--dry-run` applies to both commands.
   Both are global options, so they go before the command (`nilrt-snac --dry-run configure`).
   `configure` takes `-y`/`--yes`, `--audit-email` and `--no-log`; `verify` takes `--log`; both take `--force`.
3. **Audit log.**
   If the log is enabled, which it never is under `--dry-run` (see [Audit log](#audit-log)), `main()` checks that the effective UID is root, and then opens the log, before the prerequisite checks.
   Only root can create the log, so a normal user's run fails there with exit code 128, before the log is created (#105).
4. **Prerequisites** ([`pre_reqs.py`](../../src/nilrt_snac/pre_reqs.py)):
   * the effective UID is root;
   * the target is in runmode, that is `/etc/natinst/safemode` doesn't exist;
   * `/etc/os-release` has `ID=nilrt` and a `VERSION_ID` from `MIN_OS_VERSION` (12.0, inclusive) to `MAX_OS_VERSION` (13.0, exclusive).

   They run inside the log, so their failures are recorded in it; with the log open, the root check runs a second time.
   `--dry-run` skips the root and runmode checks, but not the OS check.
   `--force` turns a failed OS check into a warning; it doesn't override the other two (#101).
5. **configure:**
   1. prints a warning that the change is irreversible, and that a target reached over Wi-Fi loses its connection;
   2. asks for consent, unless `-y` is given, and exits 0 if the answer isn't yes;
   3. runs `opkg update`, unless `--dry-run` is given;
   4. reads `/etc/snac/snac.conf`;
   5. runs `configure()` of each enabled module, in `CONFIGS` order;
   6. tells the user to reboot (#108).
6. **verify:**
   1. reads `/etc/snac/snac.conf`;
   2. runs `verify()` of each enabled module, in `CONFIGS` order, even after one fails;
   3. exits 129 if any module failed.
7. **Errors.**
   `main()` logs a `SNACError` that the root check, the opening of the audit log, the prerequisite checks or the command raise, and exits with its code (#105).
   Any other exception escapes with a traceback and exit code 1.

`configure` makes the changes, and the reboot applies them.
Some changes, such as the `/var/log` permissions that [auditd](auditd.md) sets, only take effect at boot, so `verify` fails until the target has rebooted.

### Exit codes

`Errors` in [`__init__.py`](../../src/nilrt_snac/__init__.py) defines them.

| Code | Name | Meaning |
|---|---|---|
| 0 | `EX_OK` | Success, or `configure` declined at the prompt |
| 1 | `EX_ERROR` | Unexpected error, including any uncaught exception |
| 2 | `EX_USAGE` | No command, a bad argument, or a bad `/etc/snac/snac.conf` |
| 128 | `EX_BAD_ENVIRONMENT` | A prerequisite check failed |
| 129 | `EX_CHECK_FAILURE` | `verify` found the target out of SNAC |
| 130 | (none) | Interrupted with Ctrl-C; Python's status for an uncaught `KeyboardInterrupt` |


## Module contracts

Each module subclasses `BaseConfig` in [`base_config.py`](../../src/nilrt_snac/configs/base_config.py), and has a name and two methods.
[AGENTS.md](../../AGENTS.md#writing-a-config-module) gives the rules for writing one; this section describes what the CLI relies on.

### `configure(args)`

* **Idempotent.**
  Running `configure` again must leave the target as one run does.
  Modules guard their additions and replacements with a check (`contains()`, `contains_exact()` or `exists()`), and install packages only if they are missing.
  They still save their files, and rerun commands such as service restarts, on every run.
  Observed: a second `configure` on a configured target left the content of every file that the modules edit unchanged.
* **Honors `--dry-run`.**
  `ConfigFile.save()` doesn't write, state-changing commands are skipped, and `opkg_helper` only logs the installs and removals.
  `opkg_helper` still records them in its package list, so later modules see the simulated state.
  The CLI also skips `opkg update`, and writes no audit log (#106).
* **Not transactional.**
  `configure` stops at the first module that raises, and keeps the changes that the earlier modules made.
  Fix the cause and run `configure` again; that is safe because the modules are idempotent.
* **Audited.**
  Most state-changing commands run through `run_with_logging()` in [`log.py`](../../src/nilrt_snac/log.py), so their output reaches the console and the audit log.
  The exceptions are `opkg update`, whose output is discarded; the AIDE baseline rebuild, which runs in the background (see [aide.md](aide.md)); and commands that handle secrets, such as WireGuard key generation, so that the secrets reach neither.
  `ConfigFile.save()` logs the contents of each file it saves at debug level, unless the module passes `log_contents=False`; only the [auditd](auditd.md) email script, which may contain the SMTP password, does so (#103).

### `verify(args) -> bool`

* **Read-only.**
  It must not change the system.
  Observed: `verify` on a configured target changed none of the files that the modules edit.
* **Keeps checking.**
  It logs each failure with `logger.error()`, using the prefixes `MISSING:`, `FOUND:`, `ERROR:` or `UNSUPPORTED:`, checks the rest, and returns `False`.
  The CLI runs every module even after one fails, and then exits 129.
* **Doesn't raise.**
  An exception that escapes `verify()` aborts the run with a traceback and exit code 1, instead of reporting a failed check (#97).

Some modules don't meet these rules yet; their docs list the gaps under "Known limitations".


## Module switches

`/etc/snac/snac.conf` turns modules off for both `configure` and `verify` (#74).

```ini
[modules]
ssh = disabled
usbguard = enabled
```

* Each key is a module name from the [Modules](#modules) table; each value is `enabled` or `disabled`.
  Keys and values are case-insensitive.
* A `#` after whitespace starts an inline comment, so a line of the example file can be uncommented as it is (c76110a).
* A module that isn't listed is enabled.
  So is every module when the file doesn't exist, or when it has no `[modules]` section; the latter logs a warning.
* An unknown name, a bad value or a file that `configparser` can't parse is an error, with exit code 2.
  A value with a stray `%` raises an uncaught interpolation error instead, with exit code 1.
  `configure` reads the file after the consent prompt and `opkg update`, so it reports these errors only then.
* A disabled module is skipped, and an info message is logged.
  Disabling a module doesn't undo what an earlier `configure` did.
* nilrt-snac doesn't create the file.
  `make install` installs an example with every module commented out as `$(docdir)/nilrt-snac/snac.conf.example` (#76).


## Audit log

[`log.py`](../../src/nilrt_snac/log.py) copies the console output of each run to a file, for review after the fact (#78).

* **When:** `configure` logs unless `--no-log` is given; `verify` logs only with `--log`.
  A dry run never logs: `configure` logs that no log is written, and `verify --log` warns that `--log` is ignored (#106).
* **Who:** only root can create the log, so `main()` checks for root before it opens the log, and a normal user's run fails with exit code 128 (#105).
* **Where:** `/var/log/nilrt-snac/<command>-<YYYYmmdd>-<HHMMSS>-<microseconds>.log`, in local time.
  The directory is `0750 root:adm` and each file is `0640 root:adm`, so the `adm` group (Auditors) can read the logs.
  A file is created exclusively; if the name exists, the tool retries up to 5 times, 1 second apart.
* **What:** everything written to stdout and stderr: `print()` output, logger output, and the output of commands run through `run_with_logging()`.
  A header records the time, the command line, the user and UID, the hostname, and the Python and platform versions.
  A footer records the end time and the exit code (#98).
* **Kept:** `make uninstall` leaves the logs in place.
  nilrt-snac doesn't rotate or remove them.


## Install layout

The [Makefile](../../Makefile) installs files directly; [pyproject.toml](../../pyproject.toml) is only for developer installs.
`prefix` defaults to `/usr/local`.

| Path | Mode | Content |
|---|---|---|
| `$(sbindir)/nilrt-snac` | 0755 | [nilrt-snac.sh](../../src/nilrt-snac.sh), a bash wrapper that runs `python3 -P -B -m nilrt_snac` with `$(libdir)/nilrt-snac` on `PYTHONPATH` |
| `$(libdir)/nilrt-snac/nilrt_snac/` | | The Python package |
| `$(libdir)/nilrt-snac/nilrt_snac-<version>.dist-info/` | | Minimal package metadata, so that `importlib.metadata` finds the version |
| `$(libdir)/nilrt-snac/tests/integration/` | | The integration tests, so they can run on a target (`make installcheck`) |
| `$(libdir)/nilrt-snac/tests/system/` | | The system test harnesses; NI's acceptance tests run `remote-test-firewall.sh` from here (#117) |
| `$(datarootdir)/nilrt-snac/nilrt-snac-conflicts.ipk` | 0644 | The [conflicts meta-IPK](#the-nilrt-snac-conflicts-meta-ipk) |
| `$(docdir)/nilrt-snac/` | 0444 | `LICENSE`, `README.md` and `snac.conf.example` |
| `/etc/wireguard/wglv0.conf` | 0660 | The `wglv0` interface (see [wireguard.md](wireguard.md)) |
| `/etc/init.d/ni-wireguard-labview` | 0754 | Brings `wglv0` up and down |
| `/usr/lib/firewalld/services/ni-orb-rpc-server.xml` | 0644 | firewalld service for the NI ORB RPC server, tcp/43973 (see [firewall.md](firewall.md)) |
| `$(datarootdir)/niroco.d/x-niroco-static-port.ini` | 0644 | Pins niroco to tcp/55184, so that the firewall can allow it |

* The WireGuard and firewalld files always go under `/etc` and `/usr/lib`, whatever the `prefix`.
* `SNAC_DATA_DIR` in `__init__.py` points three directories above the package, at `$(prefix)/share/nilrt-snac`, so it assumes that `$(libdir)` is `$(prefix)/lib`.
* `make uninstall` removes the installed files, and also the WireGuard key files that `configure` generates (`/etc/wireguard/wglv0.*`).
  It keeps the audit logs.

### The nilrt-snac-conflicts meta-IPK

`nilrt-snac-conflicts` is an empty package that conflicts with packages SNAC forbids, so that opkg can't reinstall them as dependencies of other packages (08aec82).
Its [control file](../../src/nilrt-snac-conflicts/control) lists `ni-auth (<< 27.1.0)` and `niacctbase-sudo`.
`make all` builds it, which needs `ar` from binutils.

The removed `niauth` module installed it, after removing `ni-auth` and `niacctbase-sudo` (3812a44).
Since #107, the [`conflicts`](conflicts.md) module installs it again, right after `opkg`, and `verify` fails if it isn't installed.
Unlike `niauth`, it doesn't remove the conflicting packages.


## Modules

`CONFIGS` in [`configs/__init__.py`](../../src/nilrt_snac/configs/__init__.py) lists the modules in the order they run.
The name is the module's key in `/etc/snac/snac.conf`.

| # | Name | Purpose | Doc |
|---|---|---|---|
| 1 | `ntp` | Point NTP at `0.us.pool.ntp.mil` instead of the NI pool | [ntp.md](ntp.md) |
| 2 | `opkg` | Turn on opkg autoremove and drop the `NI-dist` feed | [opkg.md](opkg.md) |
| 3 | `conflicts` | Install the `nilrt-snac-conflicts` meta-IPK, so that opkg refuses forbidden packages | [conflicts.md](conflicts.md) |
| 4 | `wireguard` | Set up the `wglv0` WireGuard endpoint for legacy NI traffic | [wireguard.md](wireguard.md) |
| 5 | `cryptsetup` | Install `cryptsetup` | [cryptsetup.md](cryptsetup.md) |
| 6 | `wifi` | Stop the Wi-Fi kernel modules from loading | [wifi.md](wifi.md) |
| 7 | `faillock` | Lock accounts after failed logins (PAM faillock) | [faillock.md](faillock.md) |
| 8 | `graphical` | Turn off the embedded UI and remove the X11 and graphical packages | [graphical.md](graphical.md) |
| 9 | `console` | Turn off console output and remove its settings package | [console.md](console.md) |
| 10 | `sysapi` | Install the NI System API SSH CLI | [sysapi.md](sysapi.md) |
| 11 | `tmux` | Run login shells in tmux, locked after 15 minutes idle | [tmux.md](tmux.md) |
| 12 | `pwquality` | Enforce password complexity and history | [pwquality.md](pwquality.md) |
| 13 | `ssh` | Set the sshd keepalive and the shell idle timeout | [ssh.md](ssh.md) |
| 14 | `sudo` | Make sudo ask for the password every time | [sudo.md](sudo.md) |
| 15 | `firewall` | Allow only listed traffic in and out; legacy NI services only through the tunnel | [firewall.md](firewall.md) |
| 16 | `auditd` | Install auditd, and restrict `auditd.conf` and `/var/log` | [auditd.md](auditd.md) |
| 17 | `syslog` | Keep logs across reboots, and let logrotate rotate under `/var/log` | [syslog.md](syslog.md) |
| 18 | `usbguard` | Verify USBGuard, if the user installed it | [usbguard.md](usbguard.md) |
| 19 | `clamav` | Verify ClamAV, if the user installed it | [clamav.md](clamav.md) |
| 20 | `aide` | Install AIDE, and rebuild its baseline after the other modules | [aide.md](aide.md) |

### The firewall module

[firewall.md](firewall.md) is the design for coexisting with the NI firewall drop-ins; its Background and Design sections describe what the firewall module configures and verifies.
These points aren't covered there:

* **Idempotency.**
  Every run resets firewalld with `firewall-offline-cmd --reset-to-defaults` and builds the zones and policies again, so the result doesn't depend on earlier runs.
  Observed: a second `configure` left the zone and policy files unchanged.
* **Dry run.**
  With `--dry-run`, the package installs are only logged, and `configure` returns before it changes firewalld.
* **Starting firewalld.**
  `configure` sets `firewall.enabled` to `True` in `ni-rt.ini`, starts firewalld if it isn't running, and waits up to 30 seconds for it to answer.
* **Tests.**
  [test_firewall_config.py](../../tests/integration/test_firewall_config.py) covers `configure` and the `verify` checks, and [remote-test-firewall.sh](../../tests/system/remote-test-firewall.sh) tests a firewalld configuration in network namespaces.

### Order

The code records two ordering reasons:

* `conflicts` runs right after `opkg`, before the modules that install packages, so that opkg refuses forbidden packages from then on (#107).
* `aide` runs last, so that the baseline it rebuilds includes every other module's changes (#102).

Other dependencies between modules, found in the code:

* `firewall` binds `wglv0` (from `wireguard`) to zone `work`, and allows the `wireguard` service on the plain network.
* `syslog` adds `su root adm` to the logrotate configuration, because `auditd` makes `/var/log` group-writable (3d1aa8a).
* `opkg` runs `opkg update` again after it changes the feeds, so the modules after it install from the remaining feeds.
  `ntp` runs before it, with the image's original feeds.
* `opkg` turns on autoremove before `graphical` and `console` remove packages.
* Every package install or removal runs opkg's `post_invoke` hooks, such as AIDE's re-baseline and `ni-firewall-apply` (observed).


## Known limitations

* **Dry run prompts.**
  Without `-y`, [`auditd`](auditd.md) asks for an email address under `--dry-run` too, if it has no valid one.
* **No undo.**
  There is no command to leave SNAC, and `configure` doesn't back up the files it edits.
* **New file modes.**
  `ConfigFile` creates a file that doesn't exist with mode 0600, unless the module sets another.
  Observed: `/etc/ntp.conf`, `/etc/modprobe.d/snac_blacklist.conf` and `/etc/sudoers.d/snac` end up 0600.
* **Text matching.**
  Most checks search a file for a pattern or an exact line, without parsing it.
  They can match a comment, and they don't see a setting that another file overrides.
* **Owner checks.**
  The owner, group and mode checks that `auditd`, `syslog` and `usbguard` use raise, instead of failing, if the file is missing.
* **Forbidden packages.**
  The conflicts IPK lists only `ni-auth (<< 27.1.0)` and `niacctbase-sudo`, so nothing stops opkg from reinstalling the packages that [`graphical`](graphical.md) and [`console`](console.md) remove.
* **Wrapper quoting.**
  The wrapper passes `$@` unquoted, so an argument that contains spaces is split.


## Open questions

* Should the conflicts IPK also list the packages that `graphical` and `console` remove?
  To be decided (raised in #107).
* Should `configure` read `snac.conf` before the consent prompt, so that a bad file fails early?
* Should nilrt-snac rotate or limit its audit logs?


## Decisions

Each module doc has its own table.
**From** is the first release that includes the decision: the one the changelog names, or else the first release tag that contains the commit.

| Date | Decision | From |
|---|---|---|
| 2024-05-02 | Root-only tool that refuses to run in safemode, with a `configure` command behind a consent prompt (d789393, 8551ff8, 8baaf42) | 0.1.0 |
| 2024-07-24 | Ship the `nilrt-snac-conflicts` meta-IPK (#5) | 0.1.1 |
| 2024-08-22 | Reimplement in Python with only the standard library, one class per config module, and add `verify`, which checks without changing the system (#15, AB#2831708) | 1.0.0 |
| 2025-09-19 | Module switches in `/etc/snac/snac.conf` (#74) | 3.1.0 |
| 2025-10-17 | Audit log in `/var/log/nilrt-snac`, on by default for `configure` and off for `verify` (#78) | 3.1.0 |
| 2026-10-29 | Drop the `niauth` module; NILRT no longer uses `ni-auth` for PAM (3812a44) | Unreleased |
| 2026-12-15 | Refuse to run outside NI Linux RT 12.x unless `--force` is given (#101) | Unreleased |
| 2026-12-16 | Run `aide` last (#102) | Unreleased |
| 2026-12-16 | SNAC is a generally hardened configuration that can help satisfy NIST SP 800-171; it doesn't attempt to fully satisfy any set of security requirements | All versions |
| 2026-12-16 | Install the `nilrt-snac-conflicts` IPK again, from a `conflicts` module that runs right after `opkg` (#107) | Unreleased |
| 2026-12-16 | Drop "no password" from the reboot notice (#108) | Unreleased |
| 2026-12-16 | A dry run skips `opkg update` and the audit log (#106) | Unreleased |
| 2026-12-16 | Check for root before opening the audit log (#105) | Unreleased |
| 2026-12-16 | The source tarball installs the same files as a git checkout; `make install` doesn't install the unit tests, which run from the source tree (#109) | Unreleased |
| 2026-12-17 | `make install` installs `tests/system` again, for NI's acceptance tests (#117) | Unreleased |
| 2026-12-16 | A `#` after whitespace starts an inline comment in `snac.conf` (c76110a) | Unreleased |
