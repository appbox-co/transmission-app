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
