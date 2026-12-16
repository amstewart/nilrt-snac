# Maintenance

This document contains information about project governance and maintenance processes.


## Maintainers

The following individuals have generously donated their time to maintaining this project.

* Alex Stewart <alex.stewart@ni.com> - Active. Lead Maintainer.
* Alex Hearn <alex.hearn@ni.com> - Active. Cooperating Maintainer.


## Versioning Policy

This project uses [semantic versioning](https://semver.org/spec/v2.0.0.html), without release candidates. "Release" commits are tagged like `v${major}.${minor}.${patch}`

The tags are the only record of the version: the source holds none to bump.
`make install` and setuptools-scm both make the package version from `git describe`, and `nilrt-snac --version` prints it.
A tagged commit gets `${major}.${minor}.${patch}`.
A later commit gets a PEP 440 post-release with its commit hash, such as `3.2.0.post61+g07cdfbb88` for the 61st commit after `v3.2.0`.


## Release Process

This process should only be performed by a repo maintainer.

1. Create a PGP key associated with your identity.
2. Register your PGP key for use when signing tags.
	```bash
	gpg --list-keys \<$(git config --get user.email)\>  # Copy public key ID from output
	git config user.signingkey=$pubkey
	```
3. Review PRs since the last release. Ensure that all notable changes are represented in the CHANGELOG.
	1. Commit any CHANGELOG updates.
	2. Check that `MIN_OS_VERSION` and `MAX_OS_VERSION` in `src/nilrt_snac/_pre_reqs.py` cover the NILRT versions this release supports.
4. Tag and sign the HEAD.
	The tag sets the version of every build of this commit; `git describe` only uses annotated tags, which `--sign` makes.
	```bash
	git tag --sign v${major}.${minor}.${patch}
	```
5. Push the tag to github.
	```bash
	git push origin v${major}.${minor}.${patch}
	```
6. Create a [new release](https://github.com/ni/nilrt-snac/releases/new) in Github, attached to the tag you just pushed.
