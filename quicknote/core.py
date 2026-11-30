"""QuickNote core engine.

Fast notes with a global hotkey:
  * notes live in one human-readable JSON file on this machine
  * a global hotkey (Ctrl+Alt+Shift+Q by default) opens the quick capture
    window without stealing focus from your current app
  * search, pin, tag, export and import
  * everything is local - no network code at all
"""

from __future__ import annotations

import ctypes
import json
import os
import queue
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

APP_NAME = "QuickNote"
VERSION = "1.0.0"
PROJECT_URL = "https://github.com/hassanelsayed91/quicknote"

DEFAULT_HOTKEY = "ctrl+alt+shift+q"
MAX_NOTES = 5000

# --------------------------------------------------------------------------- #
# Windows hotkey constants
# --------------------------------------------------------------------------- #
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

_MODIFIER_NAMES = {
    "ctrl": MOD_CONTROL, "control": MOD_CONTROL,
    "alt": MOD_ALT, "shift": MOD_SHIFT,
    "win": MOD_WIN, "super": MOD_WIN, "meta": MOD_WIN,
}


# --------------------------------------------------------------------------- #
# paths
# --------------------------------------------------------------------------- #
def data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    if not base:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_NAME


def notes_path() -> Path:
    return data_dir() / "notes.json"


def config_path() -> Path:
    return data_dir() / "config.json"


# --------------------------------------------------------------------------- #
# notes
# --------------------------------------------------------------------------- #
@dataclass
class Note:
    id: str
    text: str
    created_at: float = 0.0
    updated_at: float = 0.0
    tags: list[str] = field(default_factory=list)
    pinned: bool = False

    @property
    def title(self) -> str:
        """The first line, shortened - used in the list."""
        first = self.text.strip().splitlines()[0] if self.text.strip() else ""
        first = " ".join(first.split())
        return first[:80] + ("…" if len(first) > 80 else "")

    @property
    def preview(self) -> str:
        text = " ".join(self.text.split())
        return text[:120] + ("…" if len(text) > 120 else "")

    @property
    def when(self) -> str:
        return datetime.fromtimestamp(self.updated_at or self.created_at).strftime("%Y-%m-%d %H:%M")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "text": self.text, "created_at": self.created_at,
            "updated_at": self.updated_at, "tags": list(self.tags), "pinned": self.pinned,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Note":
        return cls(
            id=str(data.get("id") or _new_id()),
            text=str(data.get("text") or ""),
            created_at=float(data.get("created_at") or 0.0),
            updated_at=float(data.get("updated_at") or 0.0),
            tags=[str(tag) for tag in data.get("tags", [])],
            pinned=bool(data.get("pinned", False)),
        )


def _new_id() -> str:
    return f"{int(time.time() * 1000):x}"[-8:] + f"{os.getpid() & 0xFFFF:04x}"


