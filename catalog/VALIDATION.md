# Transmission 4.1.5 validation

Validated 2026-12-14 on the dedicated amd64 builder (ticket 125745).

- Build source: pushed commit `6a5377c30b22563e9cdda34f7cf343a4b725f05d`
  (branch `transmission-4.1.5`).
- Archive SHA256: `a3ff3c2168f0cedfb9a648ff4323b759597304812bf335e14cf29b9d5bb670a3`.
- Transmission package: `4.1.5-0build1~ubuntu24.04` from `ppa:ubuntuhandbook1/transmission`.
- Published image: `repo.cylo.net/transmission:4.1.5`.
- Registry index digest: `sha256:d91f68ab49bcdb27b36debc3d632f1db38d128046676a7ff5ee85b059297e21d`.
- amd64 manifest: `sha256:56ff130e8bbf0c655ae231296777b721a6b8304878691abb72cc49cf0e0a1ca3`.
- The registry reported the tag absent before the build and immediately before the push.

Apart from the installed-callback block in `start.sh`, the image's `/scripts`
and `/sources` files match the published 4.1.2-1 image
(`sha256:6f366e61…`) byte for byte. The `transmission` user, its home
directory, `/opt`, the daemon's capabilities, the crontab and the installed
package list are also the same; only Transmission (4.1.2 to 4.1.5) and the
Ubuntu point release (24.04.4 to 24.04.5) differ. In a throwaway container the
web interface answers 401 without credentials and serves the Transmission Web
Interface page with them.

`release/release-gate.py` passed:

- port mapping validation and settings preservation helpers;
- fresh install and restart: Transmission 4.1.5 over RPC on the web port,
  peer TCP, a DHT answer through the forwarded UDP port, and exactly one
  installed callback;
- upgrade from the published 4.1.2-1 image with a new peer port, reversed
  port rows and a wrong legacy `LISTENING_PORT`: the settings change and a
  torrent added on 4.1.2 survived, the peer port was rewritten, one installed
  callback was sent, and all of it held after a restart.

`tests/test-installed-callback.sh`: 18 checks passed.

The first build attempt stopped before the push because the gate's magnet
hash had 38 digits (fixed in `6a5377c`); the image content was unchanged.
Disposable containers, the volume, the network, the build directory and the
job's images were removed from the builder afterwards.

Catalogue: cylo-api `migrations/20261214_transmission_4_1_5.sql` (admin-only
row copied from 4.1.2-1, version 1337) and
`migrations/20261214_transmission_4_1_5_publish.sql` (default). Existing
instances receive this release only through the normal Appbox update flow.

# Transmission 4.1.5-1 validation

Validated 2026-12-14 on the dedicated amd64 builder.

- Build source: pushed commit `c81b9e4442fe89c2b5d09e45c908c80e2f5137dc`.
- Archive SHA256: `dbb090042da9bccbb776597fd50b66f2f368a22864e0f3957fad245507a0c2a7`.
- Published image: `repo.cylo.net/transmission:4.1.5-1`.
- Registry index digest: `sha256:580dec4b4d9c495212b42035933e5db30c0ef3e9f6e0075f463bb8515edbfbc0`.
- amd64 manifest: `sha256:ffe7e657fb057addab356500bd48b81fbddee368095d7bbc2e3a01b8c55c38cf`.
- The registry reported the tag absent before the build and immediately before the push.

`release/release-gate.py` passed with the password `Pa/ss&w"o'rd$\9-x`:

- the settings fill, against the template, plain and snake_case `TR_PASS`
  and a missing password;
- fresh install and restart: the password logs in and `TR_PASS` is refused;
  Transmission's saved hash of the password is not taken for `TR_PASS`, and a
  file holding it is left alone;
- the published 4.1.5 image with the same password: `TR_PASS` logs in, the
  password is refused, and the saved hash is recognised as `TR_PASS`;
- upgrade to 4.1.5-1: the password logs in, `TR_PASS` is refused, the
  settings change and a torrent survive, one installed callback is sent,
  and all of it holds after a restart; ports and DHT as for 4.1.5.

`tests/test-installed-callback.sh`: 18 checks passed. The builder's job
containers, volume, network, images and build directory were removed.

Catalogue: cylo-api `migrations/20261214_transmission_4_1_5_1.sql` and
`migrations/20261214_transmission_4_1_5_1_publish.sql`.
