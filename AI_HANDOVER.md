# AI_HANDOVER — İndirme Yöneticisi (Download Manager)

> Project: **İndirme Yöneticisi (Download Manager)** · Repository: https://github.com/FenerHotspur/indirme-yoneticisi · Default branch: `main` · Docs written 2026-12-17 during the GitHub migration.

This file is written for any AI assistant (ChatGPT, Gemini, Claude, …) or human developer taking over. It is self-contained: you do not need previous chat history.

## 1. What the project does
Personal IDM-style download manager written from scratch: segmented multi-connection downloads (8 parts, 3 files at once), pause/resume across restarts, queue, clipboard watch, auto-sorting by type, tray icon, yt-dlp/ffmpeg integration, converter (MP4/MKV/MP3/M4A/WAV/GIF) and a Chrome extension.

## 2. Technology and architecture (short; details in ARCHITECTURE.md)
Python 3 (Tkinter-style desktop UI in app.py), local HTTP bridge server.py for the Chrome extension (Manifest V3 in Chrome-Eklentisi/), PowerShell for the portable EXE build.

Repository layout:
- engine.py — download engine
- app.py — UI
- server.py — Chrome bridge
- tray.py — system tray
- araclar.py — yt-dlp / ffmpeg installer
- converter.py — converter
- Chrome-Eklentisi/ — Chrome extension (manifest.json, background.js, content.js, popup.*)
- Baslat.cmd — start; Exe-Yap.cmd/.ps1 — portable build; Kopru-Tani.* — bridge diagnostics

## 3. Current status
**Works (as recorded by the project files; re-verify before relying on it):**
- Per README: segmented downloads, pause/resume, queue, sorting, notifications, tray, autostart, converter, Chrome extension features

**Does not work / known problems:**
- No automated tests
- Not re-verified during the GitHub migration

## 4. Install, build, run
1. Install Python 3.12 (Windows).
2. Run Baslat.cmd (or `python app.py`).
3. Portable EXE: Exe-Yap.cmd (PyInstaller).
4. Chrome: chrome://extensions → Developer mode → Load unpacked → Chrome-Eklentisi/.

## 5. Test
- `python -m py_compile *.py` (syntax). CI: .github/workflows/ci.yml runs it.

CI: `.github/workflows/ci.yml` (python).

## 6. Next tasks (in order)
1. Add unit tests for engine.py (range splitting, resume)
2. Document Python dependencies in requirements.txt (verify imports first)

## 7. Important decisions already taken
- Uses official yt-dlp.exe and ffmpeg downloaded on demand (not bundled)

## 8. Do not change without understanding the dependencies
- server.py port must match the extension background.js

## 9. What is NOT in this repository (and why)
- __pycache__/, portable build output

## 10. History
No previous git history; one snapshot commit of the local folder.

## 11. Rules for whoever continues
- The owner (GitHub: FenerHotspur) makes product decisions; ask before purchases, publishing, deleting, or changing visibility.
- Work on a branch, open a pull request, describe what you tested. Never force-push the default branch.
- Never commit secrets: keystores, passwords, API keys, Plex tokens, `.env` files, `local.properties`.
- Keep this file, PROJECT_STATUS.md and CHANGELOG.md updated in the same pull request as the change.
- A successful command is not proof: re-read/re-run to verify, and write down what was not tested.
