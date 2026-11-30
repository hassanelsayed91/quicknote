"""QuickNote - fast notes with a global hotkey."""

from .core import (
    DEFAULT_HOTKEY,
    VERSION,
    HotkeyListener,
    Note,
    Store,
    format_hotkey,
    format_note,
    human_size,
    load_config,
    notes_path,
    parse_hotkey,
    save_config,
)

__all__ = [
    "DEFAULT_HOTKEY", "VERSION", "HotkeyListener", "Note", "Store",
    "format_hotkey", "format_note", "human_size", "load_config", "notes_path",
    "parse_hotkey", "save_config",
]
__version__ = VERSION
