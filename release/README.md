# Transmission 4.1.5-1

Build the repository root on the dedicated amd64 builder. The root `Dockerfile`
installs Transmission from the `ppa:ubuntuhandbook1/transmission` package pinned
in `TRANSMISSION_VERSION` (`4.1.5-0build1~ubuntu24.04`) on Ubuntu 24.04. The
`.dockerignore` limits the build context to `Dockerfile`, `scripts/` and
`sources/`.

4.1.5-1 replaces the `sed` that filled the login into a new `settings.json`
with `scripts/fill-settings.py`, which sets it through the json module. With
`sed`, a password containing `/` left the RPC password as the `TR_PASS`
placeholder, and `&`, `\` or `"` corrupted it. On the first start of each new
container (install or update) the script also resets an RPC password that is
still `TR_PASS`, in plain text or as Transmission's salted hash, to `PASSWORD`.
It leaves any other existing settings alone, and the start stops if the login
cannot be set.

Not repaired: installs where `sed` stored a mangled password (a password with
`&` but no `/`) or left invalid JSON (a password with `"`). None of the stored
passwords had these on 2026-12-14. A password that starts with `{` does not
work either, because Transmission takes it for a stored hash; none of the
stored passwords start with `{`.

Compared with the published 4.1.2-1 image, 4.1.5 (and so 4.1.5-1):

- updates Transmission to 4.1.5, the upstream security and bugfix release;
- sends the Appbox installed callback in the background with
  `scripts/appbox-installed-callback`, so an API outage during the first
  start no longer holds Transmission back (`tests/test-installed-callback.sh`);
- keeps the 4.1.2-1 port handling: `scripts/select-peer-port.py` reads the
  version-scoped `APPBOX_PORTS` template, sets the combined TCP/UDP peer port
  in an existing `settings.json` and then runs `scripts/start.sh`. Existing
  settings are kept and startup tracing stays off.

Before building, run `python3 release/registry-check.py repo.cylo.net/transmission:4.1.5-1`.
Build from a reviewed archive of the pushed commit, then run
`./release/release-gate.py repo.cylo.net/transmission:4.1.5-1` immediately before push.
The gate uses disposable containers, a volume, a network, a dummy password
containing `/ & " ' $ \` and a stubbed installed callback. It checks a fresh
install and restart, and an upgrade from the published 4.1.5 image, where that
password leaves `TR_PASS` as the login: after the upgrade the password works
and `TR_PASS` is refused. It also checks the Transmission version over RPC,
the port mapping, a DHT answer through the forwarded UDP port, settings and a
torrent carried over, and exactly one installed callback per container. Empty
clients may query public DHT bootstrap nodes. No customer data or production
callback is used.

Catalogue publication is separate from image publication and lives in
cylo-api migrations. Existing instances receive this change only through the
normal Appbox update flow.
