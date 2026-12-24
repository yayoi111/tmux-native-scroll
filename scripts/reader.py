"""Open a pane-sized, read-only tmux copy mode above a live CLI composer."""

import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import contextmanager, suppress

sys.path.insert(0, str(Path(__file__).resolve().parent))
import transcript


def run(args, data=None, timeout=5):
    return subprocess.run(
        args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        check=True, timeout=timeout,
    ).stdout


def outer(*args, data=None, timeout=5):
    return run(["tmux", *args], data, timeout)


def body_height(lines):
    # Locate the actual composer so multiline drafts stay visible too.
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].lstrip().startswith("›"):
            return i - 1
    return len(lines) - 5


def resolve(pane):
    fmt = "#{pane_tty}\t#{pane_current_path}\t#{pane_title}"
    tty, cwd, title = outer("display", "-pt", pane, fmt).decode().rstrip("\n").split("\t", 2)
    pid = transcript.foreground(tty)
    if pid is None:
        return None
    root = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    path = transcript.codex_path(root, cwd, title)
    return (pid, path) if path else None


@contextmanager
def reader(width, height, mode, step, text):
    # Keep the scratch pane out of the user's sessions and persistence plugins.
    with tempfile.TemporaryDirectory(prefix="tns-", dir="/tmp") as directory:
        socket = str(Path(directory) / "tmux.sock")
        base = ["tmux", "-S", socket, "-f", "/dev/null"]

        def inner(*args, data=None):
            return run([*base, *args], data)

        try:
            inner("new-session", "-d", "-s", "read", "-x", str(width), "-y", str(height),
                  "/bin/sleep", "86400", ";",
                  "set", "-g", "status", "off", ";",
                  "set", "-g", "mouse", "on", ";",
                  "set", "-s", "set-clipboard", "off", ";",
                  "set", "-g", "prefix", "None", ";",
                  "set", "-g", "history-limit", "50000", ";",
                  "setw", "-g", "mode-keys", mode, ";",
                  "split-window", "-h", "", ";", "kill-pane", "-t", "%0")
            # Never pass conversation text in argv, environment or a disk file.
            inner("display-message", "-I", "-t", "%1", data=text)
            table = "copy-mode-vi" if mode == "vi" else "copy-mode"
            keys = []
            for key, action in (("WheelUpPane", "scroll-up"), ("WheelDownPane", "scroll-down")):
                keys.extend(["bind", "-T", table, key, "send", "-X", "-N", step, action, ";"])
            for key in ("Enter", "MouseDragEnd1Pane", "y"):
                keys.extend(["bind", "-T", table, key, "send", "-X", "copy-selection-and-cancel", ";"])
            inner(*keys, "bind", "-T", table, "q", "send", "-X", "cancel", ";",
                  "copy-mode", "-e", ";",
                  "set-hook", "-g", "pane-mode-changed",
                  'if-shell -F "#{==:#{pane_in_mode},0}" "detach-client -s read"')
            yield socket
        finally:
            subprocess.run([*base, "kill-server"], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=3)


def copy_back(socket, client):
    try:
        selection = run(["tmux", "-S", socket, "show-buffer"])
    except subprocess.CalledProcessError:
        return  # User cancelled without selecting anything.
    if not selection:
        return
    # No shell interpolation and no copy of the entire log to the outer server.
    clipboard = outer("show-option", "-sqv", "set-clipboard").strip()
    flags = ["-w", "-t", client] if clipboard in (b"on", b"external") else []
    outer("load-buffer", *flags, "-", data=selection)
    command = outer("show-option", "-sqv", "copy-command").decode().strip()
    if command in ("pbcopy", "wl-copy"):
        # A missing local clipboard (e.g. over SSH) must not cancel the tmux copy.
        with suppress(OSError, subprocess.SubprocessError):
            run([command], selection)


def open_history(pane, client, wheel):
    target = resolve(pane)
    if not target:
        return False
    _, path = target
    text = transcript.transcript(path)
    if not text:
        return False
    fmt = "#{pane_width} #{pane_height} #{mode-keys} #{@native-scroll-lines}"
    width, height, mode, step = outer("display", "-pt", pane, fmt).decode().rstrip("\n").split(" ", 3)
    step = step if re.fullmatch("[1-9]", step) else "1"
    screen = outer("capture-pane", "-pt", pane).decode(errors="replace").splitlines()
    rows = body_height(screen)
    if rows < 4 or rows >= int(height) or int(width) < 12:
        return False
    with reader(int(width), rows, mode, step, text) as socket:
        # The user may have changed windows while the snapshot was loading.
        window = outer("display", "-pt", pane, "#{window_id}").strip()
        clients = outer("list-clients", "-F", "#{client_name} #{window_id}").splitlines()
        if client.encode() + b" " + window not in clients or resolve(pane) != target:
            return True
        if wheel:
            pending = outer("show", "-pqv", "-t", pane, "@native-scroll-pending").strip()
            ticks = int(pending or b"0")
            if ticks <= 0:
                return True
            run(["tmux", "-S", socket, "send", "-X", "-N", str(min(ticks * int(step), 50000)), "scroll-up"])
        outer("display-popup", "-BE", "-c", client, "-t", pane, "-x", "P",
              "-y", "#{popup_pane_top}", "-w", width, "-h", str(rows),
              "env", "-u", "TMUX", "-u", "TMUX_PANE", "tmux", "-S", socket,
              "attach-session", "-t", "read", timeout=None)
        copy_back(socket, client)
    return True


if __name__ == "__main__":
    pane, client, origin = sys.argv[1:]
    wheel = origin == "wheel"
    try:
        ok = open_history(pane, client, wheel)
    except (OSError, ValueError, sqlite3.Error, subprocess.SubprocessError):
        ok = False
    finally:
        if wheel:
            subprocess.run(["tmux", "set", "-pu", "-t", pane, "@native-scroll-pending"],
                           stderr=subprocess.DEVNULL)
    if not ok:
        if not wheel:
            outer("copy-mode", "-t", pane)
        outer("display-message", "-c", client, "Codex history unavailable. Try /rename or prefix + [ to select visible text.")
