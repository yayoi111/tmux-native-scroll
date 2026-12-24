"""Read only visible messages of an identified local CLI conversation."""

import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
from collections import deque

UUID = re.compile(r"[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}")
CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")
MAX_READ = 64 * 1024 * 1024
MAX_TEXT = 2 * 1024 * 1024


def foreground(tty):
    """Find a foreground process group leader on a local PTY, never via pane title."""
    if not re.fullmatch(r"/dev/(?:pts/\d+|tty[\w.-]+)", tty):
        return None
    rows = subprocess.check_output(
        ["ps", "-t", tty, "-o", "pid=,tpgid=,comm="], text=True, timeout=2,
    )
    for row in rows.splitlines():
        pid, group, command = row.split(None, 2)
        name = os.path.basename(command)
        if pid == group and name == "codex":
            return int(pid)
    return None


def under(path, root):
    return path.is_file() and path.resolve().is_relative_to(root.resolve())


def codex_path(root, cwd, title):
    # A shared Codex daemon may own all the files. Never choose by recency.
    title = re.sub(r"^[\u2800-\u28ff]\s+", "", title.strip())
    title = re.sub(r"^\[ [!.] \] Action Required \| ", "", title)
    if not title or not cwd:
        return None
    databases = [p for p in root.glob("state_*.sqlite")
                 if re.fullmatch(r"state_\d+", p.stem) and under(p, root)]
    if not databases:
        return None
    database = max(databases, key=lambda p: int(p.stem.split("_")[1]))
    db = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.2)
    try:
        rows = db.execute(
            "SELECT id, rollout_path FROM threads WHERE archived=0 AND cwd=? "
            "AND length(name)>0 AND (name=? OR name || ' | ' || ? = ?) LIMIT 2",
            (cwd, title, Path(cwd).name, title),
        ).fetchall()
    finally:
        db.close()
    if len(rows) != 1:
        return None
    session, path = rows[0]
    p = Path(path)
    if (UUID.fullmatch(session) and p.name.endswith(f"-{session}.jsonl")
            and under(p, root / "sessions")):
        return p
    return None


def visible_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part["text"] for part in content
                         if isinstance(part, dict) and part.get("type") in ("text", "Text")
                         and isinstance(part.get("text"), str))
    return ""


def message(row):
    # Only public transcript events. Raw response items may contain context,
    # tools, internal roles or duplicate messages and are intentionally ignored.
    payload = row.get("payload")
    if row.get("type") != "event_msg" or not isinstance(payload, dict):
        return None
    if payload.get("type") == "item_completed":
        item = payload.get("item")
        if not isinstance(item, dict):
            return None
        role = {"UserMessage": "user", "AgentMessage": "assistant"}.get(item.get("type"))
        value = item.get("content")
    else:
        role = {"user_message": "user", "agent_message": "assistant"}.get(payload.get("type"))
        value = payload.get("message")
    if role not in ("user", "assistant"):
        return None
    text = CONTROL.sub("", visible_text(value).replace("\r\n", "\n").expandtabs(4)).strip()
    return (role, text) if text else None


def transcript(path):
    messages = deque()
    total = 0
    with path.open("rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        if size > MAX_READ:
            stream.seek(size - MAX_READ)
            stream.readline(MAX_READ)
        while stream.tell() < size:
            line = stream.readline(size - stream.tell())
            if b'"event_msg"' not in line:
                continue
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if not isinstance(row, dict):
                continue
            entry = message(row)
            if entry:
                role, text = entry
                label = "\033[1;36mYou" if role == "user" else "\033[1;32mCodex"
                chunk = (label + "\033[0m\n" + text[-MAX_TEXT:]).encode("utf-8", "replace")
                messages.append(chunk)
                total += len(chunk)
                while len(messages) > 1 and total > MAX_TEXT:
                    total -= len(messages.popleft())
    return b"\n\n".join(messages)
