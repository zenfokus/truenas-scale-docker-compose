"""Command-line interface for tdc."""

from __future__ import annotations

import argparse
import os
import sys

from tdc import __version__, core, midclt


def _add_target_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-f", "--file",
        metavar="PATH",
        help="Path to a compose file or a directory containing one "
             "(default: look in the current directory).",
    )
    parser.add_argument(
        "-n", "--name",
        metavar="NAME",
        help="App name to use (default: derived from the compose file's directory name).",
    )


def _print_app_summary(app: dict) -> None:
    name = app.get("name", "?")
    state = app.get("state", "UNKNOWN")
    print(f"{name}: {state}")
    workloads = app.get("active_workloads") or {}
    for container in workloads.get("container_details", []):
        service = container.get("service_name", "?")
        image = container.get("image", "?")
        cstate = container.get("state", "?")
        print(f"  {service:<20} {image:<40} {cstate}")


def cmd_up(args: argparse.Namespace) -> int:
    target = core.resolve_target(args.file, args.name)
    print(f"Registering {target.name} from {target.compose_file}")
    app = core.up(target, start=not args.no_start)
    _print_app_summary(app)
    return 0


def cmd_down(args: argparse.Namespace) -> int:
    target = core.resolve_target(args.file, args.name)
    print(f"Stopping {target.name}")
    app = core.down(target)
    _print_app_summary(app)
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    target = core.resolve_target(args.file, args.name)
    print(f"Pulling latest images and restarting {target.name}")
    app = core.update(target)
    _print_app_summary(app)
    return 0


def cmd_rm(args: argparse.Namespace) -> int:
    target = core.resolve_target(args.file, args.name)
    if not args.yes:
        answer = input(f"Delete app {target.name!r} and its containers? [y/N] ")
        if answer.strip().lower() not in ("y", "yes"):
            print("Aborted.")
            return 1
    core.remove(target)
    print(f"Deleted {target.name}")
    return 0


def cmd_ps(args: argparse.Namespace) -> int:
    target = core.resolve_target(args.file, args.name)
    app = core.get_app(target.name)
    if app is None:
        raise core.TdcError(f"App {target.name!r} is not registered with TrueNAS")
    _print_app_summary(app)
    return 0


def cmd_ls(args: argparse.Namespace) -> int:
    apps = core.list_apps()
    if not apps:
        print("No custom apps installed.")
        return 0
    print(f"{'NAME':<30} {'STATE':<12} CONTAINERS")
    for app in sorted(apps, key=lambda a: a.get("name", "")):
        containers = (app.get("active_workloads") or {}).get("containers", 0)
        print(f"{app.get('name', '?'):<30} {app.get('state', '?'):<12} {containers}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tdc",
        description="Deploy Docker Compose projects as native TrueNAS SCALE Apps.",
    )
    parser.add_argument("--version", action="version", version=f"tdc {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_up = sub.add_parser("up", help="Register (or update) the app and start it.")
    _add_target_args(p_up)
    p_up.add_argument(
        "-d", "--detach",
        action="store_true",
        help="Accepted for familiarity; apps always run detached.",
    )
    p_up.add_argument(
        "--no-start",
        action="store_true",
        help="Register the app but don't start it.",
    )
    p_up.set_defaults(func=cmd_up)

    p_down = sub.add_parser("down", help="Stop the app (keeps its TrueNAS registration).")
    _add_target_args(p_down)
    p_down.set_defaults(func=cmd_down)

    p_update = sub.add_parser(
        "update",
        aliases=["restart", "redeploy", "pull"],
        help="Pull the latest images and restart (the Apps UI 'Update' action).",
    )
    _add_target_args(p_update)
    p_update.set_defaults(func=cmd_update)

    p_rm = sub.add_parser("rm", help="Delete the app and its containers entirely.")
    _add_target_args(p_rm)
    p_rm.add_argument("-y", "--yes", action="store_true", help="Don't ask for confirmation.")
    p_rm.set_defaults(func=cmd_rm)

    p_ps = sub.add_parser("ps", help="Show the app's status and containers.")
    _add_target_args(p_ps)
    p_ps.set_defaults(func=cmd_ps)

    p_ls = sub.add_parser("ls", help="List all custom apps installed on this host.")
    p_ls.set_defaults(func=cmd_ls)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if os.geteuid() != 0:
        print("tdc must be run as root (it talks to midclt, which requires it).", file=sys.stderr)
        return 1

    try:
        return args.func(args)
    except (core.TdcError, midclt.MidcltError, midclt.MidcltNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Aborted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
