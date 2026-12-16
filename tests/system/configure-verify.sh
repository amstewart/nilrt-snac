#!/bin/bash
# SPDX-License-Identifier: MIT
#
# Install this working tree on a NILRT target over SSH, run
# `nilrt-snac configure -y`, reboot the target, and run `nilrt-snac verify`.
# Run it from a development machine; it irreversibly reconfigures the target.
#
# All the code is in functions, so that bash has read the whole script before
# it runs any of it, and editing the working tree during a run is safe.

set -u -o pipefail

readonly PREFIX=/usr/local
readonly SNAC=$PREFIX/sbin/nilrt-snac
readonly LOG_DIR=/var/log/nilrt-snac
# Unbuffered, so that the output shows up as it happens.
readonly SNAC_ENV=PYTHONUNBUFFERED=1

usage () {
	cat <<EOF
Usage: ${0##*/} [-h] [-y] [-V] [-p port] [-o ssh_option]... [-t timeout] destination

Install this working tree on a NILRT target over SSH, run
'nilrt-snac configure -y', reboot the target, wait for it to come back, and run
'nilrt-snac verify'. Passes only if both commands exit 0.

This irreversibly reconfigures the target. Run it only against a testbench.

  destination    SSH destination of the target, as root (e.g. root@10.0.0.2).
  -p port        SSH port of the target.
  -o ssh_option  Option for ssh, e.g. -o IdentityFile=~/.ssh/id_ed25519.
                 Repeat for more options.
  -t timeout     Seconds to wait for the target to come back after the reboot
                 (default: 300).
  -V             Only install and verify; skip configure and the reboot.
  -y             Don't ask for confirmation.
  -h             Show this help and exit.
EOF
}

die_usage () {
	echo "error: $*" >&2
	usage >&2
	exit 2
}

log_section () {
	printf '===\n'
	printf '=== %s\n' "$@"
	printf '===\n'
}

remote () {
	"${ssh[@]}" "$dest" "$@" </dev/null
}

boot_id () {
	remote cat /proc/sys/kernel/random/boot_id
}

cleanup () {
	"${ssh[@]}" -O exit "$dest" >&/dev/null
	rm -rf "$work"
}

finish () {
	local rc=$1
	log_section "Summary"
	printf '  %s\n' "${results[@]}"
	if (( logs > 0 )); then
		printf 'Logs of this run, on %s:\n' "$dest"
		if [[ $target_up == y ]]; then
			remote "ls -1t $LOG_DIR/*.log" 2>/dev/null | head -n "$logs" | sed 's/^/  /'
		else
			printf '  %s/\n' "$LOG_DIR"
		fi
	fi
	printf 'Elapsed: %dm%02ds\n' $((SECONDS / 60)) $((SECONDS % 60))
	if (( rc == 0 )); then
		printf '= RESULT: PASS\n'
	else
		printf '= RESULT: FAIL\n'
	fi
	exit "$rc"
}

# Run step_$1 and record its result. Stop at the first failure.
run_step () {
	local name=$1 start=$SECONDS rc=0
	log_section "$name"
	"step_$name" || rc=$?
	if (( rc == 0 )); then
		results+=("$(printf '%-10s PASS (%ds)' "$name:" $((SECONDS - start)))")
	else
		results+=("$(printf '%-10s FAIL (exit %d)' "$name:" "$rc")")
		finish 1
	fi
}

step_connect () {
	local uid
	uid=$(remote id -u) || return
	target_up=y
	[[ $uid == 0 ]] || { echo "error: $dest must log in as root, not as uid $uid" >&2; return 1; }
	remote cat /etc/os-release | grep -E '^(PRETTY_NAME|BUILD_ID)='
	return 0
}

step_install () {
	local stage=$work/stage version
	mkdir -m 0755 "$stage" || return
	(umask 022 && make -s -C "$srcdir" install DESTDIR="$stage" prefix="$PREFIX") || return
	echo "Installing $srcdir into $PREFIX on $dest"
	# Replace the library so that no module of an earlier install is left over.
	# Leave the metadata of existing directories, such as /etc, alone, and
	# don't restore modification times, which the target's clock may predate.
	tar -C "$stage" --owner=0 --group=0 --numeric-owner -cf - . \
		| "${ssh[@]}" "$dest" "rm -rf $PREFIX/lib/nilrt-snac && tar -C / --no-overwrite-dir -m -xf -" \
		|| return
	version=$(remote "$SNAC" --version) || return
	echo "${version%%$'\n'*}"
}

step_configure () {
	logs=$((logs + 1))
	remote "$SNAC_ENV" "$SNAC" configure -y
}

step_reboot () {
	local old_id new_id deadline=$((SECONDS + timeout))
	old_id=$(boot_id) || return
	remote reboot || true # the connection can drop before reboot returns
	target_up=n
	echo "Waiting up to ${timeout}s for $dest to reboot..."
	# Wait for the shared connection to drop, so that the next one is to the
	# rebooted target.
	while "${ssh[@]}" -O check "$dest" >&/dev/null; do
		(( SECONDS < deadline )) || { echo "error: $dest did not shut down" >&2; return 1; }
		sleep 2
	done
	until new_id=$(boot_id 2>/dev/null) && [[ $new_id != "$old_id" ]]; do
		(( SECONDS < deadline )) || { echo "error: $dest did not come back" >&2; return 1; }
		sleep 5
	done
	target_up=y
	echo "$dest is back up."
}

step_verify () {
	logs=$((logs + 1))
	remote "$SNAC_ENV" "$SNAC" verify --log
}

main () {
	local opt port='' ssh_opts=() verify_only=n confirmed=n prompt answer
	timeout=300
	while getopts ":hyVp:o:t:" opt; do
		case $opt in
			h) usage; exit 0 ;;
			y) confirmed=y ;;
			V) verify_only=y ;;
			p) port=$OPTARG ;;
			o) ssh_opts+=(-o "$OPTARG") ;;
			t) timeout=$OPTARG ;;
			:) die_usage "-$OPTARG requires an argument" ;;
			*) die_usage "unknown option -$OPTARG" ;;
		esac
	done
	shift $((OPTIND - 1))
	(( $# == 1 )) || die_usage "expected one destination"
	dest=$1
	[[ $timeout =~ ^[1-9][0-9]*$ ]] || die_usage "timeout must be a positive number of seconds"

	srcdir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd) || exit 1
	[[ -f $srcdir/Makefile ]] || { echo "error: no Makefile in $srcdir" >&2; exit 1; }

	if [[ $confirmed != y ]]; then
		[[ -t 0 ]] || die_usage "stdin is not a terminal; pass -y to confirm"
		if [[ $verify_only == y ]]; then
			prompt="This installs $srcdir on $dest."
		else
			prompt="This irreversibly reconfigures $dest."
		fi
		read -r -p "$prompt Type 'yes' to continue: " answer
		[[ $answer == yes ]] || { echo "Aborted." >&2; exit 2; }
	fi

	work=$(mktemp -d) || exit 1
	# Share one connection between all the ssh calls, so that a password is
	# asked for at most once per boot of the target. ssh takes the first value
	# it gets for each option, so the user's options come first.
	ssh=(ssh)
	[[ -z $port ]] || ssh+=(-p "$port")
	ssh+=(
		"${ssh_opts[@]}"
		-o ControlMaster=auto -o ControlPath="$work/ssh" -o ControlPersist=120
		-o ConnectTimeout=10 -o ServerAliveInterval=5 -o ServerAliveCountMax=6
	)
	trap cleanup EXIT

	results=()
	target_up=n
	logs=0
	run_step connect
	run_step install
	if [[ $verify_only != y ]]; then
		run_step configure
		run_step reboot
	fi
	run_step verify
	finish 0
}

main "$@"
