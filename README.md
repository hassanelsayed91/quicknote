# QuickNote

Fast notes with a global hotkey - capture a thought without leaving your app.

![screenshot](docs/screenshot.png)

## Problem

You think of something while you are deep in another program. Opening a notes
app means switching windows, finding the right note, saving, and switching
back. QuickNote puts a single hotkey away: press it, type, press Ctrl+Enter -
the note is saved and you never left what you were doing.

## Features

- A global hotkey (Ctrl+Alt+Shift+Q by default) opens the quick capture window.
- The capture window is small and stays on top of other windows.
- Notes are stored in one human-readable JSON file on your machine.
- Search, tags, pin, edit, delete and copy a note back.
- Export to JSON or Markdown, import a JSON file back.
- Configurable hotkey (`quicknote hotkey --set ctrl+alt+n`).
- Desktop app (Tkinter) and CLI. No runtime dependencies, no network code.

## Install

Download `QuickNote.exe` from the
[Releases](https://github.com/hassanelsayed91/quicknote/releases) page, or run
from source:

```powershell
git clone https://github.com/hassanelsayed91/quicknote.git
cd quicknote
python -m quicknote gui
```

## Examples

```powershell
# add a note from the command line
quicknote add "call the plumber tomorrow" --tag home

# list and search
quicknote list
quicknote list --search plumber
quicknote list --tag home

# show, pin, delete
quicknote show 1a2b3c
quicknote pin 1a2b3c
quicknote delete 1a2b3c

# export / import
quicknote export notes.json
quicknote export notes.md --format md
quicknote import backup.json

# change the global hotkey
quicknote hotkey --set ctrl+alt+n

# open the desktop app (hotkey + note list)
quicknote gui
```

## Safety and privacy

- Notes never leave your machine. QuickNote contains no network code.
- The notes file is plain JSON, so you can read, back up or delete it easily.
- The hotkey is registered only while the app is running and released on exit.
- A global hotkey can collide with another program - QuickNote tells you when
  that happens instead of failing silently.

## Arabic / العربية

**QuickNote** ملاحظات سريعة بمفتاح عام (Hotkey): اضغط Ctrl+Alt+Shift+Q لتفتح
نافذة صغيرة فوق كل النوافذ، اكتب الملاحظة، واضغط Ctrl+Enter لتُحفظ — دون
مغادرة البرنامج الذي تعمل عليه. البحث والوسوم والتثبيت والتصدير إلى
JSON/Markdown. تُحفظ الملاحظات محليًا فقط في ملف JSON واحد، ولا يوجد أي
اتصال بالإنترنت. يمكن تغيير المفتاح: `quicknote hotkey --set ctrl+alt+n`.

## License

MIT
