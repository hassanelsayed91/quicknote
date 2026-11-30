"""Tests for the QuickNote core. Run with: python -m pytest -q"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from quicknote import core
from quicknote.core import Note, Store


class StoreCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db = Path(self._tmp.name) / "notes.json"
        self.store = Store(self.db)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class NoteTests(StoreCase):
    def test_add_a_note(self) -> None:
        note = self.store.add("buy milk")
        self.assertIsNotNone(note)
        self.assertEqual(note.text, "buy milk")
        self.assertEqual(len(self.store.list()), 1)

    def test_empty_note_is_rejected(self) -> None:
        self.assertIsNone(self.store.add(""))
        self.assertIsNone(self.store.add("   "))
        self.assertEqual(len(self.store.list()), 0)

    def test_notes_are_saved_to_disk(self) -> None:
        self.store.add("persisted")
        data = json.loads(self.db.read_text(encoding="utf-8"))
        self.assertEqual(data["app"], "QuickNote")
        self.assertEqual(len(data["notes"]), 1)

    def test_notes_survive_a_restart(self) -> None:
        self.store.add("persisted")
        reopened = Store(self.db)
        self.assertEqual(reopened.list()[0].text, "persisted")

    def test_update_a_note(self) -> None:
        note = self.store.add("first")
        updated = self.store.update(note.id, text="second")
        self.assertEqual(updated.text, "second")
        self.assertEqual(self.store.get(note.id).text, "second")

    def test_update_unknown_note(self) -> None:
        self.assertIsNone(self.store.update("nope", text="x"))

    def test_delete_a_note(self) -> None:
        note = self.store.add("temporary")
        self.assertTrue(self.store.delete(note.id))
        self.assertFalse(self.store.delete(note.id))
        self.assertEqual(len(self.store.list()), 0)

    def test_pin_and_unpin(self) -> None:
        note = self.store.add("keep")
        self.assertTrue(self.store.toggle_pin(note.id))
        self.assertTrue(self.store.get(note.id).pinned)
        self.assertFalse(self.store.toggle_pin(note.id))
        self.assertFalse(self.store.get(note.id).pinned)

    def test_pinned_notes_come_first(self) -> None:
        plain = self.store.add("plain")
        pinned = self.store.add("pinned")
        self.store.toggle_pin(pinned.id)
        notes = self.store.list()
        self.assertEqual(notes[0].id, pinned.id)
        self.assertEqual(notes[1].id, plain.id)

    def test_search_finds_text(self) -> None:
        self.store.add("invoice 2026")
        self.store.add("shopping list")
        results = self.store.list(query="invoice")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].text, "invoice 2026")

    def test_search_finds_tags(self) -> None:
        self.store.add("something", tags=["work"])
        self.assertEqual(len(self.store.list(query="work")), 1)

    def test_filter_by_tag(self) -> None:
        self.store.add("a", tags=["work"])
        self.store.add("b", tags=["home"])
        results = self.store.list(tag="work")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].text, "a")

    def test_tags_are_cleaned(self) -> None:
        note = self.store.add("x", tags=["#work", " home,life "])
        self.assertEqual(note.tags, ["work", "home", "life"])

    def test_all_tags(self) -> None:
        self.store.add("a", tags=["work"])
        self.store.add("b", tags=["work", "home"])
        self.assertEqual(self.store.all_tags(), ["home", "work"])

    def test_clear_keeps_pinned(self) -> None:
        self.store.add("plain")
        pinned = self.store.add("pinned")
        self.store.toggle_pin(pinned.id)
        removed = self.store.clear()
        self.assertEqual(removed, 1)
        self.assertEqual(len(self.store.list()), 1)

    def test_clear_all(self) -> None:
        self.store.add("a")
        self.store.add("b")
        removed = self.store.clear(keep_pinned=False)
        self.assertEqual(removed, 2)
        self.assertEqual(len(self.store.list()), 0)

    def test_stats(self) -> None:
        self.store.add("hello")
        stats = self.store.stats()
        self.assertEqual(stats["notes"], 1)
        self.assertEqual(stats["pinned"], 0)
        self.assertEqual(stats["characters"], 5)

    def test_oldest_unpinned_notes_are_pruned(self) -> None:
        store = Store(self.db, max_notes=3)
        for index in range(6):
            store.add(f"note {index}")
        self.assertEqual(len(store.list()), 3)

    def test_pinned_notes_survive_pruning(self) -> None:
        store = Store(self.db, max_notes=2)
        keep = store.add("keep me")
        store.toggle_pin(keep.id)
        for index in range(5):
            store.add(f"note {index}")
        texts = [note.text for note in store.list()]
        self.assertIn("keep me", texts)


class ExportImportTests(StoreCase):
    def test_export_json(self) -> None:
        self.store.add("hello")
        out = self.store.export(self.db.parent / "out.json")
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["text"], "hello")

    def test_export_markdown(self) -> None:
        self.store.add("hello")
        out = self.store.export(self.db.parent / "out.md", fmt="md")
        text = out.read_text(encoding="utf-8")
        self.assertIn("hello", text)
        self.assertIn("# QuickNote export", text)

    def test_import_adds_new_notes(self) -> None:
        self.store.add("one")
        out = self.store.export(self.db.parent / "out.json")
        other = Store(self.db.parent / "other.json")
        added = other.import_notes(out)
        self.assertEqual(added, 1)
        self.assertEqual(len(other.list()), 1)

    def test_import_skips_duplicates(self) -> None:
        self.store.add("one")
        out = self.store.export(self.db.parent / "out.json")
        added = self.store.import_notes(out)
        self.assertEqual(added, 0)
        self.assertEqual(len(self.store.list()), 1)

    def test_import_missing_file(self) -> None:
        with self.assertRaises(FileNotFoundError):
            self.store.import_notes(self.db.parent / "nope.json")


class ConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.config = Path(self._tmp.name) / "config.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_default_config(self) -> None:
        config = core.load_config(self.config)
        self.assertEqual(config["hotkey"], core.DEFAULT_HOTKEY)

    def test_save_and_load(self) -> None:
        core.save_config({"hotkey": "ctrl+alt+n"}, self.config)
        config = core.load_config(self.config)
        self.assertEqual(config["hotkey"], "ctrl+alt+n")

    def test_broken_config_falls_back(self) -> None:
        self.config.write_text("{not json", encoding="utf-8")
        config = core.load_config(self.config)
        self.assertEqual(config["hotkey"], core.DEFAULT_HOTKEY)


class HotkeyTests(unittest.TestCase):
    def test_parse_letters(self) -> None:
        modifiers, vk = core.parse_hotkey("ctrl+alt+shift+q")
        self.assertEqual(vk, ord("Q"))
        self.assertTrue(modifiers & core.MOD_CONTROL)
        self.assertTrue(modifiers & core.MOD_ALT)
        self.assertTrue(modifiers & core.MOD_SHIFT)

    def test_parse_digits(self) -> None:
        _modifiers, vk = core.parse_hotkey("ctrl+1")
        self.assertEqual(vk, ord("1"))

    def test_parse_function_keys(self) -> None:
        _modifiers, vk = core.parse_hotkey("f5")
        self.assertEqual(vk, 0x74)

    def test_format_hotkey(self) -> None:
        modifiers, vk = core.parse_hotkey("ctrl+shift+n")
        self.assertEqual(core.format_hotkey(modifiers, vk), "ctrl+shift+n")

    def test_unknown_modifier(self) -> None:
        with self.assertRaises(ValueError):
            core.parse_hotkey("hyper+q")

    def test_unknown_key(self) -> None:
        with self.assertRaises(ValueError):
            core.parse_hotkey("ctrl+!")

    def test_empty_hotkey(self) -> None:
        with self.assertRaises(ValueError):
            core.parse_hotkey("")


class HelperTests(unittest.TestCase):
    def test_note_title_is_one_line(self) -> None:
        note = Note(id="1", text="first line\nsecond line")
        self.assertNotIn("\n", note.title)
        self.assertEqual(note.title, "first line")

    def test_human_size(self) -> None:
        self.assertEqual(core.human_size(0), "0 B")
        self.assertEqual(core.human_size(1024), "1.0 KB")

    def test_version(self) -> None:
        self.assertEqual(core.VERSION, "1.0.0")
        self.assertIn("quicknote", core.PROJECT_URL)


if __name__ == "__main__":
    unittest.main()
