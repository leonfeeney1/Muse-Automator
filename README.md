# Muse Automator

A local HTTP bridge that lets your Muse agent work on your Windows PC:
files, shell commands, screenshots, window control, clipboard, mail
between agents, background jobs, macros and more — with a browser
dashboard to watch and control it all.

## Install

1. Download the installer zip from the releases/links provided by the
   person who shared this with you, and extract it.
2. Double-click `Install-MuseAutomator.bat`.
3. Enter the installer password (typing is hidden).
4. The installer does the rest:
   - installs Python 3.12 and Tailscale automatically if missing (winget)
   - creates a security token (kept across reinstalls)
   - sets up hidden startup: bridge + watchdog + tray icon, no console windows
   - sets up your remote link (Tailscale funnel, `/automator` path)
   - copies your link + token to the clipboard and opens your Muse —
     paste them into your Muse chat and you're connected

See `GUIDE.txt` for the quick user guide.

## What you get

- **Dashboard** at `http://127.0.0.1:8432/` — overview, system stats,
  files, terminal, mail, windows & screen, jobs & macros, settings
  (Ctrl+K command palette)
- **Tray icon** — dashboard, restart, exit
- **Permissions** — capability switches (shell, files read/write/delete,
  UI control, screenshot, clipboard, mail, system actions, automation)
  enforced by the bridge; blocked capabilities return `403`
- **No console flashes** — every child process runs windowless
- **Watchdog** — restarts the bridge if it ever stops

## Security

- The bridge binds to localhost (`127.0.0.1:8432`) and requires a
  per-install token (`X-Token` header). Keep `bridge_token.txt` private —
  anyone with the token can control the PC.
- Remote access goes through your own Tailscale funnel link.
- The installer password is verified by SHA-256 hash only; the password
  itself is never stored. Forking? Change the `HASH` value in
  `Install-MuseAutomator.bat`.

## Files

- `muse_automator.py` — the bridge (Python, stdlib only)
- `Install-MuseAutomator.bat` — password-gated installer
- `Uninstall-MuseAutomator.bat` — uninstaller
- `MuseAutomator-Tray.ps1` — tray icon
- `Watch-MuseAutomator-Loop.ps1` — watchdog
- `Start-MuseAutomator-Hidden.*` — hidden startup launcher
- `GUIDE.txt` — quick user guide

The installer zip also bundles `agent-desktop.exe` (UI automation) and
the VC++ runtime DLLs it needs; those binaries are not in this repo.

## License

Personal project by Starford Omwocha. All rights reserved.
