"""Thin wrapper around TrueNAS SCALE's local `midclt` CLI.

`midclt` is the CLI for the TrueNAS middleware daemon and is only available
on a TrueNAS SCALE host itself. It authenticates via local Unix socket
credentials, so it must be run as root (this is why tdc requires root).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any


class MidcltError(RuntimeError):
    """Raised when a `midclt call` invocation fails."""


class MidcltNotFoundError(RuntimeError):
    """Raised when `midclt` is not on PATH (i.e. this isn't a TrueNAS SCALE host)."""


# Methods that run as middleware "jobs" (create/update/delete/start/stop/redeploy)
# return a bare job ID unless midclt is told to block for the job's actual
# result with -j. Without it, tdc would report success before anything happened
# and would swallow real errors (they only surface once the job finishes).
JOB_METHODS = {
    "app.create",
    "app.update",
    "app.delete",
    "app.start",
    "app.stop",
    "app.redeploy",
}


def _require_midclt() -> str:
    path = shutil.which("midclt")
    if path is None:
        raise MidcltNotFoundError(
            "midclt was not found on PATH. tdc must be run on a TrueNAS SCALE host."
        )
    return path


def call(method: str, *args: Any) -> Any:
    """Call a TrueNAS middleware method via `midclt call`.

    Each positional arg is JSON-encoded individually, matching how `midclt`
    parses its trailing positional arguments.
    """
    midclt_path = _require_midclt()

    cmd = [midclt_path, "call"]
    if method in JOB_METHODS:
        # Block until the job finishes and print only its final result/error,
        # not the interactive progress bar.
        cmd += ["-j", "-jp", "description"]
    cmd.append(method)
    cmd += [json.dumps(arg) for arg in args]

    result = subprocess.run(cmd, capture_output=True, text=True)
    output = result.stdout.strip()

    if result.returncode != 0:
        raise MidcltError(output or result.stderr.strip() or f"midclt call {method} failed")

    if not output:
        return None
    try:
        return json.loads(output)
    except json.JSONDecodeError:
        return output
