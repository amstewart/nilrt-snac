# SPDX-License-Identifier: MIT

.DEFAULT_GOAL := all


# PROJECT VARIABLES #

export PACKAGE = nilrt-snac
export VERSION := $(shell git describe)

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

# FILES #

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
	tar -czf $@ $(DIST_FILES)


src/nilrt-snac-conflicts/nilrt-snac-conflicts.ipk :
	make -C src/nilrt-snac-conflicts $(@F)


# PHONY TARGETS #
#################

.PHONY : all check clean dist install installcheck mkinstalldirs uninstall

all : src/nilrt-snac-conflicts/nilrt-snac-conflicts.ipk


check :
	# Don't write caches into the source tree, or `make install` would ship them.
	PYTHONDONTWRITEBYTECODE=1 $(PYTEST) -p no:cacheprovider -v tests/unit


clean :
	rm -f ./$(PACKAGE)-*.tar.gz
	make -C src/nilrt-snac-conflicts clean


dist : $(PACKAGE)-$(VERSION).tar.gz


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

	# integration and system tests
	for file in $(TEST_FILES) $(SYSTEM_TEST_FILES); do \
		install -D "$${file}" "$(DESTDIR)$(libdir)/$(PACKAGE)/$${file}"; \
	done


installcheck :
	$(PYTEST) -v "$(realpath $(DESTDIR)$(libdir)/$(PACKAGE)/tests/integration)"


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