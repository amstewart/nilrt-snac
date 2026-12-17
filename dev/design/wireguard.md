# SNAC WireGuard: The `wglv0` Tunnel Endpoint

| | |
|---|---|
| **Status** | Draft (2026-12-16): describes the current implementation; not yet reviewed |
| **Module** | `wireguard` (4 of 20 in run order) |
| **Code** | [wireguard_config.py](../../src/nilrt_snac/configs/wireguard_config.py) |
| **Tracking** | AB#4173548 |


## Summary

The `wireguard` module sets up `wglv0`, a WireGuard interface at 172.16.1.1/24 on udp/51820 with its own key pair, and starts it at every boot.
The [firewall](firewall.md) binds `wglv0` to zone `work`, and allows the legacy NI services only there.
See the [overview](README.md) for what all modules share.


## Purpose

NI driver and LabVIEW traffic between the user's host and the target runs inside the tunnel.
The tunnel exists for legacy NI products that don't encrypt their own traffic, and it is transitional: once every supported product declares its ports and encrypts its traffic, the tunnel can go ([firewall.md](firewall.md#snacs-wireguard-tunnel)).
The init script describes `wglv0` as the interface that encrypts LabVIEW communications in SNAC.


## Configure

`make install` provides two files, which the module relies on:

* `/etc/wireguard/wglv0.conf` sets `Address = 172.16.1.1/24`, `ListenPort = 51820` and `Saveconfig = false`, and a `PostUp` hook that loads the private key from `/etc/wireguard/wglv0.privatekey`.
  It has no peers.
* `/etc/init.d/ni-wireguard-labview` runs `wg-quick up wglv0` and `wg-quick down wglv0`.

`configure`:

1. Installs `wireguard-tools`, unless it is installed.
2. In `/etc/ifplugd/ifplugd.conf`, keeps only the last of any blocks that earlier versions appended (#94), and appends this block unless a line starts with `ARGS_wglv0=`:
   ```sh
   # This assignment block is managed by the nilrt-snac package.
   ARGS_wglv0="$ARGS --no-auto"
   # endblock
   ```
   That keeps ifplugd from managing `wglv0`.
   An `ARGS_wglv0=` line that the user wrote is left alone.
3. If `/etc/wireguard/wglv0.privatekey` doesn't exist:
   * takes the `PrivateKey` set inline in `wglv0.conf`, without any trailing comment, or else generates one with `wg genkey`;
   * writes it to `wglv0.privatekey`, and its `wg pubkey` to `wglv0.publickey`, both with mode 0600.

   Using the inline key keeps the `PostUp` hook from replacing it with another (#94).
   `wg genkey` and `wg pubkey` run with `subprocess.run()`, not `run_with_logging()`, so that their output isn't echoed to the console or the audit log.
4. Saves the files.
5. Registers the init script with `update-rc.d ni-wireguard-labview start 03 3 4 5 . stop 05 0 6 .`, and restarts it.

Observed: after `configure`, `wglv0` is up with 172.16.1.1/24.

The module adds no peer.
The user sets up the other end on their host, and adds it as a peer; [tests/system/wireguard_fixture](../../tests/system/wireguard_fixture/) does that for a Windows host.


## Verify

`verify` fails (`MISSING:`) if:

* `wireguard-tools` isn't installed;
* `wglv0.conf`, `wglv0.privatekey` or `wglv0.publickey` is missing from `/etc/wireguard`;
* no line of `/etc/ifplugd/ifplugd.conf` starts with `ARGS_wglv0=`.

It doesn't check that `wglv0` is up, that the init script is registered, that the keys match, or their permissions.


## Idempotency and dry run

* The key pair is generated only once, and `ifplugd.conf` gets one managed block, however often `configure` runs (#94).
  Observed: a second `configure` left every file unchanged.
* Every run restarts the interface, which briefly interrupts the tunnel.
* With `--dry-run`, the install is only logged, no key is generated, no file is saved, and the init script is neither registered nor restarted.


## Ordering and interactions

* `wireguard` runs before [`firewall`](firewall.md), which adds `wglv0` to zone `work` and allows the `wireguard` service in `public-in` and `public-out`.
  The firewall is configured offline, so it doesn't need the interface to exist.
* With `wireguard` disabled in `snac.conf`, `firewall` still sets up zone `work` and its policies, but nothing brings `wglv0` up.


## Tests

* [test_wireguard_config.py](../../tests/integration/test_wireguard_config.py) covers key generation, inline-key seeding, existing key files, and the `ifplugd.conf` block across runs.
* [test_installation.py](../../tests/integration/test_installation.py) checks that `wglv0.conf` is installed.
* [tests/system/wireguard_fixture](../../tests/system/wireguard_fixture/) sets up a tunnel from a Windows host by hand.


## Known limitations

* `verify` checks only that the files exist, not that the tunnel works.
* The init script's `status` action always succeeds without checking anything.
* `make uninstall` removes `/etc/wireguard/wglv0.*`, including the key pair.


## Open questions

* Why 172.16.1.1/24 and port 51820, and should they be configurable for sites where that subnet is in use?
  To be decided.
* When is the module removed?
  [firewall.md](firewall.md#3-nilrt-snac-changes-this-repo) plans to remove it once the legacy service list is empty, targeting the EU Cyber Resilience Act date.


## Decisions

| Date | Decision | From |
|---|---|---|
| 2024-07-29 | Persistent `wglv0` interface through wg-quick and an init script, excluded from ifplugd (#6) | 0.1.1 |
| 2024-10-24 | Install `wireguard-tools` from the NILRT feeds instead of a Debian package (#36, #39) | 1.0.0 |
| 2026-11-16 | Keep one managed `ARGS_wglv0` block in `ifplugd.conf`, collapsing earlier duplicates (#94) | Unreleased |
| 2026-11-16 | Seed the key files from an inline `PrivateKey` (#94) | Unreleased |
