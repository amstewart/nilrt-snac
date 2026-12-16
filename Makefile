# SPDX-License-Identifier: MIT

.DEFAULT_GOAL := all


# PROJECT VARIABLES #

export PACKAGE = nilrt-snac
# In a git checkout, the version comes from the tags; --abbrev=9 matches the commit hash
# length that setuptools-scm uses. An unpacked `make dist` tarball has no git history, so
# `make dist` writes the version into it as .tarball-version.
ifneq ($(wildcard .git),)
export VERSION := $(shell git describe --abbrev=9)
else
export VERSION := $(shell cat .tarball-version 2>/dev/null)
endif
# VERSION in PEP 440 form, for the Python package metadata. This is the version that
# setuptools-scm makes from the same commit (see pyproject.toml):
# v3.2.0 -> 3.2.0, v3.2.0-61-g07cdfbb88 -> 3.2.0.post61+g07cdfbb88, no version -> 0+dev
export PEP440_VERSION := $(or $(shell printf '%s' '$(VERSION)' | \
	sed -E 's/^v//; s/-([0-9]+)-g([0-9a-f]{1,9})[0-9a-f]*$$/.post\1+g\2/'),0+dev)

# INSTALL PATHS #

export prefix ?= /usr/local
export exec_prefix ?= $(prefix)
export bindir ?= $(exec_prefix)/bin

export datarootdir ?= $(prefix)/share

export datadir ?= $(datarootdir)
export docdir ?= $(datarootdir)/doc
export libdir ?= $(exec_prefix)/lib
export sbindir ?= $(exec_prefix)/sbin
export sysconfdir ?= $(prefix)/etc

export nirococonfdir ?= $(datarootdir)/niroco.d

# BINARIES #

export PYTHON ?= python3
export PYTEST ?= $(PYTHON) -m pytest
export SHELL ?= /bin/sh
# ni-python-styleguide, from the "lint" dependency group in pyproject.toml.
export NPS ?= ni-python-styleguide

# FILES #

# Installed next to the package, so that importlib.metadata finds the version.
DIST_INFO = nilrt_snac-$(PEP440_VERSION).dist-info

PYNILRT_SNAC_FILES = \
	$(shell find src/nilrt_snac -name \*.py -or -name \*.txt)

TEST_FILES = \
	$(shell find tests/integration -name \*.py -or -name \*.ini)

# The system test harnesses. NI's acceptance tests run remote-test-firewall.sh on the
# target, from the installed tree.
SYSTEM_TEST_FILES = \
	$(shell find tests/system -name \*.py -or -name \*.sh -or -name \*.conf)

UNIT_TEST_FILES = \
	$(shell find tests/unit -name \*.py -or -name \*.ini)

# The directories that `make lint` and `make format` check.
PYTHON_SOURCE_DIRS = src tests

SRC_FILES = \
	src/nilrt-snac-conflicts/Makefile \
	src/nilrt-snac-conflicts/control \
	src/ni-wireguard-labview/ni-wireguard-labview.initd \
	src/ni-wireguard-labview/wglv0.conf \
	src/firewalld/services/ni-orb-rpc-server.xml \
	src/snac.conf \
	src/nilrt-snac.sh \
	src/x-niroco-static-port.ini \

DIST_FILES = \
	$(SRC_FILES) \
	$(PYNILRT_SNAC_FILES) \
	$(TEST_FILES) \
	$(SYSTEM_TEST_FILES) \
	$(UNIT_TEST_FILES) \
	LICENSE \
	README.md \
	Makefile \
	pyproject.toml \



# REAL TARGETS #
################

$(PACKAGE)-$(VERSION).tar.gz : $(DIST_FILES)
	tmpdir=$$(mktemp -d) && \
		printf '%s\n' '$(VERSION)' >"$${tmpdir}/.tarball-version" && \
		tar -czf $@ $(DIST_FILES) -C "$${tmpdir}" .tarball-version; \
		rc=$$?; rm -rf "$${tmpdir}"; exit $${rc}


src/nilrt-snac-conflicts/nilrt-snac-conflicts.ipk :
	make -C src/nilrt-snac-conflicts $(@F)


# PHONY TARGETS #
#################

.PHONY : all check clean dist format install installcheck lint mkinstalldirs uninstall

all : src/nilrt-snac-conflicts/nilrt-snac-conflicts.ipk


check :
	# Don't write caches into the source tree, or `make install` would ship them.
	PYTHONDONTWRITEBYTECODE=1 $(PYTEST) -p no:cacheprovider -v tests/unit


clean :
	rm -f ./$(PACKAGE)-*.tar.gz
	make -C src/nilrt-snac-conflicts clean


