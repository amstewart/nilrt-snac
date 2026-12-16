# Contributing to nilrt-snac

Thanks for taking an interest in contributing to [NILRT](https://github.com/ni/nilrt)'s SNAC configuration tool!

This document should provide useful information for how to get started developing, testing, and upstreaming to our mainline.


## Communications

Clone the **source** from NI's canonical upstream [GitHub](https://github.com/ni/nilrt-snac/) repo, and read the [README](https://github.com/ni/nilrt-snac/blob/master/README.md).

File **bugs** and **enhancement** requests to the canonical repo's [Issues tracker](https://github.com/ni/nilrt-snac/issues).

Send **security** concerns to the NI Security Team, per the [SECURITY.md](https://github.com/ni/nilrt-snac/blob/master/SECURITY.md).


## Development Dependencies

### Debian 12
```bash
apt install binutils
```

### Python Virtual Environment

To use Python development tools on the package, such as an IDE or a linter, install it in editable mode into a virtual environment.
This needs Python 3.11 or later, and a clone with the release tags, from which setuptools-scm makes the package version.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
```

The install has no `nilrt-snac` command, because the tool must only run on NILRT targets.
`make check` doesn't need the virtual environment: it runs the unit tests from the source tree.

## Building

Build the project with `make all`.

```bash
make all
```


## Testing

The nilrt-snac project has unit tests and integration tests, both implemented in pytest, and a system test that drives a target over SSH.

The unit tests (`tests/unit`) run from the source tree, on any system, without installing the project.
Run them with `make check`.

```bash
make check
```

The integration tests (`tests/integration`) are only valid to run after installing the project to a system. They can be invoked by calling `make installcheck`, or invoking `pytest` against the tests directly.

```bash
make install
make installcheck
```

OR

```bash
python3 -m pytest ${prefix}/lib/nilrt-snac/tests/integration
```

Some test cases are expected to fail, if you install the test to `/usr/local` or on a non-NILRT system.

### System test

The system test (`tests/system/configure-verify.sh`) checks the whole tool on a NILRT target.
You run it on your development machine, from your working tree.
It installs the working tree on the target over SSH, runs `nilrt-snac configure -y`, reboots the target, waits for it to come back, and runs `nilrt-snac verify`.
It passes only if both commands succeed.

**It irreversibly reconfigures the target**, so only run it against a testbench, such as the NILRT QEMU VM.
It asks for confirmation, unless you pass `-y`.

To use the NILRT QEMU VM (`nilrt-x64-qemu`), boot it with the `start-vm.sh` script that comes with it.
`-f` forwards a port on your machine to the VM's SSH port, and `-s` keeps the disk image unchanged, so that the VM is pristine again each time you start it.

```bash
./start-vm.sh -s -f 2222
```

Then point the test at the VM:

```bash
tests/system/configure-verify.sh -p 2222 root@localhost
```

For a real target, give its SSH destination instead, e.g. `root@10.0.0.2`.

* Log in as root.
  With NILRT's default empty root password, or with an SSH key, the test doesn't ask for a password.
  If root has a password, the test asks for it twice: once before the reboot and once after it.
* Pass options to `ssh` with `-o`, e.g. `-o IdentityFile=~/.ssh/id_ed25519`.
  Each VM image has its own host key, and all of them are at `localhost`, so for the VM you may want `-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null`.
* `-V` skips `configure` and the reboot: it only installs the working tree and runs `verify`, e.g. to check a target that is already configured.
* `-t` sets how many seconds to wait for the target to come back after the reboot (default 300).
* The test installs into `/usr/local` on the target, and runs `/usr/local/sbin/nilrt-snac`, so a `nilrt-snac` package installed from a feed doesn't get in the way.
* The logs of each run stay on the target, in `/var/log/nilrt-snac/`; the summary lists them.
* It builds the install with `make install DESTDIR=...` on your machine, so it needs the [development dependencies](#development-dependencies), `git` and `ssh` there.

Run `tests/system/configure-verify.sh -h` for all the options.


## Linting

The Python code follows NI's [Python styleguide](https://github.com/ni/python-styleguide), which CI checks on every pull request.
Install the pinned version into the virtual environment, which needs Python 3.12 or later and pip 25.1 or later, and run `make lint`:

```bash
pip install --group lint
make lint
```

`make format` fixes the formatting of the files that have findings.
See [dev/conventions/python.md](dev/conventions/python.md#formatting-and-linting) for the rules.


## Conventions

Follow the project's conventions in [dev/conventions/](dev/conventions/):

* [python.md](dev/conventions/python.md): declaring each module's public names in `__all__`, when to use a leading underscore, and formatting and linting.
* [makefiles.md](dev/conventions/makefiles.md): whitespace in the Makefiles.


## Upstreaming Changes

nilrt-snac follows a pull-request model for development.  If you wish to contribute, you will need to create a GitHub account, fork this project, push a branch with your changes to your project, and then submit a pull request.

**Base from master.** This project uses 'master' as its mainline branch ref; please base all pull requests upon that branch.

**Commit Sign-offs Required.** Please remember to sign off your commits (e.g., by using `git commit -s` if you are using the command line client). This amends your git commit message with a line of the form `Signed-off-by: Name Lastname <name.lastname@emailaddress.com>`. Please include all authors of any given commit into the commit message with a `Signed-off-by` line. This indicates that you have read and signed the Developer Certificate of Origin (see below) and are able to legally submit your code to this repository.

See [GitHub's official documentation](https://help.github.com/articles/using-pull-requests/) for more details.


### Developer Certificate of Origin (DCO)

   Developer's Certificate of Origin 1.1

   By making a contribution to this project, I certify that:

   (a) The contribution was created in whole or in part by me and I
       have the right to submit it under the open source license
       indicated in the file; or

   (b) The contribution is based upon previous work that, to the best
       of my knowledge, is covered under an appropriate open source
       license and I have the right under that license to submit that
       work with modifications, whether created in whole or in part
       by me, under the same open source license (unless I am
       permitted to submit under a different license), as indicated
       in the file; or

   (c) The contribution was provided directly to me by some other
       person who certified (a), (b) or (c) and I have not modified
       it.

   (d) I understand and agree that this project and the contribution
       are public and that a record of the contribution (including all
       personal information I submit with it, including my sign-off) is
       maintained indefinitely and may be redistributed consistent with
       this project or the open source license(s) involved.

(taken from [developercertificate.org](https://developercertificate.org/))

See [LICENSE](https://github.com/ni/nilrt-snac/blob/master/LICENSE) for details about how nilrt-snac is licensed.
