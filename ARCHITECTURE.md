# Architecture — İndirme Yöneticisi (Download Manager)
> Project: **İndirme Yöneticisi (Download Manager)** · Repository: https://github.com/FenerHotspur/indirme-yoneticisi · Default branch: `main` · Docs written 2026-12-17 during the GitHub migration.

## Stack
Python 3 (Tkinter-style desktop UI in app.py), local HTTP bridge server.py for the Chrome extension (Manifest V3 in Chrome-Eklentisi/), PowerShell for the portable EXE build.

## Components / folders
- engine.py — download engine
- app.py — UI
- server.py — Chrome bridge
- tray.py — system tray
- araclar.py — yt-dlp / ffmpeg installer
- converter.py — converter
- Chrome-Eklentisi/ — Chrome extension (manifest.json, background.js, content.js, popup.*)
- Baslat.cmd — start; Exe-Yap.cmd/.ps1 — portable build; Kopru-Tani.* — bridge diagnostics

## Key decisions
- Uses official yt-dlp.exe and ffmpeg downloaded on demand (not bundled)

## Sensitive areas
- server.py port must match the extension background.js