# --------------------------------------------------------------------------- #
# store
# --------------------------------------------------------------------------- #
class Store:
    """Notes in one JSON file. Every write is atomic."""

    def __init__(self, path: str | os.PathLike | None = None, max_notes: int = MAX_NOTES):
        self.path = Path(path) if path else notes_path()
        self.max_notes = max_notes
        self.notes: list[Note] = []
        self.load()

    # -- persistence ------------------------------------------------------ #
    def load(self) -> list[Note]:
        if not self.path.exists():
            self.notes = []
            return self.notes
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self.notes = []
            return self.notes
        items = data.get("notes", data) if isinstance(data, dict) else data
        self.notes = [Note.from_dict(item) for item in items if isinstance(item, dict)]
        return self.notes

    def save(self) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "app": APP_NAME,
            "version": VERSION,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "notes": [note.to_dict() for note in self.notes],
        }
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)
        return self.path

    # -- write ------------------------------------------------------------ #
    def add(self, text: str, tags: Iterable[str] | None = None) -> Optional[Note]:
        text = (text or "").strip()
        if not text:
            return None
        now = time.time()
        note = Note(id=_new_id(), text=text, created_at=now, updated_at=now,
                    tags=_clean_tags(tags or []))
        self.notes.append(note)
        self._prune()
        self.save()
        return note

    def update(self, note_id: str, text: str | None = None,
               tags: Iterable[str] | None = None) -> Optional[Note]:
        note = self.get(note_id)
        if note is None:
            return None
        if text is not None:
            cleaned = text.strip()
            if cleaned:
                note.text = cleaned
        if tags is not None:
            note.tags = _clean_tags(tags)
        note.updated_at = time.time()
        self.save()
        return note

    def delete(self, note_id: str) -> bool:
        before = len(self.notes)
        self.notes = [note for note in self.notes if note.id != note_id]
        if len(self.notes) == before:
            return False
        self.save()
        return True

    def toggle_pin(self, note_id: str) -> Optional[bool]:
        note = self.get(note_id)
        if note is None:
            return None
        note.pinned = not note.pinned
        note.updated_at = time.time()
        self.save()
        return note.pinned

    def clear(self, keep_pinned: bool = True) -> int:
        before = len(self.notes)
        if keep_pinned:
            self.notes = [note for note in self.notes if note.pinned]
        else:
            self.notes = []
        removed = before - len(self.notes)
        self.save()
        return removed

    def _prune(self) -> None:
        if len(self.notes) <= self.max_notes:
            return
        # drop the oldest unpinned notes first
        removable = [note for note in self.notes if not note.pinned]
        excess = len(self.notes) - self.max_notes
        for note in removable[:excess]:
            self.notes.remove(note)

    # -- read ------------------------------------------------------------- #
    def get(self, note_id: str) -> Optional[Note]:
        for note in self.notes:
            if note.id == note_id:
                return note
        return None

    def list(self, query: str = "", tag: str = "", only_pinned: bool = False,
             limit: int | None = None) -> list[Note]:
        notes = list(self.notes)
        if query:
            needle = query.lower()
            notes = [note for note in notes
                     if needle in note.text.lower() or
                     any(needle in t.lower() for t in note.tags)]
        if tag:
            needle = tag.lower()
            notes = [note for note in notes if any(t.lower() == needle for t in note.tags)]
        if only_pinned:
            notes = [note for note in notes if note.pinned]
        notes.sort(key=lambda note: (not note.pinned, -(note.updated_at or note.created_at)))
        if limit:
            notes = notes[:limit]
        return notes

    def all_tags(self) -> list[str]:
        tags = {tag for note in self.notes for tag in note.tags}
        return sorted(tags)

    def stats(self) -> dict:
        return {
            "notes": len(self.notes),
            "pinned": sum(1 for note in self.notes if note.pinned),
            "tags": len(self.all_tags()),
            "characters": sum(len(note.text) for note in self.notes),
        }

    # -- import / export -------------------------------------------------- #
    def export(self, path: str | os.PathLike, fmt: str = "json") -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "md":
            lines = [f"# QuickNote export ({datetime.now():%Y-%m-%d %H:%M})", ""]
            for note in self.list():
                if note.pinned:
                    lines.append("*pinned*")
                lines.append(f"## {note.when}  `{note.id}`")
                if note.tags:
                    lines.append("tags: " + ", ".join(note.tags))
                lines.append("")
                lines.append(note.text)
                lines.append("")
            out.write_text("\n".join(lines), encoding="utf-8")
        else:
            out.write_text(json.dumps([note.to_dict() for note in self.notes],
                                      indent=2, ensure_ascii=False), encoding="utf-8")
        return out

    def import_notes(self, path: str | os.PathLike) -> int:
        source = Path(path)
        if not source.is_file():
            raise FileNotFoundError(f"no such file: {source}")
        data = json.loads(source.read_text(encoding="utf-8"))
        items = data.get("notes", data) if isinstance(data, dict) else data
        added = 0
        for item in items:
            if not isinstance(item, dict):
                continue
            note = Note.from_dict(item)
            if not note.text.strip():
                continue
            if self.get(note.id) is None:
                self.notes.append(note)
                added += 1
        if added:
            self.save()
        return added


def _clean_tags(tags: Iterable[str]) -> list[str]:
    result: list[str] = []
    for tag in tags:
        for part in str(tag).split(","):
            cleaned = part.strip().lstrip("#")
            if cleaned and cleaned not in result:
                result.append(cleaned)
    return result


# --------------------------------------------------------------------------- #
# config (hotkey)
# --------------------------------------------------------------------------- #
def load_config(path: str | os.PathLike | None = None) -> dict:
    config = Path(path) if path else config_path()
    if not config.exists():
        return {"hotkey": DEFAULT_HOTKEY, "always_on_top": True}
    try:
        data = json.loads(config.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"hotkey": DEFAULT_HOTKEY, "always_on_top": True}
    data.setdefault("hotkey", DEFAULT_HOTKEY)
    data.setdefault("always_on_top", True)
    return data


