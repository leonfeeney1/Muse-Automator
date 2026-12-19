#!/usr/bin/env python3
"""
Muse Automator 2.16.6 -- a from-scratch rebuild of the Windows laptop bridge.

What it is
----------
A small web server that lets Muse (your AI assistant) see, edit and run
things on this Windows laptop over your private Tailscale network, plus a
dashboard you can open in a browser to watch everything live.

STDLIB ONLY. No pip packages, no venv, no build step. It runs with plain
    py -3 muse_automator.py
on a freshly reset Windows laptop that has nothing but Python installed.

How to run it
-------------
    py -3 muse_automator.py            # port 8432 (the Tailscale funnel port)
    py -3 muse_automator.py --port 18432   # scratch port, for testing

On first run it prints a TOKEN and saves it to bridge_token.txt next to
this file. Copy that token to Muse once; it is reused on every restart.
If you are upgrading from v6, copy the old bridge_token.txt into this
folder BEFORE the first run and the token stays the same.

Endpoints (every one needs the X-Token header, except /dashboard and
/api/activity which also accept ?token= in the URL)
------------------------------------------------------------------------
Legacy (identical JSON shapes to v6 -- the VM helpers depend on them):
    GET  /ls?path=<folder>            list a folder
    GET  /read?path=<file>            read a file as text
    POST /write   {"path","content"}  write a file (creates parent dirs)
    POST /exec    {"cmd"}             run a command (cmd.exe on Windows)
    GET  /dashboard?token=<tok>       live dashboard (browser)
    GET  /api/activity?token=<tok>    stats + recent request feed
    POST /api/clear?token=<tok>       clear the activity feed

New in v2:
    GET  /api/system                 CPU, memory, disks, uptime, battery,
                                      hostname, user, network
    GET  /api/processes              running processes (pid, name, memory)
    POST /api/kill     {"pid"}        terminate a process
    POST /api/mkdir    {"path"}       create a folder (parents too)
    POST /api/delete   {"path"}       delete a file or folder
    POST /api/rename   {"old","new"}  move / rename a file or folder
    GET  /api/download?path=<file>    download a file (binary-safe)
    GET  /api/ui/status              is the agent-desktop CLI present?
    POST /api/ui       {"action",...} drive Windows apps through the
                                      agent-desktop CLI (UI Automation)
    GET  /api/ui/indicator          is the on-screen banner showing now?
    POST /api/ui/indicator          {"visible": true, "for_seconds": 60}
                                      force the banner on or off
    GET  /api/autostart              does the bridge start at logon?
    POST /api/autostart              {"enabled": true|false} create or
                                      remove the Startup shortcut

New in v2.7 (multi-agent coordination -- see COORDINATION.md):
    Any request may carry an X-Agent header naming the caller
    ("agent", ...). Absent means "unknown" and behaves
    exactly as before. Identity feeds presence, the mailbox and locks.
    POST /api/mail    {"to","text","reply_to"?}  message an agent (or "all")
    GET  /api/mail?for=<agent>&since=<id>         poll the mailbox
    GET  /api/mail?recent=<n>                     latest n messages, all
                                                  recipients, newest first
                                                  (dashboard view; does not
                                                  advance anyone's cursor)
    POST /api/lock    {"path","ttl_seconds"?}     exclusive file lock
    POST /api/unlock  {"path"}                    release own lock
    GET  /api/locks                               live locks
    GET  /api/agents                              presence + unread mail
    /write, /api/delete and /api/rename refuse with 409 while a
    DIFFERENT agent holds a live lock on the target. /read returns the
    file's sha256; /write accepts base_sha256 (or "none") and refuses
    with 409 if the file changed since. Mailbox and locks persist next
    to this script (mailbox.jsonl, locks.json).
    While a /api/ui action runs, a drawn cursor glides to the action
    target with a name tag showing WHO is controlling the screen
    (agent teal, unknown grey), with a ripple ring where
    clicks land. Send X-Agent on /api/ui calls so the pointer names you
    correctly. Preview without clicking: POST /api/ui/indicator
    {"pointer_preview": {"x": 960, "y": 540, "agent": "agent",
    "seconds": 3}}.
New in v2.8 (19 Dec 2026):
    GET  /api/health                 version, uptime, pid, agents, jobs
    POST /api/jobs     {"cmd"}       start a long command in background
    GET  /api/jobs                   list jobs (running + recent)
    GET  /api/jobs?id=<n>&tail=<n>   one job with output tail
    POST /api/jobs/kill {"id"}       kill a running job's process tree
    POST /api/upload   {"path","content_base64","sha256"?}
                                      binary-safe file write (verified)
    POST /api/hash     {"path"}      sha256 + size of a file
    POST /api/zip      {"paths","dest"}   zip files/folders
    POST /api/unzip    {"path","dest"}    extract a zip
    GET  /api/search?root=&q=&ext=&limit= filename search (bounded)
    POST /api/notify   {"title","text"}   Windows toast notification
    POST /api/open     {"path"|"url"}     open file/folder/URL/app
    GET  /api/clipboard              clipboard text
    POST /api/clipboard {"text"}     set clipboard text
    GET  /api/ports                  listening TCP ports + pids
    GET  /api/windows                visible top-level windows
    POST /api/screenshot {"max_width"?}   screen PNG (base64)
New in v2.9 (19 Dec 2026):
    GET  /api/tasks                  scheduled tasks + last/next run
    GET  /api/services?limit=        Windows services
    GET  /api/network                interfaces, IPs, Wi-Fi SSID/signal
    GET  /api/env                    environment variables
    GET  /api/recent?limit=          recently used files
    GET  /api/trash                  recycle bin count + size
    POST /api/trash/empty {"confirm":true}  empty the recycle bin
    POST /api/lock-screen            lock the Windows session
    POST /api/shortcut/fix           give the desktop dashboard
                                      shortcut the automator icon
                                      (also self-heals at startup)
    Dashboard Overview gains Health and Jobs tiles.
New in v2.10 (19 Dec 2026): dashboard design overhaul -- liquid-glass
    tiles and sidebar over an aurora backdrop, Inter typography,
    gradient accent system, glass command palette and toasts, custom
    scrollbars. Same pages, ids and behaviour; dark and light themes.
New in v2.11 (19 Dec 2026):
    GET  /api/volume                 master volume + mute
    POST /api/volume {"level","muted"}  set volume / mute
    GET  /api/brightness             screen brightness
    POST /api/brightness {"level"}   set brightness
    GET  /api/startup                startup programs
    GET  /api/displays               monitors + resolutions
    GET  /api/battery                charge / status / runtime
    GET  /api/wifi/scan              nearby Wi-Fi networks
    GET  /api/usb                    present USB devices
    GET  /api/drives                 drives with size/free
    GET  /api/fonts?limit=           installed font families
    POST /api/wallpaper {"path"}     set desktop wallpaper
    GET  /api/idle                   seconds since last input
    GET  /api/foreground             foreground window title/pid
    POST /api/focus {"match"}        bring window to front by title
    POST /api/sleep {"confirm":true} sleep the machine
    POST /api/hibernate {"confirm":true} hibernate the machine
New in v2.12 (19 Dec 2026):
    /exec gains timeout_seconds, cwd, env, idempotency_key (retry
      after a transport timeout returns the original result)
    GET  /api/jobs?id=&offset=       job output from byte offset
    /api/processes now carries commandline, ppid, start time
    GET  /api/events?log=&level=&n=  Windows event log tail
    GET  /api/registry?path=HKLM\\... registry values + subkeys (read)
    POST /api/batch {"ops":[{method,path,body}]}  many calls, 1 request
    POST /api/watch {"path","ttl_seconds"?}  file watch -> mailbox
    GET  /api/watches                active watches
    POST /api/watch/stop {"id"}      stop a watch
    GET  /api/tailscale              tailscale status (self + peers)
    POST /api/screenshot gains format jpeg, quality, region {x,y,w,h}
    GET  /api/requests?n=            request audit tail
    /api/system disks[] fixed (was empty on this machine)
New in v2.13 (19 Dec 2026): the new features get a dashboard surface --
    Overview gains Controls (volume/brightness sliders, mute, battery,
    lock, screenshot, empty recycle bin) and Machine+ (Wi-Fi, Tailscale,
    drives, foreground, idle) tiles. UI Automation page gains screenshot
    preview, clipboard read/set, media keys, quick launch, and a live
    windows list with Focus buttons. POST /api/media {"action"}.
New in v2.14 (19 Dec 2026): printers, bluetooth, installed apps,
    ping, dns, notes scratchpad (dashboard Notes tile), countdown
    timer -> toast (Tools tile), mouse move/click/scroll, hotkeys,
    display on/off.
New in v2.15 (19 Dec 2026): system-info, gpu, defender, firewall,
    connections, arp, shares, local users, weather (Nairobi, Open-Meteo
    keyless), uuid/password utilities; Weather/Security/System Info/
    Utilities dashboard tiles; symmetrical tile grid (equal spans and
    heights per row).
New in v2.16 (19 Dec 2026): direct chat to Muse from the dashboard
    (mailbox-backed, Boss <-> agent), macros (named step
    sequences), scheduler (one-shot + recurring), automation rules
    (idle/battery/time triggers), clipboard history, cleanup
    (largest files, duplicates, organize Downloads, empty temp),
    service start/stop/restart, run scheduled task, kill by port.
    The dashboard Overview shows the coordination layer live: Agents
    (presence, unread mail, held locks), Mailbox (recent messages) and
    Locks tiles, refreshed every few seconds. Dashboard requests carry
    X-Agent: dashboard so they are attributed honestly.

UI automation (agent-desktop)
------------------------------
POST /api/ui shells out to the agent-desktop CLI (vercel-labs/agent-desktop).
The bridge looks for agent-desktop.exe in this order:
    1. the AGENT_DESKTOP_BIN environment variable
    2. next to this script (muse_automator.py's own folder)
    3. anywhere on PATH (agent-desktop / agent-desktop.exe)
    4. %LOCALAPPDATA%\\agent-desktop\\agent-desktop.exe
    5. %USERPROFILE%\\Downloads\\agent-desktop.exe
If the binary is missing, /api/ui answers with a clean JSON error
(ok:false + the download URL) instead of crashing. Nothing else breaks.

Download the CLI (v1.4.1, Windows x64) from:
    https://github.com/vercel-labs/agent-desktop/releases/download/v1.4.1/agent-desktop-v1.4.1-x86_64-pc-windows-msvc.tar.gz
    SHA-256 6eedf935ad62b73bd8fe2ce029d870694455f9a0b26bc5a548d4e0eebf8a0f7d
Extract it (Windows ships tar:  tar -xf <file>  in PowerShell) and put
agent-desktop.exe next to this script, or anywhere on PATH.
Do NOT confuse it with agent-desktop-ffi-*.zip -- that is the C library,
not the CLI, and it does not contain agent-desktop.exe.

While a UI action runs, the screen frame glows with the Apple Intelligence
gradient -- a soft, diffused light bleeding in from the very edge, pastel
purple / pink / blue / coral / orange, brightest at the edge with a long
faint tail inward, breathing gently and fading in/out over ~0.4s. There is
no banner or pill -- just the glow, like Apple Intelligence on iPhone. It
is click-through and never takes focus, so it cannot steal a click from
the app being driven. Pressing Esc on the laptop stops the action in
flight and pauses UI control for a minute (physical Esc only -- the
agent's own Esc keypresses are ignored). Metadata actions (version,
status, permissions) never touch the screen and do not show it. Force it
on or off with POST /api/ui/indicator -- GET /api/ui/indicator reports
its state.

Security notes
--------------
* Only someone with the token can call it, and it only listens while
  this window is open. The funnel exposes it on the public internet,
  so the token is the only thing standing between the world and your
  files -- keep bridge_token.txt private, same as a password.
* /api/delete refuses to delete this script, bridge_token.txt, the
  bridge's own folder, or a filesystem root. /api/kill refuses the
  bridge's own process.
* /api/ui actions that take the foreground (type, right-click, focus,
  drag, ...) need the --headed flag and WILL move the mouse / steal
  focus on the laptop. Headless-safe actions (snapshot, click,
  set-value, list-*, clipboard-get) work without disturbing anything.
"""

import argparse
import base64
import collections
import csv
import ctypes
import datetime
import difflib
import hashlib
import io
import json
import os
import platform
import queue
import secrets
import shutil
import signal
import socket
import subprocess

# Never flash console windows: every child process runs windowless.
if os.name == "nt":
    _CREATE_NO_WINDOW = 0x08000000
    _orig_popen = subprocess.Popen

    class _NoWindowPopen(_orig_popen):
        def __init__(self, *args, **kwargs):
            kwargs.setdefault("creationflags", _CREATE_NO_WINDOW)
            super().__init__(*args, **kwargs)

    subprocess.Popen = _NoWindowPopen
    _orig_run = subprocess.run

    def _no_window_run(*args, **kwargs):
        kwargs.setdefault("creationflags", _CREATE_NO_WINDOW)
        return _orig_run(*args, **kwargs)

    subprocess.run = _no_window_run
import sys
import threading
import time
import urllib.error
import uuid
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "2.16.6"
DEFAULT_PORT = 8432
EXEC_TIMEOUT = 120          # seconds, for /exec
UI_TIMEOUT_MS = 60000       # default timeout for one agent-desktop call
UI_TIMEOUT_MAX_MS = 120000
MAX_DIFF_LINES = 40         # cap for diffs shown in the log
MAX_PREVIEW_LINES = 6       # cap for read previews
MAX_OUT_LINES = 12          # cap for command output shown in the log
ACTIVITY_MAX = 120          # how many recent requests the dashboard keeps
RATE_WINDOW = 1800          # seconds of request-rate history for the sparkline
DOWNLOAD_CHUNK = 65536      # bytes per chunk when streaming a download
PROCESSES_MAX = 200         # most processes /api/processes ever returns

# ---------------------------------------------------------------------------
# agent-desktop (UI automation CLI) -- see the module docstring for the
# download URL. The FFI zip is NOT the CLI.
# ---------------------------------------------------------------------------
AGENT_DESKTOP_VERSION = "1.4.1"
AGENT_DESKTOP_DOWNLOAD_URL = (
    "https://github.com/vercel-labs/agent-desktop/releases/download/"
    "v1.4.1/agent-desktop-v1.4.1-x86_64-pc-windows-msvc.tar.gz"
)
AGENT_DESKTOP_SHA256 = (
    "6eedf935ad62b73bd8fe2ce029d870694455f9a0b26bc5a548d4e0eebf8a0f7d"
)
AGENT_DESKTOP_FFI_NOTE = (
    "agent-desktop-ffi-v1.4.1-x86_64-pc-windows-msvc.zip is the C library, "
    "not the CLI -- it does not contain agent-desktop.exe."
)


def _base_dir():
    # When packaged as a Windows exe (PyInstaller), __file__ points into a
    # temp extraction folder; the real home is the exe's own directory.
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = _base_dir()
SCRIPT_PATH = os.path.abspath(__file__)
TOKEN_FILE = os.path.join(BASE_DIR, "bridge_token.txt")
# --- Agent permissions (controlled from the Muse Automator app) -------------
# permissions.json in BASE_DIR maps capability -> bool. Missing file or
# missing keys mean "allowed" (the pre-permissions behaviour). The local
# app (X-Agent: automator-app) is always exempt so Alan can always manage
# the bridge from the app itself.
PERMISSIONS_FILE = os.path.join(BASE_DIR, "permissions.json")
_PERMISSION_DEFAULTS = {
    "shell": True, "files_read": True, "files_write": True,
    "files_delete": True, "ui_control": True, "screenshot": True,
    "clipboard": True, "mail_send": True, "system_actions": True,
    "automation": True,
}
_PERMISSION_MAP = {
    ("POST", "/exec"): "shell",
    ("POST", "/api/jobs"): "shell",
    ("POST", "/api/batch"): "shell",
    ("POST", "/api/task/run"): "shell",
    ("POST", "/api/macros/run"): "shell",
    ("GET", "/read"): "files_read",
    ("GET", "/api/download"): "files_read",
    ("POST", "/write"): "files_write",
    ("POST", "/api/mkdir"): "files_write",
    ("POST", "/api/rename"): "files_write",
    ("POST", "/api/upload"): "files_write",
    ("POST", "/api/unzip"): "files_write",
    ("POST", "/api/zip"): "files_write",
    ("POST", "/api/organize-downloads"): "files_write",
    ("POST", "/api/empty-temp"): "files_write",
    ("POST", "/api/delete"): "files_delete",
    ("POST", "/api/trash/empty"): "files_delete",
    ("POST", "/api/ui"): "ui_control",
    ("POST", "/api/ui/indicator"): "ui_control",
    ("POST", "/api/keys"): "ui_control",
    ("POST", "/api/mouse"): "ui_control",
    ("POST", "/api/focus"): "ui_control",
    ("POST", "/api/open"): "ui_control",
    ("POST", "/api/wallpaper"): "ui_control",
    ("POST", "/api/display"): "ui_control",
    ("POST", "/api/media"): "ui_control",
    ("POST", "/api/volume"): "ui_control",
    ("POST", "/api/brightness"): "ui_control",
    ("POST", "/api/screenshot"): "screenshot",
    ("GET", "/api/clipboard"): "clipboard",
    ("GET", "/api/clipboard/history"): "clipboard",
    ("POST", "/api/clipboard"): "clipboard",
    ("POST", "/api/mail"): "mail_send",
    ("POST", "/api/chat"): "mail_send",
    ("POST", "/api/kill"): "system_actions",
    ("POST", "/api/jobs/kill"): "system_actions",
    ("POST", "/api/kill-port"): "system_actions",
    ("POST", "/api/service"): "system_actions",
    ("POST", "/api/lock-screen"): "system_actions",
    ("POST", "/api/hibernate"): "system_actions",
    ("POST", "/api/shutdown"): "system_actions",
    ("POST", "/api/restart"): "system_actions",
    ("POST", "/api/autostart"): "system_actions",
    ("POST", "/api/shortcut/fix"): "system_actions",
    ("POST", "/api/macros"): "automation",
    ("POST", "/api/macros/delete"): "automation",
    ("POST", "/api/schedules"): "automation",
    ("POST", "/api/rules"): "automation",
    ("POST", "/api/watch"): "automation",
    ("POST", "/api/watch/stop"): "automation",
    ("POST", "/api/timer"): "automation",
}
_perm_cache = {"mtime": None, "values": dict(_PERMISSION_DEFAULTS)}


def _load_permissions():
    try:
        mtime = os.path.getmtime(PERMISSIONS_FILE)
    except OSError:
        return dict(_PERMISSION_DEFAULTS)
    if _perm_cache["mtime"] != mtime:
        values = dict(_PERMISSION_DEFAULTS)
        try:
            with open(PERMISSIONS_FILE, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k in values:
                    if k in data:
                        values[k] = bool(data[k])
        except Exception:
            pass
        _perm_cache["mtime"] = mtime
        _perm_cache["values"] = values
    return _perm_cache["values"]


def _permission_denied(method, path, agent):
    """Return the capability name if this request is turned off, else None."""
    if agent == "automator-app":
        return None
    cap = _PERMISSION_MAP.get((method, path))
    if cap is None:
        return None
    if _load_permissions().get(cap, True):
        return None
    return cap




def _load_or_create_token():
    """Reuse the saved token across restarts so it only needs pasting once."""
    try:
        with open(TOKEN_FILE, "r", encoding="utf-8") as f:
            tok = f.read().strip()
        if tok:
            return tok, False
    except FileNotFoundError:
        pass
    tok = secrets.token_hex(16)
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(tok)
    return tok, True


TOKEN, _TOKEN_FRESH = _load_or_create_token()
PORT = DEFAULT_PORT
EXEC_TIMEOUT_S = EXEC_TIMEOUT


# ---------------------------------------------------------------------------
# Autostart -- the Startup shortcut that starts the bridge at logon.
# The installer creates it; the dashboard toggle and the tray menu turn it
# on/off. Deleting it only affects the NEXT logon -- it never stops the
# bridge that is already running.
# ---------------------------------------------------------------------------
def _autostart_shortcut_path():
    """Path of the Startup shortcut, or None where it cannot exist."""
    appdata = os.environ.get("APPDATA", "")
    if not appdata:
        return None
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu",
                        "Programs", "Startup", "MuseAutomator.lnk")


def _autostart_enabled():
    """True if the Startup shortcut exists (bridge starts at logon)."""
    path = _autostart_shortcut_path()
    return bool(path and os.path.exists(path))


def _set_autostart(enabled):
    """Create or delete the Startup shortcut. Returns (ok, detail)."""
    path = _autostart_shortcut_path()
    if not path:
        return False, "autostart is only supported on Windows (APPDATA not set)"
    if enabled:
        if os.path.exists(path):
            return True, "already on"
        # Create the shortcut the same way the installer does
        # (WScript.Shell, hidden powershell, 15s delay).
        dest = BASE_DIR.replace("'", "''")
        ps = (
            "$d='" + dest + "'; "
            "$q=[char]34; $s=New-Object -ComObject WScript.Shell; "
            "$st=$env:APPDATA+'\\Microsoft\\Windows\\Start Menu\\Programs\\Startup'; "
            "$l=$s.CreateShortcut($st+'\\MuseAutomator.lnk'); "
            "$l.TargetPath='powershell.exe'; "
            "$l.Arguments='-NoProfile -WindowStyle Hidden -Command '+$q+'Start-Sleep 15; py -3 '+$q+$d+'\\muse_automator.py'+$q+$q; "
            "$l.WorkingDirectory=$d; "
            "$l.Description='Muse Automator 2.6.1 bridge. Starts at logon.'; "
            "$l.Save()"
        )
        try:
            p = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-Command", ps],
                capture_output=True, text=True, errors="replace", timeout=30)
        except Exception as e:  # noqa: BLE001
            return False, str(e)
        if p.returncode != 0:
            return False, (p.stderr or p.stdout or "powershell failed").strip()[:200]
        if not os.path.exists(path):
            return False, "shortcut was not created"
        return True, "created"
    if not os.path.exists(path):
        return True, "already off"
    try:
        os.remove(path)
    except Exception as e:  # noqa: BLE001
        return False, str(e)
    return True, "removed"

# ---------------------------------------------------------------------------
# Colours: plain ANSI. Windows Terminal handles them; cmd.exe mostly does.
# (v6 tried colorama when installed; v2 is stdlib-only, so no colorama.)
# ---------------------------------------------------------------------------
try:
    import colorama  # noqa: F401  -- only if it happens to be installed
    colorama.init()
except ImportError:
    pass

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"
WHITE = "\033[37m"
GRAY = "\033[90m"

if os.environ.get("NO_COLOR"):
    RESET = BOLD = DIM = RED = GREEN = YELLOW = BLUE = ""
    MAGENTA = CYAN = WHITE = GRAY = ""

WIDTH = 64
_PRINT_LOCK = threading.Lock()
_REQUEST_COUNT = 0
_COUNT_LOCK = threading.Lock()
_STATS = {"ls": 0, "read": 0, "write": 0, "exec": 0, "bytes_written": 0,
          "system": 0, "processes": 0, "kill": 0, "mkdir": 0, "delete": 0,
          "rename": 0, "download": 0, "ui": 0, "autostart": 0,
          "mail": 0, "lock": 0}
_STARTED_AT = datetime.datetime.now()
ACTIVITY = collections.deque(maxlen=ACTIVITY_MAX)
_RATE = collections.deque()  # epoch seconds of each tracked request
_REQ_CTX = threading.local()  # per-request agent name (v2.7), read by _emit


def _next_id():
    global _REQUEST_COUNT
    with _COUNT_LOCK:
        _REQUEST_COUNT += 1
        return _REQUEST_COUNT


def _ts(dt=None):
    return (dt or datetime.datetime.now()).strftime("%H:%M:%S")


def _p(text):
    with _PRINT_LOCK:
        print(text, flush=True)


def _rule(left, right=""):
    fill = WIDTH - len(left) - len(right) - 2
    if fill < 3:
        fill = 3
    _p(f"{DIM}{'─' * 2} {RESET}{left}{DIM} {'─' * fill} {RESET}{right}")


def _fmt_size(n):
    return f"{n:,} chars" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"


def _fmt_bytes(n):
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    if n < 1024 * 1024 * 1024:
        return f"{n / 1024 / 1024:.1f} MB"
    return f"{n / 1024 / 1024 / 1024:.2f} GB"


def _shorten(text, limit):
    text = text.replace("\t", "    ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _diff_parts(old, new):
    """Return (adds, dels, diff_lines) where diff_lines are (kind, text)."""
    if old is None:
        lines = new.splitlines()
        return len(lines), 0, [("newfile", None)] + [("add", l) for l in lines]
    if old == new:
        return 0, 0, [("same", None)]
    diff = list(difflib.unified_diff(
        old.splitlines(), new.splitlines(), lineterm="", n=2))
    body = [d for d in diff if not (d.startswith("---") or d.startswith("+++"))]
    adds = sum(1 for d in body if d.startswith("+"))
    dels = sum(1 for d in body if d.startswith("-"))
    parts = []
    for d in body:
        if d.startswith("+"):
            parts.append(("add", d))
        elif d.startswith("-"):
            parts.append(("del", d))
        elif d.startswith("@@"):
            parts.append(("hunk", d))
        else:
            parts.append(("ctx", d))
    return adds, dels, parts


# ---------------------------------------------------------------------------
# Activity entries: single source of truth for terminal + dashboard.
# ---------------------------------------------------------------------------
def _emit(entry):
    """Render one activity entry to the terminal and store it for the dashboard."""
    entry.setdefault("agent", getattr(_REQ_CTX, "agent", "unknown"))
    with _PRINT_LOCK:
        ACTIVITY.append(entry)
    rid, method, endpoint = entry["id"], entry["method"], entry["endpoint"]
    mcol = GREEN if method == "GET" else CYAN
    who = entry.get("agent", "unknown")
    _rule(f"{BOLD}#{rid:03d}{RESET} {mcol}{BOLD}{method}{RESET} "
          f"{YELLOW}{endpoint}{RESET}"
          + (f" {DIM}· {who}{RESET}" if who != "unknown" else ""),
          f"{GRAY}{entry['time']}{RESET}")
    kind = entry["kind"]
    if kind == "write":
        _p(f"   {WHITE}{_shorten(entry['title'], WIDTH - 4)}{RESET}")
        parts = entry["diff"]
        if parts and parts[0][0] == "newfile":
            _p(f"   {GREEN}{BOLD}✚ new file{RESET}")
            shown = 0
            for k, t in parts[1:]:
                if shown >= MAX_DIFF_LINES:
                    break
                _p(f"   {GREEN}+ {_shorten(t, WIDTH - 6)}{RESET}")
                shown += 1
        elif parts and parts[0][0] == "same":
            _p(f"   {GRAY}no changes (content identical){RESET}")
        else:
            _p(f"   {DIM}@@ {entry['adds']} addition{'s' if entry['adds'] != 1 else ''}, "
               f"{entry['dels']} deletion{'s' if entry['dels'] != 1 else ''} @@{RESET}")
            shown = 0
            for k, t in parts:
                if shown >= MAX_DIFF_LINES:
                    break
                if k == "add":
                    _p(f"   {GREEN}{_shorten(t, WIDTH - 4)}{RESET}")
                elif k == "del":
                    _p(f"   {RED}{_shorten(t, WIDTH - 4)}{RESET}")
                elif k == "hunk":
                    _p(f"   {CYAN}{_shorten(t, WIDTH - 4)}{RESET}")
                else:
                    _p(f"   {DIM}{_shorten(t, WIDTH - 4)}{RESET}")
                shown += 1
            if len(parts) - shown > 0:
                _p(f"   {DIM}… {len(parts) - shown} more diff lines{RESET}")
    elif kind == "exec":
        _p(f"   {YELLOW}$ {_shorten(entry['title'], WIDTH - 6)}{RESET}")
        out = entry.get("output_lines") or []
        if out:
            _p(f"   {DIM}── output ──{RESET}")
            for ln in out[:MAX_OUT_LINES]:
                _p(f"   {DIM}{_shorten(ln, WIDTH - 5)}{RESET}")
            if len(out) - MAX_OUT_LINES > 0:
                _p(f"   {DIM}… {len(out) - MAX_OUT_LINES} more lines{RESET}")
        err = entry.get("error_lines") or []
        if err:
            _p(f"   {DIM}── errors ──{RESET}")
            for ln in err[:MAX_OUT_LINES]:
                _p(f"   {RED}{_shorten(ln, WIDTH - 5)}{RESET}")
    elif kind == "read":
        _p(f"   {_shorten(entry['title'], WIDTH - 4)}")
        _p(f"   {DIM}── preview ──{RESET}")
        for i, ln in enumerate(entry.get("preview_lines") or [], 1):
            if i > MAX_PREVIEW_LINES:
                break
            _p(f"   {GRAY}{i:>3} │{RESET} {DIM}{_shorten(ln, WIDTH - 10)}{RESET}")
    elif kind == "ls":
        _p(f"   {_shorten(entry['title'], WIDTH - 4)}")
        for name, is_dir, size in (entry.get("entries") or [])[:8]:
            icon = "▸" if is_dir else "·"
            col = CYAN if is_dir else WHITE
            extra = "" if is_dir else f" {GRAY}{_fmt_size(size)}{RESET}"
            _p(f"   {DIM}{icon}{RESET} {col}{_shorten(name, 40)}{RESET}{extra}")
    elif kind == "denied":
        _p(f"   {RED}{BOLD}!! bad token, denied{RESET}")
    elif kind == "error":
        _p(f"   {RED}{entry.get('title', '')}{RESET}")
    else:
        # New v2 kinds (system, processes, kill, mkdir, delete, rename,
        # download, ui): one plain line, no special rendering.
        _p(f"   {_shorten(entry.get('title', ''), WIDTH - 4)}")
    ok = entry.get("ok", True)
    mark = f"{GREEN}✔" if ok else f"{RED}✘"
    extra = entry.get("result_extra", "")
    line = f"   {mark if kind == 'exec' else (GREEN if ok else RED)}{'─' * 2}▶{RESET} {entry['result']}"
    if extra:
        line += f" {DIM}·{RESET} {extra}"
    _p(line)


def _show_denied(method, endpoint):
    _emit({"id": _next_id(), "time": _ts(), "method": method,
           "endpoint": endpoint, "kind": "denied", "ok": False,
           "result": f"{RED}401 bad token{RESET}", "result_extra": ""})


# ---------------------------------------------------------------------------
# System information -- stdlib only, platform-branched.
# Windows uses ctypes against kernel32; Linux reads /proc (used by the VM
# test rig). Anything that fails returns None instead of crashing the call.
# ---------------------------------------------------------------------------
def _primary_ip():
    """Best guess at the machine's LAN IP without sending any traffic."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # no packets are sent by connect() on UDP
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def _all_ipv4():
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        return sorted({info[4][0] for info in infos})
    except OSError:
        return []


def _cpu_percent_windows():
    """Overall CPU usage via GetSystemTimes, sampled 0.3s apart."""
    try:
        kernel32 = ctypes.windll.kernel32

        class FILETIME(ctypes.Structure):
            _fields_ = [("low", ctypes.c_uint32), ("high", ctypes.c_uint32)]

        def read():
            idle, kernel, user = FILETIME(), FILETIME(), FILETIME()
            if not kernel32.GetSystemTimes(
                    ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
                return None
            to_int = lambda f: (f.high << 32) | f.low
            return to_int(idle), to_int(kernel), to_int(user)

        a = read()
        if a is None:
            return None
        time.sleep(0.3)
        b = read()
        if b is None:
            return None
        idle_d = b[0] - a[0]
        total_d = (b[1] - a[1]) + (b[2] - a[2])
        if total_d <= 0:
            return 0.0
        return round(100.0 * (1.0 - idle_d / total_d), 1)
    except Exception:
        return None


def _cpu_percent_linux():
    """Overall CPU usage from /proc/stat, sampled 0.3s apart."""
    try:
        def read():
            with open("/proc/stat", "r", encoding="utf-8") as f:
                parts = f.readline().split()
            vals = [int(x) for x in parts[1:]]
            return vals[3], sum(vals)  # idle, total

        idle_a, total_a = read()
        time.sleep(0.3)
        idle_b, total_b = read()
        total_d = total_b - total_a
        if total_d <= 0:
            return 0.0
        return round(100.0 * (1.0 - (idle_b - idle_a) / total_d), 1)
    except Exception:
        return None


def _memory_windows():
    try:
        kernel32 = ctypes.windll.kernel32

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        st = MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return None
        total = st.ullTotalPhys
        avail = st.ullAvailPhys
        return {"total": total, "available": avail, "used": total - avail,
                "percent": round(100.0 * (total - avail) / total, 1) if total else 0.0}
    except Exception:
        return None


def _memory_linux():
    try:
        info = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                key, _, rest = line.partition(":")
                info[key.strip()] = int(rest.strip().split()[0]) * 1024
        total = info.get("MemTotal", 0)
        avail = info.get("MemAvailable", info.get("MemFree", 0))
        return {"total": total, "available": avail, "used": total - avail,
                "percent": round(100.0 * (total - avail) / total, 1) if total else 0.0}
    except Exception:
        return None


def _disks_windows():
    """One entry per logical drive: {"drive", "total", "free", "used", "percent"}.
    v2.12: shutil.disk_usage per drive letter (the GetLogicalDriveStringsW
    buffer parse returned [] on Boss's machine -- 19 Dec 2026)."""
    out = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        drive = f"{letter}:\\"
        if not os.path.exists(drive):
            continue
        try:
            usage = shutil.disk_usage(drive)
        except OSError:
            continue
        t, f = usage.total, usage.free
        out.append({"drive": drive, "total": t, "free": f, "used": t - f,
                    "percent": round(100.0 * (t - f) / t, 1) if t else 0.0})
    return out


def _disks_linux():
    out = []
    for mount in ("/", os.path.expanduser("~")):
        try:
            st = os.statvfs(mount)
            total = st.f_blocks * st.f_frsize
            free = st.f_bavail * st.f_frsize
            out.append({"drive": mount, "total": total, "free": free,
                        "used": total - free,
                        "percent": round(100.0 * (total - free) / total, 1) if total else 0.0})
        except OSError:
            pass
    # de-duplicate when home is on /
    seen, uniq = set(), []
    for d in out:
        if d["drive"] not in seen:
            seen.add(d["drive"])
            uniq.append(d)
    return uniq


def _uptime_seconds_windows():
    try:
        return int(ctypes.windll.kernel32.GetTickCount64() // 1000)
    except Exception:
        return None


def _uptime_seconds_linux():
    try:
        with open("/proc/uptime", "r", encoding="utf-8") as f:
            return int(float(f.read().split()[0]))
    except Exception:
        return None


def _battery_windows():
    try:
        kernel32 = ctypes.windll.kernel32

        class SYSTEM_POWER_STATUS(ctypes.Structure):
            _fields_ = [
                ("ACLineStatus", ctypes.c_byte),
                ("BatteryFlag", ctypes.c_byte),
                ("BatteryLifePercent", ctypes.c_byte),
                ("SystemStatusFlag", ctypes.c_byte),
                ("BatteryLifeTime", ctypes.c_ulong),
                ("BatteryFullLifeTime", ctypes.c_ulong),
            ]

        st = SYSTEM_POWER_STATUS()
        if not kernel32.GetSystemPowerStatus(ctypes.byref(st)):
            return None
        if st.BatteryFlag == 128:  # no system battery
            return {"present": False, "percent": None, "charging": None,
                    "ac_power": st.ACLineStatus == 1}
        pct = None if st.BatteryLifePercent == 255 else int(st.BatteryLifePercent)
        return {"present": True, "percent": pct,
                "charging": bool(st.BatteryFlag & 8),
                "ac_power": st.ACLineStatus == 1}
    except Exception:
        return None


def _battery_linux():
    try:
        base = "/sys/class/power_supply"
        for name in sorted(os.listdir(base)):
            if not name.startswith("BAT"):
                continue
            cap_path = os.path.join(base, name, "capacity")
            status_path = os.path.join(base, name, "status")
            if not os.path.exists(cap_path):
                continue
            with open(cap_path, "r", encoding="utf-8") as f:
                pct = int(f.read().strip())
            status = ""
            try:
                with open(status_path, "r", encoding="utf-8") as f:
                    status = f.read().strip()
            except OSError:
                pass
            return {"present": True, "percent": pct,
                    "charging": status.lower() == "charging",
                    "ac_power": status.lower() in ("charging", "full")}
        return {"present": False, "percent": None, "charging": None, "ac_power": None}
    except Exception:
        return None


def get_system_info():
    """Full machine snapshot for GET /api/system. Never raises."""
    is_win = sys.platform.startswith("win")
    try:
        username = os.environ.get("USERNAME") or os.environ.get("USER") or ""
        if not username:
            try:
                import getpass
                username = getpass.getuser()
            except Exception:
                username = ""
    except Exception:
        username = ""
    if is_win:
        cpu = _cpu_percent_windows()
        mem = _memory_windows()
        disks = _disks_windows()
        uptime = _uptime_seconds_windows()
        battery = _battery_windows()
    else:
        cpu = _cpu_percent_linux()
        mem = _memory_linux()
        disks = _disks_linux()
        uptime = _uptime_seconds_linux()
        battery = _battery_linux()
    bridge_up = datetime.datetime.now() - _STARTED_AT
    return {
        "hostname": socket.gethostname(),
        "username": username,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "cpu_percent": cpu,
        "memory": mem,
        "disks": disks,
        "uptime_seconds": uptime,
        "battery": battery,
        "network": {"primary_ip": _primary_ip(), "addresses": _all_ipv4()},
        "bridge": {"version": VERSION, "port": PORT,
                   "uptime_seconds": int(bridge_up.total_seconds())},
    }


# ---------------------------------------------------------------------------
# Processes -- tasklist on Windows, ps on Linux. No psutil, no pip.
# ---------------------------------------------------------------------------
def list_processes():
    """Return [{"pid","name","cpu","mem_mb","ppid"}] sorted by memory desc."""
    procs = []
    if sys.platform.startswith("win"):
        try:
            data = _ps_json(
                "Get-CimInstance Win32_Process | ForEach-Object { "
                "[PSCustomObject]@{ pid=$_.ProcessId; name=$_.Name; "
                "ppid=$_.ParentProcessId; cmd=$_.CommandLine; "
                "start=[string]$_.CreationDate; "
                "mem_mb=[Math]::Round($_.WorkingSetSize/1MB,1) } } "
                "| ConvertTo-Json -Depth 3", timeout=60)
            rows = data if isinstance(data, list) else [data]
            for row in rows:
                procs.append({"pid": row.get("pid"), "name": row.get("name"),
                              "cpu": None, "mem_mb": row.get("mem_mb") or 0,
                              "ppid": row.get("ppid"),
                              "commandline": row.get("cmd"),
                              "start": row.get("start")})
            procs.sort(key=lambda d: d["mem_mb"], reverse=True)
            return procs[:PROCESSES_MAX]
        except Exception:
            procs = []
        try:
            p = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
                text=True, errors="replace", timeout=30)
            # Columns: "Image Name","PID","Session Name","Session#","Mem Usage"
            reader = csv.reader(io.StringIO(p.stdout))
            for row in reader:
                if len(row) < 5:
                    continue
                try:
                    pid = int(row[1])
                    mem_kb = int(row[4].replace(",", "").replace(" K", "").strip())
                except ValueError:
                    continue
                procs.append({"pid": pid, "name": row[0], "cpu": None,
                              "mem_mb": round(mem_kb / 1024, 1), "ppid": None})
        except Exception:
            return []
    else:
        try:
            p = subprocess.run(
                ["ps", "-eo", "pid,ppid,comm,%cpu,%mem,rss", "--no-headers"],
                capture_output=True, text=True, errors="replace", timeout=30)
            for line in p.stdout.splitlines():
                parts = line.split(None, 5)
                if len(parts) < 6:
                    continue
                try:
                    pid, ppid = int(parts[0]), int(parts[1])
                    cpu = float(parts[3])
                    rss_kb = int(parts[5])
                except ValueError:
                    continue
                procs.append({"pid": pid, "name": parts[2], "cpu": cpu,
                              "mem_mb": round(rss_kb / 1024, 1), "ppid": ppid})
        except Exception:
            return []
    procs.sort(key=lambda d: d["mem_mb"], reverse=True)
    return procs[:PROCESSES_MAX]


def kill_process(pid):
    """Terminate a process. Returns (ok, detail). Refuses the bridge itself."""
    if not isinstance(pid, int) or pid <= 0:
        return False, "pid must be a positive integer"
    if pid == os.getpid():
        return False, "refusing to kill the bridge itself"
    if sys.platform.startswith("win") and pid <= 4:
        return False, "refusing to kill a system process (pid <= 4)"
    if sys.platform.startswith("win"):
        try:
            p = subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                               capture_output=True, text=True, errors="replace", timeout=30)
            if p.returncode == 0:
                return True, "terminated (taskkill /F)"
            return False, (p.stderr or p.stdout or "taskkill failed").strip()
        except Exception as e:
            return False, str(e)
    try:
        os.kill(pid, signal.SIGTERM)
        deadline = time.time() + 2.0
        while time.time() < deadline:
            try:
                os.kill(pid, 0)
            except OSError:
                return True, "terminated (SIGTERM)"
            time.sleep(0.2)
        os.kill(pid, signal.SIGKILL)
        return True, "terminated (SIGKILL after SIGTERM timed out)"
    except ProcessLookupError:
        return False, "no such process"
    except PermissionError:
        return False, "permission denied"
    except Exception as e:
        return False, str(e)


# ---------------------------------------------------------------------------
# File safety guards for /api/delete and /api/rename.
# ---------------------------------------------------------------------------
def _protected_path(path):
    """True if the path must never be deleted or renamed away."""
    try:
        ap = os.path.abspath(path)
    except Exception:
        return True
    if ap.casefold() in (BASE_DIR.casefold(), SCRIPT_PATH.casefold(),
                         TOKEN_FILE.casefold(), MAILBOX_FILE.casefold(),
                         LOCKS_FILE.casefold(), AGENTS_FILE.casefold()):
        return True
    # A filesystem root (C:\, /) is never a valid target.
    root = os.path.abspath(os.path.join(ap, os.sep)) if False else None
    if ap in (os.path.abspath(os.sep),):
        return True
    if len(ap) == 3 and ap[1] == ":" and ap[2] in ("\\", "/"):  # e.g. C:\
        return True
    return False


# ---------------------------------------------------------------------------
# agent-desktop (UI automation CLI)
# ---------------------------------------------------------------------------
def find_agent_desktop():
    """Locate agent-desktop.exe. Returns (path_or_None, [places_searched])."""
    searched = []
    cands = []
    env_bin = os.environ.get("AGENT_DESKTOP_BIN")
    if env_bin:
        cands.append(env_bin)
    cands.append(os.path.join(BASE_DIR, "agent-desktop.exe"))
    cands.append(os.path.join(BASE_DIR, "agent-desktop"))
    for name in ("agent-desktop", "agent-desktop.exe"):
        found = shutil.which(name)
        if found:
            cands.append(found)
    if sys.platform.startswith("win"):
        home = os.path.expanduser("~")
        cands.append(os.path.join(home, "Downloads", "agent-desktop.exe"))
        local = os.environ.get("LOCALAPPDATA", "")
        if local:
            cands.append(os.path.join(local, "agent-desktop", "agent-desktop.exe"))
        pf = os.environ.get("ProgramFiles", "")
        if pf:
            cands.append(os.path.join(pf, "agent-desktop", "agent-desktop.exe"))
    for cand in cands:
        searched.append(cand)
        if cand and os.path.isfile(cand):
            return cand, searched
    return None, searched


def agent_desktop_status():
    """{"available", "path", "version", "download_url", "searched"}."""
    path, searched = find_agent_desktop()
    if not path:
        return {"available": False, "path": None, "version": None,
                "download_url": AGENT_DESKTOP_DOWNLOAD_URL,
                "sha256": AGENT_DESKTOP_SHA256,
                "hint": "Download the CLI (not the -ffi- zip), extract "
                        "agent-desktop.exe next to the bridge or onto PATH.",
                "searched": searched}
    version = None
    try:
        p = subprocess.run([path, "version"], capture_output=True,
                           text=True, errors="replace", timeout=15)
        version = (p.stdout or p.stderr or "").strip().splitlines()
        version = version[0].strip() if version else None
    except Exception:
        version = None
    return {"available": True, "path": path, "version": version,
            "download_url": AGENT_DESKTOP_DOWNLOAD_URL,
            "sha256": AGENT_DESKTOP_SHA256,
            "searched": searched}


# ---------------------------------------------------------------------------
# On-screen indicator -- an Apple Intelligence style glow around the
# screen frame, visible while Muse is driving the desktop through
# agent-desktop.
# tkinter (stdlib) draws it; a dedicated daemon thread owns the Tk event
# loop so the HTTP server never blocks on the GUI. The window is
# click-through (WS_EX_TRANSPARENT) and never takes focus, so it can never
# steal a click or a keystroke from the app being driven. On a machine
# without tkinter (or off Windows) the indicator is silently a no-op.
# ---------------------------------------------------------------------------
INDICATOR_IDLE_SECONDS = 5       # hide this long after the last UI action
INDICATOR_FORCE_MAX_SECONDS = 600
INDICATOR_STOP_LATCH_SECONDS = 60  # Esc pauses UI control for this long
INDICATOR_GLOW_MARGIN = 0       # zero inset -- the light touches the edge
INDICATOR_GLOW_RADIUS = 10      # match the laptop panel's own corners

# Apple Intelligence gradient stops (clone palette -- Apple publishes no
# hexes). Pastel-leaning, conic order clockwise from the top: purple ->
# pink -> blue -> coral -> orange -> light purple -> purple.
_APPLE_STOPS = [
    (0.000, (188, 130, 243)),   # purple #BC82F3
    (0.167, (245, 185, 234)),   # pale pink #F5B9EA
    (0.333, (141, 159, 255)),   # blue #8D9FFF
    (0.500, (255, 103, 120)),   # coral #FF6778
    (0.667, (255, 186, 113)),   # pale orange #FFBA71
    (0.833, (198, 134, 255)),   # light purple #C686FF
    (1.000, (188, 130, 243)),   # purple (wrap)
]


def _apple_gradient(t):
    """Apple Intelligence gradient colour at position t in [0, 1)."""
    t = t % 1.0
    for i in range(len(_APPLE_STOPS) - 1):
        t0, c0 = _APPLE_STOPS[i]
        t1, c1 = _APPLE_STOPS[i + 1]
        if t0 <= t <= t1:
            f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            r = round(c0[0] + (c1[0] - c0[0]) * f)
            g = round(c0[1] + (c1[1] - c0[1]) * f)
            b = round(c0[2] + (c1[2] - c0[2]) * f)
            return f"#{r:02x}{g:02x}{b:02x}"
    return "#3b82f6"


def _lighten(hex_color, amount=0.6):
    """Blend a hex colour toward white (soft halo pass)."""
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    r = round(r + (255 - r) * amount)
    g = round(g + (255 - g) * amount)
    b = round(b + (255 - b) * amount)
    return f"#{r:02x}{g:02x}{b:02x}"


def _rounded_rect_points(w, h, margin, radius):
    """Points around a rounded-rectangle perimeter (clockwise from top)."""
    import math
    pts = []
    step = 36  # px along straight edges
    # top edge (left -> right)
    x = margin + radius
    while x < w - margin - radius:
        pts.append((x, margin))
        x += step
    pts.append((w - margin - radius, margin))
    # top-right corner (arc -90..0 deg)
    cx, cy = w - margin - radius, margin + radius
    for a in range(-90, 1, 10):
        rad = math.radians(a)
        pts.append((cx + radius * math.cos(rad), cy + radius * math.sin(rad)))
    # right edge (top -> bottom)
    y = margin + radius
    while y < h - margin - radius:
        pts.append((w - margin, y))
        y += step
    pts.append((w - margin, h - margin - radius))
    # bottom-right corner (arc 0..90 deg)
    cx, cy = w - margin - radius, h - margin - radius
    for a in range(0, 91, 10):
        rad = math.radians(a)
        pts.append((cx + radius * math.cos(rad), cy + radius * math.sin(rad)))
    # bottom edge (right -> left)
    x = w - margin - radius
    while x > margin + radius:
        pts.append((x, h - margin))
        x -= step
    pts.append((margin + radius, h - margin))
    # bottom-left corner (arc 90..180 deg)
    cx, cy = margin + radius, h - margin - radius
    for a in range(90, 181, 10):
        rad = math.radians(a)
        pts.append((cx + radius * math.cos(rad), cy + radius * math.sin(rad)))
    # left edge (bottom -> top)
    y = h - margin - radius
    while y > margin + radius:
        pts.append((margin, y))
        y -= step
    pts.append((margin, margin + radius))
    # top-left corner (arc 180..270 deg)
    cx, cy = margin + radius, margin + radius
    for a in range(180, 271, 10):
        rad = math.radians(a)
        pts.append((cx + radius * math.cos(rad), cy + radius * math.sin(rad)))
    return pts


# ---------------------------------------------------------------------------
# Agent cursor overlay (v2.7): while a /api/ui action runs, a drawn
# pointer glides to the action target with a name tag showing WHO is
# controlling the screen. Colour per agent so Kerry can tell at a glance:
# Agent teal, unknown grey. Drawn on a second transparent
# click-through window using the same technique as the glow frame; it
# never takes focus and Esc still stops everything.
# ---------------------------------------------------------------------------
CURSOR_GLIDE_SECONDS = 0.26     # pointer glide to a new target
CURSOR_LINGER_SECONDS = 3.5     # pointer stays this long after last action
CURSOR_RIPPLE_SECONDS = 0.65    # click pulse lifetime
_AGENT_COLORS = {"agent": "#0F766E", "unknown": "#6B7280",
                 "dashboard": "#38BDF8"}
_AGENT_LABELS = {"agent": "Agent", "unknown": "Unknown agent",
                 "dashboard": "Dashboard"}
_AGENT_PALETTE = ["#0EA5E9", "#DB2777", "#059669", "#DC2626", "#4F46E5",
                  "#B45309"]
_UI_CLICK_ACTIONS = frozenset({"click", "double-click", "right-click",
                               "middle-click", "tap", "mouse-click"})


def _agent_color(name):
    if name in _AGENT_COLORS:
        return _AGENT_COLORS[name]
    return _AGENT_PALETTE[sum(name.encode()) % len(_AGENT_PALETTE)]


def _agent_label(name):
    return _AGENT_LABELS.get(name, name)


def _xy_pair(x, y):
    try:
        x, y = float(x), float(y)
    except (TypeError, ValueError):
        return None
    if x != x or y != y:  # NaN
        return None
    if not (-10000 <= x <= 20000 and -10000 <= y <= 20000):
        return None
    return (x, y)


def _find_xy(obj, depth=0):
    """Best-effort target coordinates from an agent-desktop result."""
    if depth > 6 or not isinstance(obj, dict):
        return None
    for key in ("center", "centre", "point", "position", "location"):
        v = obj.get(key)
        if isinstance(v, dict):
            p = _xy_pair(v.get("x"), v.get("y"))
            if p:
                return p
        elif isinstance(v, (list, tuple)) and len(v) >= 2:
            p = _xy_pair(v[0], v[1])
            if p:
                return p
    for key in ("bounds", "rect", "frame", "bounding_box", "bbox"):
        v = obj.get(key)
        if isinstance(v, dict):
            if "width" in v and "height" in v:
                p = _xy_pair(v.get("x"), v.get("y"))
                if p:
                    try:
                        return (p[0] + float(v["width"]) / 2,
                                p[1] + float(v["height"]) / 2)
                    except (TypeError, ValueError):
                        pass
            if all(k in v for k in ("left", "right", "top", "bottom")):
                try:
                    return ((float(v["left"]) + float(v["right"])) / 2,
                            (float(v["top"]) + float(v["bottom"])) / 2)
                except (TypeError, ValueError):
                    pass
    if "x" in obj and "y" in obj:
        p = _xy_pair(obj.get("x"), obj.get("y"))
        if p:
            return p
    for v in obj.values():
        if isinstance(v, dict):
            p = _find_xy(v, depth + 1)
            if p:
                return p
        elif isinstance(v, list):
            for item in v[:20]:
                if isinstance(item, dict):
                    p = _find_xy(item, depth + 1)
                    if p:
                        return p
    return None


def _ui_target_xy(body, result=None):
    """Cursor target: explicit body x/y wins, then CLI result coords,
    else None (pointer stays at its last known position)."""
    if isinstance(body, dict) and "x" in body and "y" in body:
        p = _xy_pair(body.get("x"), body.get("y"))
        if p:
            return p
    if isinstance(result, dict):
        return _find_xy(result)
    return None


def _pill_points(x, y, w, h, r):
    """Rounded-rectangle polygon points (for smooth canvas polygons)."""
    return [x + r, y, x + w - r, y, x + w, y, x + w, y + r,
            x + w, y + h - r, x + w, y + h, x + w - r, y + h,
            x + r, y + h, x, y + h, x, y + h - r,
            x, y + r, x, y]



class _ScreenIndicator:
    """Amber top-of-screen banner, visible only during UI automation."""

    def __init__(self):
        self._lock = threading.RLock()
        self._in_progress = 0
        self._last_activity = 0.0       # monotonic time of the last UI action
        self._force_until = 0.0         # monotonic time; 0 = no force
        self._visible = False
        self._queue = queue.Queue()
        self._thread = None
        self._stopped_until = 0.0    # monotonic; Esc pauses UI control
        self._current_proc = None    # agent-desktop Popen in flight
        self._stopped_proc = None    # proc the Esc hook terminated
        self._hook = None            # low-level keyboard hook handle
        self._hook_proc = None       # hook callback (kept alive)
        self._glow_canvas = None     # fullscreen canvas for the frame glow
        self._glow_bright = []       # bright core segment ids (3 px)
        self._glow_halo = []         # bloom segment ids (8 px, softened)
        self._glow_wash = []         # faint wash segment ids (18 px)
        self._glow_tick = 0          # animation clock
        self._fade_alpha = 0.0       # current window opacity (fade in/out)
        self._fade_target = 0.0      # 0 = hidden, 1 = fully shown
        # agent cursor overlay state (v2.7)
        self._cursor_agent = None     # who is controlling, or None
        self._cursor_pos = None       # (x, y) current drawn position
        self._cursor_target = None    # (x, y) glide destination
        self._cursor_from = None      # (x, y) glide start
        self._cursor_glide_start = 0.0
        self._cursor_last = 0.0       # monotonic; last cursor activity
        self._cursor_preview_until = 0.0
        self._cursor_alpha = 0.0
        self._ripples = []            # [{x, y, start, color}]
        self._screen_size = None      # (w, h) once the overlay thread runs

    # -- called from HTTP handler threads ----------------------------------
    def note_ui_start(self):
        with self._lock:
            self._in_progress += 1
            self._last_activity = time.monotonic()
        self._ensure_thread()
        self._send("show")

    def note_ui_end(self):
        with self._lock:
            self._in_progress = max(0, self._in_progress - 1)
            self._last_activity = time.monotonic()
        self._send("tick")

    def force(self, visible, for_seconds=60):
        """Force the banner on (for up to N seconds) or off, on demand."""
        with self._lock:
            if visible:
                self._force_until = time.monotonic() + max(
                    1, min(int(for_seconds), INDICATOR_FORCE_MAX_SECONDS))
            else:
                self._force_until = 0.0
        self._ensure_thread()
        self._send("show" if visible else "hide")

    def note_cursor(self, agent, x=None, y=None, click=False):
        """Show the agent cursor gliding to (x, y); click adds a ripple.

        x/y None keeps the last known position (screen centre first time).
        Never raises: the overlay must never block a UI action.
        """
        try:
            now = time.monotonic()
            with self._lock:
                self._cursor_agent = agent
                self._cursor_last = now
                if x is not None and y is not None:
                    target = (float(x), float(y))
                    if self._cursor_pos is None:
                        self._cursor_pos = target
                    self._cursor_from = self._cursor_pos
                    self._cursor_target = target
                    self._cursor_glide_start = now
                if click:
                    pos = self._cursor_target or self._cursor_pos
                    if pos is not None:
                        self._ripples.append(
                            {"x": pos[0], "y": pos[1], "start": now,
                             "color": _agent_color(agent)})
            self._ensure_thread()
            self._send("cursor")
        except Exception:
            pass

    def preview_cursor(self, agent, x=None, y=None, seconds=3):
        """Show the cursor without clicking (verification / demo)."""
        try:
            secs = max(1, min(int(seconds), 30))
        except (TypeError, ValueError):
            secs = 3
        with self._lock:
            self._cursor_preview_until = time.monotonic() + secs
        self.note_cursor(agent, x, y, click=False)

    def _cursor_active_locked(self, now):
        if self._cursor_agent is None:
            return False
        if now < self._stopped_until:
            return False
        return (now < self._cursor_preview_until
                or (now - self._cursor_last) < CURSOR_LINGER_SECONDS)

    def cursor_state(self):
        with self._lock:
            if self._cursor_agent is None:
                return None
            pos = self._cursor_target or self._cursor_pos
            return {"agent": self._cursor_agent,
                    "label": _agent_label(self._cursor_agent),
                    "color": _agent_color(self._cursor_agent),
                    "x": pos[0] if pos else None,
                    "y": pos[1] if pos else None,
                    "active": self._cursor_active_locked(time.monotonic())}

    def request_stop(self):
        """Esc pressed while the pill is up: stop the action, pause control."""
        with self._lock:
            self._stopped_until = time.monotonic() + INDICATOR_STOP_LATCH_SECONDS
            self._force_until = 0.0
            self._cursor_last = 0.0
            self._cursor_preview_until = 0.0
            self._ripples = []
            proc = self._current_proc
            self._stopped_proc = proc
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
        self._send("hide")

    def is_stopped(self):
        with self._lock:
            return time.monotonic() < self._stopped_until

    def stopped_retry_after(self):
        with self._lock:
            if time.monotonic() >= self._stopped_until:
                return 0
            return max(0, int(self._stopped_until - time.monotonic()))

    def take_stop_for(self, proc):
        """True if the Esc hook terminated this exact proc (clears the flag)."""
        with self._lock:
            if self._stopped_proc is proc and proc is not None:
                self._stopped_proc = None
                return True
            self._stopped_proc = None
            return False

    def set_proc(self, proc):
        with self._lock:
            self._current_proc = proc

    def clear_proc(self):
        with self._lock:
            self._current_proc = None

    def is_visible(self):
        with self._lock:
            return self._visible

    def state(self):
        with self._lock:
            stopped = time.monotonic() < self._stopped_until
            return {"visible": self._visible,
                    "in_progress": self._in_progress,
                    "force_until": self._force_until or None,
                    "last_activity": self._last_activity or None,
                    "stopped": stopped,
                    "stopped_retry_after_seconds":
                        max(0, int(self._stopped_until - time.monotonic()))
                        if stopped else None,
                    "cursor": self.cursor_state()}

    # -- internal -----------------------------------------------------------
    def _send(self, cmd):
        if self._thread is not None and self._thread.is_alive():
            self._queue.put(cmd)

    def _ensure_thread(self):
        if self._thread is not None and self._thread.is_alive():
            return
        if os.name != "nt":
            return  # the banner is a Windows-only feature
        try:
            import tkinter  # noqa: F401  (verified present on the laptop)
        except Exception:
            return
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="screen-indicator")
        self._thread.start()

    def _should_show(self):
        now = time.monotonic()
        with self._lock:
            if now < self._stopped_until:
                return False  # Esc latch wins over everything
            if now < self._force_until:
                return True
            if self._in_progress > 0:
                return True
            return (now - self._last_activity) < INDICATOR_IDLE_SECONDS

    def _run(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except Exception:
            return
        root.withdraw()
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        # Apple Intelligence style: a glowing gradient border around the
        # whole screen frame -- no banner, no pill, no text. The window is
        # fullscreen and transparent except for the border itself.
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"{sw}x{sh}+0+0")
        win.configure(bg="#FF00FF")
        win.attributes("-transparentcolor", "#FF00FF")
        win.attributes("-alpha", 0.0)
        win.withdraw()  # hidden until poll decides to show it (fades in)
        canvas = tk.Canvas(win, width=sw, height=sh, bg="#FF00FF",
                           highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        self._glow_canvas = canvas
        pts = _rounded_rect_points(sw, sh, INDICATOR_GLOW_MARGIN,
                                   INDICATOR_GLOW_RADIUS)
        n = len(pts)
        # Three stacked passes of the same gradient -- the "light" trick:
        # a crisp core at the edge, a bloom, and a long faint wash inward.
        # Lines are centred on the screen edge, so half of each width is
        # clipped off-screen and the visible tail falls off exponentially.
        self._glow_wash = []
        self._glow_halo = []
        self._glow_bright = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            color = _apple_gradient(i / n)
            self._glow_wash.append(canvas.create_line(
                x1, y1, x2, y2, fill=_lighten(color, 0.88),
                width=18, capstyle="round", joinstyle="round"))
            self._glow_halo.append(canvas.create_line(
                x1, y1, x2, y2, fill=_lighten(color, 0.5),
                width=8, capstyle="round", joinstyle="round"))
            self._glow_bright.append(canvas.create_line(
                x1, y1, x2, y2, fill=color,
                width=3, capstyle="round", joinstyle="round"))
        self._make_click_through(win)
        # Agent cursor window: same transparent click-through technique,
        # separate window so the pointer stays fully opaque while the
        # glow breathes underneath it.
        cwin = tk.Toplevel(root)
        cwin.overrideredirect(True)
        cwin.attributes("-topmost", True)
        cwin.geometry(f"{sw}x{sh}+0+0")
        cwin.configure(bg="#FF00FF")
        cwin.attributes("-transparentcolor", "#FF00FF")
        cwin.attributes("-alpha", 0.0)
        cwin.withdraw()
        ccanvas = tk.Canvas(cwin, width=sw, height=sh, bg="#FF00FF",
                            highlightthickness=0)
        ccanvas.pack(fill="both", expand=True)
        self._make_click_through(cwin)
        with self._lock:
            self._screen_size = (sw, sh)
            if self._cursor_pos is None:
                self._cursor_pos = (sw / 2, sh / 2)
                self._cursor_target = self._cursor_pos
                self._cursor_from = self._cursor_pos
        cursor_items = {"arrow": None, "pill": None, "label": None,
                        "ripples": {}}
        self._install_esc_hook()

        def draw_cursor():
            now = time.monotonic()
            with self._lock:
                active = self._cursor_active_locked(now)
                agent = self._cursor_agent
                pos = self._cursor_pos
                target = self._cursor_target
                start_pos = self._cursor_from
                glide_start = self._cursor_glide_start
                ripples = list(self._ripples)
                self._ripples = [r for r in self._ripples
                                 if now - r["start"] < CURSOR_RIPPLE_SECONDS]
            if pos is not None and target is not None and start_pos is not None:
                t = (now - glide_start) / CURSOR_GLIDE_SECONDS
                if t >= 1.0:
                    pos = target
                elif t > 0:
                    e = 1 - (1 - t) ** 3  # ease-out cubic
                    pos = (start_pos[0] + (target[0] - start_pos[0]) * e,
                           start_pos[1] + (target[1] - start_pos[1]) * e)
                with self._lock:
                    self._cursor_pos = pos
            goal = 1.0 if active else 0.0
            if self._cursor_alpha < goal:
                self._cursor_alpha = min(goal, self._cursor_alpha + 0.15)
            elif self._cursor_alpha > goal:
                self._cursor_alpha = max(goal, self._cursor_alpha - 0.08)
            try:
                if self._cursor_alpha <= 0.0 or agent is None or pos is None:
                    cwin.withdraw()
                    return
                cwin.deiconify()
                cwin.lift()
                cwin.attributes("-alpha", self._cursor_alpha)
                color = _agent_color(agent)
                label = _agent_label(agent)
                x, y = pos
                live_ids = set()
                for r in ripples:
                    age = now - r["start"]
                    if age >= CURSOR_RIPPLE_SECONDS:
                        continue
                    key = id(r)
                    live_ids.add(key)
                    frac = age / CURSOR_RIPPLE_SECONDS
                    rad = 6 + 30 * frac
                    width = max(1, round(3 * (1 - frac)))
                    coords = (r["x"] - rad, r["y"] - rad,
                              r["x"] + rad, r["y"] + rad)
                    item = cursor_items["ripples"].get(key)
                    if item is None:
                        item = ccanvas.create_oval(
                            *coords, outline=r["color"], width=width)
                        cursor_items["ripples"][key] = item
                    else:
                        ccanvas.coords(item, *coords)
                        ccanvas.itemconfig(item, outline=r["color"],
                                           width=width)
                for key in list(cursor_items["ripples"]):
                    if key not in live_ids:
                        ccanvas.delete(cursor_items["ripples"].pop(key))
                arrow = [(x, y), (x, y + 19), (x + 5, y + 14.5),
                         (x + 8, y + 21), (x + 10.8, y + 19.6),
                         (x + 7.8, y + 13.2), (x + 13.5, y + 13.2)]
                flat = [c for pt in arrow for c in pt]
                if cursor_items["arrow"] is None:
                    cursor_items["arrow"] = ccanvas.create_polygon(
                        flat, fill=color, outline="#FFFFFF", width=1.5,
                        joinstyle="round")
                else:
                    ccanvas.coords(cursor_items["arrow"], flat)
                    ccanvas.itemconfig(cursor_items["arrow"], fill=color)
                if cursor_items["label"] is None:
                    cursor_items["label"] = ccanvas.create_text(
                        0, 0, text=label, fill="#FFFFFF",
                        font=("Segoe UI", 11, "bold"), anchor="nw")
                else:
                    ccanvas.itemconfig(cursor_items["label"], text=label)
                bbox = ccanvas.bbox(cursor_items["label"])
                tw = (bbox[2] - bbox[0]) if bbox else 60
                th = (bbox[3] - bbox[1]) if bbox else 16
                pad_x, pad_y = 9, 4
                pw, ph = tw + pad_x * 2, th + pad_y * 2
                px, py = x + 16, y + 22
                if px + pw > sw - 4:
                    px = max(4, x - pw - 6)
                if py + ph > sh - 4:
                    py = max(4, y - ph - 6)
                pill_pts = _pill_points(px, py, pw, ph, min(11, ph / 2))
                if cursor_items["pill"] is None:
                    cursor_items["pill"] = ccanvas.create_polygon(
                        pill_pts, fill=color, outline="#FFFFFF", width=1,
                        smooth=True)
                else:
                    ccanvas.coords(cursor_items["pill"], pill_pts)
                    ccanvas.itemconfig(cursor_items["pill"], fill=color)
                ccanvas.coords(cursor_items["label"], px + pad_x, py + pad_y)
                ccanvas.tag_raise(cursor_items["pill"])
                ccanvas.tag_raise(cursor_items["label"])
                ccanvas.tag_raise(cursor_items["arrow"])
            except Exception:
                pass

        def poll():
            try:
                while True:
                    cmd = self._queue.get_nowait()
                    if cmd == "show":
                        self._set_visible(win, True)
                    elif cmd == "hide":
                        self._set_visible(win, False)
                    # "cursor" / "tick" just wake the loop; draw_cursor
                    # reads the shared state below.
            except queue.Empty:
                pass
            if self._visible and not self._should_show():
                self._set_visible(win, False)
            elif not self._visible and self._should_show():
                self._set_visible(win, True)
            self._fade_step(win)
            if self._visible:
                self._animate_glow()
            draw_cursor()
            win.after(33, poll)

        win.after(33, poll)
        try:
            root.mainloop()
        except Exception:
            pass

    def _set_visible(self, win, visible):
        # Showing fades in (~0.4s); hiding fades out, then withdraws.
        # _visible stays True through a fade-out so the window is still
        # reported as up while it fades.
        if visible:
            if self._visible and self._fade_target > 0.0:
                return
            with self._lock:
                self._visible = True
            self._fade_target = 1.0
            try:
                win.deiconify()
                win.lift()
            except Exception:
                pass
        else:
            self._fade_target = 0.0

    def _fade_step(self, win):
        """Step the window opacity toward its target; breathe while up."""
        import math
        try:
            if self._fade_alpha < self._fade_target:
                self._fade_alpha = min(self._fade_target,
                                       self._fade_alpha + 0.085)
            elif self._fade_alpha > self._fade_target:
                self._fade_alpha = max(self._fade_target,
                                       self._fade_alpha - 0.085)
            if self._fade_alpha <= 0.0:
                if self._visible:
                    with self._lock:
                        self._visible = False
                    try:
                        win.withdraw()
                    except Exception:
                        pass
                return
            # slow ~4s breathe on top of the fade (opacity 0.25-0.50)
            breathe = 0.375 + 0.125 * math.sin(time.monotonic() * 1.57)
            win.attributes("-alpha", self._fade_alpha * breathe)
        except Exception:
            pass

    def _animate_glow(self):
        """Let the hues drift slowly around the frame (fluid, not a carousel)."""
        if self._glow_canvas is None or not self._glow_bright:
            return
        try:
            self._glow_tick += 1
            if self._glow_tick % 6:
                return  # colour flow at ~5 fps is plenty for a slow drift
            phase = self._glow_tick * 0.0016     # ~60s per full cycle
            n = len(self._glow_bright)
            for i in range(n):
                color = _apple_gradient(i / n + phase)
                self._glow_canvas.itemconfig(self._glow_bright[i],
                                             fill=color)
                self._glow_canvas.itemconfig(self._glow_halo[i],
                                             fill=_lighten(color, 0.5))
                self._glow_canvas.itemconfig(self._glow_wash[i],
                                             fill=_lighten(color, 0.88))
        except Exception:
            pass

    def _install_esc_hook(self):
        """Global Esc kill switch (low-level keyboard hook, Windows only).

        Only physical Esc presses count: synthetic keys (agent-desktop's
        own Esc, on-screen keyboards) carry LLKHF_INJECTED and are ignored,
        so the agent can still send Esc as part of its work. The hook only
        acts while the pill is up or a UI action is in flight; at any other
        time every key passes through untouched.
        """
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            WH_KEYBOARD_LL = 13
            WM_KEYDOWN = 0x0100
            VK_ESCAPE = 0x1B
            LLKHF_INJECTED = 0x10

            class KBDLLHOOKSTRUCT(ctypes.Structure):
                _fields_ = [("vkCode", ctypes.c_uint32),
                            ("scanCode", ctypes.c_uint32),
                            ("flags", ctypes.c_uint32),
                            ("time", ctypes.c_uint32),
                            ("dwExtraInfo", ctypes.c_ulonglong)]

            user32.SetWindowsHookExW.restype = ctypes.c_void_p
            user32.SetWindowsHookExW.argtypes = [
                ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_uint32]
            user32.CallNextHookEx.restype = ctypes.c_ssize_t
            user32.CallNextHookEx.argtypes = [
                ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t,
                ctypes.POINTER(KBDLLHOOKSTRUCT)]
            kernel32.GetModuleHandleW.restype = ctypes.c_void_p
            kernel32.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]

            HOOKPROC = ctypes.WINFUNCTYPE(
                ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t,
                ctypes.POINTER(KBDLLHOOKSTRUCT))

            def _low_level_keyboard(nCode, wParam, kb):
                try:
                    if nCode == 0 and wParam == WM_KEYDOWN and kb:
                        info = kb.contents
                        if (info.vkCode == VK_ESCAPE
                                and not (info.flags & LLKHF_INJECTED)
                                and (self._visible or self._in_progress > 0)):
                            self.request_stop()
                            return 1  # swallow the Esc
                except Exception:
                    pass
                return user32.CallNextHookEx(self._hook, nCode, wParam, kb)

            self._hook_proc = HOOKPROC(_low_level_keyboard)
            hmod = kernel32.GetModuleHandleW(None)
            self._hook = user32.SetWindowsHookExW(
                WH_KEYBOARD_LL, self._hook_proc, hmod, 0)
        except Exception:
            self._hook = None

    @staticmethod
    def _make_click_through(win):
        """Let mouse clicks pass through the banner (Windows only)."""
        try:
            hwnd = win.winfo_id()
            user32 = ctypes.windll.user32
            GWL_EXSTYLE = -20
            WS_EX_TRANSPARENT = 0x20
            WS_EX_NOACTIVATE = 0x08000000
            WS_EX_TOOLWINDOW = 0x80
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE,
                                  style | WS_EX_TRANSPARENT |
                                  WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
        except Exception:
            pass


INDICATOR = _ScreenIndicator()

# Actions that never touch the screen or any app (pure CLI queries) -- they
# do not light the on-screen indicator.
_UI_METADATA_ACTIONS = frozenset({"version", "status", "permissions"})


def _ui_flag_args(body):
    """--headed / --force, passed through from the request body."""
    args = []
    if body.get("headed"):
        args.append("--headed")
    if body.get("force"):
        args.append("--force")
    return args


def _ui_scope_args(body):
    """--app / --window-id / --timeout-ms, passed through when present."""
    args = []
    if body.get("app"):
        args.extend(["--app", str(body["app"])])
    if body.get("window_id"):
        args.extend(["--window-id", str(body["window_id"])])
    if body.get("timeout_ms") is not None:
        args.extend(["--timeout-ms", str(int(body["timeout_ms"]))])
    return args


# Actions whose argv the bridge builds from named fields. Anything else
# falls through to a verbatim "args" list (see run_agent_desktop_ui).
_UI_BUILDERS = {}


def _ui_register(action):
    def deco(fn):
        _UI_BUILDERS[action] = fn
        return fn
    return deco


@_ui_register("snapshot")
def _ui_snapshot(b):
    args = ["snapshot"]
    if b.get("root"):
        args.extend(["--root", str(b["root"])])
    if b.get("compact"):
        args.append("--compact")
    if b.get("interactive"):
        args.append("-i")
    args += _ui_scope_args(b)
    if b.get("surface"):
        args.extend(["--surface", str(b["surface"])])
    return args


@_ui_register("find")
def _ui_find(b):
    args = ["find", str(b.get("text", ""))]
    args += _ui_scope_args(b)
    return args


@_ui_register("get")
def _ui_get(b):
    args = ["get", str(b.get("ref", ""))]
    if b.get("timeout_ms") is not None:
        args.extend(["--timeout-ms", str(int(b["timeout_ms"]))])
    return args


@_ui_register("click")
def _ui_click(b):
    return ["click", str(b.get("ref", ""))] + _ui_flag_args(b)


@_ui_register("mouse-click")
def _ui_mouse_click(b):
    # agent-desktop 1.4.1: headless window-relative click --
    # mouse-click --window-id <id> --window-xy X,Y clicks inside a window
    # without moving the pointer or raising it. Body fields: window_id,
    # window_xy ("X,Y") or window_x/window_y, modifiers (e.g. "rctrl").
    args = ["mouse-click"]
    if b.get("window_id"):
        args.extend(["--window-id", str(b["window_id"])])
    xy = b.get("window_xy")
    if xy is None and b.get("window_x") is not None \
            and b.get("window_y") is not None:
        xy = f"{int(b['window_x'])},{int(b['window_y'])}"
    if xy is not None:
        args.extend(["--window-xy", str(xy)])
    if b.get("modifiers"):
        args.extend(["--modifiers", str(b["modifiers"])])
    args += _ui_flag_args(b)
    return args


@_ui_register("set-value")
def _ui_set_value(b):
    return ["set-value", str(b.get("ref", "")), str(b.get("value", ""))]


@_ui_register("type")
def _ui_type(b):
    # type synthesises keystrokes into the element named by ref, which
    # needs --headed on Windows; add it unless the caller turned it off.
    # agent-desktop usage: type --headed <REF> <TEXT>
    args = ["type"]
    if b.get("headed", True):
        args.append("--headed")
    if b.get("force"):
        args.append("--force")
    if b.get("ref"):
        args.append(str(b["ref"]))
    args.append(str(b.get("text", "")))
    return args


@_ui_register("press")
def _ui_press(b):
    args = ["press", str(b.get("keys", ""))]
    args += _ui_scope_args(b)
    args += _ui_flag_args(b)
    return args


@_ui_register("scroll")
def _ui_scroll(b):
    args = ["scroll"]
    if b.get("ref"):
        args.append(str(b["ref"]))
    if b.get("dx") is not None:
        args.extend(["--dx", str(b["dx"])])
    if b.get("dy") is not None:
        args.extend(["--dy", str(b["dy"])])
    args += _ui_flag_args(b)
    return args


@_ui_register("launch")
def _ui_launch(b):
    args = ["launch", str(b.get("path", ""))]
    if b.get("cdp"):
        args.append("--cdp")
    return args


@_ui_register("close-app")
def _ui_close_app(b):
    args = ["close-app"]
    if b.get("app"):
        args.extend(["--app", str(b["app"])])
    if b.get("window_id"):
        args.extend(["--window-id", str(b["window_id"])])
    if b.get("force"):
        args.append("--force")
    return args


@_ui_register("focus")
def _ui_focus(b):
    args = ["focus"]
    if b.get("ref"):
        args.append(str(b["ref"]))
    args += _ui_scope_args(b)
    args += _ui_flag_args(b)
    return args


@_ui_register("focus-window")
def _ui_focus_window(b):
    args = ["focus-window"]
    args += _ui_scope_args(b)
    args += _ui_flag_args(b)
    return args


@_ui_register("minimize")
def _ui_minimize(b):
    return ["minimize"] + _ui_scope_args(b)


@_ui_register("maximize")
def _ui_maximize(b):
    return ["maximize"] + _ui_scope_args(b)


@_ui_register("restore")
def _ui_restore(b):
    return ["restore"] + _ui_scope_args(b)


@_ui_register("clipboard-get")
def _ui_clipboard_get(b):
    return ["clipboard-get"]


@_ui_register("clipboard-set")
def _ui_clipboard_set(b):
    return ["clipboard-set", str(b.get("text", ""))]


@_ui_register("clipboard-clear")
def _ui_clipboard_clear(b):
    return ["clipboard-clear"]


@_ui_register("screenshot")
def _ui_screenshot(b):
    args = ["screenshot"]
    args += _ui_scope_args(b)
    return args


@_ui_register("wait")
def _ui_wait(b):
    args = ["wait"]
    if b.get("mode"):
        args.extend(["--" + str(b["mode"])])
    args += _ui_scope_args(b)
    return args


# No-argument read-only commands.
for _simple in ("list-windows", "list-apps", "list-notifications",
                "list-surfaces", "list-displays", "status", "permissions",
                "version"):
    def _make_simple(cmd):
        return lambda b: [cmd] + _ui_scope_args(b)
    _UI_BUILDERS[_simple] = _make_simple(_simple)


def _parse_ui_output(raw_bytes):
    """Try to read the CLI's JSON envelope; fall back to raw text, or
    base64 when the output is not text at all (e.g. a PNG screenshot)."""
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return None, "", True, base64.b64encode(raw_bytes).decode("ascii")
    text = text.strip()
    if not text:
        return None, "", False, None
    try:
        return json.loads(text), text, False, None
    except json.JSONDecodeError:
        pass
    # One JSON object per line: take the last one that parses.
    parsed = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
    return parsed, text, False, None


def run_agent_desktop_ui(body, agent="unknown"):
    """Run one agent-desktop command. Returns (http_status, response_dict).

    Never raises and never crashes the bridge: a missing binary, a bad
    action or a CLI failure all come back as clean JSON.
    """
    action = str(body.get("action", "")).strip()
    if not action:
        return 400, {"ok": False, "error": "missing 'action'"}
    binary, searched = find_agent_desktop()
    if not binary:
        return 200, {"ok": False, "action": action,
                     "error": "agent-desktop binary not found",
                     "hint": "Download the CLI (not the -ffi- zip) and put "
                             "agent-desktop.exe next to the bridge or on PATH.",
                     "download_url": AGENT_DESKTOP_DOWNLOAD_URL,
                     "sha256": AGENT_DESKTOP_SHA256,
                     "searched": searched}
    builder = _UI_BUILDERS.get(action)
    if builder is not None:
        argv = builder(body)
    else:
        # Escape hatch: any other agent-desktop subcommand, verbatim args.
        # Example: {"action": "double-click", "args": ["@s1:e2"]}
        extra = body.get("args", [])
        if not isinstance(extra, list) or any(not isinstance(a, str) for a in extra):
            return 400, {"ok": False, "action": action,
                         "error": "'args' must be a list of strings"}
        argv = [action] + extra + _ui_flag_args(body)
    try:
        timeout_ms = int(body.get("timeout_ms", UI_TIMEOUT_MS))
    except (TypeError, ValueError):
        timeout_ms = UI_TIMEOUT_MS
    timeout_s = max(1, min(timeout_ms, UI_TIMEOUT_MAX_MS) / 1000.0)
    env = dict(os.environ)
    if body.get("session"):
        env["AGENT_DESKTOP_SESSION"] = str(body["session"])
    if body.get("home"):
        env["AGENT_DESKTOP_HOME"] = str(body["home"])
    show_indicator = action not in _UI_METADATA_ACTIONS
    if show_indicator and INDICATOR.is_stopped():
        return 200, {"ok": False, "action": action, "argv": argv,
                     "error": "UI control is paused (stopped by user with Esc)",
                     "retry_after_seconds": INDICATOR.stopped_retry_after()}
    if show_indicator:
        INDICATOR.note_ui_start()
        pre = _ui_target_xy(body)
        if pre:
            INDICATOR.note_cursor(agent, pre[0], pre[1])
        else:
            INDICATOR.note_cursor(agent)
    proc = None
    out = b""
    err = b""
    try:
        try:
            proc = subprocess.Popen([binary] + argv,
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, env=env)
            INDICATOR.set_proc(proc)
            try:
                out, err = proc.communicate(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                proc.kill()
                out, err = proc.communicate()
                return 200, {"ok": False, "action": action, "argv": argv,
                             "error": f"agent-desktop timed out after {timeout_s:g}s"}
        except OSError as e:
            return 200, {"ok": False, "action": action, "argv": argv,
                         "error": f"could not run agent-desktop: {e}"}
    finally:
        INDICATOR.clear_proc()
        if show_indicator:
            INDICATOR.note_ui_end()
    if show_indicator and INDICATOR.take_stop_for(proc):
        return 200, {"ok": False, "action": action, "argv": argv,
                     "error": "stopped by user (Esc)"}
    parsed, text, is_binary, b64 = _parse_ui_output(out or b"")
    if show_indicator:
        target = _ui_target_xy(body, parsed if isinstance(parsed, dict) else None)
        if target:
            INDICATOR.note_cursor(agent, target[0], target[1],
                                  click=action in _UI_CLICK_ACTIONS)
        elif action in _UI_CLICK_ACTIONS:
            INDICATOR.note_cursor(agent, click=True)
    stderr = (err or b"").decode("utf-8", "replace").strip()
    ok = proc.returncode == 0
    if isinstance(parsed, dict) and "ok" in parsed:
        ok = bool(parsed["ok"]) and ok
    resp = {"ok": ok, "action": action, "argv": argv,
            "exit": proc.returncode, "result": parsed, "output": text,
            "stderr": stderr}
    if is_binary:
        resp["binary"] = True
        resp["data_b64"] = b64
        resp["output"] = ""
    return 200, resp


# ---------------------------------------------------------------------------
# Multi-agent coordination (v2.7) -- identity, mailbox, file locks,
# optimistic concurrency, presence.
#
# Two (or more) Muses share this bridge with the same token. The optional
# X-Agent header says WHO is calling ("agent", ...); absent
# means "unknown" and behaves exactly as before v2.7. On top of identity:
#   * a persisted mailbox so agents can message/consult each other,
#   * exclusive per-file locks so one agent cannot overwrite another's
#     in-progress work (/write, /api/delete, /api/rename refuse with 409
#     while a different agent holds a live lock),
#   * base_sha256 optimistic concurrency on /write,
#   * presence via /api/agents.
# State lives next to the script: mailbox.jsonl (append-only),
# locks.json and agents.json (presence). See COORDINATION.md.
# ---------------------------------------------------------------------------
MAILBOX_FILE = os.path.join(BASE_DIR, "mailbox.jsonl")
LOCKS_FILE = os.path.join(BASE_DIR, "locks.json")
AGENTS_FILE = os.path.join(BASE_DIR, "agents.json")
MAIL_TEXT_MAX = 8000          # chars per message
MAIL_POLL_MAX = 100           # messages per poll
LOCK_TTL_DEFAULT = 600        # seconds
LOCK_TTL_MIN = 5
LOCK_TTL_MAX = 86400
_AGENT_NAME_MAX = 64

_COORD_LOCK = threading.Lock()
_MAIL = []                    # [{id, from, to, text, time, reply_to}]
_MAIL_NEXT_ID = 1
_LOCKS = {}                   # key -> {path, holder, acquired_at, expires_at} (epochs)
_AGENTS = {}                  # name -> {last_seen, requests, mail_cursor}


def _clean_agent(raw):
    """Sanitize an X-Agent header value; absent/blank -> 'unknown'."""
    name = (raw or "").strip()
    if not name:
        return "unknown"
    name = "".join(c for c in name if c.isprintable())[:_AGENT_NAME_MAX].strip()
    return name or "unknown"


def _iso(epoch):
    return datetime.datetime.fromtimestamp(epoch).isoformat(timespec="seconds")


_AGENTS_LAST_SAVE = 0.0


def _agents_save_locked(force=False):
    """Persist presence (throttled). Caller holds _COORD_LOCK.

    Without this, a bridge restart wiped last_seen/request counts and
    the dashboard Agents tile showed active agents as "never" until
    their next request (seen live 12 Dec 2026 after the 2.7.2 restart).
    """
    global _AGENTS_LAST_SAVE
    now = time.time()
    if not force and now - _AGENTS_LAST_SAVE < 10:
        return
    _AGENTS_LAST_SAVE = now
    try:
        tmp = AGENTS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_AGENTS, f)
        os.replace(tmp, AGENTS_FILE)
    except OSError:
        pass


def _agents_load():
    try:
        with open(AGENTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    for name, rec in data.items():
        if isinstance(name, str) and isinstance(rec, dict):
            _AGENTS[name] = {
                "last_seen": rec.get("last_seen")
                if isinstance(rec.get("last_seen"), (int, float)) else None,
                "requests": rec.get("requests")
                if isinstance(rec.get("requests"), int) else 0,
                "mail_cursor": rec.get("mail_cursor")
                if isinstance(rec.get("mail_cursor"), int) else None,
            }


def _note_agent(name):
    """Record presence for an authenticated request."""
    now = time.time()
    with _COORD_LOCK:
        rec = _AGENTS.setdefault(
            name, {"last_seen": None, "requests": 0, "mail_cursor": None})
        rec["last_seen"] = now
        rec["requests"] += 1
        _agents_save_locked()


def _mail_load():
    global _MAIL_NEXT_ID
    try:
        with open(MAILBOX_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if isinstance(msg, dict) and isinstance(msg.get("id"), int):
                    _MAIL.append(msg)
    except OSError:
        pass
    _MAIL.sort(key=lambda m: m["id"])
    if _MAIL:
        _MAIL_NEXT_ID = _MAIL[-1]["id"] + 1


def _mail_send(sender, to, text, reply_to):
    global _MAIL_NEXT_ID
    with _COORD_LOCK:
        msg = {"id": _MAIL_NEXT_ID, "from": sender, "to": to,
               "text": text, "time": _iso(time.time()),
               "reply_to": reply_to}
        _MAIL_NEXT_ID += 1
        _MAIL.append(msg)
        try:
            with open(MAILBOX_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(msg) + "\n")
        except OSError:
            pass  # in-memory copy still serves this session
        return msg


def _mail_poll(for_agent, since):
    """Messages for an agent (or 'all') with id > since, oldest first.

    Polling advances the agent's mail cursor to the highest `since` it has
    polled with; /api/agents counts unread as addressed messages beyond
    that cursor (all addressed messages if the agent never polled).
    """
    with _COORD_LOCK:
        rec = _AGENTS.setdefault(
            for_agent, {"last_seen": None, "requests": 0, "mail_cursor": None})
        if rec["mail_cursor"] is None or since > rec["mail_cursor"]:
            rec["mail_cursor"] = since
            _agents_save_locked(force=True)
        msgs = [m for m in _MAIL
                if m["id"] > since and m["to"] in (for_agent, "all")]
        return msgs[:MAIL_POLL_MAX]


def _mail_recent(n):
    """Latest n messages across all recipients, newest first.

    Dashboard view only: unlike _mail_poll this advances nobody's mail
    cursor, so reading the dashboard never marks an agent's mail read.
    """
    n = max(1, min(int(n), MAIL_POLL_MAX))
    with _COORD_LOCK:
        return list(reversed(_MAIL[-n:]))


def _lock_key(path):
    """Normalize a path for lock comparison: absolute, unified slashes,
    case-insensitive (Windows paths)."""
    ap = os.path.normpath(os.path.abspath(path))
    ap = ap.replace("/", os.sep)
    if len(ap) > 3:
        ap = ap.rstrip(os.sep)
    return ap.casefold()


def _locks_save_locked():
    """Persist locks. Caller holds _COORD_LOCK."""
    try:
        tmp = LOCKS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_LOCKS, f)
        os.replace(tmp, LOCKS_FILE)
    except OSError:
        pass


def _locks_load():
    try:
        with open(LOCKS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    now = time.time()
    for key, rec in data.items():
        if (isinstance(rec, dict) and rec.get("holder")
                and isinstance(rec.get("expires_at"), (int, float))
                and rec["expires_at"] > now):
            _LOCKS[key] = rec


def _prune_locks_locked(now=None):
    now = time.time() if now is None else now
    dead = [k for k, r in _LOCKS.items() if r["expires_at"] <= now]
    for k in dead:
        del _LOCKS[k]
    if dead:
        _locks_save_locked()
    return now


def _lock_public(rec):
    return {"path": rec["path"], "holder": rec["holder"],
            "acquired_at": _iso(rec["acquired_at"]),
            "expires_at": _iso(rec["expires_at"])}


def _lock_acquire(path, agent, ttl):
    """Acquire or renew an exclusive lock. (ok, public_rec); ok=False
    means a different agent holds a live lock."""
    key = _lock_key(path)
    with _COORD_LOCK:
        now = _prune_locks_locked()
        cur = _LOCKS.get(key)
        if cur and cur["holder"] != agent:
            return False, _lock_public(cur)
        rec = {"path": os.path.abspath(path), "holder": agent,
               "acquired_at": cur["acquired_at"] if cur else now,
               "expires_at": now + ttl}
        _LOCKS[key] = rec
        _locks_save_locked()
        return True, _lock_public(rec)


def _lock_release(path, agent):
    """Release own lock. (ok, released, public_rec_or_None).
    Idempotent: no lock / already released is ok. Someone else's lock
    is refused."""
    key = _lock_key(path)
    with _COORD_LOCK:
        _prune_locks_locked()
        cur = _LOCKS.get(key)
        if cur is None:
            return True, False, None
        if cur["holder"] != agent:
            return False, False, _lock_public(cur)
        del _LOCKS[key]
        _locks_save_locked()
        return True, True, _lock_public(cur)


def _lock_conflict(path, agent):
    """Live lock held by a DIFFERENT agent on path, else None."""
    key = _lock_key(path)
    with _COORD_LOCK:
        _prune_locks_locked()
        cur = _LOCKS.get(key)
        if cur and cur["holder"] != agent:
            return _lock_public(cur)
        return None


def _locks_live():
    with _COORD_LOCK:
        _prune_locks_locked()
        return sorted((_lock_public(r) for r in _LOCKS.values()),
                      key=lambda r: r["path"].casefold())


def _agents_snapshot():
    """Presence: every agent seen, holding a lock, or in the mailbox."""
    with _COORD_LOCK:
        _prune_locks_locked()
        names = set(_AGENTS)
        names.update(r["holder"] for r in _LOCKS.values())
        for m in _MAIL:
            names.add(m["from"])
            if m["to"] != "all":
                names.add(m["to"])
        out = []
        for name in sorted(names):
            rec = _AGENTS.get(name) or {}
            cursor = rec.get("mail_cursor")
            unread = sum(1 for m in _MAIL
                         if m["to"] in (name, "all")
                         and m["from"] != name
                         and (cursor is None or m["id"] > cursor))
            out.append({
                "agent": name,
                "last_seen": _iso(rec["last_seen"]) if rec.get("last_seen") else None,
                "requests": rec.get("requests", 0),
                "locks": sorted(r["path"] for r in _LOCKS.values()
                                 if r["holder"] == name),
                "unread_mail": unread,
            })
        return out


def _file_sha256(path):
    """Hex sha256 of a file's bytes, or None if it cannot be read."""
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(DOWNLOAD_CHUNK), b""):
                h.update(chunk)
    except OSError:
        return None
    return h.hexdigest()


_mail_load()
_locks_load()
_agents_load()



# ---------------------------------------------------------------------------
# v2.8 additions (Boss's order, 19 Dec 2026): health, async jobs, binary
# upload, zip/unzip, filename search, notify, open, clipboard, ports,
# windows, screenshot. All additive; legacy shapes untouched. Stdlib only.
# ---------------------------------------------------------------------------
import zipfile as _zipfile

_JOBS = {}
_JOBS_LOCK = threading.Lock()
_JOB_SEQ = [0]
JOB_OUTPUT_MAX = 200000      # chars kept per stream per job
JOBS_KEEP = 50               # finished jobs retained


def _job_snapshot(job, tail=20000):
    return {"id": job["id"], "cmd": job["cmd"], "agent": job["agent"],
            "status": job["status"], "exit": job["exit"], "pid": job["pid"],
            "started_at": job["started_at"], "finished_at": job["finished_at"],
            "stdout": job["stdout"][-tail:], "stderr": job["stderr"][-tail:]}


def _job_start(cmd, agent):
    with _JOBS_LOCK:
        _JOB_SEQ[0] += 1
        jid = _JOB_SEQ[0]
        job = {"id": jid, "cmd": cmd, "agent": agent, "status": "running",
               "exit": None, "pid": None, "stdout": "", "stderr": "",
               "started_at": _ts(), "finished_at": None, "proc": None}
        _JOBS[jid] = job
        done = [j for j in _JOBS.values() if j["status"] != "running"]
        for old in sorted(done, key=lambda j: j["id"])[:-JOBS_KEEP]:
            _JOBS.pop(old["id"], None)

    def run():
        try:
            proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True,
                                    errors="replace")
            job["proc"] = proc
            job["pid"] = proc.pid
            out, err = proc.communicate()
            job["stdout"] = (out or "")[-JOB_OUTPUT_MAX:]
            job["stderr"] = (err or "")[-JOB_OUTPUT_MAX:]
            job["exit"] = proc.returncode
            job["status"] = "killed" if job.get("kill_requested") else "done"
        except Exception as e:  # noqa: BLE001
            job["stderr"] = str(e)
            job["status"] = "error"
        job["finished_at"] = _ts()

    threading.Thread(target=run, daemon=True).start()
    return job


def _listening_ports():
    ports = []
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"],
                             capture_output=True, text=True,
                             errors="replace", timeout=20).stdout or ""
    except Exception:
        return ports
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0].upper() == "TCP" and parts[3].upper() == "LISTENING":
            local = parts[1]
            port = local.rsplit(":", 1)[-1]
            ports.append({"address": local, "port": int(port) if port.isdigit() else port,
                          "pid": int(parts[4]) if parts[4].isdigit() else parts[4]})
    ports.sort(key=lambda p: (isinstance(p["port"], str), p["port"]))
    return ports


def _list_windows():
    """Top-level visible windows with titles (Windows only)."""
    if os.name != "nt":
        return []
    user32 = ctypes.windll.user32
    windows = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        rect = ctypes.create_string_buffer(16)
        user32.GetWindowRect(hwnd, rect)
        left, top, right, bottom = __import__("struct").unpack("iiii", rect.raw)
        windows.append({"hwnd": int(hwnd), "title": buf.value, "pid": pid.value,
                        "x": left, "y": top, "width": right - left,
                        "height": bottom - top,
                        "minimized": bool(user32.IsIconic(hwnd))})
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return windows


def _screenshot_png(max_width=1600, fmt="png", quality=80, region=None):
    """Capture screen as base64 PNG/JPEG via PowerShell + System.Drawing.
    v2.12: jpeg+quality and region crop options."""
    if region:
        capture = (
            f"$bmp=New-Object System.Drawing.Bitmap({int(region['w'])},{int(region['h'])}); "
            "$g=[System.Drawing.Graphics]::FromImage($bmp); "
            f"$g.CopyFromScreen({int(region['x'])},{int(region['y'])},0,0,$bmp.Size); ")
    else:
        capture = (
            "$b=[System.Windows.Forms.SystemInformation]::VirtualScreen; "
            "$bmp=New-Object System.Drawing.Bitmap($b.Width,$b.Height); "
            "$g=[System.Drawing.Graphics]::FromImage($bmp); "
            "$g.CopyFromScreen($b.X,$b.Y,0,0,$bmp.Size); ")
    if fmt == "jpeg":
        # Plain ImageFormat::Jpeg save: the EncoderParameters variant
        # trips AMSI on Boss's machine (19 Dec 2026).
        save = "$bmp.Save($ms,[System.Drawing.Imaging.ImageFormat]::Jpeg); "
    else:
        save = "$bmp.Save($ms,[System.Drawing.Imaging.ImageFormat]::Png); "
    ps = (
        "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
        + capture
        + f"if ($bmp.Width -gt {int(max_width)}) {{ "
        + f"$h=[int]($bmp.Height*{int(max_width)}/$bmp.Width); "
        + f"$small=New-Object System.Drawing.Bitmap($bmp,{int(max_width)},$h); "
        + "$bmp.Dispose(); $bmp=$small }; "
        + "$ms=New-Object System.IO.MemoryStream; "
        + save
        + "[Convert]::ToBase64String($ms.ToArray())"
    )
    p = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, text=True, errors="replace", timeout=60)
    b64 = (p.stdout or "").strip()
    if p.returncode != 0 or not b64:
        raise RuntimeError((p.stderr or "screenshot failed").strip()[:300])
    return b64


def _notify(title, text):
    """Windows toast via the WinRT notification API (PowerShell)."""
    def esc(s):
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") \
                .replace('"', "&quot;").replace("'", "''")
    ps = (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
        "ContentType = WindowsRuntime] | Out-Null; "
        "$xml = [Windows.UI.Notifications.ToastNotificationManager]::"
        "GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
        "$nodes = $xml.GetElementsByTagName('text'); "
        f"$nodes.Item(0).AppendChild($xml.CreateTextNode('{esc(title)}')) | Out-Null; "
        f"$nodes.Item(1).AppendChild($xml.CreateTextNode('{esc(text)}')) | Out-Null; "
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml); "
        "[Windows.UI.Notifications.ToastNotificationManager]::"
        "CreateToastNotifier('Muse Automator').Show($toast)"
    )
    p = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, text=True, errors="replace", timeout=30)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or "notify failed").strip()[:300])


def _clipboard_get():
    p = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                       capture_output=True, text=True, errors="replace", timeout=20)
    return p.stdout or ""


def _clipboard_set(text):
    p = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "$input | Set-Clipboard"],
                       input=text, capture_output=True, text=True,
                       errors="replace", timeout=20)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or "clipboard set failed").strip()[:300])


def _search_files(root, query, ext, limit):
    query = query.lower()
    ext = ext.lower().lstrip(".")
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d not in ("node_modules", ".git", "__pycache__",
                                    "AppData", "$Recycle.Bin", "System Volume Information")]
        for name in filenames:
            if query and query not in name.lower():
                continue
            if ext and not name.lower().endswith("." + ext):
                continue
            full = os.path.join(dirpath, name)
            try:
                size = os.path.getsize(full)
            except OSError:
                size = 0
            hits.append({"path": full, "name": name, "size": size})
            if len(hits) >= limit:
                return hits, True
    return hits, False



# ---------------------------------------------------------------------------
# v2.9 additions (19 Dec 2026): scheduled tasks, services, network, env,
# recent files, recycle bin, lock screen, desktop shortcut icon self-heal.
# ---------------------------------------------------------------------------

def _ps_json(script, timeout=30):
    p = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                       capture_output=True, text=True, errors="replace",
                       timeout=timeout)
    out = (p.stdout or "").strip()
    if p.returncode != 0 or not out:
        raise RuntimeError((p.stderr or "powershell failed").strip()[:300])
    return json.loads(out)


def _scheduled_tasks():
    data = _ps_json(
        "Get-ScheduledTask | ForEach-Object { "
        "$i = $_ | Get-ScheduledTaskInfo -ErrorAction SilentlyContinue; "
        "[PSCustomObject]@{ name=$_.TaskName; path=$_.TaskPath; "
        "state=[string]$_.State; "
        "last_run=if($i){[string]$i.LastRunTime}else{$null}; "
        "next_run=if($i){[string]$i.NextRunTime}else{$null}; "
        "last_result=if($i){$i.LastTaskResult}else{$null} } } "
        "| ConvertTo-Json -Depth 3", timeout=60)
    return data if isinstance(data, list) else [data]


def _services(limit=200):
    data = _ps_json(
        f"Get-Service | Select-Object -First {int(limit)} | ForEach-Object {{ "
        "[PSCustomObject]@{ name=$_.Name; display=$_.DisplayName; "
        "status=[string]$_.Status; start=[string]$_.StartType } } "
        "| ConvertTo-Json -Depth 3", timeout=60)
    return data if isinstance(data, list) else [data]


def _network_info():
    info = {"hostname": socket.gethostname(), "interfaces": [], "wifi": None}
    try:
        for name, addrs in _if_addrs():
            info["interfaces"].append({"name": name, "addresses": addrs})
    except Exception:
        pass
    try:
        out = subprocess.run(["netsh", "wlan", "show", "interfaces"],
                             capture_output=True, text=True, errors="replace",
                             timeout=20).stdout or ""
        wifi = {}
        for line in out.splitlines():
            if ":" in line:
                key, _, val = line.partition(":")
                key, val = key.strip().lower(), val.strip()
                if key in ("ssid", "state", "signal", "radio type", "channel"):
                    wifi[key.replace(" ", "_")] = val
        if wifi.get("ssid"):
            info["wifi"] = wifi
    except Exception:
        pass
    return info


def _if_addrs():
    # socket.if_nameindex + getaddrinfo per interface is unreliable on
    # Windows; parse ipconfig instead (stdlib-only constraint).
    out = subprocess.run(["ipconfig"], capture_output=True, text=True,
                         errors="replace", timeout=20).stdout or ""
    interfaces, current = [], None
    for line in out.splitlines():
        if line and not line[0].isspace() and ":" in line:
            current = {"name": line.rstrip(":").strip(), "addresses": []}
            interfaces.append(current)
        elif current is not None and "IPv4 Address" in line and ":" in line:
            current["addresses"].append(line.rsplit(":", 1)[-1].strip())
    return [(i["name"], i["addresses"]) for i in interfaces if i["addresses"]]


def _recent_files(limit=50):
    folder = os.path.join(os.environ.get("APPDATA", ""),
                          "Microsoft", "Windows", "Recent")
    items = []
    try:
        names = os.listdir(folder)
    except OSError:
        return items
    for name in names:
        full = os.path.join(folder, name)
        try:
            mtime = os.path.getmtime(full)
        except OSError:
            continue
        items.append({"name": name, "path": full,
                      "modified": datetime.datetime.fromtimestamp(mtime)
                      .isoformat(timespec="seconds")})
    items.sort(key=lambda i: i["modified"], reverse=True)
    return items[:limit]


def _trash_info():
    data = _ps_json(
        "$shell = New-Object -ComObject Shell.Application; "
        "$bin = $shell.Namespace(10); "
        "$items = @($bin.Items()); "
        "$size = ($items | Measure-Object -Property Size -Sum).Sum; "
        "[PSCustomObject]@{ count=$items.Count; "
        "size=if($size){[int64]$size}else{0} } | ConvertTo-Json")
    return data


def _fix_dashboard_shortcut():
    """Point the desktop dashboard shortcut at the automator logo icon.
    The shortcut targets rundll32, so without an explicit IconLocation
    Windows shows a generic icon (Boss, 19 Dec 2026)."""
    if os.name != "nt":
        return {"ok": False, "detail": "not Windows"}
    icon = os.path.join(BASE_DIR, "muse-automator-logo.ico")
    if not os.path.isfile(icon):
        return {"ok": False, "detail": "icon file missing"}
    ps = (
        "$desktops = @(\"$env:USERPROFILE/Desktop\", \"$env:PUBLIC/Desktop\", "
        "\"$env:USERPROFILE/OneDrive/Desktop\"); "
        "$fixed = @(); "
        "foreach ($d in $desktops) { "
        "$lnkPath = Join-Path $d 'Muse Automator Dashboard.lnk'; "
        "if (Test-Path $lnkPath) { "
        "$sh = New-Object -ComObject WScript.Shell; "
        "$lnk = $sh.CreateShortcut($lnkPath); "
        f"$lnk.IconLocation = '{icon},0'; "
        "$lnk.Save(); $fixed += $lnkPath } }; "
        "[PSCustomObject]@{ fixed=$fixed } | ConvertTo-Json"
    )
    data = _ps_json(ps)
    fixed = data.get("fixed") or []
    if isinstance(fixed, str):
        fixed = [fixed]
    return {"ok": True, "fixed": fixed, "icon": icon}



# ---------------------------------------------------------------------------
# v2.11 additions (19 Dec 2026): volume, brightness, startup programs,
# displays, battery, wifi scan, usb, drives, fonts, wallpaper, idle time,
# foreground window + focus, sleep/hibernate (confirm-gated).
# ---------------------------------------------------------------------------

def _volume_get():
    """Master volume 0-100 + mute via Core Audio COM (ctypes, stdlib)."""
    if os.name != "nt":
        return {"level": None, "muted": None}
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                    ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

    def guid(s):
        parts = s.strip("{}").split("-")
        g = GUID()
        g.Data1 = int(parts[0], 16); g.Data2 = int(parts[1], 16)
        g.Data3 = int(parts[2], 16)
        tail = bytes.fromhex(parts[3] + parts[4])
        for i, b in enumerate(tail):
            g.Data4[i] = b
        return g

    ole32 = ctypes.windll.ole32
    ole32.CoInitialize(None)
    try:
        clsid = guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")  # MMDeviceEnumerator
        iid_enum = guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        enumerator = ctypes.c_void_p()
        hr = ole32.CoCreateInstance(ctypes.byref(clsid), None, 1,
                                    ctypes.byref(iid_enum),
                                    ctypes.byref(enumerator))
        if hr != 0:
            raise RuntimeError(f"CoCreateInstance hr={hr:#x}")
        vtbl = ctypes.cast(enumerator, ctypes.POINTER(ctypes.c_void_p)).contents
        funcs = ctypes.cast(vtbl, ctypes.POINTER(ctypes.c_void_p * 8)).contents
        # IMMDeviceEnumerator::GetDefaultAudioEndpoint (index 4)
        get_default = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
            ctypes.POINTER(ctypes.c_void_p))(funcs[4])
        device = ctypes.c_void_p()
        hr = get_default(enumerator, 0, 1, ctypes.byref(device))  # eRender, eMultimedia
        if hr != 0:
            raise RuntimeError(f"GetDefaultAudioEndpoint hr={hr:#x}")
        dvtbl = ctypes.cast(device, ctypes.POINTER(ctypes.c_void_p)).contents
        dfuncs = ctypes.cast(dvtbl, ctypes.POINTER(ctypes.c_void_p * 8)).contents
        # IMMDevice::Activate (index 3)
        activate = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(GUID),
            wintypes.DWORD, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p))(dfuncs[3])
        iid_vol = guid("{5CDF2C82-841E-4546-9722-0CF74078229A}")  # IAudioEndpointVolume
        volume = ctypes.c_void_p()
        hr = activate(device, ctypes.byref(iid_vol), 1, None,
                      ctypes.byref(volume))
        if hr != 0:
            raise RuntimeError(f"Activate hr={hr:#x}")
        vvtbl = ctypes.cast(volume, ctypes.POINTER(ctypes.c_void_p)).contents
        vfuncs = ctypes.cast(vvtbl, ctypes.POINTER(ctypes.c_void_p * 16)).contents
        # IAudioEndpointVolume: GetMasterVolumeLevelScalar idx 9, GetMute idx 15
        get_level = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_float))(vfuncs[9])
        get_mute = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p,
            ctypes.POINTER(wintypes.BOOL))(vfuncs[15])
        level = ctypes.c_float()
        muted = wintypes.BOOL()
        get_level(volume, ctypes.byref(level))
        get_mute(volume, ctypes.byref(muted))
        return {"level": round(level.value * 100), "muted": bool(muted.value),
                "_volume_iface": volume, "_vfuncs": vfuncs}
    except Exception:
        ole32.CoUninitialize()
        raise


def _volume_set(level=None, muted=None):
    info = _volume_get()
    volume, vfuncs = info.pop("_volume_iface"), info.pop("_vfuncs")
    import ctypes
    from ctypes import wintypes
    if level is not None:
        set_level = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.c_float,
            ctypes.c_void_p)(vfuncs[7])  # SetMasterVolumeLevelScalar
        set_level(volume, max(0, min(100, int(level))) / 100.0, None)
    if muted is not None:
        set_mute = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, wintypes.BOOL,
            ctypes.c_void_p)(vfuncs[14])  # SetMute
        set_mute(volume, bool(muted), None)
    ctypes.windll.ole32.CoUninitialize()
    info = _volume_get()
    info.pop("_volume_iface", None); info.pop("_vfuncs", None)
    ctypes.windll.ole32.CoUninitialize()
    return info


def _brightness():
    data = _ps_json(
        "$b = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness "
        "-ErrorAction SilentlyContinue | Select-Object -First 1; "
        "if ($b) { [PSCustomObject]@{ level=$b.CurrentBrightness } | ConvertTo-Json } "
        "else { [PSCustomObject]@{ level=$null } | ConvertTo-Json }")
    return data


def _brightness_set(level):
    level = max(0, min(100, int(level)))
    _ps_json(
        "$m = Get-CimInstance -Namespace root/WMI "
        "-ClassName WmiMonitorBrightnessMethods -ErrorAction Stop | Select-Object -First 1; "
        f"Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness "
        f"-Arguments @{{ Timeout=1; Brightness={level} }} | Out-Null; "
        "[PSCustomObject]@{ok=$true} | ConvertTo-Json")
    return _brightness()


def _startup_programs():
    data = _ps_json(
        "$items = @(); "
        "foreach ($key in @('HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run',"
        "'HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run')) { "
        "$props = Get-ItemProperty $key -ErrorAction SilentlyContinue; "
        "if ($props) { $props.PSObject.Properties | "
        "Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object { "
        "$items += [PSCustomObject]@{ name=$_.Name; command=[string]$_.Value; "
        "source=$key } } } }; "
        "$folder = [Environment]::GetFolderPath('Startup'); "
        "Get-ChildItem $folder -ErrorAction SilentlyContinue | ForEach-Object { "
        "$items += [PSCustomObject]@{ name=$_.Name; command=$_.FullName; "
        "source='Startup folder' } }; "
        "$items | ConvertTo-Json -Depth 3", timeout=60)
    return data if isinstance(data, list) else [data]


def _displays():
    data = _ps_json(
        "Add-Type -AssemblyName System.Windows.Forms; "
        "[System.Windows.Forms.Screen]::AllScreens | ForEach-Object { "
        "[PSCustomObject]@{ name=$_.DeviceName; primary=$_.Primary; "
        "width=$_.Bounds.Width; height=$_.Bounds.Height; "
        "x=$_.Bounds.X; y=$_.Bounds.Y } } | ConvertTo-Json -Depth 3")
    return data if isinstance(data, list) else [data]


def _battery():
    data = _ps_json(
        "$b = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | "
        "Select-Object -First 1; "
        "if ($b) { [PSCustomObject]@{ charge=$b.EstimatedChargeRemaining; "
        "status=$b.BatteryStatus; runtime_min=$b.EstimatedRunTime; "
        "name=$b.Name } | ConvertTo-Json } "
        "else { [PSCustomObject]@{ charge=$null } | ConvertTo-Json }")
    return data


def _wifi_scan():
    out = subprocess.run(["netsh", "wlan", "show", "networks", "mode=bssid"],
                         capture_output=True, text=True, errors="replace",
                         timeout=30).stdout or ""
    networks, current = [], None
    for line in out.splitlines():
        stripped = line.strip()
        if stripped.startswith("SSID ") and ":" in stripped:
            current = {"ssid": stripped.split(":", 1)[1].strip()}
            networks.append(current)
        elif current is not None and ":" in stripped:
            key, _, val = stripped.partition(":")
            key = key.strip().lower().replace(" ", "_")
            if key in ("authentication", "encryption", "signal", "radio_type",
                       "channel", "bssid_1"):
                current[key] = val.strip()
    return networks


def _usb_devices():
    data = _ps_json(
        "Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | "
        "Where-Object { $_.InstanceId -like 'USB*' } | Select-Object -First 60 | "
        "ForEach-Object { [PSCustomObject]@{ name=$_.FriendlyName; "
        "status=[string]$_.Status; class=$_.Class } } | ConvertTo-Json -Depth 3",
        timeout=60)
    return data if isinstance(data, list) else [data]


def _drives():
    data = _ps_json(
        "Get-CimInstance Win32_LogicalDisk | ForEach-Object { "
        "[PSCustomObject]@{ drive=$_.DeviceID; label=$_.VolumeName; "
        "filesystem=$_.FileSystem; size=$_.Size; free=$_.FreeSpace } } "
        "| ConvertTo-Json -Depth 3", timeout=60)
    return data if isinstance(data, list) else [data]


def _fonts(limit=200):
    data = _ps_json(
        "Add-Type -AssemblyName System.Drawing; "
        "(New-Object System.Drawing.Text.InstalledFontCollection).Families | "
        f"Select-Object -First {int(limit)} | ForEach-Object {{ $_.Name }} "
        "| ConvertTo-Json", timeout=60)
    return data if isinstance(data, list) else [data]


def _set_wallpaper(path):
    if os.name != "nt":
        raise RuntimeError("not Windows")
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    SPI_SETDESKWALLPAPER = 0x0014
    ok = ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, os.path.abspath(path), 0x01 | 0x02)
    if not ok:
        raise RuntimeError("SystemParametersInfo failed")
    return {"ok": True, "path": os.path.abspath(path)}


def _idle_seconds():
    if os.name != "nt":
        return None
    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    tick = ctypes.windll.kernel32.GetTickCount()
    return max(0, (tick - info.dwTime) // 1000)


def _foreground_window():
    if os.name != "nt":
        return {"title": None, "pid": None}
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
    pid = ctypes.c_ulong()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return {"title": buf.value, "pid": pid.value, "hwnd": int(hwnd)}


def _focus_window(match):
    if os.name != "nt":
        raise RuntimeError("not Windows")
    match = str(match).lower()
    for win in _list_windows():
        if match in (win.get("title") or "").lower():
            hwnd = win.get("hwnd")
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                ctypes.windll.user32.SetForegroundWindow(hwnd)
                return {"ok": True, "title": win["title"]}
    return {"ok": False, "error": f"no window matching {match!r}"}



# ---------------------------------------------------------------------------
# v2.12 additions (19 Dec 2026): exec timeout/cwd/env +
# idempotency, process command lines, event log, registry read, batch,
# file watch -> mailbox, tailscale status, screenshot jpeg/region,
# request audit tail, disks fix.
# ---------------------------------------------------------------------------

_REQUEST_AUDIT = []
_REQUEST_AUDIT_LOCK = threading.Lock()
_IDEMPOTENCY = {}
_IDEMPOTENCY_LOCK = threading.Lock()
_WATCHES = {}
_WATCHES_LOCK = threading.Lock()
_WATCH_SEQ = [0]


def _audit_record(method, path, agent, status, started):
    ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
    with _REQUEST_AUDIT_LOCK:
        _REQUEST_AUDIT.append({
            "time": _ts(), "method": method, "path": path, "agent": agent,
            "status": status, "ms": ms})
        del _REQUEST_AUDIT[:-300]


def _events(log="Application", level=None, n=20):
    level_map = {"critical": 1, "error": 2, "warning": 3, "information": 4}
    filt = f"LogName='{log}'"
    if level and str(level).lower() in level_map:
        filt += f"; Level={level_map[str(level).lower()]}"
    data = _ps_json(
        f"Get-WinEvent -FilterHashtable @{{{filt}}} -MaxEvents {int(n)} "
        "-ErrorAction Stop | ForEach-Object { "
        "[PSCustomObject]@{ time=[string]$_.TimeCreated; id=$_.Id; "
        "level=$_.LevelDisplayName; provider=$_.ProviderName; "
        "message=($_.Message -replace '\\s+',' ').Substring(0, "
        "[Math]::Min(300, ($_.Message -replace '\\s+',' ').Length)) } } "
        "| ConvertTo-Json -Depth 3", timeout=60)
    return data if isinstance(data, list) else [data]


def _registry_read(path):
    import winreg
    hives = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE,
             "HKCR": winreg.HKEY_CLASSES_ROOT, "HKU": winreg.HKEY_USERS,
             "HKCC": winreg.HKEY_CURRENT_CONFIG}
    parts = path.replace("/", "\\").strip("\\").split("\\", 1)
    hive = hives.get(parts[0].upper())
    if hive is None:
        raise ValueError("path must start with HKCU/HKLM/HKCR/HKU/HKCC")
    sub = parts[1] if len(parts) > 1 else ""
    with winreg.OpenKey(hive, sub) as key:
        values, subkeys = {}, []
        i = 0
        while True:
            try:
                name, value, _type = winreg.EnumValue(key, i)
            except OSError:
                break
            values[name or "(Default)"] = (value if isinstance(
                value, (str, int, float)) else str(value))
            i += 1
        i = 0
        while True:
            try:
                subkeys.append(winreg.EnumKey(key, i))
            except OSError:
                break
            i += 1
    return {"path": path, "values": values, "subkeys": subkeys}


def _tailscale_status():
    exe = None
    for cand in (r"C:\Program Files\Tailscale\tailscale.exe", "tailscale"):
        if os.path.isfile(cand) or shutil.which(cand):
            exe = cand
            break
    if not exe:
        return {"ok": False, "error": "tailscale CLI not found"}
    p = subprocess.run([exe, "status", "--json"], capture_output=True,
                       text=True, errors="replace", timeout=30)
    if p.returncode != 0:
        return {"ok": False, "error": (p.stderr or "tailscale failed")[:300]}
    data = json.loads(p.stdout)
    self_node = data.get("Self") or {}
    peers = []
    for peer in (data.get("Peer") or {}).values():
        peers.append({"host": peer.get("HostName"), "dns": peer.get("DNSName"),
                      "ips": peer.get("TailscaleIPs"),
                      "online": peer.get("Online"), "os": peer.get("OS")})
    return {"ok": True, "backend_state": data.get("BackendState"),
            "self": {"host": self_node.get("HostName"),
                     "ips": self_node.get("TailscaleIPs")},
            "peers": peers}


def _watch_start(path, agent, ttl_seconds=3600, max_events=20):
    with _WATCHES_LOCK:
        _WATCH_SEQ[0] += 1
        wid = _WATCH_SEQ[0]
        watch = {"id": wid, "path": path, "agent": agent,
                 "expires": time.time() + ttl_seconds,
                 "max_events": max_events, "events": 0, "stopped": False,
                 "state": _watch_state(path)}
        _WATCHES[wid] = watch

    def loop():
        while True:
            time.sleep(2)
            with _WATCHES_LOCK:
                if watch["stopped"] or time.time() > watch["expires"] \
                        or watch["events"] >= watch["max_events"]:
                    _WATCHES.pop(wid, None)
                    return
            state = _watch_state(path)
            if state != watch["state"]:
                old, watch["state"] = watch["state"], state
                watch["events"] += 1
                kind = ("created" if old is None else
                        "deleted" if state is None else "modified")
                _mail_send("automator", agent,
                           f"watch #{wid}: {path} {kind} "
                           f"(size={state[0] if state else chr(45)})", None)

    threading.Thread(target=loop, daemon=True).start()
    return {"ok": True, "id": wid, "path": path, "ttl_seconds": ttl_seconds}


def _watch_state(path):
    try:
        st = os.stat(path)
        return (st.st_size, int(st.st_mtime))
    except OSError:
        return None



# ---------------------------------------------------------------------------
# v2.14 additions (19 Dec 2026): printers, bluetooth, installed apps,
# ping, dns, notes scratchpad, countdown timer -> toast, mouse control,
# hotkeys, display power.
# ---------------------------------------------------------------------------

_NOTES_FILE = os.path.join(BASE_DIR, "notes.txt")


def _printers():
    data = _ps_json(
        "Get-Printer -ErrorAction SilentlyContinue | ForEach-Object { "
        "[PSCustomObject]@{ name=$_.Name; driver=$_.DriverName; "
        "port=$_.PortName; default=$_.Default } } | ConvertTo-Json -Depth 3",
        timeout=60)
    return data if isinstance(data, list) else [data]


def _bluetooth_devices():
    data = _ps_json(
        "Get-PnpDevice -Class Bluetooth -PresentOnly -ErrorAction SilentlyContinue | "
        "Select-Object -First 40 | ForEach-Object { "
        "[PSCustomObject]@{ name=$_.FriendlyName; status=[string]$_.Status } } "
        "| ConvertTo-Json -Depth 3", timeout=60)
    return data if isinstance(data, list) else [data]


def _installed_apps(limit=300):
    data = _ps_json(
        "$paths = @('HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*',"
        "'HKLM:\\Software\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*',"
        "'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\*'); "
        "Get-ItemProperty $paths -ErrorAction SilentlyContinue | "
        "Where-Object { $_.DisplayName } | Sort-Object DisplayName | "
        f"Select-Object -First {int(limit)} | ForEach-Object {{ "
        "[PSCustomObject]@{ name=$_.DisplayName; version=$_.DisplayVersion; "
        "publisher=$_.Publisher } } | ConvertTo-Json -Depth 3", timeout=90)
    return data if isinstance(data, list) else [data]


def _ping(host, count=3):
    host = str(host).strip()
    if not host or any(c in host for c in " &|;<>\"'"):
        raise ValueError("bad host")
    flag = "-n" if os.name == "nt" else "-c"
    p = subprocess.run(["ping", flag, str(int(count)), host],
                       capture_output=True, text=True, errors="replace",
                       timeout=30)
    return {"host": host, "ok": p.returncode == 0,
            "output": (p.stdout or "")[-2000:]}


def _dns_lookup(host):
    host = str(host).strip()
    infos = socket.getaddrinfo(host, None)
    addrs = sorted({info[4][0] for info in infos})
    return {"host": host, "addresses": addrs}


def _notes_get():
    try:
        with open(_NOTES_FILE, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def _notes_set(text):
    with open(_NOTES_FILE, "w", encoding="utf-8") as f:
        f.write(str(text)[:100000])
    return {"ok": True, "chars": len(str(text))}


def _timer_start(seconds, label):
    seconds = max(1, min(86400, int(seconds)))
    label = str(label or "Timer done")[:120]

    def fire():
        try:
            _notify("Muse Automator timer", label)
        except Exception:
            pass
        _mail_send("automator", "all", f"timer done: {label}", None)

    threading.Timer(seconds, fire).start()
    return {"ok": True, "seconds": seconds, "label": label}


_VK = {"ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10,
       "win": 0x5B, "enter": 0x0D, "esc": 0x1B, "escape": 0x1B, "tab": 0x09,
       "space": 0x20, "backspace": 0x08, "delete": 0x2E, "home": 0x24,
       "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "up": 0x26,
       "down": 0x28, "left": 0x25, "right": 0x27, "printscreen": 0x2C}
for _i in range(1, 13):
    _VK[f"f{_i}"] = 0x70 + _i - 1


def _send_hotkey(combo):
    if os.name != "nt":
        raise RuntimeError("not Windows")
    keys = []
    for part in str(combo).lower().split("+"):
        part = part.strip()
        if part in _VK:
            keys.append(_VK[part])
        elif len(part) == 1 and part.isalnum():
            keys.append(ord(part.upper()))
        else:
            raise ValueError(f"unknown key {part!r}")
    for vk in keys:
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(keys):
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    return {"ok": True, "combo": combo}


def _mouse(action, x=None, y=None, amount=0):
    if os.name != "nt":
        raise RuntimeError("not Windows")
    user32 = ctypes.windll.user32
    if action == "move" and x is not None and y is not None:
        user32.SetCursorPos(int(x), int(y))
    elif action in ("click", "right_click", "double_click"):
        if x is not None and y is not None:
            user32.SetCursorPos(int(x), int(y))
            time.sleep(0.05)
        down, up = (0x0008, 0x0010) if action == "right_click" else (0x0002, 0x0004)
        for _ in range(2 if action == "double_click" else 1):
            user32.mouse_event(down, 0, 0, 0, 0)
            user32.mouse_event(up, 0, 0, 0, 0)
            time.sleep(0.05)
    elif action == "scroll":
        user32.mouse_event(0x0800, 0, 0, int(amount) * 120, 0)
    elif action == "position":
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        pt = POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return {"ok": True, "x": pt.x, "y": pt.y}
    else:
        raise ValueError(f"unknown mouse action {action!r}")
    return {"ok": True, "action": action}


def _display_power(on):
    if os.name != "nt":
        raise RuntimeError("not Windows")
    # WM_SYSCOMMAND / SC_MONITORPOWER: -1 on, 2 off
    ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, -1 if on else 2)
    return {"ok": True, "on": bool(on)}



# ---------------------------------------------------------------------------
# v2.15 additions (19 Dec 2026): system info, GPU, defender, firewall,
# network connections, ARP, shares, local users, weather (Open-Meteo,
# keyless), uuid/password/base64 utilities.
# ---------------------------------------------------------------------------

def _system_info():
    data = _ps_json(
        "$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1; "
        "$cs = Get-CimInstance Win32_ComputerSystem; "
        "$os = Get-CimInstance Win32_OperatingSystem; "
        "$bios = Get-CimInstance Win32_BIOS; "
        "$board = Get-CimInstance Win32_BaseBoard; "
        "[PSCustomObject]@{ cpu=$cpu.Name; cores=$cpu.NumberOfCores; "
        "threads=$cpu.NumberOfLogicalProcessors; "
        "ram_gb=[Math]::Round($cs.TotalPhysicalMemory/1GB,1); "
        "manufacturer=$cs.Manufacturer; model=$cs.Model; "
        "os=$os.Caption; os_build=$os.BuildNumber; "
        "bios=$bios.SMBIOSBIOSVersion; board=$board.Product } "
        "| ConvertTo-Json -Depth 3", timeout=60)
    return data


def _gpu_info():
    data = _ps_json(
        "Get-CimInstance Win32_VideoController | ForEach-Object { "
        "[PSCustomObject]@{ name=$_.Name; driver=$_.DriverVersion; "
        "vram_gb=if($_.AdapterRAM){[Math]::Round($_.AdapterRAM/1GB,1)}else{$null}; "
        "resolution=if($_.CurrentHorizontalResolution)"
        "{$_.CurrentHorizontalResolution.ToString() + 'x' + "
        "$_.CurrentVerticalResolution}else{$null} } } | ConvertTo-Json -Depth 3",
        timeout=60)
    return data if isinstance(data, list) else [data]


def _defender_status():
    data = _ps_json(
        "$s = Get-MpComputerStatus -ErrorAction Stop; "
        "[PSCustomObject]@{ antivirus=$s.AntivirusEnabled; "
        "realtime=$s.RealTimeProtectionEnabled; "
        "antispyware=$s.AntispywareEnabled; "
        "signature_age_days=$s.AntivirusSignatureAge; "
        "last_quick_scan=[string]$s.QuickScanEndTime; "
        "last_full_scan=[string]$s.FullScanEndTime } | ConvertTo-Json",
        timeout=60)
    return data


def _firewall_status():
    data = _ps_json(
        "Get-NetFirewallProfile | ForEach-Object { "
        "[PSCustomObject]@{ profile=$_.Name; enabled=[bool]$_.Enabled } } "
        "| ConvertTo-Json -Depth 3", timeout=60)
    return data if isinstance(data, list) else [data]


def _connections(limit=60):
    out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                         errors="replace", timeout=30).stdout or ""
    conns = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0] in ("TCP", "UDP") \
                and parts[3] == "ESTABLISHED":
            conns.append({"proto": parts[0], "local": parts[1],
                          "remote": parts[2], "state": parts[3],
                          "pid": parts[4]})
            if len(conns) >= limit:
                break
    return conns


def _arp_table():
    out = subprocess.run(["arp", "-a"], capture_output=True, text=True,
                         errors="replace", timeout=20).stdout or ""
    entries = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[1].count("-") == 5:
            entries.append({"ip": parts[0], "mac": parts[1],
                            "type": parts[2]})
    return entries


def _shares():
    data = _ps_json(
        "Get-SmbShare -ErrorAction SilentlyContinue | ForEach-Object { "
        "[PSCustomObject]@{ name=$_.Name; path=$_.Path; "
        "description=$_.Description } } | ConvertTo-Json -Depth 3", timeout=60)
    return data if isinstance(data, list) else [data]


def _local_users():
    data = _ps_json(
        "Get-LocalUser -ErrorAction SilentlyContinue | ForEach-Object { "
        "[PSCustomObject]@{ name=$_.Name; enabled=[bool]$_.Enabled; "
        "last_logon=[string]$_.LastLogon } } | ConvertTo-Json -Depth 3",
        timeout=60)
    return data if isinstance(data, list) else [data]


def _weather(lat=-1.2921, lon=36.8219):
    """Nairobi weather via Open-Meteo (keyless)."""
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={float(lat)}&longitude={float(lon)}"
           "&current=temperature_2m,relative_humidity_2m,weather_code,"
           "wind_speed_10m&timezone=Africa%2FNairobi")
    with urllib.request.urlopen(url, timeout=20) as resp:
        data = json.loads(resp.read())
    cur = data.get("current") or {}
    codes = {0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy",
             3: "Overcast", 45: "Fog", 48: "Fog", 51: "Light drizzle",
             53: "Drizzle", 55: "Dense drizzle", 61: "Light rain",
             63: "Rain", 65: "Heavy rain", 80: "Light showers",
             81: "Showers", 82: "Violent showers", 95: "Thunderstorm"}
    return {"temp_c": cur.get("temperature_2m"),
            "humidity": cur.get("relative_humidity_2m"),
            "wind_kmh": cur.get("wind_speed_10m"),
            "condition": codes.get(cur.get("weather_code"), "Unknown"),
            "time": cur.get("time")}


def _generate_password(length=20):
    import secrets as _secrets
    import string as _string
    alphabet = _string.ascii_letters + _string.digits + "!@#$%^&*"
    return {"password": "".join(_secrets.choice(alphabet)
                                 for _ in range(max(8, min(128, int(length)))))}



# ---------------------------------------------------------------------------
# v2.16 additions (19 Dec 2026): direct chat to Muse (mailbox-backed),
# macros, scheduler, automation rules, clipboard history, cleanup and
# control endpoints (services, tasks, kill-by-port, large files,
# duplicates, downloads organizer).
# ---------------------------------------------------------------------------

_MACROS_FILE = os.path.join(BASE_DIR, "macros.json")
_SCHEDULES_FILE = os.path.join(BASE_DIR, "schedules.json")
_RULES_FILE = os.path.join(BASE_DIR, "rules.json")
_CLIP_HISTORY = []
_CLIP_LOCK = threading.Lock()
_AUTOMATION_LOCK = threading.Lock()


def _load_json_file(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def _save_json_file(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def _macro_run(name):
    macros = _load_json_file(_MACROS_FILE, {})
    macro = macros.get(name)
    if not macro:
        return {"ok": False, "error": f"no macro {name!r}"}
    results = []
    for step in macro.get("steps", [])[:50]:
        kind = step.get("kind")
        try:
            if kind == "exec":
                p = subprocess.run(step.get("cmd", ""), shell=True,
                                   capture_output=True, text=True,
                                   errors="replace", timeout=120)
                results.append({"kind": kind, "exit": p.returncode,
                                "stdout": (p.stdout or "")[-2000:]})
            elif kind == "notify":
                _notify(step.get("title", "Macro"), step.get("text", ""))
                results.append({"kind": kind, "ok": True})
            elif kind == "open":
                _open_target(step.get("target", ""))
                results.append({"kind": kind, "ok": True})
            elif kind == "keys":
                results.append(_send_hotkey(step.get("combo", "")))
            elif kind == "volume":
                results.append(_volume_set(step.get("level"),
                                           step.get("muted")))
            elif kind == "mail":
                _mail_send("automator", step.get("to", "all"),
                           step.get("text", ""), None)
                results.append({"kind": kind, "ok": True})
            elif kind == "wait":
                time.sleep(max(0, min(60, int(step.get("seconds", 1)))))
                results.append({"kind": kind, "ok": True})
            else:
                results.append({"kind": kind, "ok": False,
                                "error": "unknown step kind"})
        except Exception as exc:
            results.append({"kind": kind, "ok": False,
                            "error": str(exc)[:200]})
    return {"ok": True, "macro": name, "results": results}


def _open_target(target):
    if os.name == "nt":
        os.startfile(target)  # noqa: S606 - Boss's own machine tool
    else:
        subprocess.Popen(["xdg-open", target])


def _automation_engine():
    """Scheduler + rules loop. Runs every 20s; persists across restarts
    via schedules.json / rules.json next to the script."""
    last_clip = None
    while True:
        time.sleep(20)
        now = datetime.datetime.now()
        # clipboard history
        try:
            if os.name == "nt":
                clip = _clipboard_get().strip()
                if clip and clip != last_clip:
                    last_clip = clip
                    with _CLIP_LOCK:
                        _CLIP_HISTORY.insert(0, {
                            "time": _ts(), "text": clip[:2000]})
                        del _CLIP_HISTORY[30:]
        except Exception:
            pass
        # schedules
        try:
            with _AUTOMATION_LOCK:
                schedules = _load_json_file(_SCHEDULES_FILE, [])
                changed = False
                for sched in schedules:
                    if not sched.get("enabled", True):
                        continue
                    due = sched.get("next_run")
                    if due and now.isoformat() >= due:
                        changed = True
                        threading.Thread(
                            target=_run_schedule, args=(sched,),
                            daemon=True).start()
                        every = sched.get("every_minutes")
                        if every:
                            sched["next_run"] = (
                                now + datetime.timedelta(
                                    minutes=int(every))).isoformat()
                        else:
                            sched["enabled"] = False
                if changed:
                    _save_json_file(_SCHEDULES_FILE, schedules)
        except Exception:
            pass
        # rules
        try:
            for rule in _load_json_file(_RULES_FILE, []):
                if rule.get("enabled", True):
                    _check_rule(rule)
        except Exception:
            pass


def _run_schedule(sched):
    try:
        action = sched.get("action", {})
        kind = action.get("kind")
        if kind == "macro":
            _macro_run(action.get("name", ""))
        elif kind == "exec":
            subprocess.run(action.get("cmd", ""), shell=True,
                           capture_output=True, text=True,
                           errors="replace", timeout=300)
        elif kind == "notify":
            _notify(action.get("title", "Scheduled"),
                    action.get("text", ""))
        elif kind == "mail":
            _mail_send("automator", action.get("to", "all"),
                       action.get("text", ""), None)
    except Exception:
        pass


_RULE_LAST_FIRED = {}


def _check_rule(rule):
    rid = rule.get("id", "")
    cooldown = int(rule.get("cooldown_minutes", 30)) * 60
    if time.time() - _RULE_LAST_FIRED.get(rid, 0) < cooldown:
        return
    cond = rule.get("condition", {})
    kind = cond.get("kind")
    fired = False
    try:
        if kind == "idle_over":
            idle = _idle_seconds()
            fired = idle is not None and idle >= int(cond.get("seconds", 600))
        elif kind == "battery_below":
            charge = _battery().get("charge")
            fired = charge is not None and charge <= int(cond.get("percent", 20))
        elif kind == "time_is":
            fired = datetime.datetime.now().strftime("%H:%M") == cond.get("time")
    except Exception:
        fired = False
    if not fired:
        return
    _RULE_LAST_FIRED[rid] = time.time()
    action = rule.get("action", {})
    akind = action.get("kind")
    try:
        if akind == "notify":
            _notify(action.get("title", "Automation rule"),
                    action.get("text", rule.get("name", "")))
        elif akind == "lock":
            ctypes.windll.user32.LockWorkStation()
        elif akind == "macro":
            _macro_run(action.get("name", ""))
        elif akind == "mail":
            _mail_send("automator", action.get("to", "all"),
                       action.get("text", rule.get("name", "")), None)
        elif akind == "exec":
            subprocess.run(action.get("cmd", ""), shell=True,
                           capture_output=True, text=True,
                           errors="replace", timeout=300)
    except Exception:
        pass


def _service_control(name, action):
    verb = {"start": "Start-Service", "stop": "Stop-Service",
            "restart": "Restart-Service"}.get(action)
    if not verb:
        raise ValueError("action must be start/stop/restart")
    _ps_json(f"{verb} -Name '{name}' -ErrorAction Stop; "
             "[PSCustomObject]@{ok=$true} | ConvertTo-Json", timeout=90)
    return {"ok": True, "service": name, "action": action}


def _task_run(name):
    _ps_json(f"Start-ScheduledTask -TaskName '{name}' -ErrorAction Stop; "
             "[PSCustomObject]@{ok=$true} | ConvertTo-Json", timeout=60)
    return {"ok": True, "task": name}


def _kill_by_port(port):
    for entry in _listening_ports():
        if entry.get("port") == int(port) and entry.get("pid"):
            ok, detail = kill_process(int(entry["pid"]))
            return {"ok": ok, "port": int(port), "pid": entry["pid"],
                    "detail": detail}
    return {"ok": False, "error": f"nothing listening on {port}"}


def _large_files(root, limit=30):
    items = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d not in ("node_modules", ".git", "AppData")]
        for name in filenames:
            full = os.path.join(dirpath, name)
            try:
                items.append({"path": full, "size": os.path.getsize(full)})
            except OSError:
                continue
        if len(items) > 20000:
            break
    items.sort(key=lambda i: -i["size"])
    return items[:limit]


def _duplicates(root, limit=30):
    by_size = {}
    for item in _large_files(root, limit=20000):
        if item["size"] > 0:
            by_size.setdefault(item["size"], []).append(item["path"])
    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = {}
        for path in paths[:20]:
            try:
                digest = hashlib.sha256()
                with open(path, "rb") as f:
                    digest.update(f.read(1024 * 1024))
                by_hash.setdefault(digest.hexdigest(), []).append(path)
            except OSError:
                continue
        for digest, dupes in by_hash.items():
            if len(dupes) > 1:
                groups.append({"size": size, "files": dupes})
        if len(groups) >= limit:
            break
    return groups


def _organize_downloads():
    folder = os.path.join(os.path.expanduser("~"), "Downloads")
    kinds = {"Images": (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"),
             "Videos": (".mp4", ".mkv", ".mov", ".avi", ".webm"),
             "Audio": (".mp3", ".wav", ".flac", ".m4a"),
             "Documents": (".pdf", ".docx", ".xlsx", ".pptx", ".txt", ".md"),
             "Archives": (".zip", ".rar", ".7z", ".tar", ".gz"),
             "Installers": (".exe", ".msi", ".apk", ".ipa")}
    moved = {}
    for name in os.listdir(folder):
        full = os.path.join(folder, name)
        if not os.path.isfile(full):
            continue
        ext = os.path.splitext(name)[1].lower()
        for category, exts in kinds.items():
            if ext in exts:
                dest_dir = os.path.join(folder, category)
                os.makedirs(dest_dir, exist_ok=True)
                dest = os.path.join(dest_dir, name)
                if not os.path.exists(dest):
                    shutil.move(full, dest)
                    moved[category] = moved.get(category, 0) + 1
                break
    return {"ok": True, "moved": moved}


# ---------------------------------------------------------------------------
# HTTP handler. Legacy endpoints keep v6's exact JSON shapes.
# ---------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "MuseAutomator/2.16.6"

    def log_message(self, *args):
        pass  # we print our own stylish summary

    def _auth(self, allow_query=False):
        if self.headers.get("X-Token") == TOKEN:
            return True
        if allow_query:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if qs.get("token", [""])[0] == TOKEN:
                return True
        return False

    def _deny(self):
        parsed = urllib.parse.urlparse(self.path)
        _show_denied(self.command, parsed.path)
        self.send_response(401)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"error":"bad token"}')

    def _json(self, obj, code=200):
        _audit_record(self.command, self.path.split('?')[0],
                      getattr(_REQ_CTX, 'agent', 'unknown'), code,
                      getattr(self, '_audit_started', datetime.datetime.now()))
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _html(self, html):
        data = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _track(self, endpoint, bytes_written=0):
        now = time.time()
        with _COUNT_LOCK:
            _STATS[endpoint] += 1
            _STATS["bytes_written"] += bytes_written
            _RATE.append(now)
            cutoff = now - RATE_WINDOW
            while _RATE and _RATE[0] < cutoff:
                _RATE.popleft()

    def _send_file(self, path):
        """Stream a file to the client (binary-safe). Caller checked auth."""
        size = os.path.getsize(path)
        name = os.path.basename(path)
        quoted = urllib.parse.quote(name)
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size))
        self.send_header(
            "Content-Disposition", f'attachment; filename="{name}"; '
            f"filename*=UTF-8''{quoted}")
        self.end_headers()
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile, DOWNLOAD_CHUNK)

    def do_GET(self):
        self._audit_started = datetime.datetime.now()
        parsed = urllib.parse.urlparse(self.path)
        agent = _clean_agent(self.headers.get("X-Agent"))
        _REQ_CTX.agent = agent
        # Dashboard + activity accept the token via ?token= (browser friendly).
        if parsed.path == "/dashboard":
            if not self._auth(allow_query=True):
                self.send_response(401)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"<h1>401 - bad token</h1>"
                                  b"<p>Open the dashboard link from the bridge window.</p>")
                return
            return self._html(DASHBOARD_HTML)
        if parsed.path == "/api/activity":
            if not self._auth(allow_query=True):
                return self._deny()
            with _COUNT_LOCK:
                stats = {"requests": _REQUEST_COUNT, "ls": _STATS["ls"],
                         "read": _STATS["read"], "write": _STATS["write"],
                         "exec": _STATS["exec"],
                         "bytes_written": _STATS["bytes_written"],
                         "system": _STATS["system"],
                         "processes": _STATS["processes"],
                         "kill": _STATS["kill"], "mkdir": _STATS["mkdir"],
                         "delete": _STATS["delete"], "rename": _STATS["rename"],
                         "download": _STATS["download"], "ui": _STATS["ui"],
                         "autostart": _STATS["autostart"],
                         "mail": _STATS["mail"], "lock": _STATS["lock"]}
                activity = list(ACTIVITY)
                now = time.time()
                buckets = {}
                for t in _RATE:
                    m = int(t // 60) * 60
                    buckets[m] = buckets.get(m, 0) + 1
                now_m = int(now // 60) * 60
                rate = [[m, buckets.get(m, 0)]
                        for m in range(now_m - 29 * 60, now_m + 60, 60)]
            up = datetime.datetime.now() - _STARTED_AT
            mins, secs = divmod(int(up.total_seconds()), 60)
            return self._json({"stats": stats, "activity": activity,
                               "uptime": f"{mins}m {secs}s", "rate": rate})
        if not self._auth():
            return self._deny()
        _note_agent(agent)
        _denied = _permission_denied("GET", parsed.path, agent)
        if _denied:
            return self._json({"ok": False, "error": "permission denied: "
                               + _denied + " is turned off in Muse Automator"}, 403)
        rid = _next_id()
        qs = urllib.parse.parse_qs(parsed.query)
        started = datetime.datetime.now()
        try:
            if parsed.path == "/ls":
                path = qs.get("path", ["."])[0]
                entries = []
                with os.scandir(path) as it:
                    for e in it:
                        entries.append((e.name, e.is_dir(),
                                        e.stat().st_size if e.is_file() else 0))
                entries.sort(key=lambda x: (not x[1], x[0].lower()))
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("ls")
                _emit({"id": rid, "time": _ts(), "method": "GET", "endpoint": "/ls",
                       "kind": "ls", "title": path,
                       "entries": entries, "ok": True,
                       "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{len(entries)} entries · {ms}ms"})
                return self._json({"path": path, "entries": [
                    {"name": n, "dir": d, "size": s} for n, d, s in entries]})
            elif parsed.path == "/read":
                path = qs.get("path", [""])[0]
                with open(path, "rb") as f:
                    raw = f.read()
                content = raw.decode("utf-8", "replace")
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("read")
                _emit({"id": rid, "time": _ts(), "method": "GET", "endpoint": "/read",
                       "kind": "read", "title": path,
                       "preview_lines": content.splitlines(), "ok": True,
                       "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{_fmt_size(len(content))} · {ms}ms"})
                return self._json({"path": path, "content": content,
                                   "sha256": hashlib.sha256(raw).hexdigest()})
            elif parsed.path == "/api/system":
                info = get_system_info()
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("system")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/system", "kind": "system",
                       "title": f"{info['hostname']} · {info['platform']}",
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json(info)
            elif parsed.path == "/api/processes":
                procs = list_processes()
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("processes")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/processes", "kind": "processes",
                       "title": f"{len(procs)} processes", "ok": True,
                       "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json({"processes": procs, "count": len(procs)})
            elif parsed.path == "/api/download":
                path = qs.get("path", [""])[0]
                if not path:
                    return self._json({"error": "missing 'path'"}, 400)
                if not os.path.exists(path):
                    return self._json({"error": "file not found"}, 404)
                if not os.path.isfile(path):
                    return self._json({"error": "path is a directory"}, 400)
                self._track("download")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/download", "kind": "download",
                       "title": path, "ok": True,
                       "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": _fmt_bytes(os.path.getsize(path))})
                return self._send_file(path)
            elif parsed.path == "/api/ui/status":
                status = agent_desktop_status()
                status["indicator_visible"] = INDICATOR.is_visible()
                status["cursor"] = INDICATOR.cursor_state()
                status["indicator_stopped"] = INDICATOR.is_stopped()
                status["indicator_stopped_retry_after_seconds"] = (
                    INDICATOR.stopped_retry_after())
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("ui")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/ui/status", "kind": "ui",
                       "title": "agent-desktop: " +
                                ("found" if status["available"] else "missing"),
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json(status)
            elif parsed.path == "/api/ui/indicator":
                self._track("ui")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/ui/indicator", "kind": "ui",
                       "title": "indicator " +
                                ("ON" if INDICATOR.is_visible() else "off"),
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": ""})
                return self._json(INDICATOR.state())
            elif parsed.path == "/api/autostart":
                path = _autostart_shortcut_path()
                enabled = _autostart_enabled()
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("autostart")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/autostart", "kind": "autostart",
                       "title": "autostart " + ("on" if enabled else "off"),
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json({"enabled": enabled,
                                   "supported": path is not None,
                                   "shortcut": path})
            elif parsed.path == "/api/mail" and "recent" in qs:
                try:
                    recent_n = int(qs.get("recent", ["20"])[0])
                except ValueError:
                    return self._json({"ok": False,
                                       "error": "'recent' must be an integer"}, 400)
                msgs = _mail_recent(recent_n)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("mail")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/mail", "kind": "mail",
                       "title": f"mail recent {recent_n} (dashboard view)",
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{len(msgs)} messages · {ms}ms"})
                return self._json({"ok": True, "messages": msgs})
            elif parsed.path == "/api/mail":
                for_agent = qs.get("for", [""])[0].strip() or (
                    agent if agent != "unknown" else "")
                if not for_agent:
                    return self._json({"ok": False,
                                       "error": "missing 'for' (or X-Agent header)"}, 400)
                try:
                    since = int(qs.get("since", ["0"])[0])
                except ValueError:
                    return self._json({"ok": False,
                                       "error": "'since' must be an integer"}, 400)
                msgs = _mail_poll(_clean_agent(for_agent), since)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("mail")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/mail", "kind": "mail",
                       "title": f"mail poll for {for_agent} since {since}",
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{len(msgs)} messages · {ms}ms"})
                return self._json({"ok": True, "messages": msgs,
                                   "next_since": msgs[-1]["id"] if msgs else since})
            elif parsed.path == "/api/locks":
                locks = _locks_live()
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("lock")
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/locks", "kind": "lock",
                       "title": f"{len(locks)} live locks",
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json({"ok": True, "locks": locks})
            elif parsed.path == "/api/agents":
                agents = _agents_snapshot()
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/agents", "kind": "agents",
                       "title": ", ".join(a["agent"] for a in agents) or "no agents yet",
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json({"ok": True, "agents": agents})
            elif parsed.path == "/api/permissions":
                return self._json({"ok": True,
                                   "permissions": _load_permissions()})
            elif parsed.path == "/api/health":
                with _JOBS_LOCK:
                    jobs_running = sum(1 for j in _JOBS.values()
                                       if j["status"] == "running")
                    jobs_total = len(_JOBS)
                up = (datetime.datetime.now() - _STARTED_AT).total_seconds()
                return self._json({"ok": True, "version": VERSION,
                                   "pid": os.getpid(), "port": PORT,
                                   "uptime_seconds": int(up),
                                   "hostname": socket.gethostname(),
                                   "agents": [a["agent"] for a in _agents_snapshot()],
                                   "jobs_running": jobs_running,
                                   "jobs_total": jobs_total})
            elif parsed.path == "/api/jobs":
                jid = qs.get("id", [""])[0]
                try:
                    tail = int(qs.get("tail", ["20000"])[0])
                except ValueError:
                    tail = 20000
                with _JOBS_LOCK:
                    if jid:
                        job = _JOBS.get(int(jid)) if jid.isdigit() else None
                        if job is None:
                            return self._json({"ok": False,
                                               "error": "no such job"}, 404)
                        snap = _job_snapshot(job, tail)
                        offset = qs.get("offset", [""])[0]
                        if offset.isdigit():
                            off = int(offset)
                            snap["stdout"] = (job.get("stdout") or "")[off:]
                            snap["stdout_offset"] = off
                            snap["stdout_total"] = len(job.get("stdout") or "")
                        return self._json({"ok": True, "job": snap})
                    jobs = [_job_snapshot(j, 2000)
                            for j in sorted(_JOBS.values(),
                                            key=lambda j: -j["id"])]
                return self._json({"ok": True, "jobs": jobs})
            elif parsed.path == "/api/search":
                root = qs.get("root", [""])[0] or os.path.expanduser("~")
                query = qs.get("q", [""])[0]
                ext = qs.get("ext", [""])[0]
                try:
                    limit = max(1, min(500, int(qs.get("limit", ["100"])[0])))
                except ValueError:
                    limit = 100
                if not os.path.isdir(root):
                    return self._json({"ok": False,
                                       "error": "root is not a folder"}, 400)
                hits, truncated = _search_files(root, query, ext, limit)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": "/api/search", "kind": "search",
                       "title": f"search {query!r} in {root}",
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{len(hits)} hits · {ms}ms"})
                return self._json({"ok": True, "root": root, "hits": hits,
                                   "count": len(hits), "truncated": truncated})
            elif parsed.path == "/api/clipboard":
                return self._json({"ok": True, "text": _clipboard_get()})
            elif parsed.path == "/api/ports":
                ports = _listening_ports()
                return self._json({"ok": True, "ports": ports,
                                   "count": len(ports)})
            elif parsed.path == "/api/windows":
                windows = _list_windows()
                return self._json({"ok": True, "windows": windows,
                                   "count": len(windows)})
            elif parsed.path == "/api/tasks":
                tasks = _scheduled_tasks()
                return self._json({"ok": True, "tasks": tasks,
                                   "count": len(tasks)})
            elif parsed.path == "/api/services":
                try:
                    limit = max(1, min(500, int(qs.get("limit", ["200"])[0])))
                except ValueError:
                    limit = 200
                services = _services(limit)
                return self._json({"ok": True, "services": services,
                                   "count": len(services)})
            elif parsed.path == "/api/network":
                return self._json({"ok": True, **_network_info()})
            elif parsed.path == "/api/env":
                return self._json({"ok": True, "env": dict(os.environ)})
            elif parsed.path == "/api/recent":
                try:
                    limit = max(1, min(200, int(qs.get("limit", ["50"])[0])))
                except ValueError:
                    limit = 50
                items = _recent_files(limit)
                return self._json({"ok": True, "items": items,
                                   "count": len(items)})
            elif parsed.path == "/api/trash":
                return self._json({"ok": True, **_trash_info()})
            elif parsed.path == "/api/volume":
                info = _volume_get()
                info.pop("_volume_iface", None); info.pop("_vfuncs", None)
                if os.name == "nt":
                    ctypes.windll.ole32.CoUninitialize()
                return self._json({"ok": True, **info})
            elif parsed.path == "/api/brightness":
                return self._json({"ok": True, **_brightness()})
            elif parsed.path == "/api/startup":
                items = _startup_programs()
                return self._json({"ok": True, "items": items,
                                   "count": len(items)})
            elif parsed.path == "/api/displays":
                items = _displays()
                return self._json({"ok": True, "displays": items,
                                   "count": len(items)})
            elif parsed.path == "/api/battery":
                return self._json({"ok": True, **_battery()})
            elif parsed.path == "/api/wifi/scan":
                items = _wifi_scan()
                return self._json({"ok": True, "networks": items,
                                   "count": len(items)})
            elif parsed.path == "/api/usb":
                items = _usb_devices()
                return self._json({"ok": True, "devices": items,
                                   "count": len(items)})
            elif parsed.path == "/api/drives":
                items = _drives()
                return self._json({"ok": True, "drives": items,
                                   "count": len(items)})
            elif parsed.path == "/api/fonts":
                try:
                    limit = max(1, min(1000, int(qs.get("limit", ["200"])[0])))
                except ValueError:
                    limit = 200
                items = _fonts(limit)
                return self._json({"ok": True, "fonts": items,
                                   "count": len(items)})
            elif parsed.path == "/api/idle":
                return self._json({"ok": True, "idle_seconds": _idle_seconds()})
            elif parsed.path == "/api/foreground":
                return self._json({"ok": True, **_foreground_window()})
            elif parsed.path == "/api/events":
                try:
                    n = max(1, min(200, int(qs.get("n", ["20"])[0])))
                except ValueError:
                    n = 20
                items = _events(qs.get("log", ["Application"])[0],
                                qs.get("level", [None])[0], n)
                return self._json({"ok": True, "events": items,
                                   "count": len(items)})
            elif parsed.path == "/api/registry":
                reg_path = qs.get("path", [""])[0]
                if not reg_path:
                    return self._json({"ok": False,
                                       "error": "need ?path=HKLM\\..."}, 400)
                return self._json({"ok": True, **_registry_read(reg_path)})
            elif parsed.path == "/api/tailscale":
                return self._json(_tailscale_status())
            elif parsed.path == "/api/watches":
                with _WATCHES_LOCK:
                    items = [{"id": w["id"], "path": w["path"],
                              "agent": w["agent"], "events": w["events"]}
                             for w in _WATCHES.values()]
                return self._json({"ok": True, "watches": items,
                                   "count": len(items)})
            elif parsed.path == "/api/chat":
                try:
                    since = int(qs.get("since", ["0"])[0])
                except ValueError:
                    since = 0
                with _COORD_LOCK:
                    msgs = [m for m in _MAIL if m["id"] > since
                            and (m["from"] == "boss" or m["to"] == "boss"
                                 or m["to"] == "all")]
                return self._json({"ok": True, "messages": msgs[-100:]})
            elif parsed.path == "/api/macros":
                return self._json({"ok": True,
                                   "macros": _load_json_file(_MACROS_FILE, {})})
            elif parsed.path == "/api/schedules":
                return self._json({"ok": True, "schedules":
                                   _load_json_file(_SCHEDULES_FILE, [])})
            elif parsed.path == "/api/rules":
                return self._json({"ok": True,
                                   "rules": _load_json_file(_RULES_FILE, [])})
            elif parsed.path == "/api/clipboard/history":
                with _CLIP_LOCK:
                    items = list(_CLIP_HISTORY)
                return self._json({"ok": True, "items": items,
                                   "count": len(items)})
            elif parsed.path == "/api/large-files":
                root = qs.get("root", [os.path.join(
                    os.path.expanduser("~"), "Downloads")])[0]
                items = _large_files(root)
                return self._json({"ok": True, "files": items,
                                   "count": len(items)})
            elif parsed.path == "/api/duplicates":
                root = qs.get("root", [os.path.join(
                    os.path.expanduser("~"), "Downloads")])[0]
                groups = _duplicates(root)
                return self._json({"ok": True, "groups": groups,
                                   "count": len(groups)})
            elif parsed.path == "/api/system-info":
                return self._json({"ok": True, **_system_info()})
            elif parsed.path == "/api/gpu":
                items = _gpu_info()
                return self._json({"ok": True, "gpus": items,
                                   "count": len(items)})
            elif parsed.path == "/api/defender":
                return self._json({"ok": True, **_defender_status()})
            elif parsed.path == "/api/firewall":
                items = _firewall_status()
                return self._json({"ok": True, "profiles": items,
                                   "count": len(items)})
            elif parsed.path == "/api/connections":
                items = _connections()
                return self._json({"ok": True, "connections": items,
                                   "count": len(items)})
            elif parsed.path == "/api/arp":
                items = _arp_table()
                return self._json({"ok": True, "entries": items,
                                   "count": len(items)})
            elif parsed.path == "/api/shares":
                items = _shares()
                return self._json({"ok": True, "shares": items,
                                   "count": len(items)})
            elif parsed.path == "/api/users":
                items = _local_users()
                return self._json({"ok": True, "users": items,
                                   "count": len(items)})
            elif parsed.path == "/api/weather":
                return self._json({"ok": True, **_weather()})
            elif parsed.path == "/api/uuid":
                return self._json({"ok": True, "uuid": str(uuid.uuid4())})
            elif parsed.path == "/api/password":
                try:
                    length = int(qs.get("length", ["20"])[0])
                except ValueError:
                    length = 20
                return self._json({"ok": True, **_generate_password(length)})
            elif parsed.path == "/api/printers":
                items = _printers()
                return self._json({"ok": True, "printers": items,
                                   "count": len(items)})
            elif parsed.path == "/api/bluetooth":
                items = _bluetooth_devices()
                return self._json({"ok": True, "devices": items,
                                   "count": len(items)})
            elif parsed.path == "/api/installed-apps":
                items = _installed_apps()
                return self._json({"ok": True, "apps": items,
                                   "count": len(items)})
            elif parsed.path == "/api/ping":
                return self._json({"ok": True,
                                   **_ping(qs.get("host", [""])[0])})
            elif parsed.path == "/api/dns":
                return self._json({"ok": True,
                                   **_dns_lookup(qs.get("host", [""])[0])})
            elif parsed.path == "/api/notes":
                return self._json({"ok": True, "text": _notes_get()})
            elif parsed.path == "/api/requests":
                try:
                    n = max(1, min(300, int(qs.get("n", ["50"])[0])))
                except ValueError:
                    n = 50
                with _REQUEST_AUDIT_LOCK:
                    items = list(_REQUEST_AUDIT[-n:])
                return self._json({"ok": True, "requests": items,
                                   "count": len(items)})
            else:
                _emit({"id": rid, "time": _ts(), "method": "GET",
                       "endpoint": parsed.path, "kind": "error",
                       "title": "unknown endpoint", "ok": False,
                       "result": f"{RED}404 unknown endpoint{RESET}", "result_extra": ""})
                return self._json({"error": "unknown endpoint"}, 404)
        except Exception as e:  # noqa: BLE001 - report back to caller
            _emit({"id": rid, "time": _ts(), "method": "GET",
                   "endpoint": parsed.path, "kind": "error",
                   "title": str(e)[:120], "ok": False,
                   "result": f"{RED}500 error{RESET}", "result_extra": ""})
            return self._json({"error": str(e)}, 500)

    def do_POST(self):
        self._audit_started = datetime.datetime.now()
        parsed = urllib.parse.urlparse(self.path)
        agent = _clean_agent(self.headers.get("X-Agent"))
        _REQ_CTX.agent = agent
        if parsed.path == "/api/clear":
            if not self._auth(allow_query=True):
                return self._deny()
            with _PRINT_LOCK:
                ACTIVITY.clear()
            return self._json({"ok": True})
        if not self._auth():
            return self._deny()
        _note_agent(agent)
        _denied = _permission_denied("POST", parsed.path, agent)
        if _denied:
            return self._json({"ok": False, "error": "permission denied: "
                               + _denied + " is turned off in Muse Automator"}, 403)
        rid = _next_id()
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except Exception:  # noqa: BLE001
            _emit({"id": rid, "time": _ts(), "method": "POST",
                   "endpoint": self.path, "kind": "error",
                   "title": "bad json", "ok": False,
                   "result": f"{RED}400 bad json{RESET}", "result_extra": ""})
            return self._json({"error": "bad json"}, 400)
        started = datetime.datetime.now()
        try:
            if self.path == "/write":
                path, content = body["path"], body["content"]
                # Never let /write replace the token file: a new token
                # would lock everyone out (that is what happened on
                # Alan's laptop). Deleting/renaming it is already refused
                # by _protected_path; the bridge script itself is NOT
                # guarded here because deployments update it via /write.
                if os.path.abspath(path).casefold() in (
                        TOKEN_FILE.casefold(), MAILBOX_FILE.casefold(),
                        LOCKS_FILE.casefold()):
                    return self._json({"ok": False, "path": path,
                                       "error": "refusing to overwrite a bridge state file "
                                                "(token, mailbox, or locks)"})
                conflict = _lock_conflict(path, agent)
                if conflict:
                    _emit({"id": rid, "time": _ts(), "method": "POST",
                           "endpoint": "/write", "kind": "error",
                           "title": f"locked by {conflict['holder']}: {path}",
                           "ok": False,
                           "result": f"{RED}409 locked{RESET}", "result_extra": ""})
                    return self._json({"ok": False, "error": "locked",
                                       "path": path,
                                       "holder": conflict["holder"],
                                       "expires_at": conflict["expires_at"]}, 409)
                base = body.get("base_sha256")
                if base is not None:
                    current = _file_sha256(path)
                    stale = (os.path.exists(path) if base == "none"
                             else current != base)
                    if stale:
                        _emit({"id": rid, "time": _ts(), "method": "POST",
                               "endpoint": "/write", "kind": "error",
                               "title": f"changed since read: {path}",
                               "ok": False,
                               "result": f"{RED}409 changed{RESET}",
                               "result_extra": ""})
                        return self._json({"ok": False, "error": "changed",
                                           "path": path,
                                           "current_sha256": current}, 409)
                try:
                    with open(path, "r", encoding="utf-8", errors="replace") as f:
                        old = f.read()
                except FileNotFoundError:
                    old = None
                adds, dels, parts = _diff_parts(old, content)
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("write", len(content))
                _emit({"id": rid, "time": _ts(), "method": "POST", "endpoint": "/write",
                       "kind": "write", "title": path, "diff": parts,
                       "adds": adds, "dels": dels, "ok": True,
                       "result": f"{GREEN}200 OK · written{RESET}",
                       "result_extra": f"+{adds} -{dels} · {_fmt_size(len(content))} · {ms}ms"})
                return self._json({"ok": True, "path": path,
                                   "sha256": _file_sha256(path)})
            elif self.path == "/exec":
                cmd = body["cmd"]
                idem = body.get("idempotency_key")
                if idem:
                    with _IDEMPOTENCY_LOCK:
                        cached = _IDEMPOTENCY.get(str(idem))
                    if cached is not None:
                        return self._json({**cached, "idempotent_replay": True})
                # errors="replace": command output is not guaranteed to
                # decode in the locale encoding (PowerShell Get-Content of
                # a UTF-8 file, OEM-codepage tools, binary junk). Strict
                # decoding used to 500 the request -- on Windows it
                # surfaced as p.stdout=None and "'NoneType' object is not
                # subscriptable" at the slice below (12 Dec 2026).
                try:
                    exec_timeout = max(1, min(3600, int(
                        body.get("timeout_seconds", EXEC_TIMEOUT_S))))
                except (TypeError, ValueError):
                    exec_timeout = EXEC_TIMEOUT_S
                exec_env = None
                if isinstance(body.get("env"), dict):
                    exec_env = {**os.environ,
                                **{str(k): str(v) for k, v in body["env"].items()}}
                p = subprocess.run(cmd, shell=True, capture_output=True,
                                   text=True, errors="replace",
                                   timeout=exec_timeout,
                                   cwd=body.get("cwd") or None, env=exec_env)
                stdout = p.stdout or ""
                stderr = p.stderr or ""
                out = stdout.rstrip().splitlines()
                err = stderr.rstrip().splitlines()
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("exec")
                ok = p.returncode == 0
                _emit({"id": rid, "time": _ts(), "method": "POST", "endpoint": "/exec",
                       "kind": "exec", "title": cmd, "output_lines": out,
                       "error_lines": err, "ok": ok,
                       "result": f"{GREEN if ok else RED}exit {p.returncode}{RESET}",
                       "result_extra": f"{ms}ms"})
                result = {"cmd": cmd, "exit": p.returncode,
                          "stdout": stdout[-20000:], "stderr": stderr[-20000:]}
                if idem:
                    with _IDEMPOTENCY_LOCK:
                        _IDEMPOTENCY[str(idem)] = result
                        while len(_IDEMPOTENCY) > 200:
                            _IDEMPOTENCY.pop(next(iter(_IDEMPOTENCY)))
                return self._json(result)
            elif self.path == "/api/kill":
                if "pid" not in body:
                    return self._json({"error": "missing 'pid'"}, 400)
                try:
                    pid = int(body["pid"])
                except (TypeError, ValueError):
                    return self._json({"error": "'pid' must be an integer"}, 400)
                ok, detail = kill_process(pid)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("kill")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/kill", "kind": "kill",
                       "title": f"pid {pid} · {detail}", "ok": ok,
                       "result": f"{GREEN if ok else RED}{'killed' if ok else 'failed'}{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json({"ok": ok, "pid": pid, "detail": detail})
            elif self.path == "/api/mkdir":
                if not body.get("path"):
                    return self._json({"error": "missing 'path'"}, 400)
                path = body["path"]
                try:
                    os.makedirs(path, exist_ok=True)
                except Exception as e:
                    return self._json({"ok": False, "path": path, "error": str(e)})
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("mkdir")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/mkdir", "kind": "mkdir",
                       "title": path, "ok": True,
                       "result": f"{GREEN}200 OK{RESET}", "result_extra": f"{ms}ms"})
                return self._json({"ok": True, "path": path})
            elif self.path == "/api/delete":
                if not body.get("path"):
                    return self._json({"error": "missing 'path'"}, 400)
                path = body["path"]
                if _protected_path(path):
                    return self._json({"ok": False, "path": path,
                                       "error": "refusing to delete a protected path "
                                                "(bridge folder, script, token, or drive root)"})
                conflict = _lock_conflict(path, agent)
                if conflict:
                    _emit({"id": rid, "time": _ts(), "method": "POST",
                           "endpoint": "/api/delete", "kind": "error",
                           "title": f"locked by {conflict['holder']}: {path}",
                           "ok": False,
                           "result": f"{RED}409 locked{RESET}", "result_extra": ""})
                    return self._json({"ok": False, "error": "locked",
                                       "path": path,
                                       "holder": conflict["holder"],
                                       "expires_at": conflict["expires_at"]}, 409)
                try:
                    if os.path.isdir(path):
                        shutil.rmtree(path)
                        what = "dir"
                    elif os.path.exists(path):
                        os.remove(path)
                        what = "file"
                    else:
                        return self._json({"ok": False, "path": path,
                                           "error": "path does not exist"})
                except Exception as e:
                    return self._json({"ok": False, "path": path, "error": str(e)})
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("delete")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/delete", "kind": "delete",
                       "title": f"{what}: {path}", "ok": True,
                       "result": f"{GREEN}200 OK{RESET}", "result_extra": f"{ms}ms"})
                return self._json({"ok": True, "path": path, "deleted": what})
            elif self.path == "/api/rename":
                if not body.get("old") or not body.get("new"):
                    return self._json({"error": "need both 'old' and 'new'"}, 400)
                old, new = body["old"], body["new"]
                if _protected_path(old):
                    return self._json({"ok": False, "old": old, "new": new,
                                       "error": "refusing to move a protected path "
                                                "(bridge folder, script, token, or drive root)"})
                conflict = _lock_conflict(old, agent) or _lock_conflict(new, agent)
                if conflict:
                    _emit({"id": rid, "time": _ts(), "method": "POST",
                           "endpoint": "/api/rename", "kind": "error",
                           "title": f"locked by {conflict['holder']}: {conflict['path']}",
                           "ok": False,
                           "result": f"{RED}409 locked{RESET}", "result_extra": ""})
                    return self._json({"ok": False, "error": "locked",
                                       "path": conflict["path"],
                                       "holder": conflict["holder"],
                                       "expires_at": conflict["expires_at"]}, 409)
                try:
                    parent = os.path.dirname(os.path.abspath(new))
                    if parent:
                        os.makedirs(parent, exist_ok=True)
                    os.rename(old, new)
                except Exception as e:
                    return self._json({"ok": False, "old": old, "new": new,
                                       "error": str(e)})
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("rename")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/rename", "kind": "rename",
                       "title": f"{old} -> {new}", "ok": True,
                       "result": f"{GREEN}200 OK{RESET}", "result_extra": f"{ms}ms"})
                return self._json({"ok": True, "old": old, "new": new})
            elif self.path == "/api/ui":
                if not isinstance(body, dict):
                    return self._json({"error": "body must be a JSON object"}, 400)
                code, resp = run_agent_desktop_ui(body, agent)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("ui")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/ui", "kind": "ui",
                       "title": str(body.get("action", "")) +
                               (f" {body.get('ref', '')}" if body.get("ref") else ""),
                       "ok": resp.get("ok", False),
                       "result": f"{GREEN if resp.get('ok') else RED}"
                                 f"{'ok' if resp.get('ok') else 'failed'}{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json(resp, code)
            elif self.path == "/api/ui/indicator":
                if not isinstance(body, dict):
                    return self._json({"error": "body must be a JSON object"}, 400)
                visible = bool(body.get("visible", True))
                try:
                    for_seconds = int(body.get("for_seconds", 60))
                except (TypeError, ValueError):
                    for_seconds = 60
                preview = body.get("pointer_preview")
                if "visible" in body or not isinstance(preview, dict):
                    INDICATOR.force(visible, for_seconds)
                if isinstance(preview, dict):
                    INDICATOR.preview_cursor(
                        _clean_agent(preview.get("agent") or agent),
                        preview.get("x"), preview.get("y"),
                        preview.get("seconds", 3))
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("ui")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/ui/indicator", "kind": "ui",
                       "title": "indicator " + ("ON" if visible else "off"),
                       "ok": True,
                       "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json({"ok": True, **INDICATOR.state()})
            elif self.path == "/api/autostart":
                if not isinstance(body, dict) or "enabled" not in body:
                    return self._json({"error": "need {'enabled': true|false}"}, 400)
                enabled = bool(body["enabled"])
                ok, detail = _set_autostart(enabled)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("autostart")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/autostart", "kind": "autostart",
                       "title": f"autostart {'on' if enabled else 'off'} · {detail}",
                       "ok": ok,
                       "result": f"{GREEN if ok else RED}{'ok' if ok else 'failed'}{RESET}",
                       "result_extra": f"{ms}ms"})
                if not ok:
                    return self._json({"ok": False, "enabled": _autostart_enabled(),
                                       "error": detail}, 500)
                return self._json({"ok": True, "enabled": _autostart_enabled(),
                                   "detail": detail})
            elif self.path == "/api/mail":
                if agent == "unknown":
                    return self._json({"ok": False,
                                       "error": "missing X-Agent header"}, 400)
                to = str(body.get("to") or "").strip()
                text = body.get("text")
                if not to or not isinstance(text, str) or not text.strip():
                    return self._json({"ok": False,
                                       "error": "need {'to', 'text'}"}, 400)
                if len(text) > MAIL_TEXT_MAX:
                    return self._json({"ok": False,
                                       "error": f"text too long (max {MAIL_TEXT_MAX} chars)"}, 400)
                reply_to = body.get("reply_to")
                if reply_to is not None:
                    try:
                        reply_to = int(reply_to)
                    except (TypeError, ValueError):
                        return self._json({"ok": False,
                                           "error": "'reply_to' must be an integer"}, 400)
                msg = _mail_send(agent, "all" if to == "all" else _clean_agent(to),
                                 text, reply_to)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("mail")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/mail", "kind": "mail",
                       "title": f"mail {agent} -> {msg['to']} (#{msg['id']})",
                       "ok": True, "result": f"{GREEN}200 OK{RESET}",
                       "result_extra": f"{ms}ms"})
                return self._json({"ok": True, "id": msg["id"]})
            elif self.path == "/api/lock":
                if agent == "unknown":
                    return self._json({"ok": False,
                                       "error": "missing X-Agent header"}, 400)
                if not body.get("path"):
                    return self._json({"error": "missing 'path'"}, 400)
                try:
                    ttl = int(body.get("ttl_seconds", LOCK_TTL_DEFAULT))
                except (TypeError, ValueError):
                    ttl = LOCK_TTL_DEFAULT
                ttl = max(LOCK_TTL_MIN, min(LOCK_TTL_MAX, ttl))
                ok, rec = _lock_acquire(body["path"], agent, ttl)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("lock")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/lock", "kind": "lock",
                       "title": f"{'locked' if ok else 'lock refused'}: {rec['path']}",
                       "ok": ok,
                       "result": f"{GREEN if ok else RED}{'200 OK' if ok else '409 locked'}{RESET}",
                       "result_extra": f"{ms}ms"})
                if not ok:
                    return self._json({"ok": False, "error": "locked",
                                       "path": rec["path"],
                                       "holder": rec["holder"],
                                       "expires_at": rec["expires_at"]}, 409)
                return self._json({"ok": True, **rec, "ttl_seconds": ttl})
            elif self.path == "/api/unlock":
                if agent == "unknown":
                    return self._json({"ok": False,
                                       "error": "missing X-Agent header"}, 400)
                if not body.get("path"):
                    return self._json({"error": "missing 'path'"}, 400)
                ok, released, rec = _lock_release(body["path"], agent)
                ms = int((datetime.datetime.now() - started).total_seconds() * 1000)
                self._track("lock")
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/unlock", "kind": "lock",
                       "title": f"{'unlocked' if released else 'unlock (nothing held)'}: "
                                f"{os.path.abspath(body['path'])}",
                       "ok": ok,
                       "result": f"{GREEN if ok else RED}{'200 OK' if ok else '409 locked'}{RESET}",
                       "result_extra": f"{ms}ms"})
                if not ok:
                    return self._json({"ok": False, "error": "locked",
                                       "path": rec["path"],
                                       "holder": rec["holder"],
                                       "expires_at": rec["expires_at"]}, 409)
                return self._json({"ok": True,
                                   "path": os.path.abspath(body["path"]),
                                   "released": released})
            elif self.path == "/api/jobs":
                if not body.get("cmd"):
                    return self._json({"error": "missing 'cmd'"}, 400)
                job = _job_start(body["cmd"], agent)
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/jobs", "kind": "exec",
                       "title": f"job #{job['id']}: {body['cmd']}",
                       "ok": True, "result": f"{GREEN}started{RESET}",
                       "result_extra": ""})
                return self._json({"ok": True, "job": _job_snapshot(job)})
            elif self.path == "/api/jobs/kill":
                with _JOBS_LOCK:
                    job = _JOBS.get(body.get("id"))
                if job is None:
                    return self._json({"ok": False, "error": "no such job"}, 404)
                proc = job.get("proc")
                if job["status"] != "running" or proc is None:
                    return self._json({"ok": True, "job": _job_snapshot(job),
                                       "detail": "not running"})
                job["kill_requested"] = True
                try:
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                                   capture_output=True, timeout=20)
                except Exception:
                    proc.kill()
                return self._json({"ok": True, "id": job["id"],
                                   "detail": "kill requested"})
            elif self.path == "/api/upload":
                path = body.get("path")
                b64 = body.get("content_base64")
                if not path or b64 is None:
                    return self._json({"error": "need {'path','content_base64'}"}, 400)
                if os.path.abspath(path).casefold() in (
                        TOKEN_FILE.casefold(), MAILBOX_FILE.casefold(),
                        LOCKS_FILE.casefold()):
                    return self._json({"ok": False, "path": path,
                                       "error": "refusing to overwrite a bridge state file"})
                conflict = _lock_conflict(path, agent)
                if conflict:
                    return self._json({"ok": False, "error": "locked",
                                       "path": path,
                                       "holder": conflict["holder"],
                                       "expires_at": conflict["expires_at"]}, 409)
                raw = base64.b64decode(b64)
                digest = hashlib.sha256(raw).hexdigest()
                if body.get("sha256") and body["sha256"].lower() != digest:
                    return self._json({"ok": False, "path": path,
                                       "error": "sha256 mismatch",
                                       "sha256": digest}, 400)
                os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
                with open(path, "wb") as f:
                    f.write(raw)
                self._track("write", len(raw))
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/upload", "kind": "upload",
                       "title": path, "ok": True,
                       "result": f"{GREEN}200 OK · uploaded{RESET}",
                       "result_extra": _fmt_bytes(len(raw))})
                return self._json({"ok": True, "path": path,
                                   "size": len(raw), "sha256": digest})
            elif self.path == "/api/hash":
                path = body.get("path")
                if not path or not os.path.isfile(path):
                    return self._json({"ok": False,
                                       "error": "file not found"}, 404)
                return self._json({"ok": True, "path": path,
                                   "size": os.path.getsize(path),
                                   "sha256": _file_sha256(path)})
            elif self.path == "/api/zip":
                paths = body.get("paths") or []
                dest = body.get("dest")
                if not paths or not dest:
                    return self._json({"error": "need {'paths','dest'}"}, 400)
                os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
                count = 0
                with _zipfile.ZipFile(dest, "w", _zipfile.ZIP_DEFLATED) as z:
                    for p in paths:
                        if os.path.isdir(p):
                            for dirpath, _dirs, files in os.walk(p):
                                for name in files:
                                    full = os.path.join(dirpath, name)
                                    z.write(full, os.path.relpath(
                                        full, os.path.dirname(os.path.abspath(p))))
                                    count += 1
                        elif os.path.isfile(p):
                            z.write(p, os.path.basename(p))
                            count += 1
                        else:
                            return self._json({"ok": False,
                                               "error": f"not found: {p}"}, 400)
                return self._json({"ok": True, "dest": dest, "files": count,
                                   "size": os.path.getsize(dest),
                                   "sha256": _file_sha256(dest)})
            elif self.path == "/api/unzip":
                path, dest = body.get("path"), body.get("dest")
                if not path or not dest:
                    return self._json({"error": "need {'path','dest'}"}, 400)
                if not os.path.isfile(path):
                    return self._json({"ok": False,
                                       "error": "file not found"}, 404)
                os.makedirs(dest, exist_ok=True)
                dest_abs = os.path.abspath(dest)
                with _zipfile.ZipFile(path) as z:
                    names = z.namelist()
                    for name in names:
                        target = os.path.abspath(os.path.join(dest_abs, name))
                        if not target.startswith(dest_abs + os.sep) and target != dest_abs:
                            return self._json({"ok": False,
                                               "error": f"unsafe entry: {name}"}, 400)
                    z.extractall(dest_abs)
                return self._json({"ok": True, "dest": dest,
                                   "files": len(names)})
            elif self.path == "/api/notify":
                title = str(body.get("title") or "Muse Automator")
                text = str(body.get("text") or "")
                _notify(title, text)
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/notify", "kind": "notify",
                       "title": title, "ok": True,
                       "result": f"{GREEN}shown{RESET}", "result_extra": ""})
                return self._json({"ok": True})
            elif self.path == "/api/open":
                target = body.get("url") or body.get("path")
                if not target:
                    return self._json({"error": "need {'path'} or {'url'}"}, 400)
                if os.name == "nt":
                    os.startfile(target)  # noqa: S606 - Boss's own laptop
                else:
                    subprocess.Popen(["xdg-open", target])
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/open", "kind": "open",
                       "title": target, "ok": True,
                       "result": f"{GREEN}opened{RESET}", "result_extra": ""})
                return self._json({"ok": True, "target": target})
            elif self.path == "/api/clipboard":
                _clipboard_set(str(body.get("text") or ""))
                return self._json({"ok": True})
            elif self.path == "/api/screenshot":
                try:
                    max_width = int(body.get("max_width", 1600))
                except (TypeError, ValueError):
                    max_width = 1600
                max_width = max(320, min(3840, max_width))
                fmt = "jpeg" if str(body.get("format", "")).lower() in (
                    "jpeg", "jpg") else "png"
                try:
                    quality = max(10, min(100, int(body.get("quality", 80))))
                except (TypeError, ValueError):
                    quality = 80
                region = body.get("region") if isinstance(
                    body.get("region"), dict) else None
                b64 = _screenshot_png(max_width, fmt, quality, region)
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/screenshot", "kind": "ui",
                       "title": "screenshot", "ok": True,
                       "result": f"{GREEN}captured{RESET}",
                       "result_extra": _fmt_bytes(len(b64) * 3 // 4)})
                return self._json({"ok": True, "format": fmt,
                                   "content_base64": b64})
            elif self.path == "/api/trash/empty":
                if body.get("confirm") is not True:
                    return self._json({"ok": False,
                                       "error": "need {'confirm': true}"}, 400)
                _ps_json("Clear-RecycleBin -Force -ErrorAction SilentlyContinue; "
                         "[PSCustomObject]@{ok=$true} | ConvertTo-Json",
                         timeout=60)
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/trash/empty", "kind": "delete",
                       "title": "recycle bin emptied", "ok": True,
                       "result": f"{GREEN}emptied{RESET}", "result_extra": ""})
                return self._json({"ok": True})
            elif self.path == "/api/lock-screen":
                if os.name != "nt":
                    return self._json({"ok": False,
                                       "error": "not Windows"}, 400)
                ctypes.windll.user32.LockWorkStation()
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": "/api/lock-screen", "kind": "ui",
                       "title": "screen locked", "ok": True,
                       "result": f"{GREEN}locked{RESET}", "result_extra": ""})
                return self._json({"ok": True})
            elif self.path == "/api/shortcut/fix":
                result = _fix_dashboard_shortcut()
                return self._json(result, 200 if result.get("ok") else 500)
            elif self.path == "/api/volume":
                info = _volume_set(body.get("level"), body.get("muted"))
                return self._json({"ok": True, **info})
            elif self.path == "/api/brightness":
                if body.get("level") is None:
                    return self._json({"ok": False,
                                       "error": "need {'level': 0-100}"}, 400)
                return self._json({"ok": True,
                                   **_brightness_set(body["level"])})
            elif self.path == "/api/wallpaper":
                if not body.get("path"):
                    return self._json({"ok": False,
                                       "error": "need {'path'}"}, 400)
                return self._json(_set_wallpaper(body["path"]))
            elif self.path == "/api/focus":
                if not body.get("match"):
                    return self._json({"ok": False,
                                       "error": "need {'match'}"}, 400)
                result = _focus_window(body["match"])
                return self._json(result, 200 if result.get("ok") else 404)
            elif self.path == "/api/chat":
                text = str(body.get("text", "")).strip()
                if not text:
                    return self._json({"ok": False,
                                       "error": "need {'text'}"}, 400)
                msg = _mail_send("boss", str(body.get("to", "agent")),
                                 text, None)
                return self._json({"ok": True, "id": msg["id"]})
            elif self.path == "/api/macros":
                name = str(body.get("name", "")).strip()
                if not name or not isinstance(body.get("steps"), list):
                    return self._json({"ok": False,
                                       "error": "need {'name','steps'}"}, 400)
                with _AUTOMATION_LOCK:
                    macros = _load_json_file(_MACROS_FILE, {})
                    macros[name] = {"steps": body["steps"]}
                    _save_json_file(_MACROS_FILE, macros)
                return self._json({"ok": True, "macro": name})
            elif self.path == "/api/macros/run":
                return self._json(_macro_run(str(body.get("name", ""))))
            elif self.path == "/api/macros/delete":
                with _AUTOMATION_LOCK:
                    macros = _load_json_file(_MACROS_FILE, {})
                    gone = macros.pop(str(body.get("name", "")), None)
                    _save_json_file(_MACROS_FILE, macros)
                return self._json({"ok": bool(gone)})
            elif self.path == "/api/schedules":
                sched = {"id": uuid.uuid4().hex[:8],
                         "name": str(body.get("name", "schedule")),
                         "next_run": body.get("next_run"),
                         "every_minutes": body.get("every_minutes"),
                         "action": body.get("action", {}),
                         "enabled": True}
                with _AUTOMATION_LOCK:
                    schedules = _load_json_file(_SCHEDULES_FILE, [])
                    schedules.append(sched)
                    _save_json_file(_SCHEDULES_FILE, schedules)
                return self._json({"ok": True, "schedule": sched})
            elif self.path == "/api/rules":
                rule = {"id": uuid.uuid4().hex[:8],
                        "name": str(body.get("name", "rule")),
                        "condition": body.get("condition", {}),
                        "action": body.get("action", {}),
                        "cooldown_minutes": body.get("cooldown_minutes", 30),
                        "enabled": True}
                with _AUTOMATION_LOCK:
                    rules = _load_json_file(_RULES_FILE, [])
                    rules.append(rule)
                    _save_json_file(_RULES_FILE, rules)
                return self._json({"ok": True, "rule": rule})
            elif self.path == "/api/service":
                return self._json(_service_control(
                    str(body.get("name", "")), str(body.get("action", ""))))
            elif self.path == "/api/task/run":
                return self._json(_task_run(str(body.get("name", ""))))
            elif self.path == "/api/kill-port":
                return self._json(_kill_by_port(body.get("port", 0)))
            elif self.path == "/api/organize-downloads":
                if body.get("confirm") is not True:
                    return self._json({"ok": False,
                                       "error": "need {'confirm': true}"}, 400)
                return self._json(_organize_downloads())
            elif self.path == "/api/empty-temp":
                if body.get("confirm") is not True:
                    return self._json({"ok": False,
                                       "error": "need {'confirm': true}"}, 400)
                deleted, freed = 0, 0
                for root in {os.environ.get("TEMP", ""), "/tmp"}:
                    if not root or not os.path.isdir(root):
                        continue
                    for name in os.listdir(root):
                        full = os.path.join(root, name)
                        try:
                            if os.path.isfile(full):
                                freed += os.path.getsize(full)
                                os.remove(full)
                                deleted += 1
                        except OSError:
                            continue
                return self._json({"ok": True, "deleted": deleted,
                                   "bytes": freed})
            elif self.path == "/api/notes":
                return self._json(_notes_set(body.get("text", "")))
            elif self.path == "/api/timer":
                return self._json(_timer_start(body.get("seconds", 300),
                                               body.get("label")))
            elif self.path == "/api/keys":
                if not body.get("combo"):
                    return self._json({"ok": False,
                                       "error": "need {'combo'}"}, 400)
                return self._json(_send_hotkey(body["combo"]))
            elif self.path == "/api/mouse":
                return self._json(_mouse(str(body.get("action", "")),
                                         body.get("x"), body.get("y"),
                                         body.get("amount", 0)))
            elif self.path == "/api/display":
                return self._json(_display_power(bool(body.get("on"))))
            elif self.path == "/api/media":
                action = str(body.get("action", ""))
                vk = {"play_pause": 0xB3, "next": 0xB0, "prev": 0xB1,
                      "stop": 0xB2, "vol_up": 0xAF, "vol_down": 0xAE,
                      "mute": 0xAD}.get(action)
                if vk is None or os.name != "nt":
                    return self._json({"ok": False,
                                       "error": "unknown media action"}, 400)
                ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
                ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
                return self._json({"ok": True, "action": action})
            elif self.path == "/api/batch":
                ops = body.get("ops")
                if not isinstance(ops, list) or not ops:
                    return self._json({"ok": False,
                                       "error": "need {'ops':[...]}"}, 400)
                if self.headers.get("X-Batch"):
                    return self._json({"ok": False,
                                       "error": "nested batch refused"}, 400)
                results = []
                for op in ops[:50]:
                    method = str(op.get("method", "GET")).upper()
                    op_path = str(op.get("path", ""))
                    if not op_path.startswith("/"):
                        results.append({"ok": False, "error": "bad path"})
                        continue
                    try:
                        req = urllib.request.Request(
                            f"http://127.0.0.1:{self.server.server_address[1]}{op_path}",
                            data=json.dumps(op.get("body") or {}).encode()
                            if method == "POST" else None,
                            method=method,
                            headers={"X-Token": TOKEN, "X-Agent": agent,
                                     "X-Batch": "1",
                                     "Content-Type": "application/json"})
                        with urllib.request.urlopen(req, timeout=120) as resp:
                            results.append({"status": resp.status,
                                            "body": json.loads(resp.read())})
                    except urllib.error.HTTPError as exc:
                        try:
                            results.append({"status": exc.code,
                                            "body": json.loads(exc.read())})
                        except Exception:
                            results.append({"status": exc.code, "body": None})
                    except Exception as exc:
                        results.append({"ok": False, "error": str(exc)[:200]})
                return self._json({"ok": True, "results": results,
                                   "count": len(results)})
            elif self.path == "/api/watch":
                if not body.get("path"):
                    return self._json({"ok": False,
                                       "error": "need {'path'}"}, 400)
                return self._json(_watch_start(
                    body["path"], agent,
                    int(body.get("ttl_seconds", 3600)),
                    int(body.get("max_events", 20))))
            elif self.path == "/api/watch/stop":
                with _WATCHES_LOCK:
                    watch = _WATCHES.pop(int(body.get("id", -1)), None)
                    if watch:
                        watch["stopped"] = True
                return self._json({"ok": bool(watch)})
            elif self.path in ("/api/sleep", "/api/hibernate"):
                if body.get("confirm") is not True:
                    return self._json({"ok": False,
                                       "error": "need {'confirm': true}"}, 400)
                hibernate = self.path == "/api/hibernate"
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": self.path, "kind": "ui",
                       "title": "hibernate" if hibernate else "sleep",
                       "ok": True, "result": f"{GREEN}sent{RESET}",
                       "result_extra": ""})
                threading.Timer(1.0, lambda: subprocess.run(
                    ["rundll32.exe", "powrprof.dll,SetSuspendState",
                     "1" if hibernate else "0", "1", "0"])).start()
                return self._json({"ok": True,
                                   "action": "hibernate" if hibernate else "sleep"})
            else:
                _emit({"id": rid, "time": _ts(), "method": "POST",
                       "endpoint": self.path, "kind": "error",
                       "title": "unknown endpoint", "ok": False,
                       "result": f"{RED}404 unknown endpoint{RESET}", "result_extra": ""})
                return self._json({"error": "unknown endpoint"}, 404)
        except Exception as e:  # noqa: BLE001 - report back to caller
            _emit({"id": rid, "time": _ts(), "method": "POST",
                   "endpoint": self.path, "kind": "error",
                   "title": str(e)[:120], "ok": False,
                   "result": f"{RED}500 error{RESET}", "result_extra": ""})
            return self._json({"error": str(e)}, 500)


# ---------------------------------------------------------------------------
# Dashboard -- one self-contained HTML page (inline CSS/JS, no build step,
# works offline). Raw string on purpose: the JS below contains \n and \d
# escapes that must reach the browser untouched.
# ---------------------------------------------------------------------------
DASHBOARD_HTML = r"""
<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Muse Automator · Control Wall</title>
<style>
  /* ============ tokens: dark-first, light is a token swap ============ */
  :root {
    --canvas: #0b0e13;
    --tile: #14181f;
    --tile-2: #10141b;
    --ink: #e6ebf2;
    --ink-2: #9aa7b8;
    --ink-3: #5b6b7e;
    --line: rgba(255,255,255,.07);
    --line-2: rgba(255,255,255,.12);
    --accent: #22d3ee;          /* electric cyan — the ONLY accent */
    --accent-dim: rgba(34,211,238,.12);
    --accent-ink: #0b0e13;
    --ok: #34d399;
    --warn: #f59e0b;
    --bad: #f87171;
    --ok-dim: rgba(52,211,153,.12);
    --warn-dim: rgba(245,158,11,.12);
    --bad-dim: rgba(248,113,113,.12);
    --sans: "Trebuchet MS", "Segoe UI", system-ui, -apple-system, sans-serif;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --radius: 20px;
    --hover: rgba(255,255,255,.05);
    --shadow: 0 10px 30px rgba(0,0,0,.35);
  }
  [data-theme="light"] {
    --canvas: #eef1f4;
    --tile: #ffffff;
    --tile-2: #f7f9fb;
    --ink: #0f172a;
    --ink-2: #475569;
    --ink-3: #94a3b8;
    --line: #e2e8f0;
    --line-2: #cbd5e1;
    --accent: #0891b2;
    --accent-dim: rgba(8,145,178,.10);
    --accent-ink: #ffffff;
    --ok: #059669;
    --warn: #b45309;
    --bad: #dc2626;
    --ok-dim: rgba(5,150,105,.10);
    --warn-dim: rgba(180,83,9,.10);
    --bad-dim: rgba(220,38,38,.08);
    --shadow: 0 10px 30px rgba(15,23,42,.10);
    --hover: rgba(15,23,42,.05);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    background: var(--canvas); color: var(--ink);
    font: 15px/1.55 var(--sans);
    min-height: 100vh;
    transition: background .25s ease, color .25s ease;
  }
  .mono { font-family: var(--mono); }
  button { font: inherit; color: inherit; }
  a { color: var(--accent); }

  /* ============ slim top strip (the only chrome) ============ */
  .strip {
    position: sticky; top: 0; z-index: 50;
    display: flex; align-items: center; gap: 14px;
    height: 52px; padding: 0 18px;
    background: color-mix(in srgb, var(--canvas) 88%, transparent);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--line);
    border-radius: 0 0 20px 20px;
  }
  .brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .brand img { width: 28px; height: 28px; border-radius: 12px; flex-shrink: 0; }
  .brand b { font-size: 16px; letter-spacing: -.01em; white-space: nowrap; }
  .brand .ver {
    font-family: var(--mono); font-size: 12px; color: var(--ink-3);
    border: 1px solid var(--line-2); border-radius: 20px; padding: 2px 8px;
    white-space: nowrap;
  }
  .strip .spacer { flex: 1; }
  .strip .clock { font-family: var(--mono); font-size: 14px; color: var(--ink-2); white-space: nowrap; }
  .strip .clock b { color: var(--ink); font-weight: 600; }
  .stripbtn {
    display: inline-flex; align-items: center; gap: 7px;
    background: var(--tile); border: 1px solid var(--line-2); border-radius: 14px;
    padding: 6px 11px; cursor: pointer; font-size: 14px; font-weight: 600; color: var(--ink-2);
    white-space: nowrap;
    transition: border-color .2s ease, color .2s ease, background-color .3s ease, transform .15s cubic-bezier(.34,1.56,.64,1), box-shadow .2s ease;
  }
  .stripbtn.icon-only { padding: 6px 9px; }
  .stripbtn:hover { color: var(--ink); border-color: var(--accent); }
  kbd {
    font-family: var(--mono); font-size: 12px; color: var(--ink-3);
    border: 1px solid var(--line-2); border-bottom-width: 2px; border-radius: 8px;
    padding: 1px 5px; background: var(--tile-2);
  }

  /* ============ bento wall ============ */
  .wall {
    display: grid;
    grid-template-columns: repeat(12, 1fr);
    grid-auto-rows: minmax(118px, auto);
    gap: 12px;
    max-width: 1460px;
    margin: 0 auto;
    padding: 16px 18px 60px;
  }
  .tile {
    background: var(--tile);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    display: flex; flex-direction: column;
    contain: layout style;
    min-height: 118px;
    overflow: hidden;
    transition: border-color .2s ease, box-shadow .25s ease, transform .25s cubic-bezier(.34,1.56,.64,1), background-color .3s ease;
    animation: tileIn .55s cubic-bezier(.22,1,.36,1) backwards;
    animation-delay: calc(var(--i, 0) * 60ms);
  }
  .tile:hover {
    border-color: rgba(34,211,238,.45);
    transform: translateY(-3px);
    box-shadow: 0 14px 34px rgba(0,0,0,.35), 0 0 0 1px rgba(34,211,238,.18);
  }
  .tile.flash { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent), 0 0 24px rgba(34,211,238,.35), var(--shadow); }
  .tile.pop { animation: tilePop .35s ease; }
  .tile.feed-pulse { animation: feedPulse .8s ease-out; }
  .tile.expanded { grid-column: 1 / -1 !important; }
  .tile.expanded .tile-body { max-height: 72vh; }
  .tile-head {
    display: flex; align-items: center; gap: 8px;
    padding: 12px 14px 0;
  }
  .tile-head h2 {
    margin: 0; font-size: 13px; font-weight: 700;
    letter-spacing: .12em; text-transform: uppercase; color: var(--ink-3);
  }
  .tile-head .tag {
    margin-left: auto; font-family: var(--mono); font-size: 12px; color: var(--ink-3);
    display: flex; align-items: center; gap: 6px;
  }
  .tile-head .xbtn {
    background: transparent; border: 1px solid var(--line); border-radius: 12px;
    width: 24px; height: 24px; cursor: pointer; color: var(--ink-3);
    display: inline-flex; align-items: center; justify-content: center; font-size: 15px; line-height: 1;
  }
  .tile-head .xbtn:hover { color: var(--accent); border-color: var(--accent); }
  .tile-body { padding: 10px 14px 14px; display: flex; flex-direction: column; gap: 10px; min-height: 0; flex: 1; transition: max-height .4s ease; }
  .tile-body.scroll { overflow-y: auto; max-height: 340px; }
  .tile-body.scroll::-webkit-scrollbar { width: 8px; }
  .tile-body.scroll::-webkit-scrollbar-thumb { background: var(--line-2); border-radius: 99px; }

  /* size tiers — size encodes importance */
  .t-hero { grid-column: span 6; grid-row: span 2; min-height: 268px; }
  .t-gauges { grid-column: span 3; grid-row: span 2; min-height: 268px; }
  .t-bridge { grid-column: span 3; grid-row: span 2; min-height: 268px; }
  .t-act { grid-column: span 2; min-height: 118px; }
  .t-feed { grid-column: span 7; grid-row: span 2; min-height: 340px; }
  .t-term { grid-column: span 5; grid-row: span 2; min-height: 340px; }
  .t-wide { grid-column: span 12; min-height: 220px; }
  .t-ui { grid-column: span 7; min-height: 300px; }
  .t-sys { grid-column: span 5; min-height: 300px; }
  .t-agents { grid-column: span 4; min-height: 264px; }
  .t-mail { grid-column: span 5; min-height: 264px; }
  .t-locks { grid-column: span 3; min-height: 264px; }

  /* ============ hero tile ============ */
  .hero-nums { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
  .hero-num .v { font-family: var(--mono); font-size: 39px; font-weight: 700; line-height: 1; letter-spacing: -.02em; }
  .hero-num .v small { font-size: 17px; color: var(--ink-3); font-weight: 600; }
  .hero-num .v.hot { color: var(--bad); }
  .hero-num .l { font-size: 12px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ink-3); margin-top: 5px; }
  .hero-num .s { font-family: var(--mono); font-size: 13px; color: var(--ink-2); margin-top: 2px; }
  .hero-chart { flex: 1; min-height: 110px; }
  .hero-chart canvas { width: 100%; height: 100%; display: block; }
  .legend { display: flex; gap: 16px; font-family: var(--mono); font-size: 13px; color: var(--ink-2); }
  .legend i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; vertical-align: middle; margin-right: 5px; }

  /* ============ gauge cluster ============ */
  .gauges { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; flex: 1; }
  .gauge {
    background: var(--tile-2); border: 1px solid var(--line); border-radius: 14px;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
    padding: 8px 4px; min-height: 0;
  }
  .gauge svg { width: 62px; height: 62px; }
  .gauge .gv { font-family: var(--mono); font-size: 15px; font-weight: 700; margin-top: -44px; }
  .gauge .gl { font-size: 12px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--ink-3); margin-top: 26px; }
  .gauge .gs { font-family: var(--mono); font-size: 12px; color: var(--ink-2); }
  .gauge .ring { stroke: var(--accent); }
  .gauge .ring.warn { stroke: var(--warn); }
  .gauge .ring.bad { stroke: var(--bad); }

  /* ============ status badges (text label, never color alone) ============ */
  .badge {
    display: inline-flex; align-items: center; gap: 5px;
    font-family: var(--mono); font-size: 12px; font-weight: 700; letter-spacing: .06em;
    border-radius: 999px; padding: 2px 8px; border: 1px solid transparent;
  }
  .badge.nom { color: var(--ok); background: var(--ok-dim); border-color: rgba(52,211,153,.25); }
  .badge.caut { color: var(--warn); background: var(--warn-dim); border-color: rgba(245,158,11,.25); }
  .badge.crit { color: var(--bad); background: var(--bad-dim); border-color: rgba(248,113,113,.25); }
  .badge.info { color: var(--accent); background: var(--accent-dim); border-color: rgba(34,211,238,.25); }

  /* ============ key/value rows ============ */
  .kv { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; font-size: 14px; }
  .kv b { color: var(--ink-3); font-weight: 600; white-space: nowrap; }
  .kv span { font-family: var(--mono); font-size: 14px; text-align: right; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .kv span.wrap { white-space: normal; word-break: break-all; text-align: left; }
  .bar { height: 6px; border-radius: 99px; background: var(--line); overflow: hidden; }
  .bar i { display: block; height: 100%; background: var(--accent); border-radius: 99px; transition: width .4s ease; }
  .bar i.hot { background: var(--bad); }
  .hint { font-size: 13px; color: var(--ink-3); }

  /* ============ buttons ============ */
  .btn {
    background: var(--tile-2); color: var(--ink); border: 1px solid var(--line-2);
    border-radius: 14px; padding: 7px 13px; cursor: pointer; font-size: 14px; font-weight: 600;
    display: inline-flex; align-items: center; gap: 7px;
    transition: border-color .2s ease, color .2s ease, background-color .3s ease, filter .2s ease, transform .15s cubic-bezier(.34,1.56,.64,1), box-shadow .2s ease;
  }
  .btn:active, .stripbtn:active, .chip:active, .snav:active, .xbtn:active {
    transform: scale(.97);
    box-shadow: 0 0 0 3px var(--accent-dim);
  }
  .btn.loading, .stripbtn.loading { opacity: .75; cursor: wait; }
  .btn:hover { border-color: var(--accent); color: var(--accent); }
  .btn:disabled { opacity: .5; cursor: default; }
  .btn.primary { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); border-radius: 999px; }
  .btn.primary:hover { filter: brightness(1.1); color: var(--accent-ink); }
  .btn.danger { border-color: var(--bad); color: var(--bad); }
  .btn.danger:hover { background: var(--bad-dim); }
  .btn.sm { padding: 4px 10px; font-size: 13px; border-radius: 12px; }
  .btnrow { display: flex; flex-wrap: wrap; gap: 8px; }
  .statusline { font-size: 14px; color: var(--ink-2); min-height: 16px; }
  .statusline.ok { color: var(--ok); }
  .statusline.err { color: var(--bad); }

  /* ============ action accent tiles ============ */
  .act-tile { cursor: pointer; align-items: flex-start; justify-content: space-between; }
  .act-tile .a-ico { font-size: 23px; line-height: 1; }
  .act-tile .a-name { font-size: 15px; font-weight: 700; }
  .act-tile .a-sub { font-size: 13px; color: var(--ink-3); font-family: var(--mono); }
  .act-tile .a-key { align-self: flex-end; }
  .act-tile:hover { border-color: var(--accent); }
  .act-tile.danger:hover { border-color: var(--bad); }
  .act-tile.danger:hover .a-name { color: var(--bad); }

  /* ============ activity feed (log stream) ============ */
  .feed-tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .feed-tools input[type="search"] {
    flex: 1; min-width: 140px; background: var(--tile-2); border: 1px solid var(--line-2);
    border-radius: 12px; padding: 7px 10px; color: var(--ink); font: inherit; font-size: 14px;
  }
  .feed-tools input[type="search"]:focus { outline: none; border-color: var(--accent); }
  .chip {
    background: var(--tile-2); border: 1px solid var(--line-2); border-radius: 999px;
    padding: 5px 11px; cursor: pointer; font-size: 13px; font-weight: 600; color: var(--ink-2);
  }
  .chip.active { background: var(--accent-dim); border-color: var(--accent); color: var(--accent); }
  .feed { display: flex; flex-direction: column; gap: 8px; }
  .ev {
    border: 1px solid var(--line); border-radius: 14px; background: var(--tile-2);
    padding: 9px 11px; font-size: 14px;
  }
  .ev-head { display: flex; align-items: center; gap: 8px; font-family: var(--mono); font-size: 13px; color: var(--ink-3); flex-wrap: wrap; }
  .ev-head .m { font-weight: 700; padding: 1px 7px; border-radius: 5px; background: var(--accent-dim); color: var(--accent); }
  .ev-head .m.exec { background: var(--warn-dim); color: var(--warn); }
  .ev-head .m.write { background: var(--ok-dim); color: var(--ok); }
  .ev-head .ok { color: var(--ok); }
  .ev-head .bad { color: var(--bad); }
  .ev .path { font-family: var(--mono); font-size: 14px; margin-top: 4px; word-break: break-all; }
  pre.diff, pre.out {
    margin: 6px 0 0; padding: 8px 10px; border-radius: 14px; background: var(--canvas);
    font-family: var(--mono); font-size: 13px; line-height: 1.55; white-space: pre-wrap; word-break: break-word;
    max-height: 220px; overflow-y: auto;
  }
  pre.diff .add { color: var(--ok); }
  pre.diff .del { color: var(--bad); }
  pre.diff .hunk { color: var(--accent); }
  pre.diff .ctx { color: var(--ink-3); }
  .dstat { font-family: var(--mono); font-size: 13px; color: var(--ink-2); margin-top: 4px; }
  .more, .copybtn {
    background: transparent; border: 1px solid var(--line-2); border-radius: 12px;
    color: var(--ink-2); cursor: pointer; font-size: 13px; padding: 3px 8px; margin-top: 6px;
  }
  .copybtn.copied { color: var(--accent); border-color: var(--accent); }
  .more:hover, .copybtn:hover { color: var(--accent); border-color: var(--accent); }
  .copybtn { margin-left: 8px; }
  .empty { color: var(--ink-3); text-align: center; padding: 26px 12px; font-size: 14px; }

  /* ============ coordination tiles: agents / mailbox / locks ============ */
  .coord-list { display: flex; flex-direction: column; gap: 8px; }
  .achip {
    display: inline-flex; align-items: center; gap: 6px;
    font-size: 13px; font-weight: 700; line-height: 1.2;
    border-radius: 999px; padding: 2px 9px 2px 7px;
    border: 1px solid var(--line-2); background: var(--tile-2); color: var(--ink);
    white-space: nowrap;
  }
  .achip i { width: 9px; height: 9px; border-radius: 3px; flex-shrink: 0; }
  .agent-row {
    display: flex; align-items: center; gap: 9px; flex-wrap: wrap;
    border: 1px solid var(--line); border-radius: 14px; background: var(--tile-2);
    padding: 9px 11px; font-size: 14px;
  }
  .agent-row .meta { font-family: var(--mono); font-size: 13px; color: var(--ink-2); }
  .agent-row .meta b { color: var(--ink); font-weight: 600; }
  .unread-badge {
    font-family: var(--mono); font-size: 12px; font-weight: 700;
    color: var(--accent-ink); background: var(--accent);
    border-radius: 999px; padding: 1px 8px; white-space: nowrap;
  }
  .mail-item {
    border: 1px solid var(--line); border-radius: 14px; background: var(--tile-2);
    padding: 9px 11px; font-size: 14px;
  }
  .mail-head { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
  .mail-head .arrow { color: var(--ink-3); font-family: var(--mono); font-size: 13px; }
  .mail-head .when { margin-left: auto; font-family: var(--mono); font-size: 12px; color: var(--ink-3); white-space: nowrap; }
  .mail-head .replytag {
    font-family: var(--mono); font-size: 12px; color: var(--ink-3);
    border: 1px solid var(--line-2); border-radius: 999px; padding: 0 7px;
  }
  .mail-text { margin-top: 6px; color: var(--ink); word-break: break-word; white-space: pre-wrap; }
  .lock-row {
    border: 1px solid var(--line); border-radius: 14px; background: var(--tile-2);
    padding: 9px 11px; font-size: 14px;
  }
  .lock-row .lpath { font-family: var(--mono); font-size: 13px; word-break: break-all; }
  .lock-row .lmeta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 6px; }
  .lock-row .lexp { font-family: var(--mono); font-size: 12px; color: var(--ink-3); }

  /* ============ terminal console tile ============ */
  .term-out {
    flex: 1; min-height: 180px; max-height: 300px; overflow-y: auto;
    background: var(--canvas); border: 1px solid var(--line); border-radius: 14px;
    padding: 10px 12px; font-family: var(--mono); font-size: 14px; line-height: 1.6;
    white-space: pre-wrap; word-break: break-word;
  }
  .term-out::-webkit-scrollbar { width: 8px; }
  .term-out::-webkit-scrollbar-thumb { background: var(--line-2); border-radius: 99px; }
  .term-out .ccmd { color: var(--accent); }
  .term-out .cout { color: var(--ink); }
  .term-out .cerr { color: var(--bad); }
  .term-out .cdim { color: var(--ink-3); }
  .term-out .cexit-ok { color: var(--ok); }
  .term-out .cexit-bad { color: var(--bad); }
  .term-in { display: flex; align-items: center; gap: 8px; background: var(--canvas); border: 1px solid var(--line-2); border-radius: 12px; padding: 0 4px 0 12px; }
  .term-in .prompt { color: var(--accent); font-family: var(--mono); font-weight: 700; }
  .term-in input {
    flex: 1; background: transparent; border: none; outline: none; color: var(--ink);
    font-family: var(--mono); font-size: 14px; padding: 9px 0; min-width: 0;
  }
  .cursor { display: inline-block; width: 8px; height: 14px; background: var(--accent); vertical-align: -2px; animation: blink 1s steps(1) infinite; }
  @keyframes blink { 50% { opacity: 0; } }

  /* ============ tables (processes, files) ============ */
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--line); }
  th { font-size: 12px; letter-spacing: .1em; text-transform: uppercase; color: var(--ink-3); font-weight: 700; }
  th.sortable { cursor: pointer; user-select: none; }
  th.sortable:hover { color: var(--accent); }
  td.num { text-align: right; font-family: var(--mono); }
  td.mono, td .mono { font-family: var(--mono); font-size: 14px; }
  tbody tr:hover { background: var(--tile-2); }
  .toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .toolbar input[type="search"], .toolbar input[type="text"] {
    background: var(--tile-2); border: 1px solid var(--line-2); border-radius: 12px;
    padding: 7px 10px; color: var(--ink); font: inherit; font-size: 14px; min-width: 160px;
  }
  .toolbar input:focus { outline: none; border-color: var(--accent); }
  .toolbar .count { margin-left: auto; font-family: var(--mono); font-size: 13px; color: var(--ink-3); }
  .crumbs { display: flex; flex-wrap: wrap; gap: 2px; align-items: center; font-family: var(--mono); font-size: 14px; }
  .crumbs button { background: transparent; border: none; cursor: pointer; color: var(--accent); padding: 3px 5px; border-radius: 10px; font-family: var(--mono); font-size: 14px; }
  .crumbs button:hover { background: var(--accent-dim); }
  .crumbs .sep { color: var(--ink-3); }
  .filerow {
    display: flex; align-items: center; gap: 10px; padding: 7px 10px;
    border-bottom: 1px solid var(--line); cursor: pointer; font-size: 14px;
  }
  .filerow:hover { background: var(--tile-2); }
  .filerow .ic { color: var(--ink-3); flex-shrink: 0; }
  .filerow .ic svg { width: 16px; height: 16px; display: block; }
  .filerow .nm { font-family: var(--mono); font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; min-width: 0; }
  .filerow .sz { font-family: var(--mono); font-size: 13px; color: var(--ink-3); }
  .filerow .dl { font-size: 13px; white-space: nowrap; }
  .rowbtn { background: transparent; border: none; cursor: pointer; color: var(--ink-3); font-size: 16px; padding: 2px 5px; border-radius: 10px; }
  .rowbtn:hover { color: var(--accent); }
  .rowbtn.del:hover { color: var(--bad); }
  .preview {
    border: 1px solid var(--line); border-radius: 14px; background: var(--canvas);
    padding: 10px 12px; font-family: var(--mono); font-size: 13px; line-height: 1.55;
    white-space: pre-wrap; word-break: break-word; max-height: 220px; overflow-y: auto;
  }
  .preview-head { display: flex; align-items: center; gap: 8px; font-family: var(--mono); font-size: 13px; color: var(--ink-2); margin-bottom: 6px; }
  .preview-head b { color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }

  /* ============ UI automation ============ */
  .ui-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .ui-grid label { display: block; font-size: 12px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: var(--ink-3); margin-bottom: 4px; }
  .ui-grid select, .ui-grid input[type="text"] {
    width: 100%; background: var(--tile-2); border: 1px solid var(--line-2); border-radius: 12px;
    padding: 7px 9px; color: var(--ink); font: inherit; font-size: 14px; font-family: var(--mono);
  }
  input.field-invalid, select.field-invalid { border-color: var(--bad) !important; }
  input.field-valid, select.field-valid { border-color: var(--ok) !important; }
  .field-hint { font-size: 13px; min-height: 15px; margin-top: 4px; }
  .field-hint.err { color: var(--bad); }
  .field-hint.ok { color: var(--ok); }
  .ui-grid select:focus, .ui-grid input:focus { outline: none; border-color: var(--accent); }
  .checkrow { display: flex; gap: 16px; font-size: 14px; color: var(--ink-2); }
  .checkrow label { display: flex; align-items: center; gap: 6px; cursor: pointer; }
  pre.result {
    margin: 0; padding: 10px 12px; border: 1px solid var(--line); border-radius: 14px; background: var(--canvas);
    font-family: var(--mono); font-size: 13px; line-height: 1.55; white-space: pre-wrap; word-break: break-word;
    max-height: 220px; overflow-y: auto;
  }
  .chipref {
    background: var(--tile-2); border: 1px solid var(--line-2); border-radius: 999px; cursor: pointer;
    font-family: var(--mono); font-size: 13px; color: var(--accent); padding: 3px 8px; margin: 0 4px 4px 0;
  }
  .chipref:hover { border-color: var(--accent); }
  .warn {
    border: 1px solid rgba(245,158,11,.35); background: var(--warn-dim);
    border-radius: 14px; padding: 10px 12px; font-size: 14px; line-height: 1.55;
  }

  /* ============ UI automation: simple controls ============ */
  .ui-intro { font-size: 15px; color: var(--ink-2); margin: 2px 0 12px; line-height: 1.5; }
  .ui-simple { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }
  .ui-card { background: var(--tile-2); border: 1px solid var(--line); border-radius: 16px; padding: 12px 14px; display: flex; flex-direction: column; gap: 10px; }
  .ui-card-head { display: flex; gap: 10px; align-items: flex-start; }
  .ui-card-ico { flex-shrink: 0; width: 34px; height: 34px; border-radius: 12px; background: var(--accent-dim); color: var(--accent); display: flex; align-items: center; justify-content: center; font-size: 17px; }
  .ui-card-head > div b { display: block; font-size: 15px; }
  .ui-card-head > div span { display: block; font-size: 13px; color: var(--ink-3); line-height: 1.45; margin-top: 2px; }
  .ui-card input[type="text"], .ui-card select { width: 100%; background: var(--canvas); border: 1px solid var(--line-2); border-radius: 12px; padding: 8px 10px; color: var(--ink); font: inherit; font-size: 15px; }
  .ui-card input:focus, .ui-card select:focus { outline: none; border-color: var(--accent); }
  .ui-inline { display: flex; gap: 8px; }
  .ui-inline input, .ui-inline select { flex: 1; min-width: 0; }
  .ui-plain { display: flex; flex-direction: column; gap: 6px; }
  .ui-plain .empty { padding: 8px 12px; }
  .ui-win { border: 1px solid var(--line); border-radius: 12px; padding: 8px 10px; background: var(--canvas); }
  .ui-win > b { font-size: 14px; display: block; margin-bottom: 6px; }
  .ui-items { display: flex; flex-wrap: wrap; gap: 6px; }
  .ui-item { background: var(--tile-2); border: 1px solid var(--line-2); border-radius: 999px; color: var(--accent); font-size: 13px; padding: 4px 10px; cursor: pointer; }
  .ui-item:hover { border-color: var(--accent); }
  .ui-winrow { display: flex; align-items: center; gap: 8px; border: 1px solid var(--line); border-radius: 12px; padding: 7px 10px; background: var(--canvas); }
  .ui-winrow span { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; }
  .ui-say { border-left: 3px solid var(--accent); background: var(--tile-2); border-radius: 12px; padding: 10px 12px; font-size: 15px; margin-bottom: 12px; }
  .ui-details, .ui-adv { border: 1px solid var(--line); border-radius: 16px; padding: 10px 12px; margin-bottom: 12px; background: var(--tile-2); }
  .ui-details summary, .ui-adv summary { cursor: pointer; font-weight: 700; font-size: 14px; padding: 2px 0; }
  .ui-details summary:hover, .ui-adv summary:hover { color: var(--accent); }
  .ui-details pre { margin-top: 10px; }
  .ui-adv .ui-grid, .ui-adv .checkrow, .ui-adv .btnrow { margin-top: 12px; }
  @media (max-width: 768px) {
    .ui-simple { grid-template-columns: 1fr; }
  }

  /* ============ command palette ============ */
  .palette-back {
    position: fixed; inset: 0; z-index: 100; background: rgba(0,0,0,.55);
    display: flex; align-items: flex-start; justify-content: center; padding-top: 14vh;
    opacity: 0; visibility: hidden; transition: opacity .18s ease, visibility .18s ease;
  }
  .palette-back.open { opacity: 1; visibility: visible; }
  .palette-back.open .palette { animation: palIn .22s cubic-bezier(.22,1,.36,1) both; }
  .palette {
    width: min(560px, calc(100vw - 32px)); background: var(--tile);
    border: 1px solid var(--line-2); border-radius: 20px; box-shadow: var(--shadow); overflow: hidden;
  }
  .palette input {
    width: 100%; background: transparent; border: none; outline: none; color: var(--ink);
    font: inherit; font-size: 17px; padding: 14px 16px; border-bottom: 1px solid var(--line);
  }
  .palette .plist { max-height: 320px; overflow-y: auto; padding: 6px; }
  .palette .pgroup { font-size: 12px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ink-3); padding: 8px 10px 3px; }
  .palette .prow {
    display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-radius: 12px;
    cursor: pointer; font-size: 15px;
  }
  .palette .prow.sel { background: var(--accent-dim); }
  .palette .prow .hint { margin-left: auto; font-family: var(--mono); font-size: 13px; color: var(--ink-3); }
  .palette .pfoot { border-top: 1px solid var(--line); padding: 8px 14px; font-size: 13px; color: var(--ink-3); display: flex; gap: 14px; }


  /* ============ sidebar (fixed left, collapsible to an icon rail) ============ */
  :root { --side-w: 232px; --side-w-rail: 64px; }
  .side {
    position: fixed; top: 0; left: 0; bottom: 0; width: var(--side-w); z-index: 60;
    background: var(--tile); border-right: 1px solid var(--line);
    border-top-right-radius: 20px; border-bottom-right-radius: 20px;
    display: flex; flex-direction: column; gap: 6px; padding: 16px 12px;
    transition: transform .32s cubic-bezier(.4,0,.2,1), background-color .3s ease, border-color .3s ease;
    overflow: hidden;
  }
  .side-brand { display: flex; align-items: center; gap: 10px; padding: 2px 6px 12px; border-bottom: 1px solid var(--line); min-height: 52px; flex-shrink: 0; }
  .side-brand img { width: 34px; height: 34px; border-radius: 12px; flex-shrink: 0; }
  .side-brand-text { display: flex; flex-direction: column; min-width: 0; transition: opacity .18s ease; }
  .side-brand-text b { font-size: 16px; letter-spacing: -.01em; white-space: nowrap; }
  .side-brand-text .ver { font-family: var(--mono); font-size: 12px; color: var(--ink-3); }
  .side-label { font-size: 12px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ink-3); padding: 12px 8px 4px; white-space: nowrap; flex-shrink: 0; }
  .side-nav { display: flex; flex-direction: column; gap: 2px; flex: 1; min-height: 0; overflow-y: auto; }
  .side-nav::-webkit-scrollbar { width: 6px; }
  .side-nav::-webkit-scrollbar-thumb { background: var(--line-2); border-radius: 99px; }
  .snav {
    display: flex; align-items: center; gap: 11px; width: 100%;
    background: transparent; border: 1px solid transparent; border-radius: 12px;
    padding: 8px 10px; cursor: pointer; text-align: left; font: inherit; font-size: 15px; font-weight: 600; color: var(--ink-2);
    transition: background .2s ease, color .2s ease, transform .2s ease, border-color .2s ease;
    white-space: nowrap; position: relative;
  }
  .snav .ico { font-size: 18px; width: 22px; text-align: center; flex-shrink: 0; }
  .ico { display: inline-flex; align-items: center; justify-content: center; }
  .ico svg { width: 20px; height: 20px; display: block; flex-shrink: 0; }
  .stripbtn > svg { width: 20px; height: 20px; display: block; flex-shrink: 0; }
  /* theme toggle icon shows the mode it switches to: sun = go light, moon = go dark */
  #sideThemeIco .ic-moon { display: none; }
  html[data-theme="light"] #sideThemeIco .ic-moon { display: block; }
  html[data-theme="light"] #sideThemeIco .ic-sun { display: none; }
  .snav .lbl { transition: opacity .18s ease; overflow: hidden; }
  .snav:hover { background: var(--hover); color: var(--ink); transform: translateX(3px); border-color: var(--line); }
  .snav.active { background: var(--accent-dim); color: var(--accent); }
  .side-status { border-top: 1px solid var(--line); padding-top: 4px; flex-shrink: 0; }
  .side-status-line { display: flex; align-items: center; gap: 8px; padding: 5px 8px; font-size: 14px; color: var(--ink-2); white-space: nowrap; }
  .side-status-line b { color: var(--ink); font-weight: 600; }
  .side-actions { display: flex; flex-direction: column; gap: 8px; padding: 10px 2px 0; flex-shrink: 0; }
  .side-actions .btn .ico, .side-foot .stripbtn .ico { font-size: 18px; line-height: 1; }
  .side-actions .btn { justify-content: center; }
  .side-foot { border-top: 1px solid var(--line); padding-top: 10px; flex-shrink: 0; }
  .side-foot .stripbtn { width: 100%; justify-content: center; }
  /* collapsed rail */
  body.side-collapsed .side { width: var(--side-w-rail); }
  body.side-collapsed .main { margin-left: var(--side-w-rail); }
  /* rail: labels fully out of layout; every icon a fixed 40x40 centered square */
  body.side-collapsed .side-brand-text,
  body.side-collapsed .snav .lbl,
  body.side-collapsed .side-actions .btn .lbl,
  body.side-collapsed .side-foot .stripbtn span { display: none; }
  body.side-collapsed .side-label,
  body.side-collapsed .side-status { display: none; }
  body.side-collapsed .side-brand { justify-content: center; padding: 0 0 12px; }
  body.side-collapsed .side-brand img { width: 40px; height: 40px; border-radius: 14px; }
  body.side-collapsed .side-nav { gap: 6px; align-items: center; }
  body.side-collapsed .snav { width: 40px; height: 40px; padding: 0; margin: 0; justify-content: center; align-items: center; flex-shrink: 0; }
  body.side-collapsed .snav .ico { width: 40px; height: 40px; display: inline-flex; align-items: center; justify-content: center; font-size: 23px; line-height: 1; }
  body.side-collapsed .snav:hover { transform: none; }
  body.side-collapsed .side-actions { align-items: center; gap: 8px; }
  body.side-collapsed .side-actions .btn { width: 40px; height: 40px; padding: 0; margin: 0; justify-content: center; align-items: center; flex-shrink: 0; }
  body.side-collapsed .side-actions .btn .ico { display: inline-flex; align-items: center; justify-content: center; font-size: 23px; line-height: 1; }
  body.side-collapsed .side-foot { display: flex; justify-content: center; }
  body.side-collapsed .side-foot .stripbtn { width: 40px; height: 40px; padding: 0; margin: 0; justify-content: center; align-items: center; flex-shrink: 0; }
  body.side-collapsed .side-foot .stripbtn .ico { display: inline-flex; align-items: center; justify-content: center; font-size: 23px; line-height: 1; }
  body.side-collapsed .snav .ico svg, body.side-collapsed .side-actions .btn .ico svg, body.side-collapsed .side-foot .stripbtn .ico svg { width: 24px; height: 24px; }
  /* rail tooltips */
  body.side-collapsed .snav:hover::after {
    content: attr(data-tip); position: absolute; left: calc(100% + 12px); top: 50%;
    background: var(--tile); border: 1px solid var(--line-2); border-radius: 10px; padding: 6px 10px;
    font-size: 14px; font-weight: 600; color: var(--ink); white-space: nowrap; box-shadow: var(--shadow); z-index: 70;
    pointer-events: none; animation: tipIn .15s ease both;
  }
  @keyframes tipIn { from { opacity: 0; transform: translateY(-50%) translateX(-4px); } to { opacity: 1; transform: translateY(-50%) translateX(0); } }
  /* main content offset */
  .main { margin-left: var(--side-w); min-width: 0; } /* margin snaps instantly — no layout animation */
  .side-backdrop { display: none; position: fixed; inset: 0; z-index: 55; background: rgba(0,0,0,.5); }

  /* sidebar collapse settle nudge — transform only, compositor cheap */
  .side-settle { animation: sideSettle .28s cubic-bezier(.34,1.56,.64,1); }
  @keyframes sideSettle { from { transform: translateX(-10px); } to { transform: translateX(0); } }

  /* ============ pages (one section per page) ============ */
  .pages { min-width: 0; }
  .page { display: none; content-visibility: auto; }
  .page.active { display: block; animation: pageIn .2s ease both; }
  @keyframes pageIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
  /* single-tile pages: the tile fills the page width, taller scroll areas */
  .wall-single .tile { grid-column: 1 / -1 !important; grid-row: auto !important; }
  .wall-single .tile-body.scroll { max-height: calc(100vh - 230px); }
  .wall-single .term-out { max-height: calc(100vh - 330px); min-height: 320px; }
  /* overview: machine tile spans the full row */
  #page-overview .t-sys { grid-column: 1 / -1; }
  /* bridge page tiles */
  .t-bid { grid-column: span 7; min-height: 300px; }
  .t-bctrl { grid-column: span 5; min-height: 300px; }

  /* ============ hero signature: slow rotating gradient border ============ */
  @property --gb-angle { syntax: "<angle>"; initial-value: 0deg; inherits: false; }
  .t-hero { position: relative; border-color: transparent; }
  .t-hero::before {
    content: ""; position: absolute; inset: 0; border-radius: inherit; padding: 1.5px;
    background: conic-gradient(from var(--gb-angle, 0deg), rgba(34,211,238,.55), rgba(34,211,238,.08) 25%, rgba(34,211,238,.55) 50%, rgba(34,211,238,.08) 75%, rgba(34,211,238,.55));
    -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
    -webkit-mask-composite: xor; mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0); mask-composite: exclude;
    animation: gbSpin 16s linear infinite;
    pointer-events: none; opacity: .8;
  }
  .t-hero:hover { border-color: transparent; }
  @keyframes gbSpin { to { --gb-angle: 360deg; } }

  /* ============ entrance, expand, feed pulse ============ */
  @keyframes tileIn { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes tilePop { from { transform: scale(.985); opacity: .85; } to { transform: scale(1); opacity: 1; } }
  @keyframes feedPulse {
    0% { box-shadow: 0 0 0 0 rgba(34,211,238,.28); }
    100% { box-shadow: 0 0 0 14px rgba(34,211,238,0); }
  }
  @keyframes palIn { from { opacity: 0; transform: translateY(-12px) scale(.97); } to { opacity: 1; transform: translateY(0) scale(1); } }
  @keyframes shake { 0%,100% { transform: translateX(0); } 20% { transform: translateX(-4px); } 40% { transform: translateX(4px); } 60% { transform: translateX(-3px); } 80% { transform: translateX(3px); } }
  .shake { animation: shake .3s ease; }

  /* ============ spinner (button loading states) ============ */
  .spinner { display: inline-block; width: 12px; height: 12px; border: 2px solid var(--line-2); border-top-color: var(--accent); border-radius: 50%; animation: spin .7s linear infinite; vertical-align: -2px; flex-shrink: 0; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .act-tile.busy { pointer-events: none; opacity: .75; }

  /* ============ toasts (bottom-right, pill) ============ */
  .toasts {
    position: fixed; right: 18px; bottom: 18px; z-index: 200;
    display: flex; flex-direction: column; gap: 10px;
    max-width: min(360px, calc(100vw - 36px));
  }
  .toast {
    display: flex; align-items: center; gap: 10px;
    background: var(--tile); border: 1px solid var(--line-2); border-radius: 999px;
    padding: 10px 14px; box-shadow: var(--shadow); font-size: 15px; color: var(--ink);
    animation: toastIn .3s cubic-bezier(.22,1,.36,1) both;
  }
  .toast.out { animation: toastOut .25s ease both; }
  @keyframes toastIn { from { opacity: 0; transform: translateY(12px) scale(.96); } to { opacity: 1; transform: translateY(0) scale(1); } }
  @keyframes toastOut { to { opacity: 0; transform: translateY(8px) scale(.96); } }
  .toast .t-ico { flex-shrink: 0; width: 20px; height: 20px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; font-size: 13px; font-weight: 700; background: var(--accent-dim); color: var(--accent); }
  .toast.error .t-ico { background: var(--bad-dim); color: var(--bad); }
  .toast .t-msg { flex: 1; min-width: 0; }
  .toast .t-close { background: transparent; border: none; color: var(--ink-3); cursor: pointer; font-size: 15px; padding: 0 2px; line-height: 1; border-radius: 50%; }
  .toast .t-close:hover { color: var(--ink); }

  /* ============ focus rings + theme transition + reduced motion ============ */
  :focus-visible { outline: 2px solid var(--accent) !important; outline-offset: 2px; }
  html.theme-anim, html.theme-anim *, html.theme-anim *::before, html.theme-anim *::after {
    transition: background-color .3s ease, border-color .3s ease, color .3s ease, transform .25s cubic-bezier(.34,1.56,.64,1), box-shadow .25s ease !important;
  }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: .01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: .01ms !important;
      scroll-behavior: auto !important;
    }
    .t-hero::before { animation: none !important; }
  }

  /* ============ responsive collapse ============ */
  @media (max-width: 1100px) {
    .wall { grid-template-columns: repeat(6, 1fr); }
    .t-hero { grid-column: span 6; }
    .t-gauges { grid-column: span 3; }
    .t-bridge { grid-column: span 3; }
    .t-act { grid-column: span 2; }
    .t-feed { grid-column: span 6; }
    .t-term { grid-column: span 6; }
    .t-wide { grid-column: span 6; }
    .t-ui { grid-column: span 6; }
    .t-sys { grid-column: span 6; }
    .t-bid { grid-column: span 3; }
    .t-bctrl { grid-column: span 3; }
    .t-agents { grid-column: span 3; }
    .t-mail { grid-column: span 6; }
    .t-locks { grid-column: span 3; }
  }
  @media (max-width: 768px) {
    .wall { grid-template-columns: 1fr; padding: 12px 12px 48px; }
    .t-hero, .t-gauges, .t-bridge, .t-act, .t-feed, .t-term, .t-wide, .t-ui, .t-sys, .t-bid, .t-bctrl, .t-agents, .t-mail, .t-locks { grid-column: span 1; grid-row: auto; min-height: 0; }
    .strip { padding: 0 10px; gap: 8px; }
    .stripbtn kbd { display: none; }
    .hero-nums { grid-template-columns: repeat(2, 1fr); }
    .ui-grid { grid-template-columns: 1fr; }
    .side, body.side-collapsed .side { width: var(--side-w); transform: translateX(-105%); }
    body.side-open .side { transform: translateX(0); }
    body.side-open .side-backdrop { display: block; }
    .main, body.side-collapsed .main { margin-left: 0; }
    .toasts { right: 12px; bottom: 12px; }
  }

  /* ================================================================
     v2.10 design overhaul (19 Dec 2026) — liquid glass, aurora
     backdrop, Inter typography, gradient accent system. Pure CSS
     layer over the existing DOM/JS contract; no ids changed.
     ================================================================ */
  :root {
    --canvas: #070a12;
    --tile: rgba(21, 27, 40, .55);
    --tile-2: rgba(255, 255, 255, .045);
    --ink: #eef2f8;
    --ink-2: #a7b4c8;
    --ink-3: #67778f;
    --line: rgba(255, 255, 255, .08);
    --line-2: rgba(255, 255, 255, .14);
    --accent: #22d3ee;
    --accent-2: #818cf8;
    --accent-3: #e879f9;
    --grad: linear-gradient(120deg, #22d3ee, #818cf8 55%, #e879f9);
    --accent-dim: rgba(56, 189, 248, .12);
    --sans: "Inter", "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, sans-serif;
    --mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Consolas, monospace;
    --radius: 22px;
    --hover: rgba(255, 255, 255, .06);
    --shadow: 0 24px 60px rgba(0, 0, 0, .45);
    --glass-edge: inset 0 1px 0 rgba(255, 255, 255, .09), inset 0 -1px 0 rgba(255, 255, 255, .03);
  }
  [data-theme="light"] {
    --canvas: #e8edf5;
    --tile: rgba(255, 255, 255, .62);
    --tile-2: rgba(255, 255, 255, .55);
    --ink: #0d1526;
    --ink-2: #45536b;
    --ink-3: #8494ad;
    --line: rgba(13, 21, 38, .09);
    --line-2: rgba(13, 21, 38, .16);
    --accent: #0284c7;
    --accent-dim: rgba(2, 132, 199, .10);
    --hover: rgba(13, 21, 38, .05);
    --shadow: 0 24px 60px rgba(30, 41, 82, .16);
    --glass-edge: inset 0 1px 0 rgba(255, 255, 255, .8), inset 0 -1px 0 rgba(13, 21, 38, .04);
  }
  body {
    font: 15px/1.6 var(--sans);
    letter-spacing: -.011em;
    background:
      radial-gradient(1100px 620px at 88% -12%, rgba(56, 189, 248, .20), transparent 62%),
      radial-gradient(900px 560px at -12% 8%, rgba(129, 140, 248, .18), transparent 60%),
      radial-gradient(760px 520px at 55% 112%, rgba(232, 121, 249, .12), transparent 62%),
      var(--canvas);
    background-attachment: fixed;
  }
  [data-theme="light"] body {
    background:
      radial-gradient(1100px 620px at 88% -12%, rgba(56, 189, 248, .28), transparent 62%),
      radial-gradient(900px 560px at -12% 8%, rgba(129, 140, 248, .24), transparent 60%),
      radial-gradient(760px 520px at 55% 112%, rgba(232, 121, 249, .16), transparent 62%),
      var(--canvas);
    background-attachment: fixed;
  }
  ::selection { background: rgba(56, 189, 248, .35); }
  * { scrollbar-width: thin; scrollbar-color: rgba(140, 160, 190, .35) transparent; }
  *::-webkit-scrollbar { width: 9px; height: 9px; }
  *::-webkit-scrollbar-thumb {
    background: rgba(140, 160, 190, .32); border-radius: 99px;
    border: 2px solid transparent; background-clip: padding-box;
  }
  *::-webkit-scrollbar-thumb:hover { background: rgba(56, 189, 248, .5); background-clip: padding-box; }
  *::-webkit-scrollbar-track { background: transparent; }

  /* ---- sidebar: floating glass rail, brand pinned, foot pinned ---- */
  .side {
    background: linear-gradient(180deg, rgba(24, 32, 50, .62), rgba(13, 18, 30, .55));
    -webkit-backdrop-filter: blur(22px) saturate(160%);
    backdrop-filter: blur(22px) saturate(160%);
    border-right: 1px solid var(--line);
    box-shadow: var(--glass-edge), 18px 0 50px rgba(0, 0, 0, .25);
  }
  [data-theme="light"] .side {
    background: linear-gradient(180deg, rgba(255, 255, 255, .66), rgba(240, 244, 252, .55));
  }
  .side-brand img {
    border-radius: 14px;
    box-shadow: 0 10px 26px rgba(56, 189, 248, .35), var(--glass-edge);
  }
  .side-brand-text b { font-size: 16.5px; letter-spacing: -.02em; }
  .side-brand-text .ver, .brand .ver {
    background: var(--accent-dim); color: var(--accent);
    border: 1px solid rgba(56, 189, 248, .3); font-weight: 700;
  }
  .side-label {
    font-size: 11px; font-weight: 700; letter-spacing: .14em;
    text-transform: uppercase; color: var(--ink-3);
  }
  .snav {
    border-radius: 14px; font-weight: 600; color: var(--ink-2);
    transition: background .18s ease, color .18s ease, transform .18s ease;
  }
  .snav:hover { background: var(--hover); color: var(--ink); transform: translateX(2px); }
  .snav.active {
    background: linear-gradient(120deg, rgba(34, 211, 238, .22), rgba(129, 140, 248, .22));
    color: var(--ink);
    box-shadow: var(--glass-edge), 0 8px 22px rgba(56, 189, 248, .18);
    border: 1px solid rgba(56, 189, 248, .35);
  }
  .snav.active .ico { color: var(--accent); }
  .side-status-line { color: var(--ink-3); font-size: 13px; }
  .side-status-line b { color: var(--ink); }

  /* ---- top strip: glass bar ---- */
  .strip {
    background: rgba(10, 14, 24, .45);
    -webkit-backdrop-filter: blur(20px) saturate(160%);
    backdrop-filter: blur(20px) saturate(160%);
    border-bottom: 1px solid var(--line);
    border-radius: 0;
    height: 58px;
  }
  [data-theme="light"] .strip { background: rgba(248, 250, 253, .5); }
  .strip .clock { font-size: 13.5px; }
  .stripbtn {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 999px; padding: 7px 14px; font-weight: 600;
    box-shadow: var(--glass-edge);
  }
  .stripbtn:hover { border-color: rgba(56, 189, 248, .5); color: var(--ink); }
  kbd { border-radius: 6px; background: var(--tile-2); }

  /* ---- tiles: liquid glass cards ---- */
  .wall { gap: 16px; padding: 22px 22px 70px; max-width: 1520px; }
  .tile {
    background: linear-gradient(160deg, rgba(255, 255, 255, .07), rgba(255, 255, 255, .02) 42%), var(--tile);
    -webkit-backdrop-filter: blur(18px) saturate(155%);
    backdrop-filter: blur(18px) saturate(155%);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    box-shadow: var(--glass-edge), 0 18px 44px rgba(0, 0, 0, .32);
  }
  [data-theme="light"] .tile {
    background: linear-gradient(160deg, rgba(255, 255, 255, .75), rgba(255, 255, 255, .35) 42%), var(--tile);
    box-shadow: var(--glass-edge), 0 18px 44px rgba(30, 41, 82, .13);
  }
  .tile:hover {
    border-color: rgba(56, 189, 248, .45);
    transform: translateY(-3px);
    box-shadow: var(--glass-edge), 0 26px 56px rgba(0, 0, 0, .4),
      0 0 0 1px rgba(56, 189, 248, .14), 0 14px 40px rgba(56, 189, 248, .12);
  }
  .tile-head { padding: 16px 18px 2px; }
  .tile-head h2 {
    font-size: 12.5px; font-weight: 750; letter-spacing: .1em;
    text-transform: uppercase; color: var(--ink-2);
  }
  .tile-body { padding: 12px 18px 18px; }
  .tag {
    background: var(--accent-dim); color: var(--accent);
    border: 1px solid rgba(56, 189, 248, .28);
    border-radius: 999px; font-weight: 700; font-size: 11.5px;
    padding: 2px 10px;
  }
  .xbtn { border-radius: 10px; color: var(--ink-3); }
  .xbtn:hover { background: var(--hover); color: var(--ink); }

  /* hero numbers: gradient figures */
  .hero-num .v {
    font-weight: 800; letter-spacing: -.03em;
    background: var(--grad);
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent; color: transparent;
  }
  .hero-num .l { font-size: 11.5px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ink-3); }
  .hero-num .s { color: var(--ink-2); }
  .gauge .gv { font-weight: 800; letter-spacing: -.02em; }
  .gauge .gl { font-size: 11px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ink-3); }
  .ring { stroke: var(--accent); filter: drop-shadow(0 0 6px rgba(56, 189, 248, .45)); }

  /* badges + chips: flat, no glow dots */
  .badge { border-radius: 999px; font-weight: 750; letter-spacing: .06em; }
  .badge.nom, .badge.ok { background: var(--ok-dim); color: var(--ok); border: 1px solid rgba(52, 211, 153, .35); }
  .badge.warn, .badge.caut { background: var(--warn-dim); color: var(--warn); border: 1px solid rgba(245, 158, 11, .35); }
  .badge.bad, .badge.crit { background: var(--bad-dim); color: var(--bad); border: 1px solid rgba(248, 113, 113, .35); }
  .achip {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 999px; font-weight: 700; box-shadow: var(--glass-edge);
  }
  .unread-badge {
    background: var(--grad); color: #fff; border: none;
    border-radius: 999px; font-weight: 750;
  }

  /* rows + lists */
  .agent-row, .lock-row, .mail-item, .filerow, .prow, .ui-item, .ui-winrow {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 14px; box-shadow: var(--glass-edge);
  }
  .agent-row:hover, .lock-row:hover, .filerow:hover, .prow:hover {
    border-color: rgba(56, 189, 248, .4);
  }
  .empty { color: var(--ink-3); font-size: 14px; }

  /* buttons + inputs */
  .btn {
    background: var(--tile-2); border: 1px solid var(--line-2);
    border-radius: 999px; font-weight: 650; color: var(--ink);
    box-shadow: var(--glass-edge);
    transition: transform .15s ease, border-color .18s ease, background .18s ease;
  }
  .btn:hover { border-color: rgba(56, 189, 248, .55); transform: translateY(-1px); }
  .btn.primary {
    background: var(--grad); color: #fff; border: none;
    box-shadow: 0 12px 30px rgba(99, 102, 241, .4), var(--glass-edge);
  }
  .btn.primary:hover { filter: brightness(1.08); }
  .btn.danger { background: var(--bad-dim); color: var(--bad); border-color: rgba(248, 113, 113, .4); }
  input, select, textarea {
    background: rgba(10, 14, 24, .35); color: var(--ink);
    border: 1px solid var(--line-2); border-radius: 12px;
    box-shadow: inset 0 1px 3px rgba(0, 0, 0, .25);
  }
  [data-theme="light"] input, [data-theme="light"] select, [data-theme="light"] textarea {
    background: rgba(255, 255, 255, .7);
  }
  input:focus, select:focus, textarea:focus {
    outline: none; border-color: var(--accent);
    box-shadow: 0 0 0 3px rgba(56, 189, 248, .22);
  }

  /* tables */
  table { border-collapse: separate; border-spacing: 0; }
  th {
    font-size: 11.5px; font-weight: 750; letter-spacing: .1em;
    text-transform: uppercase; color: var(--ink-3);
    border-bottom: 1px solid var(--line-2);
  }
  td { border-bottom: 1px solid var(--line); }
  tbody tr:hover { background: var(--hover); }

  /* action tiles */
  .act-tile { cursor: pointer; }
  .act-tile .a-ico {
    width: 42px; height: 42px; display: grid; place-items: center;
    border-radius: 14px; font-size: 20px; color: var(--accent);
    background: var(--accent-dim); border: 1px solid rgba(56, 189, 248, .3);
    box-shadow: var(--glass-edge);
  }
  .act-tile .a-name { font-size: 15.5px; font-weight: 750; letter-spacing: -.01em; }
  .act-tile .a-sub { color: var(--ink-3); font-size: 12.5px; }

  /* console / terminal */
  .term-out, .cout {
    background: rgba(4, 7, 13, .72); border: 1px solid var(--line);
    border-radius: 16px; box-shadow: inset 0 2px 14px rgba(0, 0, 0, .5);
  }
  [data-theme="light"] .term-out, [data-theme="light"] .cout {
    background: rgba(13, 21, 38, .92); color: #dbe7f5;
  }
  .prompt { color: var(--accent); font-weight: 700; }

  /* command palette + toasts: floating glass */
  .palette {
    background: rgba(18, 24, 40, .72);
    -webkit-backdrop-filter: blur(26px) saturate(170%);
    backdrop-filter: blur(26px) saturate(170%);
    border: 1px solid var(--line-2); border-radius: 22px;
    box-shadow: var(--glass-edge), 0 40px 100px rgba(0, 0, 0, .55);
  }
  [data-theme="light"] .palette { background: rgba(255, 255, 255, .78); }
  .palette .sel, .palette .rowbtn.sel { background: var(--accent-dim); }
  .toast {
    background: rgba(18, 24, 40, .78);
    -webkit-backdrop-filter: blur(20px) saturate(160%);
    backdrop-filter: blur(20px) saturate(160%);
    border: 1px solid var(--line-2); border-radius: 16px;
    box-shadow: var(--glass-edge), 0 22px 54px rgba(0, 0, 0, .45);
  }
  [data-theme="light"] .toast { background: rgba(255, 255, 255, .85); }

  /* feed / events */
  .ev { border-left: 3px solid var(--line-2); border-radius: 0 14px 14px 0; }
  .ev:hover { background: var(--hover); }
  .chip, .chipref {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 999px; font-weight: 650;
  }
  .diff .add { background: rgba(52, 211, 153, .13); }
  .diff .del { background: rgba(248, 113, 113, .13); }

  /* v2.16.3: chat composer simplified -- no nested pills (Boss) */
  .t-chat .ctl-row {
    background: none; border: none; box-shadow: none;
    padding: 0; gap: 12px;
  }
  .chat-to {
    background: none; border: none; padding: 0; gap: 22px;
    justify-content: flex-start;
  }
  .to-chip {
    flex: 0 0 auto; padding: 4px 2px; border-radius: 0;
    font-size: 15px; color: var(--ink-3); position: relative;
  }
  .to-chip:hover { background: none; color: var(--ink); }
  .to-chip.active {
    background: none; box-shadow: none; color: var(--ink);
  }
  .to-chip.active::after {
    content: ""; position: absolute; left: 0; right: 0; bottom: -3px;
    height: 3px; border-radius: 99px; background: var(--grad);
  }
  .t-chat .chat-input-row {
    background: rgba(8,12,22,.4); border: 1px solid var(--line);
    border-radius: 999px; padding: 5px 5px 5px 20px;
    box-shadow: inset 0 2px 10px rgba(0,0,0,.3), var(--glass-edge);
  }
  [data-theme="light"] .t-chat .chat-input-row { background: rgba(255,255,255,.65); }
  .t-chat .chat-input-row:focus-within { border-color: var(--accent); }
  #chatText { padding: 10px 0; }
  #chatSend { padding: 11px 26px; }
  /* v2.16.2: custom recipient chips + Utilities redesign (Boss) */
  .t-chat .ctl-row { flex-direction: column; align-items: stretch;
    border-radius: 22px; padding: 10px; gap: 10px; }
  .chat-to {
    display: flex; gap: 4px; padding: 4px; border-radius: 999px;
    background: rgba(8,12,22,.4); border: 1px solid var(--line);
  }
  [data-theme="light"] .chat-to { background: rgba(255,255,255,.6); }
  .to-chip {
    flex: 1 1 0; border: none; background: transparent; cursor: pointer;
    font: inherit; font-weight: 700; font-size: 14px; color: var(--ink-2);
    padding: 8px 6px; border-radius: 999px; transition: all .2s ease;
  }
  .to-chip:hover { color: var(--ink); background: var(--hover); }
  .to-chip.active {
    background: var(--grad); color: #fff;
    box-shadow: 0 6px 18px rgba(99,102,241,.4), var(--glass-edge);
  }
  .t-chat .chat-input-row { display: flex; align-items: center; gap: 8px; }
  .t-utils .tile-body { gap: 12px; }
  .t-utils .btnrow { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .t-utils .btnrow .btn { justify-content: center; padding: 13px 8px;
    border-radius: 16px; font-size: 15px; }
  .t-utils .ctl-row {
    flex-direction: column; align-items: stretch; gap: 10px;
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 18px; padding: 12px; box-shadow: var(--glass-edge);
  }
  .t-utils .ctl-row input[type="text"] { width: 100%;
    border-radius: 999px; padding: 11px 18px; }
  .t-utils .b64-btns { display: flex; gap: 10px; }
  .t-utils .b64-btns .btn { flex: 1 1 0; justify-content: center; }
  /* v2.16.1: Chat + Automation design polish (Boss) */
  .t-chat .tile-body, .t-automation .tile-body { gap: 14px; }
  #chatList {
    display: flex; flex-direction: column; gap: 10px;
    background: rgba(8, 12, 22, .32); border: 1px solid var(--line);
    border-radius: 18px; padding: 16px;
    box-shadow: inset 0 2px 14px rgba(0,0,0,.32), var(--glass-edge);
    scrollbar-width: none;
  }
  #chatList::-webkit-scrollbar { display: none; }
  [data-theme="light"] #chatList { background: rgba(255,255,255,.55); }
  #chatList .empty {
    margin: auto; text-align: center; max-width: 300px; line-height: 1.6;
    color: var(--ink-3); font-size: 14px;
  }
  #chatList .mail-item {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 16px 16px 16px 6px; padding: 10px 14px;
    box-shadow: var(--glass-edge); max-width: 85%; align-self: flex-start;
  }
  #chatList .mail-item .mail-text { line-height: 1.55; }
  .t-chat .ctl-row {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 999px; padding: 6px 6px 6px 10px;
    box-shadow: var(--glass-edge);
  }
  .t-chat select {
    border-radius: 999px; padding: 8px 12px; font: inherit; font-weight: 600;
    background: rgba(10,14,24,.4); color: var(--ink);
    border: 1px solid var(--line); cursor: pointer;
  }
  [data-theme="light"] .t-chat select { background: rgba(255,255,255,.7); }
  #chatText {
    border: none !important; background: transparent !important;
    box-shadow: none !important; padding: 9px 8px; font-size: 15px;
  }
  #chatText:focus { outline: none; }
  #chatSend { border-radius: 999px; padding: 10px 24px; }
  .t-automation .btnrow {
    background: rgba(8,12,22,.35); border: 1px solid var(--line);
    border-radius: 999px; padding: 5px; gap: 4px; box-shadow: var(--glass-edge);
  }
  [data-theme="light"] .t-automation .btnrow { background: rgba(255,255,255,.55); }
  .t-automation .btnrow .btn {
    flex: 1 1 0; justify-content: center; border-radius: 999px;
    background: transparent; border: none; box-shadow: none; padding: 9px 6px;
  }
  .t-automation .btnrow .btn:hover { background: var(--hover); }
  .t-automation .btnrow .btn.seg-active {
    background: var(--grad); color: #fff;
    box-shadow: 0 6px 18px rgba(99,102,241,.38);
  }
  .t-automation .ctl-row {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 18px; padding: 12px; box-shadow: var(--glass-edge);
  }
  .t-automation input[type="text"] { border-radius: 999px; padding: 9px 16px; }
  #autoList { display: flex; flex-direction: column; gap: 8px; }
  #autoList .empty {
    text-align: center; padding: 34px 20px; color: var(--ink-3);
    border: 1px dashed var(--line-2); border-radius: 18px; line-height: 1.6;
  }
  #autoList .agent-row {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 14px; padding: 10px 14px; box-shadow: var(--glass-edge);
  }
  /* v2.16: chat/automation/cleanup tiles */
  .t-chat { grid-column: span 6; min-height: 340px; }
  .t-automation { grid-column: span 6; min-height: 340px; }
  .t-cleanup { grid-column: span 12; min-height: 240px; }
  #chatList .mail-item { max-width: 88%; }
  /* v2.15.6: status badges in full, no double pill (Boss screenshot) */
  .tag:has(.badge) { background: none; border: none; padding: 0; box-shadow: none; }
  .badge { padding: 3px 12px; font-size: 12px; letter-spacing: .04em; }
  /* v2.15.5: Notes + Tools polish (Boss screenshot) */
  .t-notes .tile-body, .t-tools .tile-body { gap: 14px; }
  .t-notes textarea {
    flex: 1; min-height: 150px; resize: none; width: 100%;
    border-radius: 16px; padding: 14px 16px; font: inherit; line-height: 1.6;
    background: rgba(10, 14, 24, .35); border: 1px solid var(--line);
    box-shadow: inset 0 2px 10px rgba(0, 0, 0, .3), var(--glass-edge);
  }
  [data-theme="light"] .t-notes textarea { background: rgba(255,255,255,.65); }
  .t-notes textarea:focus { outline: none; border-color: var(--accent);
    box-shadow: 0 0 0 3px rgba(56,189,248,.22); }
  .t-tools .ctl-row {
    background: var(--tile-2); border: 1px solid var(--line);
    border-radius: 16px; padding: 10px 12px; box-shadow: var(--glass-edge);
  }
  .t-tools input[type="text"], .t-tools input[type="number"] {
    border-radius: 999px; padding: 7px 14px;
  }
  .t-tools .btnrow .btn { flex: 1 1 0; justify-content: center; }
  .t-notes .btnrow .btn { padding-left: 22px; padding-right: 22px; }
  /* v2.15.4: tile tags single-line pills, never wrap (Boss screenshot) */
  .tile-head { flex-wrap: nowrap; }
  .tile-head h2 { white-space: nowrap; }
  .tile-head .tag {
    white-space: nowrap; flex-shrink: 1; min-width: 0;
    overflow: hidden; text-overflow: ellipsis;
    padding: 2px 10px; line-height: 1.5;
  }
  .tile-head .xbtn { flex-shrink: 0; margin-left: auto; }
  /* v2.15.3: narrow tiles must wrap, never overflow (Boss screenshot) */
  .tile-body { min-width: 0; overflow-x: hidden; }
  .btnrow { display: flex; flex-wrap: wrap; gap: 8px; }
  .ctl-row { flex-wrap: wrap; }
  .ctl-row input[type="text"], .ctl-row input[type="number"] { min-width: 0; }
  .tile-head .tag { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .t-utils .ctl-row .btn { flex: 1 1 auto; }
  /* v2.15.2: no visible scrollbar on the sidebar (Boss) */
  .side, .side-nav { overflow-x: hidden; scrollbar-width: none; }
  .side::-webkit-scrollbar, .side-nav::-webkit-scrollbar { width: 0; height: 0; display: none; }
  /* v2.15.1: actions moved to top navbar as icons; sidebar full height */
  .side { height: 100dvh; }
  .side-nav { flex: 1 1 auto; min-height: 0; overflow-y: auto; }
  .side-status { margin-top: auto; }
  .strip .nav-ico {
    width: 40px; height: 40px; padding: 0; border-radius: 999px;
    display: inline-flex; align-items: center; justify-content: center;
  }
  .strip .nav-ico .ico svg { width: 20px; height: 20px; }
  .strip .primary-ico {
    background: var(--grad); color: #fff; border: none;
    box-shadow: 0 8px 22px rgba(99, 102, 241, .4), var(--glass-edge);
  }
  .strip .primary-ico:hover { filter: brightness(1.1); color: #fff; }
  /* v2.15: symmetrical grid -- equal spans/heights per row */
  .t-weather { grid-column: span 3; min-height: 300px; }
  .t-security { grid-column: span 3; min-height: 300px; }
  .t-sysinfo { grid-column: span 3; min-height: 300px; }
  .t-utils { grid-column: span 3; min-height: 300px; }
  .t-agents, .t-mail, .t-locks { grid-column: span 4; min-height: 280px; }
  .t-health, .t-jobs { grid-column: span 6; min-height: 280px; }
  .t-feed, .t-term { grid-column: span 6; min-height: 340px; }
  .t-controls, .t-machine, .t-notes, .t-tools { min-height: 280px; }
  .tile-head { min-height: 34px; }
  @media (max-width: 1100px) {
    .t-weather, .t-security, .t-sysinfo, .t-utils { grid-column: span 3; }
    .t-agents, .t-mail, .t-locks { grid-column: span 6; }
  }
  /* v2.14: Notes + Tools tiles */
  .t-notes { grid-column: span 6; min-height: 264px; }
  .t-tools { grid-column: span 6; min-height: 264px; }
  /* v2.13: Controls + Machine+ tiles */
  .t-controls { grid-column: span 6; min-height: 264px; }
  .t-machine { grid-column: span 6; min-height: 264px; }
  @media (max-width: 1100px) { .t-controls, .t-machine { grid-column: span 6; } }
  .ctl-row { display: flex; align-items: center; gap: 12px; }
  .ctl-lbl { width: 92px; font-size: 12.5px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--ink-3); }
  .ctl-row input[type="range"] { flex: 1; accent-color: var(--accent); height: 6px; }
  .ctl-val { min-width: 44px; text-align: right; font-variant-numeric: tabular-nums; }
  .ctl-info { color: var(--ink-2); }
  /* v2.10.3: Health/Jobs tiles need grid spans (were squeezed to 1 col) */
  .t-health { grid-column: span 5; min-height: 264px; }
  .t-jobs { grid-column: span 7; min-height: 264px; }
  @media (max-width: 1100px) {
    .t-health, .t-jobs { grid-column: span 6; }
  }
  /* v2.10.2: version pill must hug its text, not stretch full width */
  .side-brand-text { display: flex; flex-direction: column; align-items: flex-start; gap: 3px; min-width: 0; }
  .side-brand-text .ver, .brand .ver {
    display: inline-block; width: auto; align-self: flex-start;
    border-radius: 999px; padding: 1px 9px; font-size: 11.5px; line-height: 1.5;
  }
  @media (max-width: 760px) {
    .wall { gap: 12px; padding: 14px 12px 56px; }
    .tile { border-radius: 18px; }
  }

  /* v2.16.4 FINAL composer override (Boss: no pill design at all) */
  #tile-chat .ctl-row { background: none !important; border: none !important;
    box-shadow: none !important; padding: 0 !important; }
  #tile-chat .chat-to { background: none !important; border: none !important;
    padding: 0 !important; gap: 26px !important; justify-content: flex-start !important; }
  #tile-chat .to-chip { flex: 0 0 auto !important; background: none !important;
    box-shadow: none !important; border-radius: 0 !important;
    padding: 4px 2px !important; color: var(--ink-3) !important; }
  #tile-chat .to-chip:hover { color: var(--ink) !important; }
  #tile-chat .to-chip.active { color: var(--ink) !important; }
  #tile-chat .to-chip.active::after { content: "" !important; position: absolute;
    left: 0; right: 0; bottom: -3px; height: 3px; border-radius: 99px;
    background: var(--grad); }
  #tile-chat .chat-input-row { background: rgba(8,12,22,.4) !important;
    border: 1px solid var(--line) !important; border-radius: 999px !important;
    padding: 5px 5px 5px 20px !important;
    box-shadow: inset 0 2px 10px rgba(0,0,0,.3), var(--glass-edge) !important; }
  [data-theme="light"] #tile-chat .chat-input-row { background: rgba(255,255,255,.65) !important; }
  /* v2.16.5: Chat gets its own page (Boss) */
  .t-chatpage { grid-column: span 12; min-height: calc(100dvh - 150px); }
  .t-chatpage #chatList { flex: 1; min-height: 300px; }
  #tile-chat .ctl-row { background: none !important; border: none !important;
    box-shadow: none !important; padding: 0 !important; }
  #tile-chat .chat-to { background: none !important; border: none !important;
    padding: 0 !important; gap: 26px !important; justify-content: flex-start !important; }
  #tile-chat .to-chip { flex: 0 0 auto !important; background: none !important;
    box-shadow: none !important; border-radius: 0 !important;
    padding: 4px 2px !important; color: var(--ink-3) !important; position: relative; }
  #tile-chat .to-chip:hover { color: var(--ink) !important; }
  #tile-chat .to-chip.active { color: var(--ink) !important; }
  #tile-chat .to-chip.active::after { content: "" !important; position: absolute;
    left: 0; right: 0; bottom: -3px; height: 3px; border-radius: 99px;
    background: var(--grad); }
  #tile-chat .chat-input-row { display: flex; align-items: center; gap: 8px;
    background: rgba(8,12,22,.4) !important; border: 1px solid var(--line) !important;
    border-radius: 999px !important; padding: 5px 5px 5px 20px !important;
    box-shadow: inset 0 2px 10px rgba(0,0,0,.3), var(--glass-edge) !important; }
  [data-theme="light"] #tile-chat .chat-input-row { background: rgba(255,255,255,.65) !important; }
</style>
</head>
<body>


<!-- ================= sidebar ================= -->
<aside class="side" id="sidebar" aria-label="Muse Automator navigation">
  <div class="side-brand">
    <img src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAND0lEQVR42u1ZbYxc51V+znnf9947X7s7u2uvP+I2tps0dSNjk7gkwTKl6kdc3CbFVCY0FYiIqpQfBFQEQvwgUkBqkGgRUtSKVm0oNKL8SCq1pWkCJoU4LYSSxCVtk3UVx3biZL9nd+bO3Pu+5/Dj3pmdXa9L8iMSkfZdaXfnzr3vnOc95zznOWdoqrkXb+TFeIOvTQCbADYBbALYBLAJYBPAJoBNAG/gZV+nfYkIICIaXNHVH33dAShAr3EjLewlBiASgs9CyEUCVIv3mJjZGuvIWiKGioq8tv03ss1ueCsIqqv3rT5DUIAUOvyKAGIi8r6b5ykp4mRkZGxHY2QqqTVdpUaWvXQ76WJnaaa98Eq6tBB6mbWRq1ZhDYIUPlECoFT+ASnKi4UlVDhxYE9poC3MLe1G/7G11uvgfSWlYlMlkBAxGIQsb0vIRxu73nTV4TfvPrx15/5qc6et1zmBJNAEEiN3yG0vzWeX5qYvPvO9i0+cmvvvp7LZRVur2UqiJQwamFfGWYFn6NQGQQpAoLRlbM96D1CJRAmEPu5iQ6KBIwkgtplfUfE7Jg/t33f7lXvek4xOBIsu0EOemTwzwRuRKGhsEDNVHI8kdhx2AiGW1vn/OfeNr53/xwfbZ5639TonkfowsIGKTy2ySJU2DmqlyeYeetVJNfAsESskzZa2Nw/cuP/OPVce5cSk4rvaza14Q8HCO80dvPPBSXBQR+JIHGlCiEENl+yomW3IV2Yv3H//2b/+fPrCBTfeBIC1uaEEiA74QAfnDwBqaklzNZz/T+sL6iWbh44CR/Z98pdu/PS2LW/PJO/5TKBqSA0pk7AEo0IqRoWhpGogrJ41sHqSHJK10/Z817vayM0/P3niFko7y48/AYDjCKLDsUJMa172aY1AfQAbW1/maJk/RKRgtmm+OF7dfeLnvnDoLR8WGB9yNgxjYA2MwlAwKsVvC41UrYqBMIE0cIFEhDUwAmue5+l8qiNjE7e9v37w2tajp/KZWVOtrvEDlWFMPHyNAKzJAaXyzjIPLmEhJtvO566afNdth+4dqU2uSIbYBqYu8uUs6+RZL/S6eS8oYJ06RsRUNdLgMMZhlHzic+MDiThowsGxuhAiChXmiFA18e4mXrpw9td/Z/Hkv7vJCfV+jRW0yiWDM+8DKHL20hgbWobscj53YNutv3H9veyirskzMovd3kInXcm63dDzELKxRlY0y3rz3XzG54vBdwE2cT2amLS7ttNbJrMp413qJVPHGiE4zWNCRJQYGJhtjbhCFz5259zf/oOZnEDwJa+TAIAySKDU56tBHVg9ctow+g3sil+4dsvNH7/us2xN2+fzrXymvbKSZ94GtRIlY7HF3MozL7/8r3Pz/9lpv5DnS0F6qgIQk7WoJvHWevOakX031Q8fdvu25zYVn8IyC0LQkCli9jML2Whl6r57ebw585nPmskJlNRUVAQF+kwChdIGNLqBYCKThuWdtWv/6B0P1Ku1lzrds61sKcthKdiAyNqo8tLiqenzX5qZO5X7FrFlipgMiIvPU1VVEc1VcvZcqV4xcd2xiV/9iLx1e9ZbEosQQSx5B8RkHFEtiqaac7/3x3Of+ZzZMoE8B9GGFXk1iS+rakBB88Q2PvkzX5mqbPvxbOf5Jd8VsGU1EsUjuW8/eebup6b/rLXyrOHI2CqTI/DAy4V/iZjJWa6Qi3JpLU0/tvjoQy7ElQMHQ6Tic7VELEqqBB/E51nt+DE585P0u9/nRh0S1lBhGRs8AKCgQcleo8mYuONbv/XWvzo4ftOTF9uvdEEOYHjycdyc7zz9nWfuuDD3iLN1yxWUWm1wTrQamFrSCakSDCdV71cWH3/I/2i6duhGnRyVrAsDBQJDGapBxFc/dDT/t+9mz/2EqwmkvyGVOw0TLEF5HfkwwZBd9guHt504PHHrf53rLfWMM0bFBtWKm3hx8eQ/n76tlZ6pRBNQVQ0bJxKhn3ZDwiQEw840x+f/459e+MRH/TM/NqNjmodCpwBBoD7t5IzRL/6l2zqpvRzMq5v3NzTVSvNyMpSIe6E3nkz99tWff2Gm0srJOAjBU4jixoXWyZPP/qZqbk1F1a+zF6vKRYeKzyUrCFdqfnGm/fC34msP2Kv2SDdVx1LEkqXQ7dKuK6LdO9OvfI2SBCr93fo5UI3H1gKQoQ/jNCx9dM9fjOSHZlNvLAsjsBgXL2bTDz/7EdGe4UQ1FObqqvbTNToQAGRD1QsQxFMUhV6n88i3K9dfb3e/OWSpWgarMqnlvLtirjtI5873HnuCakWBW43SDTsyAYTJdPziDVuP7zXHX2kFw0ZUFcpEBnj87B92/ZzlRFXWlcbX0vMUAocQPMexdFdmf/935fx5rlYphKI4kYqq5mkrvutOu2sHuj3i4rHSz6aajA0d+UD2k9d8LJ748NQX03bNswpICcKaRPHTs/ednv1cxY5LGTmXrX1r3f1T4alQHIf5uez0D+q3fCAwCQn6ygq+h63bbMX2Hvg21Wr9TqgIoWR01dH9HpBhM106uuWerbihrV5hVVVZrHNL/sLD5z8+3CuiZEwaMncdgCEBhkuJrn9dhCqVbHqa8iw5+h7tdmBZDSmDDKn06OC18vCp8MIFiqN+X6oM4n4gKaCqyrCpLO6r33JNdKIVvMKoaiGSGHTq4l1pmDEUX/5cea1qXBf0WJceqoN9GD5ws9n60pd7j5zkkVGE0K8mhEw0qUZ/cAe8X+3QACZC/zgJSgTjNW/Yre8cu7snWpYHVlCosHu29fXnlh+Mzahofsm5rsVABGJQ8Q+BiqOmS8N1XX0tzG3d82laaZOxRQ0ngIyRTst84N3upp/VlTa4OHfiVf7oq55MW0eafzLCO3vBE0hJFGJgOn7h1NxdhuLhxN3IAwRigiVyTI7IESzBlqg2eIqGQoAgwvVa78nT6d9/lUcb6qX0FxH5IHFsPnYCuR9swKqiKoVWIXAq81dXj729+mvtkDOzUqlUHfjxhU8t5GccVVVVdbVrXWcNkWOKmGPDieGK4YQ5YYoZUQnjp6iWQjYFj2pl+Qtf1gsvcxyxKBUFnhnpsj32i3zNXum0lRRQHsokCppXeeIXRu/2ofBbEWghIXc2ffzplfsqPC7wVLYVWoAfCmgiOGZrTGxN1XLNmLo1DWfr1lTYxEyWyYI2Erwqiv5WIiaJ/PNn068+SPU6RAASghAh82hOul9+H7pdMKuqqSbNftdme7Lwruan9iZHuuqJzCAgRLJvzt/RkRlDDpC1FapsuQFiODLOcGxMzZqasw0XjUbRhDEjIIYG7ReZjdJmzXipmCX5CxeTXzmmsVEqGzoCwRhujuT3fx2qRMyD4OmG+atrH9zfuL0TAsEV6SYIFbJPrNx7Mf9+THXVULR3BCIwEVMZ2UTEYGZ2xtStGYmjbZXK3sTua9aO7th2e1Ld5aIxYypsIjIWzEooYkCL4yiynPo9oYKqVf/sdP6dU1xrFE4oTylNef/b7KH92kmVyRYK1Uu3ZqfeOfrnQVWJqE+pMUfnsqe+t3yPRSXTTtkbY50+IICEDBsmBYEN1yLeVU8OTFx9lUu2LD03G4UdQotB0xA6KkHFi+RQIR3Moi5lMqO+l97/gL31vUP0oAgCl5j3Hcn+5TGisiMjj87NzXub5op2yJlY+0Gi4p9e+ZsKT0bUUAgK51I5gdJyxgKAwYZN5FzDRc1KsmvLtsPXnDg8+cEGWb340MgP/+7g3Isd7lUyX8/9cpCeQhRCBFUpeb3PsUXZAZOGSTn3op57kbZPFE4oZL+GrjlyiKtVBKEtI7s7Mv+OkTvf3fzTNPQnc/0NlZBrh9mpqhrSCMGJOAksYhBcEKdqBRYaGcTMiTMVa0epfiUn79frt2gEPNbm1hNYnAntzPfQzSjPTe6dikVwKkbVabCqjsRqMAhGJUawqhbKCBUriRUueiRVVRCT186Nx/MfnbG5drbHB6+vfWIpm1ciFTCRSkF3qgoiI+LBJKISVIxK0AARiJAKK0iVVcUgGASh4EPGGmIESiE9QEGNN9HyXNBeJpQK+WC8SFAhFRGjEhCcQih4EQO1UFFYVUtiIZlghdiysqoIM6tXNBrmbXuz0z+kZmNHzKOWYlltRwbUOjQIX21JIVAq+y5FMZEmIrKGY+dGIteM4ysmp2645vh7t3yo4Rlz31o5+9APXpp+tL38dO5nvW/noaPwgKhKOZwtZJhCSwYqplBYN3QrSKo0q9vVtEtbx/YIgkJoo2n00EsdnjBtoI1RMJJhtkwxacWa8bFd40Laen7B+2W1bZGOilcEVel3njoIfKybWem6bnRQavpTamZipqnmXmxYWl6tql9VQ4Ppd1GSVH3IPAEcW4IByigedN50+XLwqoe1anEJ/Nf8xcYG3rAAmCNT6dOK6jBQXMaP/3++YtKSARSv99r8lnITwCaATQCbADYBbALYBLAJ4A28/hcnpCAGZmpT4wAAAABJRU5ErkJggg==" alt="Muse Automator logo">
    <div class="side-brand-text"><b>Muse Automator</b><span class="ver" id="sideVer">v&mdash;</span></div>
  </div>
  <div class="side-label">Navigate</div>
  <nav class="side-nav" aria-label="Dashboard sections">
    <button class="snav active" data-page="overview" data-tip="Overview"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg></span><span class="lbl">Overview</span></button>
    <button class="snav" data-page="chat" data-tip="Chat with Muse"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg></span><span class="lbl">Chat with Muse</span></button>
    <button class="snav" data-page="activity" data-tip="Activity"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg></span><span class="lbl">Activity</span></button>
    <button class="snav" data-page="console" data-tip="Console"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="4" width="20" height="16" rx="2"/><polyline points="6 9 9 12 6 15"/><line x1="12" y1="15" x2="17" y2="15"/></svg></span><span class="lbl">Console</span></button>
    <button class="snav" data-page="processes" data-tip="Processes"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><circle cx="3.5" cy="6" r="1.1" fill="currentColor" stroke="none"/><circle cx="3.5" cy="12" r="1.1" fill="currentColor" stroke="none"/><circle cx="3.5" cy="18" r="1.1" fill="currentColor" stroke="none"/></svg></span><span class="lbl">Processes</span></button>
    <button class="snav" data-page="files" data-tip="Files"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg></span><span class="lbl">Files</span></button>
    <button class="snav" data-page="ui" data-tip="UI Automation"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3l7.07 16.97 2.51-7.39 7.39-2.51L3 3z"/><path d="M13 13l6 6"/></svg></span><span class="lbl">UI Automation</span></button>
    <button class="snav" data-page="bridge" data-tip="Bridge"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 18h20"/><path d="M4 18a8 8 0 0 1 16 0"/><line x1="12" y1="10" x2="12" y2="18"/><line x1="8" y1="11" x2="8" y2="18"/><line x1="16" y1="11" x2="16" y2="18"/></svg></span><span class="lbl">Bridge</span></button>
  </nav>
  <div class="side-status">
    <div class="side-label">Status</div>
    <div class="side-status-line"><span class="badge nom" id="sideStatusBadge">ONLINE</span></div>
    <div class="side-status-line"><span>Host</span><b class="mono" id="sideHost">&mdash;</b></div>
    <div class="side-status-line"><span>Uptime</span><b class="mono" id="sideUptime">&mdash;</b></div>
  </div>
</aside>
<div class="side-backdrop" id="sideBackdrop"></div>

<div class="main" id="main">
<!-- ================= slim top strip ================= -->
<header class="strip">
  <button class="stripbtn icon-only" id="sideToggle" title="Toggle sidebar"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg></button>
  <div class="spacer"></div>
  <button class="stripbtn icon-only nav-ico primary-ico" id="sideRestart" title="Restart the bridge"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg></span></button>
  <button class="stripbtn icon-only nav-ico" id="sideSnapshot" title="Take a UI snapshot"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg></span></button>
  <button class="stripbtn icon-only nav-ico" id="sideThemeToggle" title="Toggle dark / light theme"><span class="ico" id="sideThemeIco"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" class="ic-moon"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" class="ic-sun"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg></span> <span id="sideThemeLabel" style="display:none">Light mode</span></button>
  <span class="clock"><b id="clock">--:--:--</b></span>
  <button class="stripbtn" id="paletteBtn" title="Open command palette">&#8984;K <kbd>Ctrl K</kbd></button>
</header>

<!-- ================= bento wall ================= -->
<div class="pages" id="pages">
  <section class="page active" id="page-overview" data-page="overview">
    <div class="wall ">
<section class="tile t-hero" id="tile-hero">
    <div class="tile-head"><h2>System · Live</h2><span class="tag" id="heroTag"><span class="badge nom">Nominal</span></span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="hero-nums">
        <div class="hero-num"><div class="v" id="heroCpuV">—<small>%</small></div><div class="l">CPU</div><div class="s" id="heroCpuS">—</div></div>
        <div class="hero-num"><div class="v" id="heroMemV">—<small>%</small></div><div class="l">Memory</div><div class="s" id="heroMemS">—</div></div>
        <div class="hero-num"><div class="v" id="heroDiskV">—<small>%</small></div><div class="l">Disk used</div><div class="s" id="heroDiskS">—</div></div>
        <div class="hero-num"><div class="v" id="heroUpV" style="font-size:33px">—</div><div class="l">Bridge uptime</div><div class="s" id="heroUpS">—</div></div>
      </div>
      <div class="hero-chart"><canvas id="heroChart" width="640" height="120"></canvas></div>
      <div class="legend"><span><i style="background:#22d3ee"></i>CPU</span><span><i style="background:#64748b"></i>MEM</span><span id="heroUpdated" style="margin-left:auto">—</span></div>
    </div>
  </section>

<section class="tile t-gauges" id="tile-gauges">
    <div class="tile-head"><h2>Gauges</h2><span class="tag">thresholds</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="gauges">
        <div class="gauge"><svg viewBox="0 0 80 80"><circle cx="40" cy="40" r="32" fill="none" stroke="var(--line)" stroke-width="7"/><circle class="ring" id="ringCpu" cx="40" cy="40" r="32" fill="none" stroke-width="7" stroke-linecap="round" stroke-dasharray="201" stroke-dashoffset="201" transform="rotate(-90 40 40)"/></svg><div class="gv" id="gaugeCpuV">—</div><div class="gl">CPU</div><div class="gs" id="gaugeCpuS">—</div></div>
        <div class="gauge"><svg viewBox="0 0 80 80"><circle cx="40" cy="40" r="32" fill="none" stroke="var(--line)" stroke-width="7"/><circle class="ring" id="ringMem" cx="40" cy="40" r="32" fill="none" stroke-width="7" stroke-linecap="round" stroke-dasharray="201" stroke-dashoffset="201" transform="rotate(-90 40 40)"/></svg><div class="gv" id="gaugeMemV">—</div><div class="gl">Memory</div><div class="gs" id="gaugeMemS">—</div></div>
        <div class="gauge"><svg viewBox="0 0 80 80"><circle cx="40" cy="40" r="32" fill="none" stroke="var(--line)" stroke-width="7"/><circle class="ring" id="ringDisk" cx="40" cy="40" r="32" fill="none" stroke-width="7" stroke-linecap="round" stroke-dasharray="201" stroke-dashoffset="201" transform="rotate(-90 40 40)"/></svg><div class="gv" id="gaugeDiskV">—</div><div class="gl">Disk</div><div class="gs" id="gaugeDiskS">—</div></div>
        <div class="gauge"><div class="gv" id="gaugeUpV" style="margin-top:0;font-size:20px">—</div><div class="gl">Uptime</div><div class="gs" id="gaugeUpS">machine</div><div class="gs" id="gaugeBatS">—</div></div>
      </div>
    </div>
  </section>

<section class="tile t-bridge" id="tile-bridge">
    <div class="tile-head"><h2>Bridge</h2><span class="tag" id="brBadge"><span class="badge nom">Nominal</span></span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="kv">
        <b>Version</b><span id="brVersion">—</span>
        <b>Port</b><span id="brPort">—</span>
        <b>Host</b><span id="brHost">—</span>
        <b>User</b><span id="brUser">—</span>
        <b>Python</b><span id="brPython">—</span>
        <b>Indicator</b><span id="brIndicator" class="wrap">—</span>
      </div>
      <div>
        <div class="hint" style="margin-bottom:4px">Token</div>
        <div style="display:flex;gap:8px;align-items:center">
          <code class="mono" id="brToken" style="font-size:14px">••••</code>
          <button class="btn sm" id="brCopyToken">Copy token</button>
        </div>
      </div>
      <div>
        <div class="hint" style="margin-bottom:4px">Dashboard link</div>
        <div style="display:flex;gap:8px;align-items:center">
          <code class="mono" id="brLink" style="font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1">—</code>
          <button class="btn sm" id="brCopyLink">Copy</button>
        </div>
      </div>
      <div class="statusline" id="brStatus">Bridge controls live here and in the action tiles.</div>
    </div>
  </section>

<section class="tile t-act act-tile" id="actRestart" role="button" tabindex="0">
    <div class="tile-body" style="padding:12px 14px">
      <span class="a-ico">↻</span>
      <span class="a-name">Restart bridge</span>
      <span class="a-sub">reconnects on its own</span>
    </div>
  </section>

<section class="tile t-act act-tile danger" id="actStop" role="button" tabindex="0">
    <div class="tile-body" style="padding:12px 14px">
      <span class="a-ico">⏻</span>
      <span class="a-name">Stop bridge</span>
      <span class="a-sub">stays down till logon</span>
    </div>
  </section>

<section class="tile t-act act-tile" id="actSnapshot" role="button" tabindex="0">
    <div class="tile-body" style="padding:12px 14px">
      <span class="a-ico">▦</span>
      <span class="a-name">Snapshot</span>
      <span class="a-sub">agent-desktop UI tree</span>
    </div>
  </section>

<section class="tile t-act act-tile" id="actLaunch" role="button" tabindex="0">
    <div class="tile-body" style="padding:12px 14px">
      <span class="a-ico">▶</span>
      <span class="a-name">Launch app</span>
      <span class="a-sub">name or full path</span>
    </div>
  </section>

<section class="tile t-act act-tile" id="actWindows" role="button" tabindex="0">
    <div class="tile-body" style="padding:12px 14px">
      <span class="a-ico">▤</span>
      <span class="a-name">List windows</span>
      <span class="a-sub">open app windows</span>
    </div>
  </section>

<section class="tile t-act act-tile" id="actGlow" role="button" tabindex="0">
    <div class="tile-body" style="padding:12px 14px">
      <span class="a-ico">✦</span>
      <span class="a-name">Glow test</span>
      <span class="a-sub">screen frame · 10s</span>
    </div>
  </section>

<section class="tile t-agents" id="tile-agents">
    <div class="tile-head"><h2>Agents</h2><span class="tag" id="agentsTag">presence</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="coord-list" id="agentsList"><div class="empty">Loading agents…</div></div>
    </div>
  </section>

<section class="tile t-mail" id="tile-mail">
    <div class="tile-head"><h2>Mailbox</h2><span class="tag" id="mailTag">agent messages</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="coord-list" id="mailList"><div class="empty">Loading mailbox…</div></div>
    </div>
  </section>

<section class="tile t-locks" id="tile-locks">
    <div class="tile-head"><h2>Locks</h2><span class="tag" id="locksTag">file locks</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="coord-list" id="locksList"><div class="empty">Loading locks…</div></div>
    </div>
  </section>

<section class="tile t-health" id="tile-health">
    <div class="tile-head"><h2>Health</h2><span class="tag" id="healthTag">bridge</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="coord-list" id="healthList"><div class="empty">Loading health…</div></div>
    </div>
  </section>

<section class="tile t-jobs" id="tile-jobs">
    <div class="tile-head"><h2>Jobs</h2><span class="tag" id="jobsTag">jobs</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="coord-list" id="jobsList"><div class="empty">Loading jobs…</div></div>
    </div>
  </section>

<section class="tile t-controls" id="tile-controls">
    <div class="tile-head"><h2>Controls</h2><span class="tag" id="controlsTag">controls</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="ctl-row"><span class="ctl-lbl">Volume</span><input type="range" id="ctlVolume" min="0" max="100" value="0"><b class="ctl-val" id="ctlVolumeVal">—</b><button class="btn sm" id="ctlMute">Mute</button></div>
      <div class="ctl-row"><span class="ctl-lbl">Brightness</span><input type="range" id="ctlBright" min="0" max="100" value="0"><b class="ctl-val" id="ctlBrightVal">—</b></div>
      <div class="ctl-row"><span class="ctl-lbl">Battery</span><span class="ctl-info" id="ctlBattery">—</span></div>
      <div class="btnrow">
        <button class="btn sm" id="ctlLock">Lock screen</button>
        <button class="btn sm" id="ctlShot">Screenshot</button>
        <button class="btn sm" id="ctlTrash">Empty recycle bin</button>
      </div>
      <div class="hint" id="ctlSay"></div>
    </div>
  </section>

<section class="tile t-machine" id="tile-machine">
    <div class="tile-head"><h2>Machine+</h2><span class="tag" id="machineTag">live</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="coord-list" id="machineList"><div class="empty">Loading machine info…</div></div>
    </div>
  </section>

<section class="tile t-notes" id="tile-notes">
    <div class="tile-head"><h2>Notes</h2><span class="tag">scratchpad</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <textarea id="notesText" rows="6" placeholder="Quick notes — saved on the laptop…" style="width:100%;resize:vertical"></textarea>
      <div class="btnrow"><button class="btn primary sm" id="notesSave">Save notes</button><span class="hint" id="notesSay"></span></div>
    </div>
  </section>

<section class="tile t-tools" id="tile-tools">
    <div class="tile-head"><h2>Tools</h2><span class="tag">tools</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="ctl-row"><span class="ctl-lbl">Timer</span><input type="number" id="timerMin" min="1" max="1440" value="5" style="width:80px"><span class="ctl-info">minutes</span><input type="text" id="timerLabel" placeholder="label" style="flex:1"><button class="btn primary sm" id="timerStart">Start</button></div>
      <div class="ctl-row"><span class="ctl-lbl">Ping</span><input type="text" id="pingHost" placeholder="host e.g. 8.8.8.8" style="flex:1"><button class="btn sm" id="pingBtn">Ping</button><button class="btn sm" id="dnsBtn">DNS</button></div>
      <div class="hint" id="toolsSay" style="white-space:pre-wrap"></div>
      <div class="btnrow">
        <button class="btn sm" id="toolsApps">Installed apps</button>
        <button class="btn sm" id="toolsPrinters">Printers</button>
        <button class="btn sm" id="toolsBluetooth">Bluetooth</button>
        <button class="btn sm" id="toolsDisplayOff">Display off</button>
      </div>
      <div class="coord-list" id="toolsList"></div>
    </div>
  </section>

<section class="tile t-weather" id="tile-weather">
    <div class="tile-head"><h2>Weather · Nairobi</h2><span class="tag" id="weatherTag">live</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="hero-num"><div class="v" id="weatherTemp">—</div><div class="l" id="weatherCond">loading…</div><div class="s" id="weatherMeta">—</div></div>
      <div class="coord-list" id="clockList"></div>
    </div>
  </section>

<section class="tile t-security" id="tile-security">
    <div class="tile-head"><h2>Security</h2><span class="tag">defender</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="coord-list" id="securityList"><div class="empty">Checking security…</div></div>
    </div>
  </section>

<section class="tile t-sysinfo" id="tile-sysinfo">
    <div class="tile-head"><h2>System Info</h2><span class="tag">hardware</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="coord-list" id="sysinfoList"><div class="empty">Loading hardware…</div></div>
    </div>
  </section>

<section class="tile t-utils" id="tile-utils">
    <div class="tile-head"><h2>Utilities</h2><span class="tag">tools</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="btnrow">
        <button class="btn sm" id="utilUuid">UUID</button>
        <button class="btn sm" id="utilPassword">Strong password</button>
        <button class="btn sm" id="utilConns">Connections</button>
        <button class="btn sm" id="utilArp">ARP table</button>
      </div>
      <div class="ctl-row"><input type="text" id="utilText" placeholder="text to encode / decode…"><div class="b64-btns"><button class="btn primary sm" id="utilB64Enc">Base64 encode</button><button class="btn sm" id="utilB64Dec">Decode</button></div></div>
      <div class="hint" id="utilOut" style="white-space:pre-wrap;word-break:break-all"></div>
      <div class="coord-list" id="utilList"></div>
    </div>
  </section>

<section class="tile t-automation" id="tile-automation">
    <div class="tile-head"><h2>Automation</h2><span class="tag">macros · rules</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="btnrow">
        <button class="btn sm" id="autoMacros">Macros</button>
        <button class="btn sm" id="autoSchedules">Schedules</button>
        <button class="btn sm" id="autoRules">Rules</button>
        <button class="btn sm" id="autoClip">Clipboard history</button>
      </div>
      <div class="ctl-row">
        <input type="text" id="macroName" placeholder="macro name" style="flex:1">
        <input type="text" id="macroCmd" placeholder="command to run" style="flex:2">
        <button class="btn primary sm" id="macroSave">Save macro</button>
      </div>
      <div class="coord-list" id="autoList"><div class="empty">Macros, schedules, rules and clipboard history live here.</div></div>
    </div>
  </section>

<section class="tile t-cleanup" id="tile-cleanup">
    <div class="tile-head"><h2>Cleanup</h2><span class="tag">disk</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="btnrow">
        <button class="btn sm" id="cleanLarge">Largest files</button>
        <button class="btn sm" id="cleanDupes">Duplicates</button>
        <button class="btn primary sm" id="cleanOrganize">Organize Downloads</button>
        <button class="btn sm" id="cleanTemp">Empty temp</button>
      </div>
      <div class="hint" id="cleanSay"></div>
      <div class="coord-list" id="cleanList"></div>
    </div>
  </section>

<section class="tile t-sys" id="tile-sys">
    <div class="tile-head"><h2>Machine</h2><span class="tag" id="sysUpdated">—</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div id="sysCards"><div class="empty">Loading system info…</div></div>
      <div class="btnrow"><button class="btn sm" id="sysRefresh">Refresh</button></div>
    </div>
  </section>
    </div>
  </section>

  <section class="page" id="page-chat" data-page="chat">
    <div class="wall">
<section class="tile t-chatpage" id="tile-chat">
    <div class="tile-head"><h2>Chat with Muse</h2><span class="tag">direct</span></div>
    <div class="tile-body">
      <div class="coord-list scroll" id="chatList" style="flex:1;overflow-y:auto;min-height:160px"><div class="empty">Message your agent from here — replies land in this thread.</div></div>
      <div class="ctl-row">
        <div class="chat-to" id="chatTo">
          <button type="button" class="to-chip active" data-to="agent">Agent</button>
          <button type="button" class="to-chip" data-to="all">Everyone</button>
        </div>
        <div class="chat-input-row"><input type="text" id="chatText" placeholder="Type a message to Muse…" style="flex:1">
        <button class="btn primary sm" id="chatSend">Send</button></div>
      </div>
    </div>
  </section>
    </div>
  </section>

  <section class="page" id="page-activity" data-page="activity">
    <div class="wall wall-single">
<section class="tile t-feed" id="tile-feed">
    <div class="tile-head"><h2>Activity</h2><span class="tag" id="feedCount">—</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="feed-tools">
        <input type="search" id="search" placeholder="Filter activity…  ( / to focus )">
        <button class="chip active" data-kind="all">All</button>
        <button class="chip" data-kind="write">Writes</button>
        <button class="chip" data-kind="exec">Commands</button>
        <button class="chip" data-kind="read">Reads</button>
        <button class="chip" data-kind="ls">Lists</button>
        <button class="btn sm" id="clearBtn">Clear</button>
        <button class="btn sm" id="pauseBtn">❚❚ Pause</button>
        <span class="hint" id="feedUpdated" style="margin-left:auto">—</span>
      </div>
      <div class="feed" id="feed"><div class="empty">Waiting for activity…</div></div>
    </div>
  </section>
    </div>
  </section>

  <section class="page" id="page-console" data-page="console">
    <div class="wall wall-single">
<section class="tile t-term" id="tile-term">
    <div class="tile-head"><h2>Console</h2><span class="tag">cmd · live</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="term-out" id="consoleOut"><div class="cdim">Muse Automator console — type a command below. ↑ / ↓ for history.</div></div>
      <div class="term-in"><span class="prompt">$</span><input id="consoleInput" type="text" placeholder="run a command on this computer…" autocomplete="off" spellcheck="false"><span class="cursor"></span></div>
      <div class="btnrow">
        <button class="btn primary sm" id="consoleRun">Run</button>
        <button class="btn sm" id="consoleClear">Clear output</button>
        <button class="btn sm" id="consoleCopy">Copy output</button>
      </div>
    </div>
  </section>
    </div>
  </section>

  <section class="page" id="page-processes" data-page="processes">
    <div class="wall wall-single">
<section class="tile t-wide" id="tile-proc">
    <div class="tile-head"><h2>Processes</h2><span class="tag" id="procCountLabel">—</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="toolbar">
        <input type="search" id="procSearch" placeholder="Search processes…">
        <button class="btn sm" id="procRefresh">Refresh</button>
        <label class="checkrow" style="font-size:12px"><input type="checkbox" id="procAuto" checked> auto-refresh</label>
        <span class="count" id="procCount">—</span>
      </div>
      <table>
        <thead><tr>
          <th class="sortable" data-sort="pid">PID ↕</th>
          <th class="sortable" data-sort="name">Name ↕</th>
          <th class="sortable" data-sort="cpu" style="text-align:right">CPU % ↕</th>
          <th class="sortable" data-sort="mem_mb" style="text-align:right">Memory ↕</th>
          <th></th>
        </tr></thead>
        <tbody id="procBody"><tr><td colspan="5" class="empty">Loading…</td></tr></tbody>
      </table>
    </div>
  </section>
    </div>
  </section>

  <section class="page" id="page-files" data-page="files">
    <div class="wall wall-single">
<section class="tile t-wide" id="tile-files">
    <div class="tile-head"><h2>Files</h2><span class="tag" id="fileStatus">—</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <div class="toolbar">
        <div class="crumbs" id="crumbs"></div>
        <input type="search" id="fileSearch" placeholder="Filter this folder…">
        <button class="btn sm" id="filesRefreshBtn">Refresh</button>
        <button class="btn sm" id="newFolderBtn">+ Folder</button>
        <button class="btn sm" id="newFileBtn">+ File</button>
        <button class="btn sm" id="uploadBtn">Upload</button>
        <input type="file" id="uploadInput" multiple hidden>
      </div>
      <div class="toolbar" style="margin-top:-4px">
        <button class="btn sm" data-quick=".">Bridge folder</button>
        <button class="btn sm" data-quick="C:\Users">Users</button>
        <button class="btn sm" data-quick="C:\">C:\</button>
        <span class="hint">Text files only for upload · binary files use Download.</span>
      </div>
      <div id="filelist"><div class="empty">Loading…</div></div>
      <div id="preview" hidden>
        <div class="preview-head"><b id="previewPath">—</b><button class="btn sm" id="previewClose">Close</button></div>
        <div class="preview" id="previewBody"></div>
      </div>
    </div>
  </section>
    </div>
  </section>

  <section class="page" id="page-ui" data-page="ui">
    <div class="wall wall-single">
<section class="tile t-ui" id="tile-ui">
    <div class="tile-head"><h2>UI Automation</h2><span class="tag" id="uiTag">agent-desktop</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body scroll">
      <p class="ui-intro">Control your laptop screen from here — open apps, type, press keys, and see what's open.</p>
      <div id="uiStatus"><div class="empty">Checking agent-desktop…</div></div>
      <div class="ui-simple">
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9678;</span><div><b>See what's on screen</b><span>Look at the open windows and tap anything in them to click it.</span></div></div>
          <div class="btnrow"><button class="btn primary" id="uiSimpleSnap">Look at the screen</button></div>
          <div class="ui-plain" id="uiSnapPlain"><div class="empty">Nothing checked yet.</div></div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9656;</span><div><b>Open an app</b><span>Start a program on the laptop.</span></div></div>
          <div class="ui-inline"><input type="text" id="uiSimpleApp" placeholder="notepad" autocomplete="off" spellcheck="false"><button class="btn primary" id="uiSimpleLaunch">Open</button></div>
          <div class="hint">Try notepad, calc, or the full path to a program.</div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9000;</span><div><b>Type text</b><span>Type into whatever window is focused on the laptop.</span></div></div>
          <div class="ui-inline"><input type="text" id="uiSimpleType" placeholder="Type here…" autocomplete="off" spellcheck="false"><button class="btn primary" id="uiSimpleTypeBtn">Type it</button></div>
          <div class="hint">Click the window on the laptop first, then type here.</div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#8629;</span><div><b>Press a key</b><span>Send one key to the focused window.</span></div></div>
          <div class="ui-inline"><select id="uiSimpleKey">
            <option value="Enter">Enter</option>
            <option value="Tab">Tab</option>
            <option value="Escape">Escape</option>
            <option value="Backspace">Backspace</option>
            <option value="Space">Space</option>
            <option value="ArrowUp">Up arrow</option>
            <option value="ArrowDown">Down arrow</option>
            <option value="ArrowLeft">Left arrow</option>
            <option value="ArrowRight">Right arrow</option>
            <option value="Control+c">Ctrl+C (copy)</option>
            <option value="Control+v">Ctrl+V (paste)</option>
            <option value="Alt+Tab">Alt+Tab (switch window)</option>
          </select><button class="btn primary" id="uiSimpleKeyBtn">Press</button></div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9638;</span><div><b>List open windows</b><span>See every open window and bring one forward.</span></div></div>
          <div class="btnrow"><button class="btn primary" id="uiSimpleWins">List open windows</button></div>
          <div class="ui-plain" id="uiWinsPlain"><div class="empty">Nothing listed yet.</div></div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#10022;</span><div><b>Show the control indicator</b><span>Flash the glowing frame on the laptop screen so you can see Muse is in control.</span></div></div>
          <div class="btnrow"><button class="btn primary" id="uiSimpleGlow">Show for 10 seconds</button><button class="btn sm" id="uiSimpleGlowOff">Turn it off</button></div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9635;</span><div><b>Screenshot</b><span>Capture the laptop screen and preview it here.</span></div></div>
          <div class="btnrow"><button class="btn primary" id="uiShotBtn">Take screenshot</button></div>
          <img id="uiShotImg" alt="Laptop screenshot" style="display:none;width:100%;border-radius:14px;border:1px solid var(--line)">
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9986;</span><div><b>Clipboard</b><span>Read or set the laptop clipboard.</span></div></div>
          <div class="ui-inline"><input type="text" id="uiClipText" placeholder="Clipboard text…" autocomplete="off" spellcheck="false"></div>
          <div class="btnrow"><button class="btn primary" id="uiClipGet">Read clipboard</button><button class="btn" id="uiClipSet">Set clipboard</button></div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9654;</span><div><b>Media keys</b><span>Control whatever is playing on the laptop.</span></div></div>
          <div class="btnrow">
            <button class="btn" data-media="prev">Previous</button>
            <button class="btn primary" data-media="play_pause">Play / Pause</button>
            <button class="btn" data-media="next">Next</button>
            <button class="btn" data-media="stop">Stop</button>
          </div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9889;</span><div><b>Quick launch</b><span>One tap opens these on the laptop.</span></div></div>
          <div class="btnrow" id="uiQuickLaunch">
            <button class="btn sm" data-app="notepad">Notepad</button>
            <button class="btn sm" data-app="calc">Calculator</button>
            <button class="btn sm" data-app="explorer">Explorer</button>
            <button class="btn sm" data-app="chrome">Chrome</button>
            <button class="btn sm" data-app="ms-settings:">Settings</button>
            <button class="btn sm" data-app="taskmgr">Task Manager</button>
          </div>
        </div>
        <div class="ui-card">
          <div class="ui-card-head"><span class="ui-card-ico">&#9638;</span><div><b>Windows (live)</b><span>Every open window — tap Focus to bring it forward.</span></div></div>
          <div class="btnrow"><button class="btn primary" id="uiWinsLive">Refresh windows</button></div>
          <div class="ui-plain" id="uiWinsLiveList"><div class="empty">Not loaded yet.</div></div>
        </div>
      </div>
      <div class="ui-say" id="uiSay">Nothing done yet.</div>
      <details class="ui-details">
        <summary>Details — the full technical result</summary>
        <pre class="result" id="uiResult">No UI action run yet.</pre>
      </details>
      <details class="ui-adv">
        <summary>Advanced — the full action form, only if you need a specific action</summary>
        <div class="ui-grid">
          <div><label>Action</label><select id="uiAction"></select></div>
          <div><label>Ref (from snapshot)</label><input type="text" id="uiRef" placeholder="@abc123:e4" autocomplete="off" spellcheck="false"></div>
          <div><label>Text / keys</label><input type="text" id="uiText" placeholder="text to type, or key combo" autocomplete="off" spellcheck="false"></div>
          <div><label>App</label><input type="text" id="uiApp" placeholder="notepad.exe" autocomplete="off" spellcheck="false"></div>
          <div><label>Window id</label><input type="text" id="uiWindow" placeholder="optional" autocomplete="off" spellcheck="false"></div>
          <div><label>Extra args (JSON list)</label><input type="text" id="uiArgs" placeholder='["--headed"]' autocomplete="off" spellcheck="false"><div class="field-hint" id="uiArgsHint"></div></div>
        </div>
        <div class="checkrow">
          <label><input type="checkbox" id="uiHeaded"> headed</label>
          <label><input type="checkbox" id="uiForce"> force</label>
        </div>
        <div class="btnrow">
          <button class="btn primary" id="uiRun">Run action</button>
          <button class="btn sm" id="uiSnapBtn">Snapshot</button>
          <button class="btn sm" id="uiWinsBtn">List windows</button>
          <button class="btn sm" id="uiAppsBtn">List apps</button>
          <button class="btn sm" id="uiLaunchBtn">Launch app…</button>
          <button class="btn sm" id="uiGlowBtn">Glow 10s</button>
          <button class="btn sm" id="uiGlowOffBtn">Glow off</button>
        </div>
        <div id="uiRefs"></div>
      </details>
    </div>
  </section>
    </div>
  </section>

  <section class="page" id="page-bridge" data-page="bridge">
    <div class="wall">
  <section class="tile t-bid" id="tile-bridge2">
    <div class="tile-head"><h2>Bridge</h2><span class="tag" id="br2Badge"><span class="badge nom">Nominal</span></span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="kv">
        <b>Version</b><span id="br2Version">—</span>
        <b>Port</b><span id="br2Port">—</span>
        <b>Host</b><span id="br2Host">—</span>
        <b>User</b><span id="br2User">—</span>
        <b>Python</b><span id="br2Python">—</span>
        <b>Uptime</b><span id="br2Uptime">—</span>
      </div>
      <div>
        <div class="hint" style="margin-bottom:4px">Token</div>
        <div style="display:flex;gap:8px;align-items:center">
          <code class="mono" id="br2Token" style="font-size:14px">••••</code>
          <button class="btn sm" id="br2CopyToken">Copy token</button>
        </div>
      </div>
      <div>
        <div class="hint" style="margin-bottom:4px">Dashboard link</div>
        <div style="display:flex;gap:8px;align-items:center">
          <code class="mono" id="br2Link" style="font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1">—</code>
          <button class="btn sm" id="br2CopyLink">Copy</button>
        </div>
      </div>
      <div class="statusline" id="br2Status">Bridge identity, mirrored from the Overview tile.</div>
    </div>
  </section>

  <section class="tile t-bctrl" id="tile-bridge-ctrl">
    <div class="tile-head"><h2>Bridge controls</h2><span class="tag">actions</span><button class="xbtn" data-expand title="Expand tile">⤢</button></div>
    <div class="tile-body">
      <div class="btnrow">
        <button class="btn primary" id="brRestartBtn"><span class="ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg></span> Restart bridge</button>
        <button class="btn danger" id="brStopBtn">&#9167; Stop bridge</button>
        <button class="btn" id="brOpenFolderBtn">Open bridge folder</button>
      </div>
      <div class="statusline" id="brCtrlStatus">Restart reconnects on its own. Stop stays down until next logon.</div>
      <div class="hint">Restart and Stop use the same mechanism as the action tiles. Stop also kills the watchdog loop, so the bridge stays down until the next logon.</div>
      <label style="display:flex;gap:10px;align-items:center;cursor:pointer;margin-top:12px">
        <input type="checkbox" id="brAutostartChk" style="width:18px;height:18px;accent-color:var(--accent)">
        <span><b>Start on login</b></span>
      </label>
      <div class="statusline" id="brAutostartStatus">Checking autostart…</div>
    </div>
  </section>
    </div>
  </section>
</div>
</div><!-- /main -->

<!-- ================= command palette ================= -->
<div class="palette-back" id="paletteBack">
  <div class="palette" role="dialog" aria-label="Command palette">
    <input id="paletteInput" type="text" placeholder="Type a command or search…" autocomplete="off" spellcheck="false">
    <div class="plist" id="paletteList"></div>
    <div class="pfoot"><span>↵ run</span><span>↑↓ navigate</span><span>esc close</span></div>
  </div>
</div>

<!-- ================= toasts ================= -->
<div class="toasts" id="toasts" aria-live="polite"></div>

<script>
const qs = new URLSearchParams(location.search);
const TOKEN = qs.get("token") || "";
const HDR = { "X-Token": TOKEN, "X-Agent": "dashboard" };
const esc = s => String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
const fmtBytes = n => n < 1024 ? n + " B" : n < 1048576 ? (n/1024).toFixed(1) + " KB" : n < 1073741824 ? (n/1048576).toFixed(1) + " MB" : (n/1073741824).toFixed(2) + " GB";
const fmtUptime = s => {
  if (s == null) return "—";
  const d = Math.floor(s/86400), h = Math.floor(s%86400/3600), m = Math.floor(s%3600/60);
  return (d ? d + "d " : "") + (h ? h + "h " : "") + m + "m";
};
async function api(path, opts) {
  const o = opts || {};
  o.headers = Object.assign({}, HDR, o.headers || {});
  const r = await fetch(path, o);
  const t = await r.text();
  let j = null;
  try { j = JSON.parse(t); } catch (e) {}
  return { status: r.status, ok: r.ok, json: j, text: t };
}
function copyText(t, btn, toastMsg) {
  navigator.clipboard.writeText(t).then(() => {
    if (toastMsg) toast(toastMsg, "success");
    if (!btn) return;
    const old = btn.textContent;
    btn.textContent = "✓ Copied";
    btn.classList.add("copied");
    setTimeout(() => { btn.textContent = old; btn.classList.remove("copied"); }, 1400);
  }).catch(() => {
    if (btn) btn.textContent = "copy failed";
    if (toastMsg) toast("Copy failed", "error");
  });
}
const $ = id => document.getElementById(id);

/* ---------------- theme (persisted) ---------------- */
const root = document.documentElement;
function setTheme(t) {
  root.dataset.theme = t;
  try { localStorage.setItem("bridge-theme", t); } catch (e) {}
  const lbl = $("sideThemeLabel");
  if (lbl) lbl.textContent = t === "dark" ? "Light mode" : "Dark mode";
}
try {
  const saved = localStorage.getItem("bridge-theme");
  if (saved === "light" || saved === "dark") setTheme(saved); else setTheme("dark");
} catch (e) { setTheme("dark"); }


/* ---------------- clock + uptime ---------------- */
function tickClock() {
  $("clock").textContent = new Date().toTimeString().slice(0, 8);
}
setInterval(tickClock, 1000); tickClock();

/* ---------------- tile expand ---------------- */
document.querySelectorAll("[data-expand]").forEach(b => b.onclick = e => {
  e.stopPropagation();
  const tile = b.closest(".tile");
  tile.classList.toggle("expanded");
  b.textContent = tile.classList.contains("expanded") ? "⤡" : "⤢";
  tile.classList.remove("pop");
  void tile.offsetWidth;
  tile.classList.add("pop");
});
const TILE_PAGE = { "tile-hero": "overview", "tile-gauges": "overview", "tile-bridge": "overview", "tile-sys": "overview",
  "tile-agents": "overview", "tile-mail": "overview", "tile-locks": "overview",
  "actRestart": "overview", "actStop": "overview", "actSnapshot": "overview", "actLaunch": "overview", "actWindows": "overview", "actGlow": "overview",
  "tile-feed": "activity", "tile-term": "console", "tile-proc": "processes", "tile-files": "files", "tile-ui": "ui",
  "tile-bridge2": "bridge", "tile-bridge-ctrl": "bridge" };
function flashTile(id) {
  const t = $(id);
  if (!t) return;
  const pg = TILE_PAGE[id];
  if (pg) showPage(pg, { push: true });
  t.scrollIntoView({ behavior: "smooth", block: "center" });
  t.classList.add("flash");
  setTimeout(() => t.classList.remove("flash"), 1600);
}

/* ---------------- pages (one section per page) ---------------- */
const PAGES = ["overview", "chat", "activity", "console", "processes", "files", "ui", "bridge"];
function showPage(name, opts) {
  opts = opts || {};
  if (PAGES.indexOf(name) < 0) name = "overview";
  document.querySelectorAll(".page").forEach(p => p.classList.toggle("active", p.dataset.page === name));
  document.querySelectorAll(".snav").forEach(b => b.classList.toggle("active", b.dataset.page === name));
  if (opts.push) { if (location.hash !== "#" + name) history.pushState(null, "", "#" + name); }
  else { if (location.hash !== "#" + name) history.replaceState(null, "", "#" + name); }
  window.scrollTo(0, 0);
}
function showPageFromHash() {
  const h = (location.hash || "").replace("#", "");
  showPage(PAGES.indexOf(h) >= 0 ? h : "overview");
}
window.addEventListener("hashchange", () => showPageFromHash());

/* ---------------- command palette (Ctrl+K) ---------------- */
const COMMANDS = [
  { group: "Go to", label: "Go to Overview", hint: "page", run: () => showPage("overview", { push: true }) },
  { group: "Go to", label: "Go to Chat with Muse", hint: "page", run: () => { showPage("chat", { push: true }); refreshChat(); } },
  { group: "Go to", label: "Go to Activity feed", hint: "page", run: () => { showPage("activity", { push: true }); flashTile("tile-feed"); } },
  { group: "Go to", label: "Go to Console", hint: "page", run: () => { showPage("console", { push: true }); flashTile("tile-term"); $("consoleInput").focus(); } },
  { group: "Go to", label: "Go to Files", hint: "page", run: () => { showPage("files", { push: true }); flashTile("tile-files"); if (!filesLoaded) browse("."); } },
  { group: "Go to", label: "Go to Processes", hint: "page", run: () => { showPage("processes", { push: true }); flashTile("tile-proc"); refreshProcesses(); } },
  { group: "Go to", label: "Go to UI Automation", hint: "page", run: () => { showPage("ui", { push: true }); flashTile("tile-ui"); refreshUiStatus(); } },
  { group: "Go to", label: "Go to Bridge", hint: "page", run: () => { showPage("bridge", { push: true }); refreshBridge(); refreshAutostart(); } },
  { group: "Go to", label: "Go to System stats", hint: "page", run: () => { showPage("overview", { push: true }); flashTile("tile-hero"); } },
  { group: "Go to", label: "Go to Agents", hint: "coordination", run: () => { showPage("overview", { push: true }); flashTile("tile-agents"); refreshCoordination(); } },
  { group: "Go to", label: "Go to Mailbox", hint: "coordination", run: () => { showPage("overview", { push: true }); flashTile("tile-mail"); refreshCoordination(); } },
  { group: "Go to", label: "Go to Locks", hint: "coordination", run: () => { showPage("overview", { push: true }); flashTile("tile-locks"); refreshCoordination(); } },
  { group: "Actions", label: "Restart bridge", hint: "bridge", run: () => restartBridge() },
  { group: "Actions", label: "Stop bridge", hint: "bridge", run: () => stopBridge() },
  { group: "Actions", label: "Open bridge folder", hint: "bridge", run: () => openBridgeFolder() },
  { group: "Actions", label: "Copy dashboard link", hint: "bridge", run: () => copyText(location.origin + location.pathname + "?token=" + TOKEN) },
  { group: "Actions", label: "Copy token", hint: "bridge", run: () => copyText(TOKEN) },
  { group: "Actions", label: "Clear activity feed", hint: "feed", run: () => clearActivity() },
  { group: "Actions", label: "Take UI snapshot", hint: "ui", run: () => runUiAction({ action: "snapshot" }) },
  { group: "Actions", label: "List windows", hint: "ui", run: () => runUiAction({ action: "list-windows" }) },
  { group: "Actions", label: "List apps", hint: "ui", run: () => runUiAction({ action: "list-apps" }) },
  { group: "Actions", label: "Launch app…", hint: "ui", run: () => $("uiLaunchBtn").click() },
  { group: "Actions", label: "Glow test (10s)", hint: "ui", run: () => glowTest(10) },
  { group: "Actions", label: "Glow off", hint: "ui", run: () => glowOff() },
  { group: "Actions", label: "Refresh processes", hint: "system", run: () => refreshProcesses() },
  { group: "Actions", label: "Refresh system", hint: "system", run: () => refreshSystem() },
  { group: "Actions", label: "Toggle theme", hint: "view", run: () => $("sideThemeToggle").click() }
];
function fuzzyScore(q, s) {
  q = q.toLowerCase(); s = s.toLowerCase();
  if (!q) return 1;
  let qi = 0, score = 0, last = -2;
  for (let i = 0; i < s.length && qi < q.length; i++) {
    if (s[i] === q[qi]) { score += (i === last + 1) ? 2 : 1; last = i; qi++; }
  }
  return qi === q.length ? score : 0;
}
let palSel = 0, palItems = [];
function renderPalette() {
  const q = $("paletteInput").value.trim();
  const scored = COMMANDS.map(c => ({ c, s: fuzzyScore(q, c.label) }))
    .filter(x => x.s > 0).sort((a, b) => b.s - a.s);
  palItems = scored.map(x => x.c);
  palSel = 0;
  const list = $("paletteList");
  if (!palItems.length) { list.innerHTML = '<div class="empty">No matching command.</div>'; return; }
  let html = "", lastGroup = "";
  palItems.forEach((c, i) => {
    if (c.group !== lastGroup) { html += '<div class="pgroup">' + esc(c.group) + "</div>"; lastGroup = c.group; }
    html += '<div class="prow' + (i === palSel ? " sel" : "") + '" data-i="' + i + '">' +
      "<span>" + esc(c.label) + '</span><span class="hint">' + esc(c.hint) + "</span></div>";
  });
  list.innerHTML = html;
}
function openPalette() {
  $("paletteBack").classList.add("open");
  $("paletteInput").value = "";
  renderPalette();
  $("paletteInput").focus();
}
function closePalette() { $("paletteBack").classList.remove("open"); }
$("paletteBtn").onclick = openPalette;
$("paletteBack").addEventListener("click", e => { if (e.target === $("paletteBack")) closePalette(); });
$("paletteInput").addEventListener("input", renderPalette);
$("paletteInput").addEventListener("keydown", e => {
  if (e.key === "ArrowDown") { e.preventDefault(); palSel = Math.min(palSel + 1, palItems.length - 1); renderPaletteSel(); }
  else if (e.key === "ArrowUp") { e.preventDefault(); palSel = Math.max(palSel - 1, 0); renderPaletteSel(); }
  else if (e.key === "Enter") {
    if (palItems[palSel]) { closePalette(); palItems[palSel].run(); }
  } else if (e.key === "Escape") closePalette();
});
function renderPaletteSel() {
  document.querySelectorAll("#paletteList .prow").forEach((el, i) => el.classList.toggle("sel", i === palSel));
}
$("paletteList").addEventListener("click", e => {
  const row = e.target.closest(".prow");
  if (!row) return;
  const c = palItems[parseInt(row.dataset.i, 10)];
  if (c) { closePalette(); c.run(); }
});
document.addEventListener("keydown", e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); }
  else if (e.key === "Escape") closePalette();
  else if (e.key === "/" && document.activeElement.tagName !== "INPUT" && document.activeElement.tagName !== "TEXTAREA") {
    e.preventDefault();
    $("search").focus();
  }
});

/* ---------------- activity feed (log stream) ---------------- */
let paused = false;
const lastIds = new Set();
const entryById = {};
let kindFilter = "all", textFilter = "";
function diffHtml(parts) {
  let h = '<pre class="diff">';
  for (const [k, t] of parts) {
    if (k === "newfile") { h += '<span class="add">new file</span>\n'; continue; }
    if (k === "same") { h += '<span class="ctx">no changes</span>'; continue; }
    const cls = k === "add" ? "add" : k === "del" ? "del" : k === "hunk" ? "hunk" : "ctx";
    h += '<span class="' + cls + '">' + esc(t) + "</span>\n";
  }
  return h + "</pre>";
}
function collapsible(cls, text) {
  const lines = text.split("\n");
  if (lines.length <= 25) return '<pre class="' + cls + '">' + esc(text) + "</pre>";
  const id = "x" + Math.random().toString(36).slice(2);
  const head = esc(lines.slice(0, 25).join("\n"));
  const tail = esc(lines.slice(25).join("\n"));
  return '<pre class="' + cls + '">' + head + '<span id="' + id + '" hidden>\n' + tail +
    '</span></pre><button class="more" data-target="' + id + '" data-n="' + (lines.length - 25) +
    '">show ' + (lines.length - 25) + " more lines</button>";
}
function copyBtn(text) {
  return '<button class="copybtn" data-copy="' + esc(text).replace(/"/g, "&quot;") + '">copy</button>';
}
function evHtml(e) {
  let body = "";
  if (e.kind === "write") {
    body = '<div class="path">' + esc(e.title) + copyBtn(e.title) + "</div>" + diffHtml(e.diff || []) +
      '<div class="dstat">+' + e.adds + " / -" + e.dels + "</div>";
  } else if (e.kind === "exec") {
    body = '<div class="path">$ ' + esc(e.title) + copyBtn(e.title) + "</div>";
    if (e.output_lines && e.output_lines.length)
      body += collapsible("out", e.output_lines.join("\n"));
    if (e.error_lines && e.error_lines.length)
      body += '<pre class="out"><span style="color:var(--bad)">' + esc(e.error_lines.join("\n")) + "</span></pre>";
  } else if (e.kind === "read") {
    const pv = (e.preview_lines || []).map((l, i) => (i + 1) + " | " + l).join("\n");
    body = '<div class="path">' + esc(e.title) + copyBtn(e.title) + "</div>" +
      (pv ? collapsible("out", pv) : "");
  } else if (e.kind === "ls") {
    body = '<div class="path">' + esc(e.title) + copyBtn(e.title) + "</div>" +
      '<div class="dstat">' + esc((e.entries || []).map(x => (x[1] ? "▸ " : "· ") + x[0]).join("   ")) + "</div>";
  } else if (e.kind === "denied") {
    body = '<span style="color:var(--bad)">Bad token, denied.</span>';
  } else {
    body = '<div class="path">' + esc(e.title || e.kind) + "</div>";
  }
  const okCls = e.ok ? "ok" : "bad";
  const okTxt = e.ok ? "OK" : "FAILED";
  return '<div class="ev" data-eid="' + e.id + '"><div class="ev-head">' +
    '<span class="m ' + e.method + '">' + esc(e.method) + '</span><span>' + esc(e.endpoint) + '</span>' +
    '<span>#' + String(e.id).padStart(3, "0") + '</span><span>' + esc(e.time) + '</span>' +
    '<span class="' + okCls + '" style="margin-left:auto">' + okTxt + "</span></div>" +
    body + '<div class="dstat">' + esc(e.result_extra || "") + "</div></div>";
}
function evVisible(e) {
  if (kindFilter !== "all" && e.kind !== kindFilter) return false;
  if (textFilter) {
    const hay = ((e.title || "") + " " + (e.output_lines || []).join(" ") + " " +
                 (e.error_lines || []).join(" ")).toLowerCase();
    if (!hay.includes(textFilter)) return false;
  }
  return true;
}
function applyFilters() {
  document.querySelectorAll("#feed .ev").forEach(el => {
    const e = entryById[el.dataset.eid];
    el.style.display = (!e || evVisible(e)) ? "" : "none";
  });
  const n = Object.values(entryById).filter(evVisible).length;
  $("feedCount").textContent = n + " shown · " + Object.keys(entryById).length + " total";
}
$("search").addEventListener("input", e => { textFilter = e.target.value.toLowerCase(); applyFilters(); });
document.querySelectorAll("[data-kind]").forEach(b => b.onclick = () => {
  document.querySelectorAll("[data-kind]").forEach(x => x.classList.remove("active"));
  b.classList.add("active");
  kindFilter = b.dataset.kind;
  applyFilters();
});
async function clearActivity() {
  if (!confirm("Clear the activity feed?")) return;
  await fetch("api/clear?token=" + encodeURIComponent(TOKEN), { method: "POST" });
  $("feed").innerHTML = '<div class="empty">Feed cleared.<br>New activity will appear here.</div>';
  lastIds.clear();
  for (const k in entryById) delete entryById[k];
  applyFilters();
  toast("Activity cleared", "success");
}
$("clearBtn").onclick = clearActivity;
$("pauseBtn").onclick = e => {
  paused = !paused;
  e.currentTarget.textContent = paused ? "▶ Resume" : "❚❚ Pause";
};
$("feed").addEventListener("click", e => {
  const m = e.target.closest(".more");
  if (m) {
    const t = document.getElementById(m.dataset.target);
    const opening = t.hidden;
    t.hidden = !opening;
    m.textContent = opening ? "show less" : "show " + m.dataset.n + " more lines";
    return;
  }
  const c = e.target.closest(".copybtn");
  if (c) {
    navigator.clipboard.writeText(c.dataset.copy).catch(() => {});
    c.textContent = "✓ Copied";
    c.classList.add("copied");
    setTimeout(() => { c.textContent = "copy"; c.classList.remove("copied"); }, 1400);
  }
});
async function tick() {
  if (paused) return;
  try {
    const r = await fetch("api/activity?token=" + encodeURIComponent(TOKEN));
    const j = await r.json();
    const s = j.stats;
    $("feedCount").textContent = "req " + s.requests + " · wr " + s.write + " · exec " + s.exec + " · rd " + s.read;
    const feed = $("feed");
    const items = (j.activity || []).slice().reverse();
    if (!items.length) return;
    if (!lastIds.size) feed.innerHTML = "";
    let html = "";
    for (const e of items) {
      if (lastIds.has(e.id)) continue;
      lastIds.add(e.id);
      entryById[e.id] = e;
      html = evHtml(e) + html;
    }
    if (html) {
      feed.insertAdjacentHTML("afterbegin", html);
      applyFilters();
      const ft = $("tile-feed");
      ft.classList.remove("feed-pulse");
      void ft.offsetWidth;
      ft.classList.add("feed-pulse");
      $("feedUpdated").textContent = "updated " + new Date().toTimeString().slice(0, 8);
    }
  } catch (err) { /* keep trying */ }
}
setInterval(tick, 2000); tick();
document.addEventListener("visibilitychange", () => { if (!document.hidden) tick(); });

/* ---------------- system sampler (shared, 3s) ---------------- */
const cpuHist = [], memHist = [];
const HIST_MAX = 60;
let lastSys = null;
function ringSet(id, pct) {
  const el = $(id);
  if (!el) return;
  const C = 201;
  el.style.strokeDashoffset = C - (Math.max(0, Math.min(100, pct)) / 100) * C;
  el.classList.toggle("warn", pct >= 70 && pct < 90);
  el.classList.toggle("bad", pct >= 90);
}
function drawChart(canvas) {
  if (!canvas) return;
  /* v2.10.1: size the backing store to the displayed size x devicePixelRatio.
     The old fixed 640x120 canvas was CSS-stretched across the tile, which
     is why the graph looked blurry/low-quality (Boss, 19 Dec 2026). */
  const dpr = Math.min(3, window.devicePixelRatio || 1);
  const cw = canvas.clientWidth, ch = canvas.clientHeight;
  if (!cw || !ch) return;
  const bw = Math.round(cw * dpr), bh = Math.round(ch * dpr);
  if (canvas.width !== bw || canvas.height !== bh) {
    canvas.width = bw; canvas.height = bh;
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const W = cw, H = ch;
  ctx.clearRect(0, 0, W, H);
  const dark = root.dataset.theme === "dark";
  ctx.strokeStyle = dark ? "rgba(255,255,255,.07)" : "rgba(15,23,42,.09)";
  ctx.lineWidth = 1;
  for (let g = 1; g < 4; g++) {
    const y = Math.round(H * g / 4) + 0.5;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
  }
  const pts = data => data.map((v, i) => [
    i / (HIST_MAX - 1) * W,
    H - (Math.max(0, Math.min(100, v)) / 100) * (H - 14) - 7
  ]);
  const trace = p => {
    ctx.beginPath();
    ctx.moveTo(p[0][0], p[0][1]);
    for (let i = 1; i < p.length - 1; i++) {
      const mx = (p[i][0] + p[i + 1][0]) / 2;
      const my = (p[i][1] + p[i + 1][1]) / 2;
      ctx.quadraticCurveTo(p[i][0], p[i][1], mx, my);
    }
    ctx.lineTo(p[p.length - 1][0], p[p.length - 1][1]);
  };
  const series = (data, color, fill) => {
    if (data.length < 2) return;
    const p = pts(data);
    if (fill) {
      const grad = ctx.createLinearGradient(0, 0, 0, H);
      grad.addColorStop(0, fill);
      grad.addColorStop(1, "rgba(34,211,238,0)");
      trace(p);
      ctx.lineTo(p[p.length - 1][0], H);
      ctx.lineTo(p[0][0], H);
      ctx.closePath();
      ctx.fillStyle = grad;
      ctx.fill();
    }
    trace(p);
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.2;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.shadowColor = color;
    ctx.shadowBlur = fill ? 7 : 0;
    ctx.stroke();
    ctx.shadowBlur = 0;
    const last = p[p.length - 1];
    ctx.beginPath();
    ctx.arc(last[0], last[1], 3.2, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = dark ? "rgba(10,14,24,.9)" : "rgba(255,255,255,.95)";
    ctx.stroke();
  };
  series(memHist, "#7d8ca3", null);
  series(cpuHist, "#22d3ee", "rgba(34,211,238,.20)");
}
function statusBadge(pct) {
  if (pct >= 90) return '<span class="badge crit">CRIT</span>';
  if (pct >= 70) return '<span class="badge caut">CAUT</span>';
  return '<span class="badge nom">Nominal</span>';
}
function updateHero(s) {
  const mem = s.memory || {};
  const cpu = s.cpu_percent != null ? s.cpu_percent : 0;
  const memPct = mem.percent != null ? mem.percent : 0;
  const disk = (s.disks || [])[0];
  const diskPct = disk ? disk.percent : 0;
  tweenNum($("heroCpuV"), cpu, "<small>%</small>");
  $("heroCpuV").classList.toggle("hot", cpu >= 90);
  $("heroCpuS").textContent = "sampled over 0.3s";
  tweenNum($("heroMemV"), memPct, "<small>%</small>");
  $("heroMemV").classList.toggle("hot", memPct >= 90);
  $("heroMemS").textContent = fmtBytes(mem.used || 0) + " / " + fmtBytes(mem.total || 0);
  tweenNum($("heroDiskV"), diskPct, "<small>%</small>");
  $("heroDiskV").classList.toggle("hot", diskPct >= 90);
  $("heroDiskS").textContent = disk ? disk.drive + " · " + fmtBytes(disk.free) + " free" : "no disk data";
  $("heroUpV").textContent = fmtUptime(s.bridge ? s.bridge.uptime_seconds : null);
  $("heroUpS").textContent = "machine " + fmtUptime(s.uptime_seconds);
  $("heroTag").innerHTML = statusBadge(Math.max(cpu, memPct, diskPct));
  $("heroUpdated").textContent = "updated " + new Date().toTimeString().slice(0, 8);
  drawChart($("heroChart"));
  /* gauges */
  ringSet("ringCpu", cpu);
  tweenNum($("gaugeCpuV"), cpu, "%");
  $("gaugeCpuS").textContent = statusBadge(cpu).replace(/<[^>]+>/g, "");
  ringSet("ringMem", memPct);
  tweenNum($("gaugeMemV"), memPct, "%");
  $("gaugeMemS").textContent = fmtBytes(mem.available || 0) + " avail";
  ringSet("ringDisk", diskPct);
  tweenNum($("gaugeDiskV"), diskPct, "%");
  $("gaugeDiskS").textContent = disk ? disk.drive : "—";
  $("gaugeUpV").textContent = fmtUptime(s.uptime_seconds);
  $("gaugeUpS").textContent = "machine";
  const bat = s.battery;
  $("gaugeBatS").textContent = !bat ? "—" : bat.present === false ? "no battery"
    : (bat.percent != null ? bat.percent + "%" : "—") + (bat.charging ? " · charging" : "");
  /* sidebar status — text badge only, no dots */
  $("sideHost").textContent = s.hostname || "—";
  $("sideVer").textContent = "v" + (s.bridge ? s.bridge.version : "—");
  $("sideUptime").textContent = fmtUptime(s.bridge ? s.bridge.uptime_seconds : null);
  const worst = Math.max(cpu, memPct, diskPct);
  const sb = $("sideStatusBadge");
  if (sb) {
    sb.textContent = worst >= 90 ? "Critical" : worst >= 70 ? "Caution" : "Online";
    sb.className = "badge " + (worst >= 90 ? "crit" : worst >= 70 ? "caut" : "nom");
  }
  /* bridge identity tile (+ its mirror on the Bridge page) */
  $("brVersion").textContent = "v" + (s.bridge ? s.bridge.version : "—");
  $("brPort").textContent = s.bridge ? s.bridge.port : "—";
  $("brHost").textContent = s.hostname || "—";
  $("brUser").textContent = s.username || "—";
  $("brPython").textContent = s.python || "—";
  $("brBadge").innerHTML = statusBadge(worst);
  const br2 = $("br2Version");
  if (br2) {
    br2.textContent = $("brVersion").textContent;
    $("br2Port").textContent = $("brPort").textContent;
    $("br2Host").textContent = $("brHost").textContent;
    $("br2User").textContent = $("brUser").textContent;
    $("br2Python").textContent = $("brPython").textContent;
    $("br2Uptime").textContent = fmtUptime(s.bridge ? s.bridge.uptime_seconds : null);
    $("br2Badge").innerHTML = $("brBadge").innerHTML;
  }
  renderSystemPanels(s);
}
function renderSystemPanels(s) {
  const box = $("sysCards");
  const mem = s.memory || {};
  const memPct = mem.percent != null ? mem.percent : 0;
  const disks = (s.disks || []).map(d =>
    '<div style="margin-top:8px"><div class="kv"><b>' + esc(d.drive) + '</b><span>' +
    fmtBytes(d.free) + " free of " + fmtBytes(d.total) + " (" + d.percent + "% used)</span></div>" +
    '<div class="bar" style="margin-top:4px"><i style="width:' + d.percent + '%"></i></div></div>').join("") || '<div class="hint">No disk data.</div>';
  const bat = s.battery;
  const batLine = !bat ? "—" : bat.present === false ? "No battery (desktop / AC only)"
    : (bat.percent != null ? bat.percent + "%" : "—") + (bat.charging ? " · charging" : "") + (bat.ac_power ? " · on AC power" : " · on battery");
  const net = s.network || {};
  box.innerHTML =
    '<div class="kv">' +
    "<b>Hostname</b><span>" + esc(s.hostname || "—") + "</span>" +
    "<b>User</b><span>" + esc(s.username || "—") + "</span>" +
    "<b>Platform</b><span class=\"wrap\">" + esc(s.platform || "—") + "</span>" +
    "<b>Python</b><span>" + esc(s.python || "—") + "</span>" +
    "<b>Uptime</b><span>" + fmtUptime(s.uptime_seconds) + "</span>" +
    "<b>Bridge uptime</b><span>" + fmtUptime(s.bridge ? s.bridge.uptime_seconds : null) + "</span>" +
    "</div>" +
    '<div><div class="hint" style="margin:8px 0 4px">Memory · ' + memPct + '% used</div>' +
    '<div class="kv"><b>Used</b><span>' + fmtBytes(mem.used || 0) + '</span>' +
    "<b>Available</b><span>" + fmtBytes(mem.available || 0) + "</span>" +
    "<b>Total</b><span>" + fmtBytes(mem.total || 0) + "</span></div>" +
    '<div class="bar" style="margin-top:4px"><i style="width:' + memPct + '%"></i></div></div>' +
    '<div><div class="hint" style="margin:8px 0 4px">Disks</div>' + disks + "</div>" +
    '<div class="kv" style="margin-top:8px"><b>Battery</b><span class="wrap">' + esc(batLine) + "</span>" +
    "<b>Primary IP</b><span>" + esc(net.primary_ip || "—") + "</span>" +
    "<b>Addresses</b><span class=\"wrap\">" + esc((net.addresses || []).join(", ") || "—") + "</span></div>";
  $("sysUpdated").textContent = "updated " + new Date().toTimeString().slice(0, 8);
}
async function sampleSystem() {
  if (paused || document.hidden) return;
  try {
    const { json: s } = await api("api/system");
    if (!s) return;
    lastSys = s;
    cpuHist.push(s.cpu_percent != null ? s.cpu_percent : 0);
    memHist.push(s.memory && s.memory.percent != null ? s.memory.percent : 0);
    if (cpuHist.length > HIST_MAX) cpuHist.shift();
    if (memHist.length > HIST_MAX) memHist.shift();
    updateHero(s);
  } catch (err) { /* keep trying */ }
}
setInterval(sampleSystem, 3000);
sampleSystem();
$("sysRefresh").onclick = () => { setLoading($("sysRefresh"), true, "Refreshing…"); sampleSystem().finally(() => setLoading($("sysRefresh"), false)); };
setInterval(() => { if (!paused && !document.hidden && filesLoaded && curDir) browse(curDir, true); }, 5000);

/* ---------------- coordination tiles: agents / mailbox / locks (v2.7.2) ---------------- */
const AGENT_META = {
  agent: { label: "Agent", color: "#0F766E" },
  dashboard: { label: "Dashboard", color: "#38BDF8" },
  unknown: { label: "Unknown", color: "#6B7280" },
  all: { label: "Everyone", color: "#6B7280" }
};
function agentMeta(name) { return AGENT_META[name] || { label: String(name), color: "#6B7280" }; }
function agentChip(name) {
  const m = agentMeta(name);
  return '<span class="achip"><i style="background:' + m.color + '"></i>' + esc(m.label) + '</span>';
}
function relTime(iso) {
  if (!iso) return "never";
  const t = Date.parse(iso);
  if (isNaN(t)) return "never";
  const s = Math.max(0, Math.floor((Date.now() - t) / 1000));
  if (s < 10) return "just now";
  if (s < 60) return s + "s ago";
  const m = Math.floor(s / 60);
  if (m < 60) return m + "m ago";
  const h = Math.floor(m / 60);
  if (h < 24) return h + "h ago";
  return Math.floor(h / 24) + "d ago";
}
function untilTime(iso) {
  const t = Date.parse(iso);
  if (isNaN(t)) return "";
  const s = Math.floor((t - Date.now()) / 1000);
  if (s <= 0) return "expiring";
  if (s < 60) return "expires in " + s + "s";
  const m = Math.floor(s / 60);
  if (m < 60) return "expires in " + m + "m";
  return "expires in " + Math.floor(m / 60) + "h " + (m % 60) + "m";
}
function shortPath(p) {
  const parts = String(p).split(/[\\/]/).filter(Boolean);
  return parts.length > 3 ? "…/" + parts.slice(-3).join("/") : String(p);
}
function agentsHtml(agents) {
  if (!agents || !agents.length) {
    return '<div class="empty">No agents seen yet. Your agent appears here once it connects.</div>';
  }
  const sorted = agents.slice().sort((a, b) =>
    String(b.last_seen || "").localeCompare(String(a.last_seen || "")));
  return sorted.map(a => {
    const locks = (a.locks || []).length;
    return '<div class="agent-row">' + agentChip(a.agent)
      + (a.unread_mail > 0 ? '<span class="unread-badge">' + a.unread_mail + ' unread</span>' : '')
      + '<span class="meta">last seen <b>' + esc(relTime(a.last_seen)) + '</b> · '
      + (a.requests || 0) + ' requests · ' + locks + (locks === 1 ? ' lock' : ' locks')
      + '</span></div>';
  }).join("");
}
function mailHtml(msgs) {
  if (!msgs || !msgs.length) {
    return '<div class="empty">No messages yet. Agent messages show here.</div>';
  }
  return msgs.map(m => {
    const text = String(m.text || "");
    const shown = text.length > 280 ? text.slice(0, 280) + "…" : text;
    return '<div class="mail-item"><div class="mail-head">'
      + agentChip(m.from) + '<span class="arrow">→</span>' + agentChip(m.to)
      + (m.reply_to ? '<span class="replytag">reply to #' + esc(m.reply_to) + '</span>' : '')
      + '<span class="when" title="' + esc(m.time || "").replace(/"/g, "&quot;") + '">'
      + esc(relTime(m.time)) + '</span></div>'
      + '<div class="mail-text" title="' + esc(text).replace(/"/g, "&quot;") + '">'
      + esc(shown) + '</div></div>';
  }).join("");
}
function locksHtml(locks) {
  if (!locks || !locks.length) return '<div class="empty">No files locked</div>';
  return locks.map(l =>
    '<div class="lock-row"><div class="lpath" title="'
    + esc(l.path).replace(/"/g, "&quot;") + '">' + esc(shortPath(l.path)) + '</div>'
    + '<div class="lmeta">' + agentChip(l.holder)
    + '<span class="lexp">' + esc(untilTime(l.expires_at)) + '</span></div></div>'
  ).join("");
}
let lastMailKey = "";
async function refreshCoordination() {
  if (paused || document.hidden) return;
  try {
    const results = await Promise.all([
      api("api/agents"), api("api/mail?recent=20"), api("api/locks")]);
    const ra = results[0], rm = results[1], rl = results[2];
    if (ra.json && ra.json.agents) {
      $("agentsList").innerHTML = agentsHtml(ra.json.agents);
      $("agentsTag").textContent = ra.json.agents.length
        + (ra.json.agents.length === 1 ? " agent" : " agents");
    }
    if (rm.json && rm.json.messages) {
      const key = rm.json.messages.map(m => m.id).join(",");
      if (key !== lastMailKey) {
        lastMailKey = key;
        $("mailList").innerHTML = mailHtml(rm.json.messages);
      }
      $("mailTag").textContent = rm.json.messages.length
        ? "latest " + rm.json.messages.length : "agent messages";
    }
    if (rl.json && rl.json.locks) {
      $("locksList").innerHTML = locksHtml(rl.json.locks);
      $("locksTag").textContent = rl.json.locks.length
        ? rl.json.locks.length + " held" : "file locks";
    }
  } catch (err) { /* keep trying */ }
}
setInterval(refreshCoordination, 5000);
refreshCoordination();
document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshCoordination(); });
/* ---------------- end coordination tiles ---------------- */
/* ---------------- health + jobs tiles (v2.9) ---------------- */
function healthHtml(h) {
  if (!h) return '<div class="empty">Health unavailable</div>';
  const up = h.uptime_seconds || 0;
  const upText = up < 60 ? up + "s" : up < 3600 ? Math.floor(up/60) + "m"
    : Math.floor(up/3600) + "h " + Math.floor((up%3600)/60) + "m";
  const row = (k, v) => '<div class="agent-row"><span class="meta"><b>'
    + esc(k) + '</b> · ' + esc(v) + '</span></div>';
  return row("Version", h.version || "?") + row("Uptime", upText)
    + row("Machine", h.hostname || "?") + row("Port", h.port || "?")
    + row("Agents", (h.agents || []).join(", ") || "none")
    + row("Jobs", (h.jobs_running || 0) + " running · " + (h.jobs_total || 0) + " total");
}
function jobsHtml(jobs) {
  if (!jobs || !jobs.length) {
    return '<div class="empty">No background jobs yet. Long commands your agent runs show here live.</div>';
  }
  return jobs.slice(0, 20).map(j =>
    '<div class="lock-row"><div class="lpath" title="' + esc(j.cmd).replace(/"/g, "&quot;")
    + '">#' + j.id + ' ' + esc(String(j.cmd).slice(0, 90)) + '</div>'
    + '<div class="lmeta">' + agentChip(j.agent)
    + '<span class="lexp">' + esc(j.status)
    + (j.exit !== null && j.exit !== undefined ? ' · exit ' + j.exit : '')
    + ' · ' + esc(j.started_at || '') + '</span></div></div>').join("");
}
async function refreshHealthJobs() {
  if (paused || document.hidden) return;
  try {
    const results = await Promise.all([api("api/health"), api("api/jobs")]);
    const rh = results[0], rj = results[1];
    if (rh.json && rh.json.ok) {
      $("healthList").innerHTML = healthHtml(rh.json);
      $("healthTag").textContent = "v" + (rh.json.version || "?");
    }
    if (rj.json && rj.json.jobs) {
      $("jobsList").innerHTML = jobsHtml(rj.json.jobs);
      const running = rj.json.jobs.filter(j => j.status === "running").length;
      $("jobsTag").textContent = running ? running + " running" : "background commands";
    }
  } catch (err) { /* keep trying */ }
}
setInterval(refreshHealthJobs, 5000);
refreshHealthJobs();
document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshHealthJobs(); });
/* ---------------- end health + jobs tiles ---------------- */
/* ---------------- controls + machine tiles, UI extras (v2.13) ---------------- */
const postJson = (path, body) => api(path, { method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body || {}) });
let ctlMuted = false;
async function refreshControls() {
  if (paused || document.hidden) return;
  try {
    const [rv, rb, rbat] = await Promise.all([
      api("api/volume"), api("api/brightness"), api("api/battery")]);
    if (rv.json && rv.json.level !== null && rv.json.level !== undefined) {
      if (document.activeElement !== $("ctlVolume")) $("ctlVolume").value = rv.json.level;
      $("ctlVolumeVal").textContent = rv.json.level + "%";
      ctlMuted = !!rv.json.muted;
      $("ctlMute").textContent = ctlMuted ? "Unmute" : "Mute";
    }
    if (rb.json && rb.json.level !== null && rb.json.level !== undefined) {
      if (document.activeElement !== $("ctlBright")) $("ctlBright").value = rb.json.level;
      $("ctlBrightVal").textContent = rb.json.level + "%";
    }
    if (rbat.json && rbat.json.charge !== null && rbat.json.charge !== undefined) {
      $("ctlBattery").textContent = rbat.json.charge + "%"
        + (rbat.json.status === 2 ? " · plugged in" : " · on battery");
    }
  } catch (err) { /* keep trying */ }
}
async function refreshMachine() {
  if (paused || document.hidden) return;
  try {
    const [rn, rd, ri, rf] = await Promise.all([
      api("api/network"), api("api/drives"), api("api/idle"), api("api/foreground")]);
    const rows = [];
    const row = (k, v) => rows.push('<div class="agent-row"><span class="meta"><b>'
      + esc(k) + '</b> · ' + esc(v) + '</span></div>');
    if (rn.json && rn.json.wifi) row("Wi-Fi", rn.json.wifi.ssid + " · " + (rn.json.wifi.signal || ""));
    if (rn.json && rn.json.interfaces) {
      const ts = rn.json.interfaces.find(i => /tailscale/i.test(i.name));
      if (ts) row("Tailscale", ts.addresses.join(", "));
    }
    if (rd.json && rd.json.drives) rd.json.drives.forEach(d => {
      if (d.size) row("Drive " + d.drive, fmtBytes(d.free) + " free of " + fmtBytes(d.size));
    });
    if (rf.json && rf.json.title) row("Foreground", rf.json.title);
    if (ri.json && ri.json.idle_seconds !== null && ri.json.idle_seconds !== undefined)
      row("Idle", ri.json.idle_seconds + "s since last input");
    if (rows.length) $("machineList").innerHTML = rows.join("");
  } catch (err) { /* keep trying */ }
}
setInterval(refreshControls, 8000); refreshControls();
setInterval(refreshMachine, 15000); refreshMachine();
$("ctlVolume").addEventListener("change", async e => {
  const r = await postJson("api/volume", { level: Number(e.target.value) });
  if (r.json) $("ctlVolumeVal").textContent = r.json.level + "%";
});
$("ctlVolume").addEventListener("input", e => {
  $("ctlVolumeVal").textContent = e.target.value + "%";
});
$("ctlBright").addEventListener("change", async e => {
  const r = await postJson("api/brightness", { level: Number(e.target.value) });
  if (r.json) $("ctlBrightVal").textContent = r.json.level + "%";
});
$("ctlBright").addEventListener("input", e => {
  $("ctlBrightVal").textContent = e.target.value + "%";
});
$("ctlMute").onclick = async () => {
  const r = await postJson("api/volume", { muted: !ctlMuted });
  if (r.json) { ctlMuted = !!r.json.muted; $("ctlMute").textContent = ctlMuted ? "Unmute" : "Mute"; }
};
$("ctlLock").onclick = async () => { await postJson("api/lock-screen", {}); $("ctlSay").textContent = "Screen locked."; };
$("ctlTrash").onclick = async () => {
  const r = await postJson("api/trash/empty", { confirm: true });
  $("ctlSay").textContent = r.json && r.json.ok ? "Recycle bin emptied." : "Could not empty recycle bin.";
};
$("ctlShot").onclick = async () => {
  $("ctlSay").textContent = "Capturing…";
  const r = await postJson("api/screenshot", { format: "jpeg", max_width: 1200 });
  if (r.json && r.json.content_base64) {
    const a = document.createElement("a");
    a.href = "data:image/jpeg;base64," + r.json.content_base64;
    a.download = "screenshot.jpg"; a.click();
    $("ctlSay").textContent = "Screenshot downloaded.";
  } else $("ctlSay").textContent = "Screenshot failed.";
};
/* UI Automation extras */
$("uiShotBtn").onclick = async () => {
  const r = await postJson("api/screenshot", { format: "jpeg", max_width: 1200 });
  if (r.json && r.json.content_base64) {
    const img = $("uiShotImg");
    img.src = "data:image/jpeg;base64," + r.json.content_base64;
    img.style.display = "block";
  }
};
$("uiClipGet").onclick = async () => {
  const r = await api("api/clipboard");
  if (r.json) $("uiClipText").value = r.json.text || "";
};
$("uiClipSet").onclick = async () => {
  await postJson("api/clipboard", { text: $("uiClipText").value });
  $("uiSay").textContent = "Clipboard set on the laptop.";
};
document.querySelectorAll("[data-media]").forEach(btn => {
  btn.onclick = async () => {
    await postJson("api/media", { action: btn.dataset.media });
    $("uiSay").textContent = "Media key sent: " + btn.textContent + ".";
  };
});
document.querySelectorAll("#uiQuickLaunch [data-app]").forEach(btn => {
  btn.onclick = async () => {
    await postJson("api/open", { path: btn.dataset.app });
    $("uiSay").textContent = "Opening " + btn.textContent + " on the laptop…";
  };
});
$("uiWinsLive").onclick = async () => {
  const r = await api("api/windows");
  const wins = (r.json && r.json.windows) || [];
  $("uiWinsLiveList").innerHTML = wins.length ? wins.map(w =>
    '<div class="agent-row"><span class="meta">' + esc(w.title) + '</span>'
    + '<button class="btn sm" data-focus="' + esc(w.title).replace(/"/g, "&quot;")
    + '">Focus</button></div>').join("")
    : '<div class="empty">No windows found.</div>';
  document.querySelectorAll("[data-focus]").forEach(btn => {
    btn.onclick = async () => {
      await postJson("api/focus", { match: btn.dataset.focus });
      $("uiSay").textContent = "Brought forward: " + btn.dataset.focus;
    };
  });
};
/* ---------------- end v2.13 ---------------- */
/* ---------------- notes + tools tiles (v2.14) ---------------- */
(async () => {
  try {
    const r = await api("api/notes");
    if (r.json && typeof r.json.text === "string") $("notesText").value = r.json.text;
  } catch (err) { /* ignore */ }
})();
$("notesSave").onclick = async () => {
  const r = await postJson("api/notes", { text: $("notesText").value });
  $("notesSay").textContent = r.json && r.json.ok ? "Saved." : "Save failed.";
};
$("timerStart").onclick = async () => {
  const mins = Number($("timerMin").value) || 5;
  const r = await postJson("api/timer", { seconds: mins * 60,
    label: $("timerLabel").value || "Timer done" });
  $("toolsSay").textContent = r.json && r.json.ok
    ? "Timer set for " + mins + " minute(s). You will get a toast."
    : "Timer failed.";
};
$("pingBtn").onclick = async () => {
  $("toolsSay").textContent = "Pinging…";
  const r = await api("api/ping?host=" + encodeURIComponent($("pingHost").value));
  $("toolsSay").textContent = r.json ? (r.json.output || JSON.stringify(r.json)) : "Ping failed.";
};
$("dnsBtn").onclick = async () => {
  const r = await api("api/dns?host=" + encodeURIComponent($("pingHost").value));
  $("toolsSay").textContent = r.json && r.json.addresses
    ? r.json.host + " → " + r.json.addresses.join(", ") : "DNS lookup failed.";
};
function toolsShow(title, items, fmt) {
  $("toolsList").innerHTML = items && items.length
    ? items.slice(0, 60).map(i => '<div class="agent-row"><span class="meta">'
      + esc(fmt(i)) + '</span></div>').join("")
    : '<div class="empty">No ' + esc(title) + ' found.</div>';
}
$("toolsApps").onclick = async () => {
  $("toolsSay").textContent = "Loading installed apps…";
  const r = await api("api/installed-apps");
  $("toolsSay").textContent = r.json ? r.json.count + " apps installed." : "";
  toolsShow("apps", r.json && r.json.apps, a => a.name + (a.version ? " · " + a.version : ""));
};
$("toolsPrinters").onclick = async () => {
  const r = await api("api/printers");
  toolsShow("printers", r.json && r.json.printers,
    p => p.name + (p.default ? " (default)" : ""));
};
$("toolsBluetooth").onclick = async () => {
  const r = await api("api/bluetooth");
  toolsShow("bluetooth devices", r.json && r.json.devices,
    d => d.name + " · " + d.status);
};
$("toolsDisplayOff").onclick = async () => {
  await postJson("api/display", { on: false });
  $("toolsSay").textContent = "Display off — move the mouse to wake it.";
};
/* ---------------- end v2.14 ---------------- */
/* ---------------- weather/security/sysinfo/utils (v2.15) ---------------- */
async function refreshWeather() {
  try {
    const r = await api("api/weather");
    if (r.json && r.json.temp_c !== undefined) {
      $("weatherTemp").innerHTML = Math.round(r.json.temp_c) + "<small>°C</small>";
      $("weatherCond").textContent = r.json.condition;
      $("weatherMeta").textContent = "humidity " + r.json.humidity
        + "% · wind " + r.json.wind_kmh + " km/h";
    }
  } catch (err) { /* keep trying */ }
}
function refreshClocks() {
  const zones = [["Nairobi", "Africa/Nairobi"], ["London", "Europe/London"],
                 ["New York", "America/New_York"], ["Dubai", "Asia/Dubai"]];
  $("clockList").innerHTML = zones.map(([name, tz]) =>
    '<div class="agent-row"><span class="meta"><b>' + name + '</b> · '
    + new Date().toLocaleTimeString("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit" })
    + '</span></div>').join("");
}
setInterval(refreshWeather, 600000); refreshWeather();
setInterval(refreshClocks, 30000); refreshClocks();
(async () => {
  try {
    const [rd, rf] = await Promise.all([api("api/defender"), api("api/firewall")]);
    const rows = [];
    const row = (k, v) => rows.push('<div class="agent-row"><span class="meta"><b>'
      + esc(k) + '</b> · ' + esc(v) + '</span></div>');
    if (rd.json) {
      row("Antivirus", rd.json.antivirus ? "on" : "OFF");
      row("Real-time protection", rd.json.realtime ? "on" : "OFF");
      row("Signatures", rd.json.signature_age_days + " day(s) old");
      if (rd.json.last_quick_scan) row("Last quick scan", rd.json.last_quick_scan);
    }
    if (rf.json && rf.json.profiles) rf.json.profiles.forEach(p =>
      row("Firewall " + p.profile, p.enabled ? "on" : "OFF"));
    if (rows.length) $("securityList").innerHTML = rows.join("");
  } catch (err) { /* ignore */ }
  try {
    const [rs, rg] = await Promise.all([api("api/system-info"), api("api/gpu")]);
    const rows = [];
    const row = (k, v) => { if (v) rows.push('<div class="agent-row"><span class="meta"><b>'
      + esc(k) + '</b> · ' + esc(v) + '</span></div>'); };
    if (rs.json) {
      row("CPU", rs.json.cpu + " (" + rs.json.cores + "c/" + rs.json.threads + "t)");
      row("RAM", rs.json.ram_gb + " GB");
      row("Machine", (rs.json.manufacturer || "") + " " + (rs.json.model || ""));
      row("OS", rs.json.os + " build " + rs.json.os_build);
      row("BIOS", rs.json.bios);
    }
    if (rg.json && rg.json.gpus) rg.json.gpus.forEach(g =>
      row("GPU", g.name + (g.resolution ? " · " + g.resolution : "")));
    if (rows.length) $("sysinfoList").innerHTML = rows.join("");
  } catch (err) { /* ignore */ }
})();
$("utilUuid").onclick = async () => {
  const r = await api("api/uuid");
  $("utilOut").textContent = r.json ? r.json.uuid : "failed";
};
$("utilPassword").onclick = async () => {
  const r = await api("api/password?length=20");
  $("utilOut").textContent = r.json ? r.json.password : "failed";
};
$("utilB64Enc").onclick = () => { $("utilOut").textContent = btoa(unescape(encodeURIComponent($("utilText").value))); };
$("utilB64Dec").onclick = () => {
  try { $("utilOut").textContent = decodeURIComponent(escape(atob($("utilText").value))); }
  catch (e) { $("utilOut").textContent = "Not valid base64."; }
};
$("utilConns").onclick = async () => {
  const r = await api("api/connections");
  const items = (r.json && r.json.connections) || [];
  $("utilList").innerHTML = items.length ? items.slice(0, 40).map(c =>
    '<div class="agent-row"><span class="meta">' + esc(c.proto + " " + c.local
    + " → " + c.remote + " · pid " + c.pid) + '</span></div>').join("")
    : '<div class="empty">No established connections.</div>';
};
$("utilArp").onclick = async () => {
  const r = await api("api/arp");
  const items = (r.json && r.json.entries) || [];
  $("utilList").innerHTML = items.length ? items.map(e =>
    '<div class="agent-row"><span class="meta">' + esc(e.ip + " · " + e.mac
    + " · " + e.type) + '</span></div>').join("")
    : '<div class="empty">ARP table empty.</div>';
};
/* ---------------- end v2.15 ---------------- */
/* ---------------- chat + automation + cleanup (v2.16) ---------------- */
let chatLastId = 0;
async function refreshChat() {
  if (document.hidden) return;
  try {
    const r = await api("api/chat?since=" + chatLastId);
    if (r.json && r.json.messages && r.json.messages.length) {
      const list = $("chatList");
      if (chatLastId === 0) list.innerHTML = "";
      r.json.messages.forEach(m => {
        chatLastId = Math.max(chatLastId, m.id);
        const mine = m.from === "boss";
        list.innerHTML += '<div class="mail-item" style="'
          + (mine ? "align-self:flex-end;text-align:right;" : "") + '">'
          + '<div class="mail-head">' + agentChip(m.from)
          + '<span class="when">' + esc(relTime(m.time)) + '</span></div>'
          + '<div class="mail-text">' + esc(m.text) + '</div></div>';
      });
      list.scrollTop = list.scrollHeight;
    }
  } catch (err) { /* keep trying */ }
}
setInterval(refreshChat, 4000); refreshChat();
async function sendChat() {
  const text = $("chatText").value.trim();
  if (!text) return;
  $("chatText").value = "";
  const toBtn = document.querySelector("#chatTo .to-chip.active");
  await postJson("api/chat", { to: toBtn ? toBtn.dataset.to : "agent", text: text });
  refreshChat();
}
document.querySelectorAll("#chatTo .to-chip").forEach(chip => {
  chip.onclick = () => {
    document.querySelectorAll("#chatTo .to-chip").forEach(c => c.classList.remove("active"));
    chip.classList.add("active");
    $("chatText").focus();
  };
});
$("chatSend").onclick = sendChat;
$("chatText").addEventListener("keydown", e => { if (e.key === "Enter") sendChat(); });
function segActive(id) {
  ["autoMacros","autoSchedules","autoRules","autoClip"].forEach(b =>
    $(b).classList.toggle("seg-active", b === id));
}
function autoShow(items, fmt, empty) {
  $("autoList").innerHTML = items && items.length
    ? items.map(i => '<div class="agent-row"><span class="meta">' + esc(fmt(i)) + '</span></div>').join("")
    : '<div class="empty">' + esc(empty) + '</div>';
}
$("autoMacros").onclick = async () => { segActive("autoMacros");
  const r = await api("api/macros");
  const names = r.json ? Object.keys(r.json.macros || {}) : [];
  $("autoList").innerHTML = names.length ? names.map(n =>
    '<div class="agent-row"><span class="meta"><b>' + esc(n) + '</b></span>'
    + '<button class="btn sm" data-macro="' + esc(n).replace(/"/g, "&quot;") + '">Run</button></div>').join("")
    : '<div class="empty">No macros yet — save one below.</div>';
  document.querySelectorAll("[data-macro]").forEach(btn => {
    btn.onclick = async () => {
      await postJson("api/macros/run", { name: btn.dataset.macro });
      btn.textContent = "Ran";
    };
  });
};
$("macroSave").onclick = async () => {
  const name = $("macroName").value.trim(), cmd = $("macroCmd").value.trim();
  if (!name || !cmd) return;
  await postJson("api/macros", { name: name, steps: [{ kind: "exec", cmd: cmd }] });
  $("macroName").value = ""; $("macroCmd").value = "";
  $("autoMacros").click();
};
$("autoSchedules").onclick = async () => { segActive("autoSchedules");
  const r = await api("api/schedules");
  autoShow(r.json && r.json.schedules,
    s => s.name + " · next " + (s.next_run || "-") + (s.enabled ? "" : " (off)"),
    "No schedules yet.");
};
$("autoRules").onclick = async () => { segActive("autoRules");
  const r = await api("api/rules");
  autoShow(r.json && r.json.rules,
    s => s.name + " · " + (s.condition || {}).kind + " → " + (s.action || {}).kind,
    "No rules yet.");
};
$("autoClip").onclick = async () => { segActive("autoClip");
  const r = await api("api/clipboard/history");
  autoShow(r.json && r.json.items, i => i.time + " · " + i.text.slice(0, 120),
    "Clipboard history is empty.");
};
$("cleanLarge").onclick = async () => {
  $("cleanSay").textContent = "Scanning Downloads…";
  const r = await api("api/large-files");
  $("cleanSay").textContent = "";
  const items = (r.json && r.json.files) || [];
  $("cleanList").innerHTML = items.length ? items.slice(0, 30).map(f =>
    '<div class="agent-row"><span class="meta">' + esc(fmtBytes(f.size) + " · " + f.path) + '</span></div>').join("")
    : '<div class="empty">Nothing found.</div>';
};
$("cleanDupes").onclick = async () => {
  $("cleanSay").textContent = "Scanning for duplicates…";
  const r = await api("api/duplicates");
  $("cleanSay").textContent = "";
  const groups = (r.json && r.json.groups) || [];
  $("cleanList").innerHTML = groups.length ? groups.map(g =>
    '<div class="agent-row"><span class="meta">' + esc(fmtBytes(g.size) + " × " + g.files.length + " · " + g.files.join(" | ")) + '</span></div>').join("")
    : '<div class="empty">No duplicates found.</div>';
};
$("cleanOrganize").onclick = async () => {
  const r = await postJson("api/organize-downloads", { confirm: true });
  $("cleanSay").textContent = r.json && r.json.moved
    ? "Moved: " + Object.entries(r.json.moved).map(([k, v]) => k + " " + v).join(", ") || "Nothing to move."
    : "Organize failed.";
};
$("cleanTemp").onclick = async () => {
  const r = await postJson("api/empty-temp", { confirm: true });
  $("cleanSay").textContent = r.json && r.json.ok
    ? "Temp cleaned: " + r.json.deleted + " items, " + fmtBytes(r.json.bytes || 0) + " freed."
    : "Temp cleanup failed.";
};
/* ---------------- end v2.16 ---------------- */





/* ---------------- files ---------------- */
let filesLoaded = false, curDir = "", lastEntries = [], fileFilter = "";
const fmtFSize = n => n < 1024 ? n + " B" : n < 1048576 ? (n / 1024).toFixed(1) + " KB" : (n / 1048576).toFixed(1) + " MB";
const FOLDER_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>';
const FILE_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>';
function fileStatus(msg, cls) {
  const el = $("fileStatus");
  if (el) { el.textContent = msg || "—"; el.style.color = cls === "err" ? "var(--bad)" : cls === "ok" ? "var(--ok)" : ""; }
}
function joinPath(dir, name) {
  return dir.replace(/\\$/, "") + "\\" + name;
}
function renderFiles() {
  const list = $("filelist");
  const rows = lastEntries.filter(e => !fileFilter || e.name.toLowerCase().includes(fileFilter));
  if (!rows.length) {
    list.innerHTML = '<div class="empty">' + (lastEntries.length ? "No files match that filter." : "Empty folder.") + "</div>";
    return;
  }
  list.innerHTML = rows.map(e => {
    const full = joinPath(curDir, e.name);
    const attr = 'data-path="' + esc(full).replace(/"/g, "&quot;") + '" data-name="' + esc(e.name).replace(/"/g, "&quot;") + '"';
    if (e.dir)
      return '<div class="filerow dir" ' + attr + '>' +
        '<span class="ic">' + FOLDER_SVG + '</span><span class="nm">' + esc(e.name) + "</span>" +
        '<button class="rowbtn" data-rename title="Rename folder">✎</button>' +
        '<button class="rowbtn del" data-del title="Delete folder">🗑</button></div>';
    const dl = "api/download?path=" + encodeURIComponent(full) + "&token=" + encodeURIComponent(TOKEN);
    return '<div class="filerow" ' + attr + '>' +
      '<span class="ic">' + FILE_SVG + '</span><span class="nm">' + esc(e.name) + '</span><span class="sz">' +
      fmtFSize(e.size) + '</span><a class="dl" href="' + dl + '">download</a>' +
      '<button class="rowbtn" data-rename title="Rename file">✎</button>' +
      '<button class="rowbtn del" data-del title="Delete file">🗑</button></div>';
  }).join("");
}
async function browse(path, silent) {
  filesLoaded = true;
  const list = $("filelist");
  if (!silent) {
    list.innerHTML = '<div class="empty">Loading…</div>';
    $("preview").hidden = true;
  }
  try {
    const r = await fetch("ls?path=" + encodeURIComponent(path), { headers: HDR });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const j = await r.json();
    curDir = path;
    lastEntries = j.entries || [];
    renderCrumbs(path);
    renderFiles();
    fileStatus(lastEntries.length + " items");
  } catch (err) {
    list.innerHTML = '<div class="empty">Could not list that folder.<br>' + esc(String(err)) + "</div>";
    fileStatus("list failed", "err");
  }
}
function renderCrumbs(path) {
  const c = $("crumbs");
  const parts = path.split("\\");
  let html = "", acc = "";
  parts.forEach((p, i) => {
    acc = i === 0 ? p : acc + "\\" + p;
    if (i > 0) html += '<span class="sep">›</span>';
    html += '<button data-crumb="' + esc(acc).replace(/"/g, "&quot;") + '">' + esc(p || "\\") + "</button>";
  });
  c.innerHTML = html;
}
$("crumbs").addEventListener("click", e => {
  const b = e.target.closest("[data-crumb]");
  if (b) browse(b.dataset.crumb);
});
$("filelist").addEventListener("click", async e => {
  if (e.target.closest(".dl")) return;
  const row = e.target.closest(".filerow");
  if (!row) return;
  const delBtn = e.target.closest("[data-del]");
  if (delBtn) {
    const full = row.dataset.path, name = row.dataset.name;
    if (!confirm("Delete " + name + "?" + (row.classList.contains("dir") ? " The whole folder and everything in it will be deleted." : ""))) return;
    fileStatus("Deleting " + name + "…");
    const r = await api("api/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: full }) });
    if (r.json && r.json.ok) { fileStatus("Deleted " + name + ".", "ok"); toast("File deleted: " + name, "success"); glowTile("tile-files"); browse(curDir, true); }
    else { fileStatus("Delete failed: " + ((r.json && (r.json.error || r.json.detail)) || r.status), "err"); toast("Delete failed: " + name, "error"); }
    return;
  }
  const renBtn = e.target.closest("[data-rename]");
  if (renBtn) {
    const full = row.dataset.path, name = row.dataset.name;
    const next = prompt("Rename " + name + " to:", name);
    if (!next || next === name) return;
    if (/[\\/:*?"<>|]/.test(next)) { fileStatus("That name has characters Windows does not allow in a file name.", "err"); return; }
    fileStatus("Renaming " + name + "…");
    const r = await api("api/rename", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ old: full, new: joinPath(curDir, next) }) });
    if (r.json && r.json.ok) { fileStatus("Renamed to " + next + ".", "ok"); toast("Renamed to " + next, "success"); glowTile("tile-files"); browse(curDir, true); }
    else { fileStatus("Rename failed: " + ((r.json && (r.json.error || r.json.detail)) || r.status), "err"); toast("Rename failed: " + name, "error"); }
    return;
  }
  if (row.classList.contains("dir")) browse(row.dataset.path);
  else previewFile(row.dataset.path);
});
document.querySelectorAll("[data-quick]").forEach(b => b.onclick = () => browse(b.dataset.quick));
$("fileSearch").addEventListener("input", e => { fileFilter = e.target.value.toLowerCase(); renderFiles(); });
$("filesRefreshBtn").onclick = () => { setLoading($("filesRefreshBtn"), true, "Refreshing…"); browse(curDir || "."); setLoading($("filesRefreshBtn"), false); };
$("newFolderBtn").onclick = async () => {
  const name = prompt("New folder name:", "New folder");
  if (!name) return;
  if (/[\\/:*?"<>|]/.test(name)) { fileStatus("That name has characters Windows does not allow in a folder name.", "err"); return; }
  fileStatus("Creating folder " + name + "…");
  setLoading($("newFolderBtn"), true, "Creating…");
  const r = await api("api/mkdir", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: joinPath(curDir || ".", name) }) });
  setLoading($("newFolderBtn"), false);
  if (r.json && r.json.ok) { fileStatus("Folder " + name + " created.", "ok"); toast("Folder created: " + name, "success"); glowTile("tile-files"); browse(curDir, true); }
  else { fileStatus("Could not create folder: " + ((r.json && (r.json.error || r.json.detail)) || r.status), "err"); toast("Failed to create folder: " + name, "error"); }
};
$("newFileBtn").onclick = async () => {
  const name = prompt("New file name:", "untitled.txt");
  if (!name) return;
  if (/[\\/:*?"<>|]/.test(name)) { fileStatus("That name has characters Windows does not allow in a file name.", "err"); return; }
  fileStatus("Creating file " + name + "…");
  setLoading($("newFileBtn"), true, "Creating…");
  const r = await api("write", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: joinPath(curDir || ".", name), content: "" }) });
  setLoading($("newFileBtn"), false);
  if (r.json && r.json.ok) { fileStatus("File " + name + " created.", "ok"); toast("File created: " + name, "success"); glowTile("tile-files"); browse(curDir, true); previewFile(joinPath(curDir || ".", name)); }
  else { fileStatus("Could not create file: " + ((r.json && (r.json.error || r.json.detail)) || r.status), "err"); toast("Failed to create file: " + name, "error"); }
};
$("uploadBtn").onclick = () => $("uploadInput").click();
$("uploadInput").addEventListener("change", async e => {
  const files = Array.from(e.target.files || []);
  e.target.value = "";
  if (!files.length) return;
  for (const f of files) {
    fileStatus("Uploading " + f.name + "…");
    try {
      const text = await new Promise((res, rej) => {
        const rd = new FileReader();
        rd.onload = () => res(rd.result);
        rd.onerror = () => rej(new Error("could not read file"));
        rd.readAsText(f);
      });
      if (text.indexOf("\0") !== -1) { fileStatus(f.name + " looks binary — upload only works for text files.", "err"); continue; }
      setLoading($("uploadBtn"), true, "Uploading…");
      const r = await api("write", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path: joinPath(curDir || ".", f.name), content: text }) });
      setLoading($("uploadBtn"), false);
      if (r.json && r.json.ok) { fileStatus("Uploaded " + f.name + " (" + fmtFSize(f.size) + ").", "ok"); toast("File uploaded: " + f.name, "success"); glowTile("tile-files"); }
      else { fileStatus("Upload failed for " + f.name + ": " + ((r.json && (r.json.error || r.json.detail)) || r.status), "err"); toast("Upload failed: " + f.name, "error"); }
    } catch (err) {
      fileStatus("Upload failed for " + f.name + ": " + err, "err");
      toast("Upload failed: " + f.name, "error");
    }
  }
  browse(curDir, true);
});
async function previewFile(path) {
  const pv = $("preview");
  $("previewPath").textContent = path;
  $("previewBody").textContent = "Loading…";
  pv.hidden = false;
  pv.scrollIntoView({ block: "nearest" });
  try {
    const r = await fetch("read?path=" + encodeURIComponent(path), { headers: HDR });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const j = await r.json();
    const lines = j.content.split("\n");
    const shown = lines.slice(0, 400).join("\n");
    $("previewBody").textContent = shown + (lines.length > 400 ? "\n… (" + (lines.length - 400) + " more lines)" : "");
  } catch (err) {
    $("previewBody").textContent = "Could not read file: " + err + "\n(Binary files cannot be previewed — use the download link.)";
  }
}
$("previewClose").onclick = () => { $("preview").hidden = true; };

/* ---------------- console (terminal tile) ---------------- */
const consoleOut = $("consoleOut");
const consoleInput = $("consoleInput");
const hist = [];
let hi = -1, running = false;
function cAppend(text, cls) {
  const d = document.createElement("div");
  d.className = cls || "";
  d.textContent = text;
  consoleOut.appendChild(d);
  consoleOut.scrollTop = consoleOut.scrollHeight;
  return d;
}
async function runConsole(cmd) {
  if (!cmd.trim() || running) return;
  running = true;
  hist.unshift(cmd); hi = -1;
  cAppend("$ " + cmd, "ccmd");
  const row = cAppend("running…", "cdim");
  setLoading($("consoleRun"), true, "Running…");
  try {
    const r = await fetch("exec", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Token": TOKEN },
      body: JSON.stringify({ cmd: cmd })
    });
    const j = await r.json();
    row.remove();
    if (j.stdout) cAppend(j.stdout.replace(/\s+$/, ""), "cout");
    if (j.stderr) cAppend(j.stderr.replace(/\s+$/, ""), "cerr");
    cAppend("exit " + j.exit, j.exit === 0 ? "cexit-ok" : "cexit-bad");
    if (j.exit === 0) glowTile("tile-term");
    else toast("Command exited with code " + j.exit, "error");
  } catch (err) {
    row.remove();
    cAppend("request failed: " + err, "cerr");
    toast("Command failed: " + err, "error");
  }
  setLoading($("consoleRun"), false);
  running = false;
  consoleInput.focus();
}
$("consoleRun").onclick = () => { runConsole(consoleInput.value); consoleInput.value = ""; };
consoleInput.addEventListener("keydown", e => {
  if (e.key === "Enter") { runConsole(consoleInput.value); consoleInput.value = ""; }
  else if (e.key === "ArrowUp") {
    if (hi < hist.length - 1) { hi++; consoleInput.value = hist[hi]; }
    e.preventDefault();
  } else if (e.key === "ArrowDown") {
    if (hi > 0) { hi--; consoleInput.value = hist[hi]; }
    else { hi = -1; consoleInput.value = ""; }
    e.preventDefault();
  }
});
$("consoleClear").onclick = () => { consoleOut.innerHTML = '<div class="cdim">Output cleared.</div>'; };
$("consoleCopy").onclick = e => { copyText(consoleOut.innerText, e.currentTarget, "Console copied"); };

/* ---------------- processes ---------------- */
let procFilter = "", lastProcs = [];
let procSortKey = "mem_mb", procSortDir = -1;
$("procSearch").addEventListener("input", e => { procFilter = e.target.value.toLowerCase(); renderProcesses(lastProcs); });
$("procRefresh").onclick = () => { setLoading($("procRefresh"), true, "Refreshing…"); refreshProcesses().finally(() => setLoading($("procRefresh"), false)); };
document.querySelectorAll("th.sortable").forEach(th => th.onclick = () => {
  const k = th.dataset.sort;
  if (procSortKey === k) procSortDir = -procSortDir;
  else { procSortKey = k; procSortDir = k === "name" ? 1 : -1; }
  document.querySelectorAll("th.sortable").forEach(x => x.textContent = x.textContent.replace(/ [▲▼↕]$/, "") + " ↕");
  th.textContent = th.textContent.replace(/ [▲▼↕]$/, "") + (procSortDir === 1 ? " ▲" : " ▼");
  renderProcesses(lastProcs);
});
function renderProcesses(procs) {
  lastProcs = procs || [];
  const body = $("procBody");
  const rows = lastProcs.filter(p => !procFilter || (p.name || "").toLowerCase().includes(procFilter));
  rows.sort((a, b) => {
    let av = a[procSortKey], bv = b[procSortKey];
    if (av == null) av = procSortKey === "name" ? "" : -1;
    if (bv == null) bv = procSortKey === "name" ? "" : -1;
    if (typeof av === "string") return procSortDir * av.localeCompare(bv);
    return procSortDir * (av - bv);
  });
  $("procCountLabel").textContent = rows.length + " of " + lastProcs.length + " processes";
  $("procCount").textContent = lastProcs.length + " processes";
  if (!rows.length) {
    body.innerHTML = '<tr><td colspan="5" class="empty">No processes match.</td></tr>';
    return;
  }
  body.innerHTML = rows.map(p =>
    "<tr><td>" + p.pid + "</td><td class=\"mono\">" + esc(p.name) + "</td>" +
    '<td class="num">' + (p.cpu != null ? p.cpu.toFixed(1) : "—") + "</td>" +
    '<td class="num">' + (p.mem_mb != null ? p.mem_mb.toFixed(1) + " MB" : "—") + "</td>" +
    '<td><button class="btn danger sm" data-kill="' + p.pid + '" data-name="' + esc(p.name).replace(/"/g, "&quot;") + '">Kill</button></td></tr>'
  ).join("");
}
async function refreshProcesses() {
  try {
    const { json: j } = await api("api/processes");
    renderProcesses((j && j.processes) || []);
  } catch (err) {
    $("procBody").innerHTML =
      '<tr><td colspan="5" class="empty">Could not load processes.<br>' + esc(String(err)) + "</td></tr>";
  }
}
$("procBody").addEventListener("click", async e => {
  const btn = e.target.closest("[data-kill]");
  if (!btn) return;
  const pid = btn.dataset.kill, name = btn.dataset.name;
  if (!confirm("Kill " + name + " (pid " + pid + ")?")) return;
  btn.disabled = true;
  const r = await api("api/kill", { method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pid: parseInt(pid, 10) }) });
  if (r.json && r.json.ok) { toast("Process killed: " + name + " (PID " + pid + ")", "success"); glowTile("tile-proc"); refreshProcesses(); }
  else toast("Failed to kill process: " + ((r.json && (r.json.detail || r.json.error)) || r.status), "error");
  btn.disabled = false;
});
setInterval(() => {
  if (paused || document.hidden) return;
  if ($("procAuto").checked) refreshProcesses();
}, 8000);

/* ---------------- UI automation ---------------- */
const UI_ACTIONS = [
  "snapshot", "find", "get", "click", "set-value", "type", "press", "scroll",
  "launch", "close-app", "focus", "focus-window", "minimize", "maximize", "restore",
  "list-windows", "list-apps", "list-notifications", "list-surfaces", "list-displays",
  "clipboard-get", "clipboard-set", "clipboard-clear", "screenshot", "wait",
  "status", "permissions", "version"
];
const uiActionSel = $("uiAction");
UI_ACTIONS.forEach(a => {
  const o = document.createElement("option");
  o.value = a; o.textContent = a;
  uiActionSel.appendChild(o);
});
async function refreshUiStatus() {
  const box = $("uiStatus");
  try {
    const { json: s } = await api("api/ui/status");
    if (!s) throw new Error("no data");
    if (s.available) {
      $("uiTag").innerHTML = '<span class="badge nom">AVAILABLE</span>';
      box.innerHTML = '<div class="kv">' +
        "<b>Binary</b><span class=\"wrap\">" + esc(s.path || "—") + "</span>" +
        "<b>Version</b><span>" + esc(s.version || "—") + "</span>" +
        "<b>Indicator</b><span class=\"wrap\">" + (s.indicator_stopped ? "Paused — stopped with Esc on the laptop" : (s.indicator_visible ? "ON — glowing around the screen frame" : "Off — it glows while a UI action runs")) + "</span>" +
        "</div>";
    } else {
      $("uiTag").innerHTML = '<span class="badge crit">MISSING</span>';
      box.innerHTML = '<div class="warn"><b>agent-desktop is not installed.</b> UI actions will fail until it is. ' +
        'Download the <b>CLI</b> (not the -ffi- zip) v' + esc("1.4.1") + ' for Windows x64, extract it, and put ' +
        '<b>agent-desktop.exe</b> next to the bridge or on PATH.<br>' +
        '<a href="' + esc(s.download_url) + '" target="_blank" rel="noopener">Download agent-desktop-v1.4.1-x86_64-pc-windows-msvc.tar.gz</a><br>' +
        '<span class="mono" style="font-size:11.5px">SHA-256 ' + esc(s.sha256 || "") + '</span><br>' +
        '<span style="font-size:12px">In PowerShell: <span class="mono">tar -xf agent-desktop-v1.4.1-x86_64-pc-windows-msvc.tar.gz</span> ' +
        'then move agent-desktop.exe into the bridge folder. Verify: <span class="mono">agent-desktop version</span></span></div>';
    }
  } catch (err) {
    box.innerHTML = '<div class="empty">Could not check UI status.<br>' + esc(String(err)) + "</div>";
  }
}
function renderUiRefs(resultObj) {
  const box = $("uiRefs");
  const text = JSON.stringify(resultObj || {});
  const refs = [...new Set(text.match(/@[A-Za-z0-9]+:e\d+/g) || [])];
  if (!refs.length) { box.innerHTML = ""; return; }
  box.innerHTML = '<div class="hint" style="margin-bottom:4px">Clickable elements in this snapshot — click one to fill the Ref box:</div>' +
    refs.map(r => '<button class="chipref" data-ref="' + esc(r) + '">' + esc(r) + "</button>").join("");
}
$("uiRefs").addEventListener("click", e => {
  const chip = e.target.closest("[data-ref]");
  if (!chip) return;
  $("uiRef").value = chip.dataset.ref;
  $("uiRef").focus();
});
async function runUiAction(body, note, btn, opts) {
  const out = $("uiResult");
  opts = opts || {};
  if (btn) setLoading(btn, true, "Running…");
  out.textContent = "Running agent-desktop " + body.action + " …";
  try {
    const r = await api("api/ui", { method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body) });
    const env = r.json || {};
    if (env.ok === false) throw new Error(env.error || ("agent-desktop failed: " + body.action));
    out.textContent = JSON.stringify(r.json || r.text, null, 2);
    renderUiRefs(r.json && r.json.result ? r.json.result : r.json);
    if (body.action === "snapshot") renderSnapPlain(env);
    if (body.action === "list-windows") renderWinsPlain(env);
    if (note) out.textContent = note + "\n" + out.textContent;
    if (opts.toast) toast(opts.toast, "success");
    if (opts.glow) glowTile(opts.glow);
    if (opts.onResult) opts.onResult(env);
    if (opts.say) sayUi(opts.say);
  } catch (err) {
    out.textContent = "Request failed: " + err;
    toast(opts.toastFail || ("UI action failed: " + body.action), "error");
    if (opts.sayFail) sayUi(opts.sayFail);
  } finally {
    if (btn) setLoading(btn, false);
  }
}
$("uiRun").onclick = async () => {
  const btn = $("uiRun");
  const action = uiActionSel.value;
  const body = { action: action };
  const ref = $("uiRef").value.trim();
  const text = $("uiText").value;
  const app = $("uiApp").value.trim();
  const win = $("uiWindow").value.trim();
  const argsRaw = $("uiArgs").value.trim();
  if (ref) body.ref = ref;
  if (text) { body.text = text; body.value = text; body.keys = text; }
  if (app) body.app = app;
  if (win) body.window_id = win;
  if ($("uiHeaded").checked) body.headed = true;
  if ($("uiForce").checked) body.force = true;
  if (argsRaw) {
    try { body.args = JSON.parse(argsRaw); }
    catch (e) { $("uiResult").textContent = "Extra args is not a valid JSON list: " + e; toast("Invalid args: " + e.message, "error"); return; }
  }
  await runUiAction(body, null, btn, { toast: "UI action done: " + action, toastFail: "UI action failed: " + action, glow: "tile-ui" });
};
$("uiSnapBtn").onclick = () => runUiAction({ action: "snapshot" }, null, $("uiSnapBtn"), { toast: "Snapshot taken", toastFail: "Snapshot failed", glow: "tile-ui" });
$("uiWinsBtn").onclick = () => runUiAction({ action: "list-windows" }, null, $("uiWinsBtn"), { toast: "Windows listed", toastFail: "Failed to list windows", glow: "tile-ui" });
$("uiAppsBtn").onclick = () => runUiAction({ action: "list-apps" }, null, $("uiAppsBtn"), { toast: "Apps listed", toastFail: "Failed to list apps", glow: "tile-ui" });
$("uiLaunchBtn").onclick = () => {
  const app = prompt("Launch which app? (name or full path, e.g. notepad.exe)", "notepad.exe");
  if (!app) return;
  runUiAction({ action: "launch", path: app }, null, $("uiLaunchBtn"), { toast: "agent-desktop launched", toastFail: "Failed to launch agent-desktop", glow: "tile-ui" });
};
async function glowTest(seconds, btn) {
  if (btn) setLoading(btn, true, "Turning on…");
  try {
    const r = await api("api/ui/indicator", { method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ visible: true, for_seconds: seconds || 10 }) });
    toast("Indicator on for " + (seconds || 10) + "s", "success");
    glowTile("tile-ui");
    return r;
  } catch (err) {
    toast("Indicator failed: " + err, "error");
    throw err;
  } finally {
    if (btn) setLoading(btn, false);
  }
}
async function glowOff(btn) {
  if (btn) setLoading(btn, true, "Turning off…");
  try {
    const r = await api("api/ui/indicator", { method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ visible: false }) });
    toast("Indicator off", "success");
    return r;
  } catch (err) {
    toast("Indicator failed: " + err, "error");
    throw err;
  } finally {
    if (btn) setLoading(btn, false);
  }
}
$("uiGlowBtn").onclick = async () => {
  try {
    await glowTest(10, $("uiGlowBtn"));
    $("uiResult").textContent = "Glow forced on for 10 seconds — look at the screen frame.";
  } catch (err) { $("uiResult").textContent = "Glow failed: " + err; }
};
$("uiGlowOffBtn").onclick = async () => {
  try {
    await glowOff($("uiGlowOffBtn"));
    $("uiResult").textContent = "Glow turned off.";
  } catch (err) { $("uiResult").textContent = "Glow off failed: " + err; }
};

/* ---------------- UI automation: simple controls ---------------- */
function sayUi(text) {
  const el = $("uiSay");
  if (el) el.textContent = text;
}
function snapNameOf(n) {
  return (n && (n.name || n.title || n.text || n.label || n.value)) || "";
}
function collectSnap(res) {
  const windows = [], loose = [];
  const seen = new Set();
  const WIN_ROLES = { window: 1, dialog: 1, application: 1 };
  const ITEM_ROLES = { button: 1, textbox: 1, textfield: 1, link: 1, checkbox: 1, combobox: 1, menuitem: 1, tab: 1, listitem: 1, edit: 1, spinbutton: 1, slider: 1, radio: 1, switch: 1 };
  function kids(n) { return (n && (n.children || n.nodes || n.elements)) || []; }
  function walk(node, win) {
    if (!node || typeof node !== "object") return;
    if (Array.isArray(node)) { node.forEach(n => walk(n, win)); return; }
    const role = String(node.role || node.type || "").toLowerCase();
    if (WIN_ROLES[role]) {
      const w = { title: snapNameOf(node) || "Untitled window", items: [] };
      windows.push(w);
      kids(node).forEach(c => walk(c, w));
      return;
    }
    if (ITEM_ROLES[role] && node.ref && snapNameOf(node)) {
      if (win) {
        if (win.items.length < 5 && !seen.has(node.ref)) { seen.add(node.ref); win.items.push({ name: snapNameOf(node), ref: node.ref }); }
      } else if (loose.length < 8 && !seen.has(node.ref)) {
        seen.add(node.ref); loose.push({ name: snapNameOf(node), ref: node.ref });
      }
      return;
    }
    kids(node).forEach(c => walk(c, win));
  }
  const root = res && (res.root || res.snapshot || res.tree || res);
  walk(root, null);
  return { windows: windows.slice(0, 6), loose: loose };
}
function renderSnapPlain(env) {
  const box = $("uiSnapPlain");
  if (!box) return;
  const res = env && env.result !== undefined ? env.result : env;
  const found = collectSnap(res);
  if (!found.windows.length && !found.loose.length) {
    const raw = env && typeof env.output === "string" ? env.output.trim() : "";
    if (raw && raw[0] !== "{") {
      const lines = raw.split(/\r?\n/).map(l => l.replace(/^[│├└─\s]+/, "").trim()).filter(Boolean).slice(0, 15);
      if (lines.length) {
        box.innerHTML = '<div class="ui-win"><b>On screen</b>' + lines.map(l => '<div class="ui-winrow"><span>' + esc(l) + '</span></div>').join("") + '</div>';
        return;
      }
    }
    box.innerHTML = '<div class="empty">I looked at the screen, but I could not list the windows in plain words. The full result is under Details below.</div>';
    return;
  }
  let html = "";
  found.windows.forEach(w => {
    html += '<div class="ui-win"><b>' + esc(w.title) + '</b>';
    if (w.items.length) {
      html += '<div class="ui-items">' + w.items.map(it =>
        '<button class="ui-item" data-ref="' + esc(it.ref) + '" title="Click this on the laptop">' + esc(it.name) + '</button>').join("") + '</div>';
    }
    html += '</div>';
  });
  if (found.loose.length) {
    html += '<div class="ui-win"><b>Things you can click</b><div class="ui-items">' + found.loose.map(it =>
      '<button class="ui-item" data-ref="' + esc(it.ref) + '" title="Click this on the laptop">' + esc(it.name) + '</button>').join("") + '</div></div>';
  }
  box.innerHTML = html;
}
$("uiSnapPlain").addEventListener("click", e => {
  const b = e.target.closest("[data-ref]");
  if (!b) return;
  const name = b.textContent.trim();
  runUiAction({ action: "click", ref: b.dataset.ref }, null, b, {
    toastFail: "Could not click " + name, glow: "tile-ui",
    onResult: () => { toast("Clicked " + name, "success"); sayUi("Clicked " + name + "."); },
    sayFail: "Could not click " + name + "."
  });
});
function winsListFrom(env) {
  const res = env && env.result !== undefined ? env.result : env;
  let list = null;
  if (Array.isArray(res)) list = res;
  else if (res && Array.isArray(res.windows)) list = res.windows;
  else if (res && Array.isArray(res.items)) list = res.items;
  else if (res && Array.isArray(res.elements)) list = res.elements;
  if (list) return list.map(it => {
    if (typeof it === "string") return { title: it, id: null, ref: null };
    return {
      title: it.title || it.name || it.text || it.label || "Untitled window",
      id: it.id != null ? String(it.id) : (it.window_id != null ? String(it.window_id) : null),
      ref: it.ref || null
    };
  });
  if (env && typeof env.output === "string" && env.output.trim()) {
    return env.output.split(/\r?\n/).map(l => l.replace(/^(\s*[-*•]|\s*\d+[.)\]])\s+/, "").trim()).filter(Boolean).map(t => ({ title: t, id: null, ref: null }));
  }
  return [];
}
function renderWinsPlain(env) {
  const box = $("uiWinsPlain");
  if (!box) return;
  const rows = winsListFrom(env);
  if (!rows.length) { box.innerHTML = '<div class="empty">No open windows found.</div>'; return; }
  box.innerHTML = rows.slice(0, 20).map(r => {
    let btn = "";
    if (r.id) btn = '<button class="btn sm" data-winid="' + esc(r.id) + '">Focus</button>';
    else if (r.ref) btn = '<button class="btn sm" data-ref="' + esc(r.ref) + '">Focus</button>';
    return '<div class="ui-winrow"><span>' + esc(r.title) + '</span>' + btn + '</div>';
  }).join("");
}
$("uiWinsPlain").addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  const row = b.closest(".ui-winrow");
  const title = row ? row.querySelector("span").textContent : "that window";
  const common = { toastFail: "Could not focus " + title, glow: "tile-ui",
    onResult: () => { toast("Focused " + title, "success"); sayUi("Focused " + title + "."); },
    sayFail: "Could not focus " + title + "." };
  if (b.dataset.winid) runUiAction({ action: "focus-window", window_id: b.dataset.winid, headed: true }, null, b, common);
  else if (b.dataset.ref) runUiAction({ action: "focus", ref: b.dataset.ref, headed: true }, null, b, common);
});
$("uiSimpleSnap").onclick = () => runUiAction({ action: "snapshot" }, null, $("uiSimpleSnap"), {
  toastFail: "Could not look at the screen", glow: "tile-ui",
  onResult: () => {
    const n = document.querySelectorAll("#uiSnapPlain .ui-win").length;
    toast(n ? "Found " + n + " window" + (n === 1 ? "" : "s") + " on screen" : "Looked at the screen", "success");
    sayUi(n ? "Found " + n + " window" + (n === 1 ? "" : "s") + " on screen — tap an item to click it." : "I looked at the screen but could not list the windows in plain words — the full result is under Details.");
  },
  sayFail: "Could not look at the screen."
});
$("uiSimpleWins").onclick = () => runUiAction({ action: "list-windows" }, null, $("uiSimpleWins"), {
  toastFail: "Could not list windows", glow: "tile-ui",
  onResult: () => {
    const n = document.querySelectorAll("#uiWinsPlain .ui-winrow").length;
    toast(n ? "Found " + n + " open window" + (n === 1 ? "" : "s") : "No open windows found", n ? "success" : "info");
    sayUi(n ? "Found " + n + " open window" + (n === 1 ? "" : "s") + " — tap Focus to bring one forward." : "No open windows found.");
  },
  sayFail: "Could not list windows."
});
$("uiSimpleLaunch").onclick = () => {
  const inp = $("uiSimpleApp");
  const app = inp.value.trim();
  if (!app) {
    inp.classList.add("field-invalid");
    toast("Type an app name first", "error");
    sayUi("Type an app name first — for example notepad.");
    inp.focus();
    return;
  }
  inp.classList.remove("field-invalid");
  runUiAction({ action: "launch", path: app }, null, $("uiSimpleLaunch"), {
    toastFail: "Could not open " + app, glow: "tile-ui",
    onResult: () => { toast("Opened " + app, "success"); sayUi("Opened " + app + "."); },
    sayFail: "Could not open " + app + "."
  });
};
$("uiSimpleApp").addEventListener("keydown", e => { if (e.key === "Enter") $("uiSimpleLaunch").click(); });
$("uiSimpleApp").addEventListener("input", () => $("uiSimpleApp").classList.remove("field-invalid"));
$("uiSimpleTypeBtn").onclick = () => {
  const inp = $("uiSimpleType");
  const text = inp.value;
  if (!text) {
    inp.classList.add("field-invalid");
    toast("Type some text first", "error");
    sayUi("Type some text first.");
    inp.focus();
    return;
  }
  inp.classList.remove("field-invalid");
  runUiAction({ action: "type", text: text, headed: true }, null, $("uiSimpleTypeBtn"), {
    toastFail: "Could not type that text", glow: "tile-ui",
    onResult: () => { toast("Typed your text", "success"); sayUi("Typed your text into the focused window."); },
    sayFail: "Could not type that text."
  });
};
$("uiSimpleType").addEventListener("keydown", e => { if (e.key === "Enter") $("uiSimpleTypeBtn").click(); });
$("uiSimpleType").addEventListener("input", () => $("uiSimpleType").classList.remove("field-invalid"));
$("uiSimpleKeyBtn").onclick = () => {
  const sel = $("uiSimpleKey");
  const label = sel.options[sel.selectedIndex].textContent;
  runUiAction({ action: "press", keys: sel.value, headed: true }, null, $("uiSimpleKeyBtn"), {
    toastFail: "Could not press " + label, glow: "tile-ui",
    onResult: () => { toast("Pressed " + label, "success"); sayUi("Pressed " + label + "."); },
    sayFail: "Could not press " + label + "."
  });
};
$("uiSimpleGlow").onclick = async () => {
  try { await glowTest(10, $("uiSimpleGlow")); sayUi("Indicator is showing for 10 seconds — look at the screen frame."); }
  catch (e) { sayUi("Could not turn the indicator on."); }
};
$("uiSimpleGlowOff").onclick = async () => {
  try { await glowOff($("uiSimpleGlowOff")); sayUi("Indicator turned off."); }
  catch (e) { sayUi("Could not turn the indicator off."); }
};

/* ---------------- bridge controls ---------------- */
let bridgeFolder = null;
async function getBridgeFolder() {
  if (bridgeFolder) return bridgeFolder;
  const r = await api("exec", { method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cmd: 'powershell -NoProfile -Command "(Get-Location).Path"' }) });
  const p = (r.json && r.json.stdout || "").trim();
  if (p) bridgeFolder = p;
  return bridgeFolder;
}
function bridgeStatus(msg, cls) {
  const el = $("brStatus");
  if (el) { el.textContent = msg || ""; el.style.color = cls === "err" ? "var(--bad)" : cls === "ok" ? "var(--ok)" : ""; }
}
async function waitForBridgeBack(timeoutMs) {
  const deadline = Date.now() + (timeoutMs || 90000);
  while (Date.now() < deadline) {
    try {
      const r = await fetch("api/system", { headers: HDR });
      if (r.ok) return true;
    } catch (e) { /* still down */ }
    await new Promise(res => setTimeout(res, 2000));
  }
  return false;
}
function controlScript(restart, folder) {
  const lines = [
    "Start-Sleep -Seconds 2",
    "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*muse_automator.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
  ];
  if (restart) {
    lines.push("Start-Sleep -Seconds 1");
    lines.push("Start-Process -FilePath 'py.exe' -ArgumentList '-3', '" + folder.replace(/'/g, "''") + "\\muse_automator.py' -WindowStyle Hidden");
  } else {
    lines.push("Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | Where-Object { $_.CommandLine -like '*Watch-MuseAutomator-Loop*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }");
  }
  return lines.join("\r\n");
}
async function restartBridge() {
  if (!confirm("Restart the bridge? This page will pause for a few seconds and reconnect on its own.")) return;
  setTileLoading($("actRestart"), true);
  setLoading($("sideRestart"), true, "Restarting…");
  bridgeStatus("Restarting the bridge…");
  try {
    const folder = await getBridgeFolder();
    if (!folder) { bridgeStatus("Could not work out the bridge folder — restart from the laptop instead.", "err"); return; }
    const name = "restart-bridge.ps1";
    const w = await api("write", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: folder + "\\" + name, content: controlScript(true, folder) }) });
    if (!w.json || !w.json.ok) { bridgeStatus("Could not write the restart script: " + ((w.json && w.json.error) || w.status), "err"); toast("Failed to restart bridge: could not write restart script", "error"); setTileLoading($("actRestart"), false); setLoading($("sideRestart"), false); return; }
    try {
      await api("exec", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ cmd: 'powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + folder + "\\" + name + '"' }) });
    } catch (e) { /* expected: the bridge dies before answering */ }
    bridgeStatus("Bridge is restarting — waiting for it to come back…");
    const back = await waitForBridgeBack(90000);
    if (back) {
      bridgeStatus("Bridge is back online.", "ok");
      toast("Bridge restarted", "success");
      glowTile("tile-bridge");
      tick(); sampleSystem(); refreshBridge(); refreshProcesses();
    }
    else { bridgeStatus("The bridge has not come back after 90s — check the laptop (tray icon / Startup folder).", "err"); toast("Bridge did not come back within 90s", "error"); }
  } catch (err) {
    bridgeStatus("Restart request failed: " + err, "err");
    toast("Failed to restart bridge: " + err, "error");
  } finally {
    setTileLoading($("actRestart"), false);
    setLoading($("sideRestart"), false);
  }
}
async function stopBridge() {
  if (!confirm("STOP the bridge?\n\nThis dashboard will stop responding, the tray icon will turn red, and the bridge stays down until the next logon (or until it is started again from the laptop).")) return;
  setTileLoading($("actStop"), true);
  bridgeStatus("Stopping the bridge…");
  try {
    const folder = await getBridgeFolder();
    if (!folder) { bridgeStatus("Could not work out the bridge folder — stop it from the laptop instead.", "err"); return; }
    const name = "stop-bridge.ps1";
    const w = await api("write", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: folder + "\\" + name, content: controlScript(false, folder) }) });
    if (!w.json || !w.json.ok) { bridgeStatus("Could not write the stop script: " + ((w.json && w.json.error) || w.status), "err"); toast("Failed to stop bridge: could not write stop script", "error"); setTileLoading($("actStop"), false); return; }
    try {
      await api("exec", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ cmd: 'powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + folder + "\\" + name + '"' }) });
    } catch (e) { /* expected: the bridge dies before answering */ }
    bridgeStatus("Bridge stopped. This page will no longer update.", "err");
    toast("Bridge stopped", "success");
    glowTile("tile-bridge");
  } catch (err) {
    bridgeStatus("Stop request failed: " + err, "err");
    toast("Failed to stop bridge: " + err, "error");
  } finally {
    setTileLoading($("actStop"), false);
  }
}
async function openBridgeFolder() {
  const folder = await getBridgeFolder();
  if (!folder) { bridgeStatus("Could not work out the bridge folder.", "err"); return; }
  await api("exec", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cmd: 'explorer "' + folder + '"' }) });
}
async function refreshBridge() {
  try {
    const { json: st } = await api("api/ui/status");
    const el = $("brIndicator");
    if (el && st) {
      el.textContent = st.indicator_stopped ? "Paused — stopped with Esc on the laptop"
        : (st.indicator_visible ? "ON — glowing around the screen frame" : "Off — it glows while a UI action runs");
    }
  } catch (err) { /* keep old values */ }
  const link = location.origin + location.pathname + "?token=" + TOKEN;
  $("brLink").textContent = link;
  $("brToken").textContent =
    TOKEN.length > 8 ? TOKEN.slice(0, 4) + "…" + TOKEN.slice(-4) : "••••";
  const br2Link = $("br2Link"), br2Token = $("br2Token");
  if (br2Link) br2Link.textContent = link;
  if (br2Token) br2Token.textContent = $("brToken").textContent;
  const br2Status = $("br2Status");
  if (br2Status) br2Status.textContent = "Bridge identity loaded from /api/system.";
}
$("brCopyLink").onclick = e => {
  copyText(location.origin + location.pathname + "?token=" + TOKEN, e.currentTarget, "Dashboard link copied");
};
$("brCopyToken").onclick = e => copyText(TOKEN, e.currentTarget, "Token copied");
$("br2CopyLink").onclick = e => {
  copyText(location.origin + location.pathname + "?token=" + TOKEN, e.currentTarget, "Dashboard link copied");
};
$("br2CopyToken").onclick = e => copyText(TOKEN, e.currentTarget, "Token copied");
$("brRestartBtn").onclick = restartBridge;
$("brStopBtn").onclick = stopBridge;
$("brOpenFolderBtn").onclick = openBridgeFolder;

/* ---------------- autostart toggle (Bridge page) ---------------- */
async function refreshAutostart() {
  const chk = $("brAutostartChk"), st = $("brAutostartStatus");
  try {
    const { json: s } = await api("api/autostart");
    if (!s) throw new Error("no data");
    if (chk) chk.checked = !!s.enabled;
    if (st) st.textContent = s.supported === false
      ? "Autostart is only available on Windows."
      : (s.enabled ? "On — Muse Automator starts itself at every logon."
                   : "Off — Muse Automator will not start at logon. Start it from the Desktop shortcut or the tray.");
  } catch (err) {
    if (st) st.textContent = "Could not check autostart.";
  }
}
const brAutostartChk = $("brAutostartChk");
if (brAutostartChk) brAutostartChk.onchange = async () => {
  const on = brAutostartChk.checked;
  try {
    const { json: s } = await api("api/autostart", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: on }) });
    if (!s || s.ok === false) throw new Error((s && s.error) || "failed");
    toast(on ? "Autostart on — Muse Automator will start at logon." : "Autostart off — it will not start at logon.", "success");
  } catch (err) {
    toast("Could not change autostart: " + err, "error");
  }
  refreshAutostart();
};

/* ---------------- action accent tiles ---------------- */
$("actRestart").onclick = restartBridge;
$("actStop").onclick = stopBridge;
$("actSnapshot").onclick = () => { flashTile("tile-ui"); runUiAction({ action: "snapshot" }, null, null, { toast: "Snapshot taken", toastFail: "Snapshot failed", glow: "tile-ui" }); };
$("actLaunch").onclick = () => $("uiLaunchBtn").click();
$("actWindows").onclick = () => { flashTile("tile-ui"); runUiAction({ action: "list-windows" }, null, null, { toast: "Windows listed", toastFail: "Failed to list windows", glow: "tile-ui" }); };
$("actGlow").onclick = async () => {
  try {
    await glowTest(10);
    bridgeStatus("Glow forced on for 10 seconds — look at the screen frame.", "ok");
  } catch (err) { bridgeStatus("Glow failed: " + err, "err"); }
};
document.querySelectorAll(".act-tile").forEach(t => t.addEventListener("keydown", e => {
  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); t.click(); }
}));


/* ---------------- feedback: toasts, loading, glow, tween ---------------- */
function toast(msg, type) {
  const box = $("toasts");
  if (!box) return;
  const t = document.createElement("div");
  t.className = "toast " + (type || "info");
  const icon = type === "success" ? "✓" : type === "error" ? "✕" : "ℹ";
  t.innerHTML = '<span class="t-ico">' + icon + '</span><span class="t-msg"></span><button class="t-close" title="Dismiss" aria-label="Dismiss">✕</button>';
  t.querySelector(".t-msg").textContent = msg;
  t.querySelector(".t-close").onclick = () => dismissToast(t);
  box.appendChild(t);
  setTimeout(() => dismissToast(t), 4000);
}
function dismissToast(t) {
  if (!t.parentNode || t.classList.contains("out")) return;
  t.classList.add("out");
  setTimeout(() => t.remove(), 260);
}
function setLoading(btn, on, label) {
  if (!btn) return;
  if (on) {
    if (btn.dataset.orig == null) btn.dataset.orig = btn.innerHTML;
    btn.disabled = true;
    btn.classList.add("loading");
    btn.innerHTML = '<span class="spinner"></span> ' + esc(label || "Working…");
  } else {
    btn.disabled = false;
    btn.classList.remove("loading");
    if (btn.dataset.orig != null) { btn.innerHTML = btn.dataset.orig; delete btn.dataset.orig; }
  }
}
function setTileLoading(tileEl, on) {
  if (!tileEl) return;
  const ico = tileEl.querySelector(".a-ico");
  if (on) {
    if (tileEl.dataset.ico == null && ico) tileEl.dataset.ico = ico.innerHTML;
    tileEl.classList.add("busy");
    if (ico) ico.innerHTML = '<span class="spinner"></span>';
  } else {
    tileEl.classList.remove("busy");
    if (ico && tileEl.dataset.ico != null) { ico.innerHTML = tileEl.dataset.ico; delete tileEl.dataset.ico; }
  }
}
function glowTile(id) {
  const t = $(id);
  if (!t) return;
  t.classList.remove("flash");
  void t.offsetWidth;
  t.classList.add("flash");
  setTimeout(() => t.classList.remove("flash"), 1400);
}
function tweenNum(el, to, suffix) {
  if (!el) return;
  const from = parseFloat(el.dataset.v || "0");
  const start = performance.now(), dur = 450;
  function step(now) {
    const p = Math.min(1, (now - start) / dur);
    const eased = 1 - Math.pow(1 - p, 3);
    const v = Math.round(from + (to - from) * eased);
    el.innerHTML = v + suffix;
    if (p < 1) requestAnimationFrame(step);
    else el.dataset.v = String(to);
  }
  requestAnimationFrame(step);
}

/* ---------------- sidebar (collapse, nav, mobile, persistence) ---------------- */
const sideToggleBtn = $("sideToggle");
function isMobileSide() { return window.innerWidth < 768; }
function applySideDefault() {
  try {
    const saved = localStorage.getItem("bridge-side");
    if (saved === "collapsed") { document.body.classList.add("side-collapsed"); return; }
    if (saved === "open") { document.body.classList.remove("side-collapsed"); return; }
  } catch (e) {}
  if (window.innerWidth <= 1100) document.body.classList.add("side-collapsed");
}
function toggleSidebar() {
  if (isMobileSide()) {
    document.body.classList.toggle("side-open");
    return;
  }
  const collapsed = document.body.classList.toggle("side-collapsed");
  try { localStorage.setItem("bridge-side", collapsed ? "collapsed" : "open"); } catch (e) {}
  const sideEl = document.querySelector(".side");
  if (sideEl) { sideEl.classList.remove("side-settle"); void sideEl.offsetWidth; sideEl.classList.add("side-settle"); }
}
if (sideToggleBtn) sideToggleBtn.onclick = toggleSidebar;
$("sideBackdrop").onclick = () => document.body.classList.remove("side-open");
document.querySelectorAll(".snav").forEach(b => b.onclick = () => {
  if (isMobileSide()) document.body.classList.remove("side-open");
  showPage(b.dataset.page, { push: true });
});
$("sideRestart").onclick = restartBridge;
$("sideSnapshot").onclick = () => { flashTile("tile-ui"); runUiAction({ action: "snapshot" }, null, null, { toast: "Snapshot taken", toastFail: "Snapshot failed", glow: "tile-ui" }); };
$("sideThemeToggle").onclick = () => {
  const nt = root.dataset.theme === "dark" ? "light" : "dark";
  root.classList.add("theme-anim");
  setTimeout(() => root.classList.remove("theme-anim"), 350);
  setTheme(nt);
  toast("Theme changed to " + nt + " mode", "info");
};
applySideDefault();

/* ---------------- entrance stagger (top-left to bottom-right) ---------------- */
document.querySelectorAll(".wall .tile").forEach((t, i) => t.style.setProperty("--i", i));

/* ---------------- input validation feedback (UI extra args) ---------------- */
const uiArgsInput = $("uiArgs"), uiArgsHint = $("uiArgsHint");
if (uiArgsInput) uiArgsInput.addEventListener("input", () => {
  const raw = uiArgsInput.value.trim();
  uiArgsInput.classList.remove("field-invalid", "field-valid", "shake");
  if (!raw) { uiArgsHint.textContent = ""; uiArgsHint.className = "field-hint"; return; }
  try {
    const v = JSON.parse(raw);
    if (!Array.isArray(v)) throw new Error("must be a JSON list");
    uiArgsInput.classList.add("field-valid");
    uiArgsHint.textContent = "✓ valid JSON list";
    uiArgsHint.className = "field-hint ok";
  } catch (e) {
    uiArgsInput.classList.add("field-invalid", "shake");
    uiArgsHint.textContent = "Not a valid JSON list: " + e.message;
    uiArgsHint.className = "field-hint err";
  }
});

/* ---------------- boot ---------------- */
showPageFromHash();
browse(".");
refreshProcesses();
refreshUiStatus();
refreshBridge();
refreshAutostart();
</script>
</body>
</html>

"""


def _banner():
    bar = "═" * WIDTH
    dash_url = f"http://127.0.0.1:{PORT}/dashboard?token={TOKEN}"
    _p(bar)
    _p(f"  {BOLD}{WHITE}███╗   ███╗██╗███╗   ██╗███╗   ███╗██╗███╗   ██╗{RESET}")
    _p(f"  {BOLD}{WHITE}████╗ ████║██║████╗  ██║████╗ ████║██║████╗  ██║{RESET}")
    _p(f"  {BOLD}{WHITE}██╔████╔██║██║██╔██╗ ██║██╔████╔██║██║██╔████╔██║{RESET}")
    _p(f"  {BOLD}{WHITE}██║╚██╔╝██║██║██║╚██╗██║██║╚██╔╝██║██║╚██╗██║{RESET}")
    _p(f"  {BOLD}{WHITE}██║ ╚═╝ ██║██║██║╚██╗██║██║╚██╗██║██║╚██╗██║{RESET}")
    _p(f"  {BOLD}{WHITE}╚═╝     ╚═╝╚═╝╚═╝  ╚═══╝╚═╝     ╚═╝╚═╝╚═╝  ╚═══╝{RESET}")
    _p(f"           {YELLOW}{BOLD}B R I D G E{RESET}  {DIM}v{VERSION}{RESET}")
    _p(bar)
    _p(f"  {BOLD}TOKEN{RESET}  {BOLD}{YELLOW}▌{TOKEN}▐{RESET}")
    if _TOKEN_FRESH:
        _p(f"  {DIM}Saved to bridge_token.txt - paste it to Muse once;{RESET}")
        _p(f"  {DIM}it is reused automatically on every restart.{RESET}")
    else:
        _p(f"  {DIM}Reused saved token from bridge_token.txt.{RESET}")
    _p(f"  {BOLD}DASHBOARD{RESET}  {CYAN}{dash_url}{RESET}")
    _p(f"  {DIM}Open that link to watch everything live in your browser.{RESET}")
    _p(f"  {DIM}Tabs: Activity · Files · Console · System · Processes · UI Automation{RESET}")
    _p(f"  {DIM}Listening on port {RESET}{BOLD}{PORT}{RESET}"
       f"{DIM} · Tailscale network only{RESET}")
    _p(f"  {DIM}UI automation:{RESET}  "
       f"{GREEN if find_agent_desktop()[0] else RED}"
       f"{'agent-desktop found' if find_agent_desktop()[0] else 'agent-desktop NOT found - see README'}{RESET}")
    _p(f"  {DIM}Press {RESET}{BOLD}Ctrl+C{RESET}{DIM} to stop.{RESET}")
    _p(bar)


def _summary():
    up = datetime.datetime.now() - _STARTED_AT
    mins, secs = divmod(int(up.total_seconds()), 60)
    bar = "─" * WIDTH
    _p("")
    _p(bar)
    _p(f"  {BOLD}Session summary{RESET}  {DIM}· uptime {mins}m {secs}s{RESET}")
    _p(f"  {DIM}requests:{RESET} {_REQUEST_COUNT}   "
       f"{DIM}reads:{RESET} {_STATS['read']}   "
       f"{DIM}lists:{RESET} {_STATS['ls']}   "
       f"{DIM}writes:{RESET} {_STATS['write']}   "
       f"{DIM}commands:{RESET} {_STATS['exec']}   "
       f"{DIM}ui:{RESET} {_STATS['ui']}")
    _p(f"  {DIM}bytes written:{RESET} {_fmt_size(_STATS['bytes_written'])}")
    _p(bar)


def main():
    # Windowless (PyInstaller) builds get a cp1252 or missing stdout; the
    # banner uses box-drawing characters. Force UTF-8 so printing never
    # crashes the bridge before it starts serving.
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    global PORT
    ap = argparse.ArgumentParser(
        description="Muse Automator 2.16.6 -- Windows laptop bridge (stdlib only).")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT,
                    help=f"port to listen on (default {DEFAULT_PORT})")
    ap.add_argument("--host", default="0.0.0.0",
                    help="interface to bind (default 0.0.0.0)")
    args = ap.parse_args()
    PORT = args.port
    try:
        threading.Thread(target=_automation_engine, daemon=True).start()
        threading.Thread(target=lambda: _fix_dashboard_shortcut(),
                         daemon=True).start()
        server = ThreadingHTTPServer((args.host, PORT), Handler)
    except OSError:
        _p(f"{RED}Port {PORT} is already in use - a bridge is already running. "
           f"Not starting a second one.{RESET}")
        return 1
    _banner()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _summary()
        _p(f"{GRAY}Bridge stopped.{RESET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
