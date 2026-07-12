# tdc - TrueNAS Docker Compose

Deploy Docker Compose projects as native TrueNAS SCALE Apps from the command line -
no web UI, no Ansible required.

```console
$ cd /mnt/pool/docker-compose/duplicati
$ tdc up -d
Registering duplicati from /mnt/pool/docker-compose/duplicati/compose.yml
duplicati: RUNNING
  duplicati            lscr.io/linuxserver/duplicati:latest     running
```

## Why not just `docker compose up -d`?

TrueNAS SCALE's Apps feature is not just Docker - it's Docker plus a layer of
bookkeeping (`/mnt/.ix-apps/app_configs`) that the Apps UI reads from. If you run
`docker compose` directly against the TrueNAS host's Docker daemon, the containers
come up fine, but TrueNAS has no idea they exist: they won't show up in the Apps UI,
can't be started/stopped from there, and won't be tracked for image updates.

`tdc` talks to the same TrueNAS middleware API the Apps UI itself uses
(`app.create`/`app.update`/`app.redeploy`/... via `midclt`), so apps deployed with it
show up and behave exactly like ones created through the UI - just from a compose file
and a terminal.

## Installation

TrueNAS SCALE deliberately blocks `pip` (the system Python is "externally managed")
and `apt`, so `tdc` is **not** installed with a package manager. Instead it ships as a
single self-contained executable - a Python [zipapp](https://docs.python.org/3/library/zipapp.html)
(`tdc.pyz`) that runs on the NAS's stock `python3` with zero dependencies to install.

Everything below runs **as root** on the NAS (`tdc` shells out to `midclt`, which needs
root - the same way the Apps UI's own backend does).

**1. Put `tdc` on a storage pool.** The SCALE root filesystem is read-only (you can't
drop a binary in `/usr/bin`, and `/root` isn't guaranteed to survive OS upgrades), so
install into a dataset on one of your pools - it's writable and persists across updates.
Download the prebuilt `tdc.pyz` from the
[latest release](https://github.com/zenfokus/truenas-scale-docker-compose/releases/latest)
straight onto the NAS and drop the `.pyz` extension:

```console
# mkdir -p /mnt/<pool>/bin
# curl -L -o /mnt/<pool>/bin/tdc \
    https://github.com/zenfokus/truenas-scale-docker-compose/releases/latest/download/tdc.pyz
# chmod +x /mnt/<pool>/bin/tdc
```

**2. Put that directory on `PATH`** so you can just type `tdc`:

```console
# echo 'export PATH="/mnt/<pool>/bin:$PATH"' >> ~/.bashrc
# source ~/.bashrc
# tdc --version        # -> tdc 0.1.0
```

(If a fresh SSH login can't find `tdc`, add the same line to `~/.profile` too - some
login shells read only that.)

The file carries a `#!/usr/bin/env python3` shebang, so once it's executable you call it
by name (`tdc up -d`). You can always fall back to the interpreter, which ignores both
the exec bit and `PATH`: `python3 /mnt/<pool>/bin/tdc up -d`.

## Usage

```console
$ tdc up [-f PATH] [-n NAME] [--no-start]     # register/update the app, start it
$ tdc down [-f PATH] [-n NAME]                # stop it (keeps the app registered)
$ tdc update [-f PATH] [-n NAME]              # pull latest images + restart
$ tdc rm [-f PATH] [-n NAME] [-y]             # delete the app entirely
$ tdc ps [-f PATH] [-n NAME]                  # show status
$ tdc ls                                      # list all custom apps
```

`-f` accepts either a compose file or a directory containing one (`compose.yml`,
`compose.yaml`, `docker-compose.yml`, `docker-compose.yaml`) and defaults to the
current directory, so both of these work:

```console
$ tdc up -f /mnt/pool/docker-compose/duplicati -d
$ cd /mnt/pool/docker-compose/duplicati && tdc up -d
```

The app name defaults to the compose file's parent directory name (sanitized to a
valid TrueNAS app name), same as `docker compose`'s own project-name convention.
Override it with `-n/--name`.

## How it works

`tdc` never moves or copies your compose file. It registers a small Compose
`include:` wrapper with TrueNAS that points at the file's real, absolute path:

```yaml
include:
- path: /mnt/pool/docker-compose/duplicati/compose.yml
services: {}
```

Docker Compose resolves relative bind mounts, `env_file:`, and build `context:` in
the *included* file relative to its own directory - so your compose file keeps
working exactly as if you'd run `docker compose` on it directly, while TrueNAS treats
it as a first-class Custom App.

`tdc up` re-applies this registration every time (cheap, and Compose re-reads the
included file fresh each run, so edits to your compose file are picked up). It does
**not** pull new images by default - matching `docker compose up`. Use `tdc update`
to pull the latest images and restart.

## Development

Releases build `tdc.pyz` automatically (see `.github/workflows/release.yml`) and attach
it to the GitHub release, so you normally never build by hand. To produce it locally -
on any machine with Python 3.9+, it does **not** have to be the NAS:

```console
$ make pyz     # or, without make:
$ python3 -m zipapp src -m "tdc.cli:main" -p "/usr/bin/env python3" -o tdc.pyz
```

Run the tests and linter with `make test` / `make lint` (or `pytest` / `ruff check src/
tests/` directly).

## Related

[`zenfokus.truenas_scale`](https://github.com/zenfokus/ansible-truenas-scale) is an
Ansible collection for the same TrueNAS Apps API, for managing a fleet of apps as
code from a control node instead of running commands locally on the NAS.

## License

MIT
