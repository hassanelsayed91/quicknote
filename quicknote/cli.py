"""Command line interface for QuickNote."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import core
from .core import Store

BANNER = "QuickNote {v} - fast notes with a global hotkey".format(v=core.VERSION)


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


def _store(args: argparse.Namespace) -> Store:
    return Store(args.db)


def cmd_add(args: argparse.Namespace) -> int:
    store = _store(args)
    text = args.text
    if text == "-":
        text = sys.stdin.read()
    note = store.add(text, tags=args.tag or [])
    if note is None:
        print("error: empty note", file=sys.stderr)
        return 1
    print(f"  saved note {note.id} ({core.human_size(len(note.text))})")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    store = _store(args)
    notes = store.list(query=args.search or "", tag=args.tag or "",
                       only_pinned=args.pinned, limit=args.limit)
    print(f"\n{BANNER}\n")
    if not notes:
        print("  no notes yet.\n")
        return 0
    for index, note in enumerate(notes, start=1):
        print("  " + core.format_note(note, index))
    print(f"\n  {len(notes)} note(s)\n")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    store = _store(args)
    note = store.get(args.id)
    if note is None:
        print(f"error: no note with id {args.id}", file=sys.stderr)
        return 1
    print(f"\n{BANNER}\n")
    print(note.text)
    print(f"\n  id: {note.id}   {note.when}")
    if note.tags:
        print(f"  tags: {', '.join(note.tags)}")
    print()
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    store = _store(args)
    if not store.delete(args.id):
        print(f"error: no note with id {args.id}", file=sys.stderr)
        return 1
    print(f"  note {args.id} deleted.")
    return 0


def cmd_pin(args: argparse.Namespace) -> int:
    store = _store(args)
    pinned = store.toggle_pin(args.id)
    if pinned is None:
        print(f"error: no note with id {args.id}", file=sys.stderr)
        return 1
    print(f"  note {args.id} is now {'pinned' if pinned else 'unpinned'}.")
    return 0


def cmd_clear(args: argparse.Namespace) -> int:
    store = _store(args)
    removed = store.clear(keep_pinned=not args.all)
    print(f"  removed {removed} note(s)."
          + ("" if args.all else " (pinned notes were kept)"))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    store = _store(args)
    out = store.export(args.path, fmt=args.format)
    print(f"  exported to {out}")
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    store = _store(args)
    added = store.import_notes(args.path)
    print(f"  imported {added} note(s).")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    store = _store(args)
    stats = store.stats()
    print(f"\n{BANNER}\n")
    print(f"  file:     {store.path}")
    print(f"  notes:    {stats['notes']}")
    print(f"  pinned:   {stats['pinned']}")
    print(f"  tags:     {stats['tags']}")
    print(f"  size:     {core.human_size(stats['characters'])}\n")
    return 0


def cmd_hotkey(args: argparse.Namespace) -> int:
    config = core.load_config(args.config)
    hotkey = args.set or config.get("hotkey", core.DEFAULT_HOTKEY)
    try:
        modifiers, vk = core.parse_hotkey(hotkey)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.set:
        config["hotkey"] = hotkey
        core.save_config(config, args.config)
        print(f"  hotkey set to {hotkey}")
        return 0
    print(f"\n{BANNER}\n")
    print(f"  hotkey: {hotkey}  ({core.format_hotkey(modifiers, vk)})")
    print(f"  file:   {core.config_path()}")
    print(f"  press it in the desktop app to open the quick capture window.\n")
    return 0


def cmd_gui(args: argparse.Namespace) -> int:
    try:
        from .gui import main as gui_main
    except ImportError as exc:
        print(f"Tkinter is not available: {exc}", file=sys.stderr)
        return 1
    gui_main(args.db)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quicknote",
        description="Fast local notes with a global hotkey.",
    )
    parser.add_argument("--version", action="version", version=f"QuickNote {core.VERSION}")
    parser.add_argument("--db", help="path to the notes file")

    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="add a note")
    add.add_argument("text", nargs="?", default="-", help="note text ('-' reads stdin)")
    add.add_argument("--tag", action="append", help="add a tag (can be repeated)")
    add.set_defaults(func=cmd_add)

    list_cmd = sub.add_parser("list", help="list the notes")
    list_cmd.add_argument("-s", "--search", help="text to look for")
    list_cmd.add_argument("--tag", help="only notes with this tag")
    list_cmd.add_argument("--pinned", action="store_true", help="only pinned notes")
    list_cmd.add_argument("-n", "--limit", type=int, default=50)
    list_cmd.set_defaults(func=cmd_list)

    show = sub.add_parser("show", help="show one note")
    show.add_argument("id")
    show.set_defaults(func=cmd_show)

    delete = sub.add_parser("delete", help="delete one note")
    delete.add_argument("id")
    delete.set_defaults(func=cmd_delete)

    pin = sub.add_parser("pin", help="pin or unpin a note")
    pin.add_argument("id")
    pin.set_defaults(func=cmd_pin)

    clear = sub.add_parser("clear", help="clear the notes")
    clear.add_argument("--all", action="store_true", help="also remove pinned notes")
    clear.set_defaults(func=cmd_clear)

    export = sub.add_parser("export", help="export the notes")
    export.add_argument("path")
    export.add_argument("--format", choices=["json", "md"], default="json")
    export.set_defaults(func=cmd_export)

    import_cmd = sub.add_parser("import", help="import notes from a JSON file")
    import_cmd.add_argument("path")
    import_cmd.set_defaults(func=cmd_import)

    stats = sub.add_parser("stats", help="show statistics")
    stats.set_defaults(func=cmd_stats)

    hotkey = sub.add_parser("hotkey", help="show or set the global hotkey")
    hotkey.add_argument("--set", help="new hotkey, e.g. ctrl+alt+shift+n")
    hotkey.add_argument("--config", help="path to the config file")
    hotkey.set_defaults(func=cmd_hotkey)

    gui = sub.add_parser("gui", help="open the desktop app")
    gui.set_defaults(func=cmd_gui)

    return parser


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
