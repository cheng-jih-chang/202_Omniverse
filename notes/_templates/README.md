# Notes templates

Copy these when creating a new note under `notes/`:

| File | Use |
|------|-----|
| `bilingual-note.html` | Offline bilingual HTML note (theme + 中文/EN) |
| `note.zh_tw.md` | Traditional Chinese Markdown |
| `note.en.md` | English Markdown |

Replace `NN_Note-Title` with the real filename stem (e.g. `02_Kit-Extensions`). The starting title must stay identical to that stem:

- HTML: `<title>`, `.brand`, page-intro `<h1>`
- Markdown: first `#` heading

After renaming a note file, run:

```powershell
.\notes\_scripts\Sync-NoteTitles.ps1
```

Cursor also runs `.cursor/hooks/sync-note-titles.ps1` on `afterFileEdit` for `notes/**` so titles track the current filename.

Cursor auto-applies format rules via `.cursor/rules/notes-format.mdc` when editing `notes/**`.