dist : $(PACKAGE)-$(VERSION).tar.gz


# Reformats the files that have lint findings, with black and isort.
format :
	$(NPS) fix $(PYTHON_SOURCE_DIRS)


install : all mkinstalldirs $(DIST_FILES)
	# binaries
	install --mode=0755 src/nilrt-snac.sh "$(DESTDIR)$(sbindir)/nilrt-snac"

	# license files
	install --mode=0444 -t "$(DESTDIR)$(docdir)/$(PACKAGE)" \
		LICENSE \
		README.md

	# install conflicts IPK
	install --mode=0644 -t "$(DESTDIR)$(datarootdir)/$(PACKAGE)" \
		src/nilrt-snac-conflicts/nilrt-snac-conflicts.ipk

	# snac configuration file
	install --mode=0444 \
		src/snac.conf \
		"$(DESTDIR)$(docdir)/$(PACKAGE)/snac.conf.example"

	# ni-wireguard-labview
	install --mode=0660 \
		src/ni-wireguard-labview/wglv0.conf \
		"$(DESTDIR)/etc/wireguard"
	install --mode=0754 \
		src/ni-wireguard-labview/ni-wireguard-labview.initd \
		"$(DESTDIR)/etc/init.d/ni-wireguard-labview"

	# firewall configuration pieces
	install --mode=0644 \
		src/firewalld/services/ni-orb-rpc-server.xml \
		"$(DESTDIR)/usr/lib/firewalld/services/ni-orb-rpc-server.xml"
	install --mode=0644 \
		src/x-niroco-static-port.ini \
		"$(DESTDIR)$(nirococonfdir)"

	# install python library
	for pyfile in $(PYNILRT_SNAC_FILES); do \
		install -D "$${pyfile}" "$(DESTDIR)$(libdir)/$(PACKAGE)/$${pyfile#src/}"; \
	done

	# python package metadata, replacing that of an earlier install, which importlib.metadata could find
	rm -rf "$(DESTDIR)$(libdir)/$(PACKAGE)"/nilrt_snac-*.dist-info
	install -d --mode=0755 "$(DESTDIR)$(libdir)/$(PACKAGE)/$(DIST_INFO)"
	printf 'Metadata-Version: 2.1\nName: %s\nVersion: %s\n' "$(PACKAGE)" "$(PEP440_VERSION)" \
		>"$(DESTDIR)$(libdir)/$(PACKAGE)/$(DIST_INFO)/METADATA"
	chmod 0644 "$(DESTDIR)$(libdir)/$(PACKAGE)/$(DIST_INFO)/METADATA"

	# integration and system tests
	for file in $(TEST_FILES) $(SYSTEM_TEST_FILES); do \
		install -D "$${file}" "$(DESTDIR)$(libdir)/$(PACKAGE)/$${file}"; \
	done


installcheck :
	$(PYTEST) -v "$(realpath $(DESTDIR)$(libdir)/$(PACKAGE)/tests/integration)"


lint :
	$(NPS) lint $(PYTHON_SOURCE_DIRS)


mkinstalldirs :
	mkdir -p --mode=0700 "$(DESTDIR)/etc/wireguard"
	mkdir -p --mode=0755 "$(DESTDIR)/etc/init.d"
	mkdir -p "$(DESTDIR)/usr/lib/firewalld/services"
	mkdir -p "$(DESTDIR)$(datarootdir)/$(PACKAGE)"
	mkdir -p "$(DESTDIR)$(docdir)/$(PACKAGE)"
	mkdir -p "$(DESTDIR)$(libdir)/$(PACKAGE)"
	mkdir -p "$(DESTDIR)$(sbindir)"
	mkdir -p "$(DESTDIR)$(nirococonfdir)"


uninstall :
	# directories
	rm -rvf "$(DESTDIR)$(datarootdir)/$(PACKAGE)"
	rm -rvf "$(DESTDIR)$(docdir)/$(PACKAGE)"
	rm -rvf "$(DESTDIR)$(libdir)/$(PACKAGE)"

	# files
	rm -vf "$(DESTDIR)/etc/init.d/ni-wireguard-labview"
	rm -vf "$(DESTDIR)/etc/wireguard"/wglv0.*
	rm -vf "$(DESTDIR)/usr/lib/firewalld/services/ni-orb-rpc-server.xml"
	rm -vf "$(DESTDIR)$(sbindir)/nilrt-snac"
	rm -vf "$(DESTDIR)$(nirococonfdir)/x-niroco-static-port.ini"
	rm -vf "$(DESTDIR)$(docdir)/$(PACKAGE)/snac.conf.example"

	# Note: log directory is NOT removed to preserve audit logs
	# Admins should manually remove /var/log/nilrt-snac if desired
