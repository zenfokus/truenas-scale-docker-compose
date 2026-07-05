"""Core logic: naming, compose wrapper construction, and app lifecycle.

The approach mirrors the zenfokus.truenas_scale Ansible collection: rather
than pushing compose *content* into TrueNAS (which renders it into its own
internal directory, breaking relative bind mounts/env_file/build context),
tdc registers a tiny Compose `include:` wrapper that points at the compose
file's real, stable path. Docker Compose then resolves relative references
against that file's own directory, exactly as if you'd run `docker compose`
in place.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tdc import midclt

_COMPOSE_FILENAMES = ("compose.yml", "compose.yaml", "docker-compose.yml", "docker-compose.yaml")

# Must match TrueNAS' app_name validation: lowercase alphanumeric + hyphens,
# starting with a letter, no leading/trailing/consecutive hyphens enforced here
# (TrueNAS itself is the source of truth; this just avoids obviously-bad names).
_APP_NAME_RE = re.compile(r"^[a-z]([-a-z0-9]*[a-z0-9])?$")
_APP_NAME_MAX_LEN = 40


class TdcError(RuntimeError):
    """User-facing error: bad input, app not found, etc."""


@dataclass
class Target:
    """A resolved (app_name, compose_file) pair to act on."""

    name: str
    compose_file: Path


def sanitize_name(raw: str) -> str:
    """Turn an arbitrary string (usually a directory name) into a valid app name."""
    name = raw.lower()
    name = re.sub(r"[^a-z0-9-]+", "-", name)
    name = re.sub(r"-+", "-", name).strip("-")
    if not name:
        raise TdcError(f"Could not derive a valid app name from {raw!r}")
    if not name[0].isalpha():
        name = f"app-{name}"
    name = name[:_APP_NAME_MAX_LEN].rstrip("-")
    if not _APP_NAME_RE.match(name):
        raise TdcError(
            f"Derived app name {name!r} is not valid. "
            "Pass one explicitly with -n/--name."
        )
    return name


def _find_compose_in_dir(directory: Path) -> Path:
    for filename in _COMPOSE_FILENAMES:
        candidate = directory / filename
        if candidate.is_file():
            return candidate.resolve()
    raise TdcError(
        f"No compose file found in {directory} "
        f"(looked for {', '.join(_COMPOSE_FILENAMES)})"
    )


def resolve_target(file_arg: str | None, name_arg: str | None) -> Target:
    """Resolve the compose file and app name from CLI arguments.

    Mirrors `docker compose`'s own lookup: an explicit -f can point at a file
    or a directory; with no -f, look in the current directory.
    """
    if file_arg:
        path = Path(file_arg).expanduser().resolve()
        if path.is_dir():
            compose_file = _find_compose_in_dir(path)
        elif path.is_file():
            compose_file = path
        else:
            raise TdcError(f"No such file or directory: {path}")
    else:
        compose_file = _find_compose_in_dir(Path.cwd())

    name = sanitize_name(name_arg) if name_arg else sanitize_name(compose_file.parent.name)
    return Target(name=name, compose_file=compose_file)


def build_wrapper(compose_file: Path) -> str:
    """Build the Compose `include:` wrapper that TrueNAS stores as the app config."""
    return f"include:\n- path: {compose_file}\nservices: {{}}\n"


def get_app(name: str) -> dict[str, Any] | None:
    """Return the app object, or None if it doesn't exist."""
    try:
        return midclt.call("app.get_instance", name)
    except midclt.MidcltError as exc:
        message = str(exc)
        if "ENOENT" in message or "does not exist" in message:
            return None
        raise TdcError(message) from exc


def list_apps() -> list[dict[str, Any]]:
    try:
        return midclt.call("app.query", [["custom_app", "=", True]])
    except midclt.MidcltError as exc:
        raise TdcError(str(exc)) from exc


def up(target: Target, *, start: bool = True) -> dict[str, Any]:
    """Register (or re-apply) the app, then ensure it's running.

    Always (re-)applies the wrapper rather than trying to detect whether it
    "changed" - the wrapper string itself rarely changes (only if the compose
    file moves), and Compose re-reads the included file fresh every time it
    runs, so an unconditional create/update already picks up edits to the
    compose file's actual content.
    """
    wrapper = build_wrapper(target.compose_file)
    existing = get_app(target.name)

    try:
        if existing is None:
            midclt.call(
                "app.create",
                {
                    "app_name": target.name,
                    "custom_app": True,
                    "custom_compose_config_string": wrapper,
                },
            )
        else:
            midclt.call("app.update", target.name, {"custom_compose_config_string": wrapper})
    except midclt.MidcltError as exc:
        raise TdcError(str(exc)) from exc

    # Job return payloads aren't reliable across TrueNAS versions/methods;
    # re-fetch the app for a consistent result.
    app = get_app(target.name) or {}

    if start and app.get("state") != "RUNNING":
        app = _start(target.name)

    return app


def down(target: Target) -> dict[str, Any]:
    """Stop the app (containers are removed; the app registration stays)."""
    _require_exists(target.name)
    try:
        midclt.call("app.stop", target.name)
    except midclt.MidcltError as exc:
        raise TdcError(str(exc)) from exc
    # app.stop's own return value isn't reliable across TrueNAS versions;
    # re-fetch the app for a consistent result.
    return get_app(target.name) or {}


def update(target: Target) -> dict[str, Any]:
    """Pull the latest images and restart - the "Update" action in the Apps UI."""
    _require_exists(target.name)
    try:
        midclt.call("app.redeploy", target.name)
    except midclt.MidcltError as exc:
        raise TdcError(str(exc)) from exc
    return get_app(target.name) or {}


def remove(target: Target) -> None:
    """Delete the app registration entirely (not just stop it)."""
    _require_exists(target.name)
    try:
        midclt.call("app.delete", target.name)
    except midclt.MidcltError as exc:
        raise TdcError(str(exc)) from exc


def _start(name: str) -> dict[str, Any]:
    try:
        midclt.call("app.start", name)
    except midclt.MidcltError as exc:
        raise TdcError(str(exc)) from exc
    return get_app(name) or {}


def _require_exists(name: str) -> dict[str, Any]:
    app = get_app(name)
    if app is None:
        raise TdcError(f"App {name!r} is not registered with TrueNAS (run `tdc up` first)")
    return app
