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

Download the prebuilt `tdc.pyz` from the
[latest release](https://github.com/zenfokus/truenas-scale-docker-compose/releases/latest)
and copy that one file to the NAS - nothing to build:

```console
$ scp tdc.pyz root@your-nas:/root/bin/tdc     # anywhere on PATH is fine
```

On the NAS, run it directly (it has a `python3` shebang, so `chmod +x` and call it by
name) or via the interpreter:

```console
# /root/bin/tdc --version        # if chmod +x and on PATH
# python3 /root/bin/tdc up -d    # always works
```

`tdc` must run **as root** on a TrueNAS SCALE host (it shells out to `midclt`, which
requires root, the same way the Apps UI's own backend does).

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