def save_config(data: dict, path: str | os.PathLike | None = None) -> Path:
    config = Path(path) if path else config_path()
    config.parent.mkdir(parents=True, exist_ok=True)
    tmp = config.with_name(config.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, config)
    return config


# --------------------------------------------------------------------------- #
# hotkey
# --------------------------------------------------------------------------- #
def parse_hotkey(hotkey: str) -> tuple[int, int]:
    """'ctrl+alt+shift+q' -> (modifier flags, virtual key code)."""
    if not hotkey:
        raise ValueError("empty hotkey")
    parts = [part.strip().lower() for part in str(hotkey).split("+") if part.strip()]
    if not parts:
        raise ValueError("empty hotkey")
    key = parts[-1]
    modifiers = 0
    for part in parts[:-1]:
        if part not in _MODIFIER_NAMES:
            raise ValueError(f"unknown modifier: {part}")
        modifiers |= _MODIFIER_NAMES[part]

    if len(key) == 1:
        if key.isalpha():
            vk = ord(key.upper())
        elif key.isdigit():
            vk = ord(key)
        else:
            raise ValueError(f"unsupported key: {key}")
    elif key.startswith("f") and key[1:].isdigit():
        number = int(key[1:])
        if not 1 <= number <= 24:
            raise ValueError(f"unsupported function key: {key}")
        vk = 0x6F + number        # VK_F1 = 0x70
    else:
        raise ValueError(f"unsupported key: {key}")
    return modifiers, vk


def format_hotkey(modifiers: int, vk: int) -> str:
    parts = []
    if modifiers & MOD_CONTROL:
        parts.append("ctrl")
    if modifiers & MOD_ALT:
        parts.append("alt")
    if modifiers & MOD_SHIFT:
        parts.append("shift")
    if modifiers & MOD_WIN:
        parts.append("win")
    key = chr(vk).lower() if 32 < vk < 127 else f"0x{vk:02x}"
    parts.append(key)
    return "+".join(parts)


class HotkeyListener:
    """Registers a global hotkey and pushes events into a queue.

    The callback runs in the listener thread, so a GUI should read the queue
    and hop back to its own thread.
    """

    def __init__(self, hotkey: str = DEFAULT_HOTKEY):
        self.hotkey = hotkey
        self.events: "queue.Queue[int]" = queue.Queue()
        self.error: str = ""
        self.registered = False
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    def start(self) -> bool:
        if os.name != "nt":
            self.error = "global hotkeys need Windows"
            return False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return True

    def _run(self) -> None:
        from ctypes import wintypes  # Windows only - imported lazily for CI on Linux

        user32 = ctypes.windll.user32
        try:
            modifiers, vk = parse_hotkey(self.hotkey)
        except ValueError as exc:
            self.error = str(exc)
            return

        if not user32.RegisterHotKey(None, 1, modifiers | MOD_NOREPEAT, vk):
            self.error = "the hotkey is already used by another program"
            return
        self.registered = True
        try:
            message = wintypes.MSG()
            while not self._stop.is_set():
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result in (0, -1):
                    break
                if message.message == WM_HOTKEY:
                    self.events.put(1)
                elif message.message == WM_QUIT:
                    break
        finally:
            user32.UnregisterHotKey(None, 1)
            self.registered = False

    def stop(self) -> None:
        self._stop.set()
        if os.name == "nt":
            try:
                ctypes.windll.user32.PostQuitMessage(0)
            except Exception:  # noqa: BLE001
                pass

    def poll(self) -> bool:
        """True when a hotkey press was queued."""
        try:
            self.events.get_nowait()
            return True
        except queue.Empty:
            return False


# --------------------------------------------------------------------------- #
# helpers for the CLI/GUI
# --------------------------------------------------------------------------- #
def human_size(num_bytes: float) -> str:
    for unit in ("B", "KB", "MB"):
        if abs(num_bytes) < 1024 or unit == "MB":
            return f"{num_bytes:.0f} {unit}" if unit == "B" else f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} MB"


def format_note(note: Note, index: int | None = None) -> str:
    prefix = f"{index:>3}. " if index is not None else ""
    pin = "*" if note.pinned else " "
    tags = f"  [{', '.join(note.tags)}]" if note.tags else ""
    return f"{prefix}[{note.id}]{pin} {note.when}  {note.title}{tags}"
