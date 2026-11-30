"""Tkinter desktop app for QuickNote."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import core
from .core import Note, Store


class App:
    def __init__(self, db: str | None = None) -> None:
        self.root = tk.Tk()
        self.root.title("QuickNote")
        self.root.geometry("820x560")
        self.root.minsize(640, 420)

        self.store = Store(db)
        self.config = core.load_config()
        self.search_var = tk.StringVar()
        self.tag_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready.")
        self.quick_window: tk.Toplevel | None = None
        self.listener: core.HotkeyListener | None = None

        self._build()
        self._refresh()
        self._start_hotkey()

    # ------------------------------------------------------------------ ui
    def _build(self) -> None:
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Search:").pack(side="left")
        entry = ttk.Entry(top, textvariable=self.search_var, width=32)
        entry.pack(side="left", padx=4)
        entry.bind("<KeyRelease>", lambda _event: self._refresh())
        ttk.Label(top, text="Tag:").pack(side="left", padx=(10, 0))
        ttk.Entry(top, textvariable=self.tag_var, width=14).pack(side="left", padx=4)
        ttk.Button(top, text="Refresh", command=self._refresh).pack(side="left", padx=4)
        ttk.Button(top, text="New note", command=self._open_quick).pack(side="right", padx=4)

        frame = ttk.Frame(self.root, padding=(8, 0, 8, 0))
        frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frame, columns=("id", "when", "text", "tags", "pin"),
                                 show="headings")
        self.tree.heading("id", text="ID")
        self.tree.heading("when", text="When")
        self.tree.heading("text", text="Note")
        self.tree.heading("tags", text="Tags")
        self.tree.heading("pin", text="Pinned")
        self.tree.column("id", width=70, anchor="e")
        self.tree.column("when", width=140)
        self.tree.column("text", width=430)
        self.tree.column("tags", width=110)
        self.tree.column("pin", width=60, anchor="center")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _event: self._edit())
        self.tree.bind("<Return>", lambda _event: self._edit())

        bar = ttk.Frame(self.root, padding=8)
        bar.pack(fill="x")
        ttk.Button(bar, text="Edit", command=self._edit).pack(side="left", padx=2)
        ttk.Button(bar, text="Pin / Unpin", command=self._toggle_pin).pack(side="left", padx=2)
        ttk.Button(bar, text="Copy", command=self._copy).pack(side="left", padx=2)
        ttk.Button(bar, text="Delete", command=self._delete).pack(side="left", padx=2)
        ttk.Button(bar, text="Export…", command=self._export).pack(side="left", padx=2)
        ttk.Label(bar, textvariable=self.status_var).pack(side="right")

    # ------------------------------------------------------------- hotkey
    def _start_hotkey(self) -> None:
        hotkey = self.config.get("hotkey", core.DEFAULT_HOTKEY)
        self.listener = core.HotkeyListener(hotkey)
        if self.listener.start():
            self.status_var.set(f"global hotkey: {hotkey}")
            self.root.after(100, self._poll_hotkey)
        else:
            self.status_var.set(self.listener.error or "hotkey unavailable")

    def _poll_hotkey(self) -> None:
        if self.listener and self.listener.poll():
            self._open_quick()
        if self.listener and self.listener.error:
            self.status_var.set(self.listener.error)
        self.root.after(100, self._poll_hotkey)

    # ------------------------------------------------------------- actions
    def _selected(self) -> Note | None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("QuickNote", "Select a note first.")
            return None
        return self.store.get(str(self.tree.item(selection[0], "values")[0]))

    def _refresh(self) -> None:
        notes = self.store.list(query=self.search_var.get().strip(),
                                tag=self.tag_var.get().strip())
        self.tree.delete(*self.tree.get_children())
        for note in notes:
            self.tree.insert("", "end", values=(note.id, note.when, note.title,
                                               ", ".join(note.tags),
                                               "yes" if note.pinned else ""))
        stats = self.store.stats()
        self.status_var.set(f"{stats['notes']} note(s) | {stats['pinned']} pinned | "
                            f"{core.human_size(stats['characters'])}")

    def _open_quick(self) -> None:
        """The small always-on-top capture window."""
        if self.quick_window and self.quick_window.winfo_exists():
            self.quick_window.lift()
            self.quick_window.focus_force()
            return

        window = tk.Toplevel(self.root)
        window.title("Quick note")
        window.geometry("420x220+60+60")
        window.attributes("-topmost", bool(self.config.get("always_on_top", True)))
        window.resizable(False, False)
        self.quick_window = window

        ttk.Label(window, text="Type the note, then press Ctrl+Enter to save",
                  padding=(8, 6)).pack(fill="x")
        text = tk.Text(window, height=6, wrap="word", font=("Consolas", 11))
        text.pack(fill="both", expand=True, padx=8)
        text.focus_set()

        tags = ttk.Entry(window)
        tags.pack(fill="x", padx=8, pady=(4, 0))

        buttons = ttk.Frame(window, padding=8)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Save (Ctrl+Enter)", command=lambda: save()).pack(side="right")
        ttk.Button(buttons, text="Close", command=window.destroy).pack(side="right", padx=4)

        def save() -> None:
            content = text.get("1.0", "end").strip()
            if not content:
                window.destroy()
                return
            tag_values = [t for t in tags.get().replace(",", " ").split() if t]
            self.store.add(content, tags=tag_values)
            self._refresh()
            window.destroy()

        def on_key(event) -> None:
            if event.state & 0x4 and event.keysym.lower() == "return":   # ctrl + enter
                save()
            elif event.keysym == "Escape":
                window.destroy()

        window.bind("<Control-Return>", on_key)
        window.bind("<Escape>", on_key)

    def _edit(self) -> None:
        note = self._selected()
        if note is None:
            return
        window = tk.Toplevel(self.root)
        window.title("Edit note")
        window.geometry("520x380")
        text = tk.Text(window, wrap="word", font=("Consolas", 11))
        text.pack(fill="both", expand=True, padx=8, pady=8)
        text.insert("1.0", note.text)
        tags = ttk.Entry(window)
        tags.insert(0, ", ".join(note.tags))
        tags.pack(fill="x", padx=8)

        def save() -> None:
            self.store.update(note.id, text=text.get("1.0", "end"),
                              tags=tags.get().replace(",", " ").split())
            self._refresh()
            window.destroy()

        buttons = ttk.Frame(window, padding=8)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Save", command=save).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="right", padx=4)
        window.bind("<Control-Return>", lambda _event: save())
        window.bind("<Escape>", lambda _event: window.destroy())

    def _toggle_pin(self) -> None:
        note = self._selected()
        if note is None:
            return
        self.store.toggle_pin(note.id)
        self._refresh()

    def _copy(self) -> None:
        note = self._selected()
        if note is None:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(note.text)
            self.status_var.set(f"copied note {note.id}")
        except Exception:  # noqa: BLE001
            messagebox.showerror("QuickNote", "Could not use the clipboard.")

    def _delete(self) -> None:
        note = self._selected()
        if note is None:
            return
        if not messagebox.askyesno("Delete", f"Delete this note?\n\n{note.preview}"):
            return
        self.store.delete(note.id)
        self._refresh()

    def _export(self) -> None:
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("Markdown", "*.md")])
        if not path:
            return
        fmt = "md" if path.lower().endswith(".md") else "json"
        out = self.store.export(path, fmt=fmt)
        self.status_var.set(f"exported to {out}")

    def run(self) -> None:
        self.root.mainloop()
        if self.listener:
            self.listener.stop()


def main(db: str | None = None) -> None:
    App(db).run()


if __name__ == "__main__":
    main()
