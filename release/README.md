# Transmission 4.1.5

Build the repository root on the dedicated amd64 builder. The root `Dockerfile`
installs Transmission from the `ppa:ubuntuhandbook1/transmission` package pinned
in `TRANSMISSION_VERSION` (`4.1.5-0build1~ubuntu24.04`) on Ubuntu 24.04. The
`.dockerignore` limits the build context to `Dockerfile`, `scripts/` and
`sources/`.

Compared with the published 4.1.2-1 image, this release:

- updates Transmission to 4.1.5, the upstream security and bugfix release;
- sends the Appbox installed callback in the background with
  `scripts/appbox-installed-callback`, so a rejected or failing callback no
  longer keeps Transmission from starting (`tests/test-installed-callback.sh`);
- keeps the 4.1.2-1 port handling: `scripts/select-peer-port.py` reads the
  version-scoped `APPBOX_PORTS` template, sets the combined TCP/UDP peer port
  in an existing `settings.json` and then runs `scripts/start.sh`. Existing
  settings are kept and startup tracing stays off.

Before building, run `python3 release/registry-check.py repo.cylo.net/transmission:4.1.5`.
Build from a reviewed archive of the pushed commit, then run
`./release/release-gate.py repo.cylo.net/transmission:4.1.5` immediately before push.
The gate uses disposable containers, a volume, a network, dummy credentials and
a stubbed installed callback. It checks a fresh install and restart, and an
upgrade from the published 4.1.2-1 image: the Transmission version over RPC,
the port mapping, a DHT answer through the forwarded UDP port, settings and a
torrent carried over, and exactly one installed callback per container. Empty
clients may query public DHT bootstrap nodes. No customer data or production
callback is used.

Catalogue publication is separate from image publication and lives in
cylo-api migrations. Existing instances receive this change only through the
normal Appbox update flow.
