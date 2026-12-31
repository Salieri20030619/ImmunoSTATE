"""Run with python -m immunostate serve or python -m immunostate export."""

import argparse
from pathlib import Path
from .data import read_bundle


def main():
    parser = argparse.ArgumentParser(description="ImmunoSTATE demo")
    cmds = parser.add_subparsers(dest="command", required=True)
    serve = cmds.add_parser("serve", help="Start Shiny on loopback")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--socket", type=Path, help="Optional local prediction socket")
    export = cmds.add_parser("export", help="Write a standalone offline HTML")
    export.add_argument("-o", "--output", default="dist/ImmunoSTATE.html", type=Path)
    export.add_argument("--allow-private-export", action="store_true")
    for cmd in (serve, export):
        cmd.add_argument(
            "--data-dir", type=Path, help="Trusted external data directory (default: bundled research replay)"
        )

    args = parser.parse_args()
    if args.command == "export" and args.data_dir and not args.allow_private_export:
        parser.error(
            "Private data export requires --allow-private-export and a path outside the repository"
        )
    if args.command == "serve" and args.socket and not args.data_dir:
        parser.error("--socket requires --data-dir")
    try:
        bundle = read_bundle(args.data_dir)
        if args.command == "export":
            from .offline import export as write_html

            print(write_html(bundle, args.output, allow_private=args.allow_private_export))
            return
        from shiny import run_app
        from .online import make_app
        from .live import connect

        predict = connect(bundle, args.data_dir, args.socket) if args.socket else None
        run_app(make_app(bundle, predict), host="127.0.0.1", port=args.port)
    except ModuleNotFoundError as exc:
        if exc.name != "shiny":
            raise
        parser.error(
            "Install the online dependency with python -m pip install -r requirements.txt"
        )
    except (ValueError, KeyError, FileNotFoundError, FileExistsError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
