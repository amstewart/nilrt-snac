# AGENTS.md

Instructions for AI agents working in this repository.

`nilrt-snac` is a root-only CLI that puts an NI Linux RT (NILRT) target into a Secured, Network-Attached Configuration (SNAC) (`configure`), or checks that it is in one (`verify`).
It runs on the target, never on your development machine (see [Build and test](#build-and-test)).
`configure` irreversibly changes the system: it installs and removes packages, rewrites config files, and resets the firewall.

Read these before making non-trivial changes:

* [README.md](README.md): what the tool does and how users run it.
* [CONTRIBUTING.md](CONTRIBUTING.md): build, test, DCO sign-off.
* [dev/MAINTENANCE.md](dev/MAINTENANCE.md): versioning and releases.
* [dev/conventions/python.md](dev/conventions/python.md): Python conventions, such as declaring each module's public names in `__all__`, and formatting and linting.
* [dev/conventions/makefiles.md](dev/conventions/makefiles.md): Makefile conventions, such as indenting with tabs.
* [dev/design/](dev/design/README.md): design docs.
  The [overview](dev/design/README.md) covers the whole SNAC configuration and links one doc per config module; read a module's doc before changing it (e.g. [firewall.md](dev/design/firewall.md) for `firewall_config.py`).


## Glossary

* **runmode / safemode**: NILRT boot modes. The tool refuses to run in safemode (`/etc/natinst/safemode` exists).
* **opkg / IPK feeds**: NILRT's package manager and package repositories.
* **`nirtcfg`**: NILRT tool that reads and writes system settings in `ni-rt.ini`.
* **`wglv0`**: the WireGuard interface SNAC sets up so legacy NI traffic between the host and the target runs through a tunnel.
* **cRIO**: a typical, slow NILRT target. Each `firewall-cmd` call costs about a second on one, so batch queries.


## Layout

* [src/nilrt_snac/\_\_main\_\_.py](src/nilrt_snac/__main__.py): CLI (argparse), `configure` and `verify` loops, and the `/etc/snac/snac.conf` module switches.
* [src/nilrt_snac/configs/](src/nilrt_snac/configs/): one module per hardened subsystem (`ssh_config.py`, `firewall_config.py`, ...).
  [`CONFIGS`](src/nilrt_snac/configs/__init__.py) lists them in the order they run.
* [src/nilrt_snac/configs/config_file.py](src/nilrt_snac/configs/config_file.py): `ConfigFile` and `EqualsDelimitedConfigFile`, the read/modify/save helpers every module uses.
* [src/nilrt_snac/opkg.py](src/nilrt_snac/opkg.py): the `opkg_helper` singleton.
  It runs `opkg list-installed` at import time on NILRT; elsewhere it only warns and starts with an empty package list.
* [src/nilrt_snac/log.py](src/nilrt_snac/log.py): `run_with_logging()` and `logging_context()`, which tee stdout and stderr to `/var/log/nilrt-snac/`.
* [src/nilrt_snac/pre_reqs.py](src/nilrt_snac/pre_reqs.py): root, runmode and supported-OS checks.
  The supported NILRT versions are `MIN_OS_VERSION` and `MAX_OS_VERSION`; `--force` overrides only the OS check.
* [src/nilrt_snac/\_\_init\_\_.py](src/nilrt_snac/__init__.py): `SNACError` and the `Errors` exit codes.
* [src/](src/): the Python package, and the installed non-Python files: the [nilrt-snac.sh](src/nilrt-snac.sh) bash wrapper (installed as `nilrt-snac`), the `snac.conf` example, WireGuard and firewalld files, and the `nilrt-snac-conflicts` meta-IPK.
* [tests/unit/](tests/unit/): pytest suite of pure Python logic, run from the source tree on any system by `make check` and by CI.
* [tests/integration/](tests/integration/): pytest suite, installed alongside the package so it can run on a target.
* [tests/system/](tests/system/): manual harnesses, not run by CI.
  [configure-verify.sh](tests/system/configure-verify.sh) installs the working tree on a NILRT target over SSH, runs `configure`, reboots the target and runs `verify` (see [CONTRIBUTING.md](CONTRIBUTING.md#system-test)).
  The others are a firewalld network-namespace test and a Windows-host WireGuard fixture.
  `make install` installs them, because NI's acceptance tests run `remote-test-firewall.sh` on the target, from the installed tree.
  See [Choosing a test suite](#choosing-a-test-suite).


## Writing a config module

Each module subclasses [`BaseConfig`](src/nilrt_snac/configs/base_config.py), calls `super().__init__("<name>")`, and implements `configure(args)` and `verify(args) -> bool`.
It lists the class in its `__all__` (see [python.md](dev/conventions/python.md)).
Follow [sudo_config.py](src/nilrt_snac/configs/sudo_config.py) or [ntp_config.py](src/nilrt_snac/configs/ntp_config.py) as small examples.

* **Name**: the name is the key users set in the `[modules]` section of `/etc/snac/snac.conf`; unknown keys are rejected.
  For a new module, add it to `CONFIGS` and add a commented line to [src/snac.conf](src/snac.conf).
* **Order**: `CONFIGS` runs in order; don't reorder it without a reason.
* **Idempotent**: `configure` must be safe to run again. Check with `contains()` or `contains_exact()` before `add()`, so repeated runs don't append duplicates (see #94).
* **Dry run**: honor `args.dry_run`.
  Pass it to `ConfigFile.save()`, guard every state-changing command with `if not dry_run`, and install or remove packages through `opkg_helper`, which honors dry run itself.
* **Read-only verify**: `verify` must never change the system.
  Log each failure with `logger.error()` using the existing prefixes (`MISSING:`, `FOUND:`, `ERROR:`, `UNSUPPORTED:`), keep checking, and return `False`.
  Don't let an exception escape `verify`; turn it into a logged failure (see #97).
* **Output**: start with `print("Configuring <thing>...")` or `print("Verifying <thing> configuration...")`; use `logger.debug()` for detail.
* **Commands**: run state-changing commands with `run_with_logging()` so their output reaches the audit log.
  Never pass secrets through it (it echoes output to the console and the log); see how [wireguard_config.py](src/nilrt_snac/configs/wireguard_config.py) generates keys with `subprocess.run()`.
* **Files SNAC creates** start with a `# NILRT SNAC configuration <file>. Do not hand-edit.` comment.
* **Errors**: raise `SNACError(message, Errors.<CODE>)` for user-facing failures; `main()` logs them and exits with the code.
* **Optional packages**: modules for packages the user installs themselves (ClamAV, USBGuard) only print a notice in `configure`, and pass `verify` when the package is missing.


## Constraints

* The target provides only `bash` and `python3`. Use only the standard library in `src/nilrt_snac/`; ask before adding any dependency.
* Targets have no pip, so the [Makefile](Makefile) installs files directly, for NI's package build and on testbenches:
  * New `.py` files under `src/nilrt_snac/` are picked up automatically.
  * New `.py` and `.ini` files under `tests/unit/` are added to `make dist` automatically.
  * New `.py` and `.ini` files under `tests/integration/` are added to `make dist` and `make install` automatically.
    Other file types there need a Makefile change.
  * New `.py`, `.sh` and `.conf` files under `tests/system/` are added to `make dist` and `make install` automatically.
  * New files under `src/` must be added to `SRC_FILES` and to the `install`, `mkinstalldirs` and `uninstall` targets.
  * `make install` also writes a minimal `nilrt_snac-<version>.dist-info/METADATA` next to the package, so that `importlib.metadata` finds the version on the target.
* [pyproject.toml](pyproject.toml) lets developers install the package into a virtual environment with `pip install -e .`, for tools such as linters; see [CONTRIBUTING.md](CONTRIBUTING.md).
  Don't add a console script to it: the tool must never run on a development machine.
* `make lint` must pass: it checks all Python code against the pinned NI Python styleguide (see [python.md](dev/conventions/python.md#formatting-and-linting)), and `make format` fixes the formatting.
  Indent Python with 4 spaces and Makefiles with tabs ([.editorconfig](.editorconfig) sets both), and use type hints, as the surrounding code does.
* The source holds no version: it comes from the git tags.
  Read it with `importlib.metadata.version("nilrt-snac")`, and don't add tags; maintainers do that at release time.


## Build and test

```bash
make all                                  # builds the conflicts IPK; needs `ar` (binutils)
make check                                # runs the unit tests; safe on any system
make lint                                 # checks the Python code; needs `pip install --group lint`
make install DESTDIR=/tmp/nilrt-snac      # stage an install, as CI does
make uninstall DESTDIR=/tmp/nilrt-snac    # CI fails if this leaves any file
make dist
make clean
```

In a git checkout, `VERSION` comes from `git describe`, so the build needs tags in the clone; without them, the package version is `0+dev` unless you pass `VERSION=<version>`.
`make dist` writes the version into the tarball as `.tarball-version`, which builds from the unpacked tarball use instead.
The Makefile turns it into `PEP440_VERSION` for the package metadata: `v3.2.0-61-g07cdfbb88` becomes `3.2.0.post61+g07cdfbb88`, the version that setuptools-scm makes from the same commit.
If you change how either one makes the version, change the other to match.

`make check` runs `tests/unit/` from the source tree, as a normal user, on any system.

Except for `make check`, never run `nilrt-snac`, or any of the tests, on a development machine or on any distro other than NILRT.
This includes `verify`, `--dry-run`, and single integration or system test files: they make major changes to system state.
Run them only on a NILRT testbench, where `make install && make installcheck` installs the package and runs the integration suite.
[configure-verify.sh](tests/system/configure-verify.sh) is the exception: it runs on the development machine, but only reconfigures the NILRT testbench it is given over SSH.
If you have no testbench, say that the integration tests were not run; never claim they passed.
Never run `make install` without `DESTDIR` outside a testbench.

* Add or update tests for every behavior change and bug fix, in the suite chosen below.
* Modules use absolute paths such as `/etc/...`. Redirect them in tests by patching `ConfigFile`, `run_with_logging`, `subprocess` and `opkg_helper` with `unittest.mock`; see the `fake_root` fixture in [test_wireguard_config.py](tests/integration/test_wireguard_config.py).


### Choosing a test suite

Put each new test in the first suite that fits:

1. **[tests/unit/](tests/unit/)**: the test calls Python logic directly, and neither changes the system nor reads or depends on its state.
   Give it its inputs through `tmp_path` and mocks; for example, the OS check tests point `OS_RELEASE_PATH` at a temporary file.
   These run anywhere, so they are the default.
2. **[tests/integration/](tests/integration/)**: the test needs the state of a NILRT system to work, or changes the system.
   It must leave no lasting change: restore anything it changes before it finishes, even when it fails.
3. **[tests/system/](tests/system/)**: the test makes lasting changes to the system it runs on, or needs more than one machine.

Don't move existing tests between suites as a side effect of other work.


## Changes, commits and pull requests

* **CHANGELOG**: add a note under `[Unreleased]` in [CHANGELOG.md](CHANGELOG.md) when a change alters user-visible behavior, fixes a bug, or affects the security profile.
  Follow the existing entries: Keep a Changelog sections, inline code in double backticks, and the PR number as `(#NN)`.
* **Design docs**: when a change alters a design recorded in `dev/design/`, update the doc in the same pull request.
* **Commits**:
  * Prefix the subject with the area: `firewall:`, `wireguard:`, `dev/design: firewall:`, `CHANGELOG:`, `workflows:`.
  * Explain why in the body.
  * Commit code, design-doc and CHANGELOG changes separately.
  * Optional trailers: `AB#<id>` (Azure Boards work item), `Reported-by:`, `Co-authored-by:`.
* **DCO**: every commit needs a `Signed-off-by:` matching its author ([check_signoffs.sh](.github/workflows/check_signoffs.sh) enforces it).
  The sign-off certifies the [Developer Certificate of Origin](CONTRIBUTING.md) for the human committer; use `git commit -s` and never add a sign-off for anyone else.
* **Pull requests** target `master` and fill in [the template](.github/PULL_REQUEST_TEMPLATE.md).
* **Security issues** go to NI privately per [SECURITY.md](SECURITY.md), never to public issues.
