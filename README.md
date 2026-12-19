<div align="center">

<img src="docs/banner.png" alt="Muse Automator" width="100%">

**A local bridge that gives your Muse agent real hands on your Windows PC** —
files, shell, screenshots, windows, UI automation, jobs and more,
with a live browser dashboard so you can watch and stay in control.

[![Release](https://img.shields.io/badge/release-v2.16.6-2563eb?style=flat-square)](https://github.com/Starford06/Muse-Automator/releases/tag/v2.16.6)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0ea5e9?style=flat-square)](#install)
[![Python](https://img.shields.io/badge/python-3.12%20(stdlib%20only)-3776ab?style=flat-square)](#how-it-works)
[![Dashboard](https://img.shields.io/badge/dashboard-localhost%3A8432-7c3aed?style=flat-square)](#dashboard-tour)
[![License](https://img.shields.io/badge/license-all%20rights%20reserved-64748b?style=flat-square)](#license)

[⬇ Download the installer](https://github.com/Starford06/Muse-Automator/releases/tag/v2.16.6) ·
[Install guide](#install) ·
[Dashboard tour](#dashboard-tour) ·
[Permissions](#permissions) ·
[API reference](#api-quick-reference) ·
[Security](#security)

</div>

---

## What it can do

| | Capability | What it means |
|---|---|---|
| 🗂️ | **Files** | Browse, read, write, rename, upload, download, zip/unzip and organize files anywhere on the PC |
| 💻 | **Shell & console** | Run PowerShell/cmd commands with timeouts, working directory and environment control |
| 🖥️ | **Screen & windows** | Screenshots (full screen or per-window), window list/focus, launch apps, wallpaper, display, volume, brightness |
| 🖱️ | **UI automation** | Click, type, send keys and read the accessibility tree of real Windows apps |
| 📋 | **Clipboard** | Read/write the clipboard with history |
| ⏱️ | **Jobs & macros** | Long-running background jobs with live output, named multi-step macros, schedules, timers and file-watch rules |
| ✉️ | **Agent mail** | A mailbox between you and your agents — chat with your Muse right from the dashboard |
| 📊 | **System insight** | Live CPU/memory/disk gauges, processes, services, ports, event log, battery, network |
| 🔐 | **Permissions** | Ten capability switches you control; blocked capabilities return `403` |
| 🌐 | **Remote access** | A private Tailscale funnel link (`/automator`) so your Muse can reach the PC from anywhere |

Everything runs **windowless** — no flashing console windows — and starts
hidden at every logon with a tray icon and a watchdog that restarts the
bridge if it ever stops.

## Screenshots

<div align="center">
<img src="docs/screenshots/overview.png" alt="Overview dashboard" width="100%">
<br><sub><b>Overview</b> — live system gauges, action tiles, connected agents and the mailbox</sub>
</div>

<table>
<tr>
<td width="50%"><img src="docs/screenshots/chat.png" alt="Chat with Muse"><br><sub><b>Chat with Muse</b> — message your agent from the dashboard; replies land in the thread</sub></td>
<td width="50%"><img src="docs/screenshots/files.png" alt="Files"><br><sub><b>Files</b> — browse, preview, upload, download, rename and delete</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/console.png" alt="Console"><br><sub><b>Console</b> — run commands on the PC with history and live output</sub></td>
<td width="50%"><img src="docs/screenshots/activity.png" alt="Activity"><br><sub><b>Activity</b> — every request, job and agent action, as it happens</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/screenshots/processes.png" alt="Processes"><br><sub><b>Processes</b> — see and manage what's running</sub></td>
<td width="50%"><img src="docs/screenshots/bridge.png" alt="Bridge controls"><br><sub><b>Bridge</b> — restart, stop, autostart and your connection details</sub></td>
</tr>
</table>

## How it works

```mermaid
flowchart LR
    A[You] -->|chat| B[Your Muse agent]
    B -->|HTTPS + token| C[Tailscale funnel<br/>/automator]
    C --> D[Muse Automator bridge<br/>127.0.0.1:8432]
    D --> E[Files & shell]
    D --> F[Screen & UI automation]
    D --> G[Jobs, macros, schedules]
    A -->|watch & control| H[Browser dashboard]
    H --> D
    I[Tray icon + watchdog] -.->|keeps it alive| D
```

- The bridge is a single Python file (`muse_automator.py`, standard library
  only) listening on `127.0.0.1:8432`.
- Every request needs your per-install token (`X-Token` header). Agents
  identify themselves with `X-Agent`, so the dashboard shows who did what.
- Remote access goes through **your own** Tailscale funnel — nothing is
  exposed except through your tailnet identity.
- The dashboard is served by the bridge itself: open
  `http://127.0.0.1:8432/` and press <kbd>Ctrl</kbd>+<kbd>K</kbd> for the
  command palette.

## Install

> **Requirements:** Windows 10/11. Python 3.12 and Tailscale are installed
> automatically by the installer if they're missing (via winget).

1. **Download** `MuseAutomator-2.16.6-Install.zip` from the
   [latest release](https://github.com/Starford06/Muse-Automator/releases/tag/v2.16.6)
   and extract it.
2. **Run** `Install-MuseAutomator.bat`.
3. **Enter the installer password** when asked (typing is hidden — ask the
   person who shared this with you).
4. The installer does the rest:
   - installs Python 3.12 and Tailscale if missing
   - creates your security token (kept across reinstalls)
   - sets up hidden startup: bridge + watchdog + tray icon
   - sets up your remote funnel link
   - copies your link + token to the clipboard and opens your Muse —
     **paste them into your Muse chat** and you're connected
5. Open the **Muse Automator** shortcut on your Desktop any time to watch
   the dashboard.

Verify your download (SHA-256):

```
76816789959de9ccb8ade5c75e4b2fd2f459c7ac43d853f1a407f658a02c07b5
```

See [`GUIDE.txt`](GUIDE.txt) for the one-page user guide. To remove
everything, run `Uninstall-MuseAutomator.bat`.

## Dashboard tour

| Page | What you get |
|---|---|
| **Overview** | Live CPU/memory/disk gauges with history chart, quick action tiles (restart, snapshot, launch app, list windows…), connected agents, mailbox, file locks |
| **Chat with Muse** | A direct thread with your agent — send tasks, read replies, broadcast to everyone |
| **Activity** | A live feed of requests, jobs, macros and agent actions |
| **Console** | Run commands on the PC with history, copyable output and exit codes |
| **Processes** | Running processes with CPU/memory, kill controls |
| **Files** | Full file browser: breadcrumbs, filter, preview, upload/download, rename, delete |
| **UI Automation** | Window snapshots, element trees, click/type/key tools for real apps |
| **Bridge** | Version, host, token, dashboard link, restart/stop and start-on-login |

Extras: dark/light themes, a <kbd>Ctrl</kbd>+<kbd>K</kbd> command palette,
toast notifications, and a screen-edge glow indicator that lights up while
a UI action runs so you always know when the agent is touching your screen.

## Permissions

You decide what the bridge may do. Ten capability switches live in
`permissions.json` next to the bridge (missing keys mean *allowed*); a
blocked capability returns `403 permission denied`. Check the live state
any time at `GET /api/permissions`.

| Capability | Covers |
|---|---|
| `shell` | Commands, jobs, batch runs, macros |
| `files_read` | Reading and downloading files |
| `files_write` | Writing, uploading, renaming, zip/unzip, organizing |
| `files_delete` | Deleting files and emptying trash |
| `ui_control` | Clicks, keys, mouse, focus, opening apps, display/volume/brightness |
| `screenshot` | Screen and window captures |
| `clipboard` | Clipboard read/write and history |
| `mail_send` | Sending agent mail and chat messages |
| `system_actions` | Killing processes, services, lock/hibernate/shutdown/restart, autostart |
| `automation` | Macros, schedules, rules, watchers and timers |

## API quick reference

All endpoints require the `X-Token` header. `X-Agent` names the caller.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Version, uptime, connected agents, job counts |
| `POST /exec` | Run a command (`cmd`, optional `timeout`, `cwd`, `env`) |
| `GET /ls?path=` · `GET /read?path=` · `POST /write` | List, read and write files |
| `GET /api/download?path=` | Download any file as binary |
| `POST /api/jobs` · `GET /api/jobs` | Start and track background jobs |
| `POST /api/mail` · `GET /api/mail` | Agent mailbox (send / poll) |
| `POST /api/screenshot` | Capture the screen or a window |
| `GET /api/windows` · `POST /api/focus` | List and focus windows |
| `POST /api/ui` | UI automation actions (snapshot, click, type…) |
| `POST /api/macros` · `POST /api/schedules` · `POST /api/timer` | Automation building blocks |
| `GET /api/system` · `GET /api/permissions` | Machine info and permission state |

```bash
curl -H "X-Token: YOUR_TOKEN" -H "X-Agent: agent" \
  -X POST http://127.0.0.1:8432/exec \
  -d '{"cmd": "echo hello from my PC"}'
```

## Security

- **Localhost first.** The bridge binds to `127.0.0.1` only; remote access
  is your own Tailscale funnel.
- **Token auth.** A random per-install token guards every endpoint. Keep
  `bridge_token.txt` private — anyone with the token can control the PC.
  The bridge itself refuses to delete or overwrite its own token file.
- **You hold the switches.** Permissions (above) can disable whole
  capability groups, and the tray/dashboard can stop the bridge instantly.
- **Installer gate.** The installer password is verified by SHA-256 hash
  only; the password itself is never stored. Forking? Change the `HASH`
  value in `Install-MuseAutomator.bat`.
- **Visible by design.** A screen-edge glow shows while UI actions run,
  and the Activity page logs everything.

## Repository layout

| File | Purpose |
|---|---|
| `muse_automator.py` | The bridge — API, dashboard, mailbox, jobs, UI automation (Python stdlib only) |
| `Install-MuseAutomator.bat` | Password-gated installer (auto-installs Python + Tailscale) |
| `Uninstall-MuseAutomator.bat` | Clean uninstaller |
| `MuseAutomator-Tray.ps1` | Tray icon (dashboard, restart, exit) |
| `Watch-MuseAutomator-Loop.ps1` | Watchdog — restarts the bridge if it stops |
| `Start-MuseAutomator-Hidden.*` | Hidden logon launcher (no console windows) |
| `GUIDE.txt` | One-page user guide |
| `docs/` | Banner and dashboard screenshots |

The release zip also bundles `agent-desktop.exe` (the UI-automation
helper) and the VC++ runtime DLLs it needs; those binaries are not kept
in this repo.

## FAQ

**Do I need to keep a terminal open?** No. The bridge starts hidden at
logon and lives in the tray.

**Can my Muse reach the PC when I'm away?** Yes — through your Tailscale
funnel link, with your token.

**What if I reinstall?** Your token, mailbox and settings are preserved;
the installer verifies this loudly before touching anything.

**How do I stop it right now?** Tray icon → Exit, or the dashboard's
**Stop bridge** tile. It stays down until next logon.

**Which Muse does it work with?** Any Muse agent that can make HTTPS
requests with headers — paste your link + token into your Muse chat and
it takes it from there.

## License

Personal project by **Starford Omwocha**. All rights reserved.

<div align="center">
<sub>Built with Python's standard library · Runs on Windows 10/11 · Dashboard at <code>127.0.0.1:8432</code></sub>
</div>
