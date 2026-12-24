"""Drive a real tmux client through a disposable pseudo-terminal."""

from contextlib import closing
import fcntl
import json
import sqlite3
import os
from pathlib import Path
import pty
import select
import shlex
import struct
import subprocess
import tempfile
import termios
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
UP = b"\x1b[<64;10;6M"
DOWN = b"\x1b[<65;10;6M"
HISTORY = "seq 1 500; exec sleep 90"


class ScrollTests(unittest.TestCase):
    def tmux(self, *args):
        return subprocess.check_output(
            [*self.command, *args], env=self.env, text=True, timeout=5
        ).strip()

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        socket = str(self.root / "test.sock")
        self.env = dict(os.environ, TERM="xterm-256color", SHELL="/bin/sh",
                        CODEX_HOME=str(self.root / "codex-home"))
        self.env.pop("TMUX", None)
        self.env.pop("TMUX_PANE", None)
        self.command = ["tmux", "-S", socket, "-f", "/dev/null"]
        self.tmux("new-session", "-d", "-x", "100", "-y", "25", "-s", "test", HISTORY)
        self.addCleanup(self.tmux, "kill-server")
        self.tmux("set", "-g", "mouse", "on")
        self.tmux("setw", "-g", "mode-keys", "vi")
        self.tmux("set", "-s", "set-clipboard", "off")
        self.tmux("run-shell", shlex.quote(str(ROOT / "native-scroll.tmux")))
        self.master, slave = pty.openpty()
        self.addCleanup(os.close, slave)
        self.addCleanup(os.close, self.master)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 25, 100, 0, 0))
        client = subprocess.Popen(
            [*self.command, "attach-session", "-t", "test"], env=self.env,
            stdin=slave, stdout=slave, stderr=slave,
        )
        self.addCleanup(client.wait, 5)
        self.addCleanup(client.terminate)
        self.wait_for(lambda: self.tmux("list-clients", "-F", "#{client_session}"), "test")
        self.drain(0.08)

    def drain(self, delay):
        output = bytearray()
        end = time.monotonic() + delay
        while time.monotonic() < end:
            if select.select([self.master], [], [], max(0, end - time.monotonic()))[0]:
                output.extend(os.read(self.master, 65536))
        return bytes(output)

    def wait_for(self, read, expected):
        end = time.monotonic() + 3
        while (actual := read()) != expected:
            if time.monotonic() >= end:
                self.assertEqual(actual, expected)
            self.drain(0.02)

    def state(self, pane="%0"):
        return self.tmux("display", "-pt", pane, "#{pane_mode}:#{scroll_position}")

    def wheel(self, data, position, pane="%0"):
        os.write(self.master, data)
        self.drain(0.03)
        expected = ":" if position is None else f"copy-mode:{position}"
        self.wait_for(lambda: self.state(pane), expected)

    def test_mouse_reporting_application_receives_wheel(self):
        # Echo the actual bytes as decimal values, avoiding any dependency on Vim.
        app = (
            r"seq 1 500; stty raw -echo; printf '\033[?1049h\033[?1002h\033[?1006h'; "
            f"dd bs=1 count={len(UP + DOWN)} 2>/dev/null | od -An -tu1 -v; sleep 60"
        )
        self.tmux("new-window", app)
        self.wait_for(lambda: self.tmux("display", "-p", "#{mouse_any_flag}"), "1")
        os.write(self.master, UP + DOWN)
        self.wait_for(
            lambda: self.tmux("capture-pane", "-p").split(),
            [str(byte) for byte in UP + DOWN],
        )
        self.assertEqual(self.state("%1"), ":")

    def test_normal_shell_retains_tmux_wheel(self):
        self.wheel(UP, 0)
        self.wheel(UP, 5)
        self.wheel(DOWN, None)

    def test_custom_binding_survives_install_and_reload(self):
        self.tmux("bind", "-T", "root", "WheelUpPane", "set", "-g", "@original", "hit")
        for _ in range(2):
            self.tmux("run-shell", shlex.quote(str(ROOT / "native-scroll.tmux")))
        os.write(self.master, UP)
        self.wait_for(lambda: self.tmux("show", "-gqv", "@original"), "hit")
        self.assertEqual(self.tmux("list-keys", "-T", "root", "WheelUpPane")
                         .count("@native-scroll-codex"), 1)

    def test_upgrade_existing_reader_bindings(self):
        self.check_upgrade(live=False)

    def test_upgrade_existing_live_bindings(self):
        self.check_upgrade(live=True)

    def check_upgrade(self, live):
        from scripts import install
        for key, command in (("WheelUpPane", install.UP), ("WheelDownPane", install.DOWN),
                             ("[", install.PREFIX["["])):
            target = "prefix '[' if-shell -F" if key == "[" else f"root {key} if-shell -F -t ="
            condition = install.ACTIVE
            if live and key == "[":
                condition = "#{&&:" + condition + "," + install.USE_READER + "}"
            elif live:
                command = (f"if-shell -F -t = '{install.USE_READER}' "
                           f"{{ {command} }} {{ send-keys -M -t = }}")
            legacy = (f"bind-key -T {target} '{condition}' "
                      f"{{ {command} }} {{ set-option -g @original '{key}' }}\n")
            subprocess.run([*self.command, "source-file", "-"], input=legacy,
                           text=True, env=self.env, check=True)
        for _ in range(2):
            self.tmux("run-shell", shlex.quote(str(ROOT / "native-scroll.tmux")))
        for key, data in (("WheelUpPane", UP), ("WheelDownPane", DOWN), ("[", b"\x02[")):
            binding = self.tmux("list-keys", "-T", "prefix" if key == "[" else "root", key)
            self.assertEqual(binding.count("@native-scroll-wheel"), 1)
            self.assertEqual(binding.count("@native-scroll-codex"), 1)
            if key != "[":
                self.assertEqual(binding.count("mouse_sgr_flag"), 1)
            os.write(self.master, data)
            self.wait_for(lambda: self.tmux("show", "-gqv", "@original"), key)

    def fixture(self, split=False, prior_history=False):
        home = Path(self.env["CODEX_HOME"])
        (home / "sessions").mkdir(parents=True)
        uid = "12345678-0000-0000-1111-0123456789ab"
        file = home / "sessions" / f"rollout-{uid}.jsonl"
        with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
            db.execute("CREATE TABLE threads (id, rollout_path, cwd, name, archived)")
            db.execute("INSERT INTO threads VALUES (?, ?, ?, 'fixture', 0)",
                       (uid, str(file), str(self.root)))
            db.commit()
        with file.open("w") as stream:
            for i in range(120):
                item = {"type": "AgentMessage", "content": [{"type": "Text", "text": f"Check-{i:03}"}]}
                payload = {"type": "item_completed", "item": item}
                print(json.dumps({"type": "event_msg", "payload": payload}), file=stream)
        # A real foreground process named codex with a fake screen and a PTY.
        subprocess.run(["cc", str(ROOT / "tests/fixture.c"), "-o", str(self.root / "codex")],
                       check=True)
        command = ["split-window", "-h"] if split else ["new-window"]
        # Leave the launch line immediately above the alternate screen.
        setup = "printf 'previous output\\n~ > codex --flag\\n'; seq 1 23; " if prior_history else ""
        self.tmux(*command, "-c", str(self.root), setup + "exec ./codex")
        self.tmux("select-pane", "-T", "fixture")
        self.wait_for(lambda: self.tmux("display", "-p", "#{mouse_any_flag}"), "1")
        self.assertEqual(self.tmux("display", "-p", "#{b:pane_current_command}"), "codex")
        if prior_history:
            self.assertIn("~ > codex --flag", self.tmux("capture-pane", "-p", "-S", "-1"))
        self.drain(0.1)

    def expect(self, marker):
        data = b""
        end = time.monotonic() + 5
        while marker not in data and time.monotonic() < end:
            data += self.drain(0.07)
        self.assertTrue(marker in data, f"Expected {marker!r} in terminal output, tail={data[-320:]!r}")
        return data

    def test_live_wheel_only_forwards_scroll_to_hovered_codex(self):
        self.fixture(split=True)
        self.tmux("select-pane", "-t", "%1", "-T", "unmatched")
        self.tmux("select-pane", "-t", "%0")
        before = self.tmux("capture-pane", "-pt", "%1")
        events = UP * 6 + DOWN * 3
        offset = int(self.tmux("display", "-pt", "%1", "#{pane_left}"))
        os.write(self.master, events.replace(b";10;", f";{offset + 10};".encode()))
        log = self.root / "received"
        self.wait_for(lambda: log.read_bytes() if log.exists() else b"", events)
        self.assertEqual(self.tmux("show", "-pqv", "-t", "%1", "@native-scroll-pending"), "")
        self.assertEqual(self.tmux("display", "-p", "#{pane_id}"), "%0")
        self.assertEqual(self.tmux("capture-pane", "-pt", "%1"), before)
        self.assertEqual(self.state("%1"), ":")

    def test_live_wheel_redirects_composer_and_footer_only(self):
        self.fixture()
        events = (UP + b"\x1b[<64;80;21M" + b"\x1b[<65;4;24M" + DOWN)
        expected = (UP + b"\x1b[<64;4;3M" + b"\x1b[<65;4;3M" + DOWN)
        log = self.root / "received"
        os.write(self.master, events)
        self.wait_for(lambda: log.read_bytes() if log.exists() else b"", expected)
        self.tmux("set", "-g", "@native-scroll-codex", "off")
        os.write(self.master, events)
        self.wait_for(log.read_bytes, expected + events)

    def test_live_wheel_leaves_copy_mode_without_exposing_shell(self):
        self.fixture(prior_history=True)
        log = self.root / "received"
        sent = b""
        for mode, event in (("vi", UP), ("emacs", DOWN)):
            self.tmux("setw", "mode-keys", mode)
            os.write(self.master, b"\x02[")
            self.wait_for(lambda: self.state("%1"), "copy-mode:0")
            os.write(self.master, event * 3)
            sent += event * 3
            self.assertNotIn(b"codex --flag", self.drain(0.12))
            self.wait_for(lambda: log.read_bytes() if log.exists() else b"", sent)
            self.assertEqual(self.state("%1"), ":")

        self.tmux("set", "-g", "@native-scroll-codex", "off")
        self.tmux("copy-mode")
        os.write(self.master, UP)
        self.expect(b"codex --flag")
        self.assertEqual(log.read_bytes(), sent)

    def test_wheel_preserves_keyboard_selection(self):
        self.fixture(prior_history=True)
        self.tmux("copy-mode")
        self.tmux("send", "-X", "begin-selection")
        os.write(self.master, UP + DOWN)
        self.drain(0.12)
        self.assertEqual(self.state("%1"), "copy-mode:0")
        self.assertEqual(self.tmux("display", "-p", "#{selection_active}"), "1")
        self.assertFalse((self.root / "received").exists())

    def test_drag_to_top_stays_on_the_current_screen(self):
        self.fixture(prior_history=True)
        for mode in ("vi", "emacs"):
            self.tmux("setw", "mode-keys", mode)
            for event in (b"\x1b[<0;10;5M", b"\x1b[<32;5;3M", b"\x1b[<32;1;1M", UP):
                os.write(self.master, event)
                self.assertNotIn(b"codex --flag", self.drain(0.09))
            self.assertEqual(self.state("%1"), "copy-mode:0")
            os.write(self.master, b"\x1b[<0;1;1m")
            self.wait_for(lambda: self.state("%1"), ":")
            self.assertEqual(self.tmux("show-buffer"), "Visible text")
            self.assertFalse((self.root / "received").exists())

    def test_hovered_codex_in_split_preserves_keyboard_focus(self):
        self.fixture(split=True)
        self.tmux("select-pane", "-t", "%0")
        self.tmux("set", "-g", "@native-scroll-wheel", "reader")
        self.tmux("set", "-g", "@native-scroll-lines", "2")
        self.drain(0.05)
        os.write(self.master, UP.replace(b";10;", b";75;") * 3)
        self.expect(b"[6/")
        os.write(self.master, b"q")
        self.expect(b"Draft stays here")
        self.assertEqual(self.tmux("display", "-p", "#{pane_id}"), "%0")
        self.assertEqual(self.state(), ":")
        self.assertFalse((self.root / "received").exists())

    def test_unknown_title_uses_visible_copy_mode(self):
        self.fixture()
        self.tmux("set", "-g", "@native-scroll-wheel", "reader")
        self.tmux("select-pane", "-T", "no match")
        os.write(self.master, b"\x02[")
        self.wait_for(lambda: self.state("%1"), "copy-mode:0")
        self.assertFalse((self.root / "received").exists())

    def test_history_scroll_search_copy_and_return(self):
        self.fixture()
        self.tmux("set", "-g", "@native-scroll-wheel", "reader")
        os.write(self.master, UP * 4)
        self.expect(b"[4/")
        os.write(self.master, DOWN * 4)
        self.expect(b"Draft stays here")
        self.wait_for(lambda: self.tmux("show", "-pqv", "@native-scroll-pending"), "")
        os.write(self.master, b"\x02[")
        self.expect(b"Check-119")
        os.write(self.master, b"?")
        self.expect(b"search up")
        os.write(self.master, b"Check-020\r")
        self.expect(b"Check-019")
        os.write(self.master, b"V")
        self.drain(0.1)
        os.write(self.master, b"y")
        self.expect(b"Draft stays here")
        self.wait_for(lambda: self.tmux("list-buffers", "-F", "#{buffer_name}"), "buffer0")
        self.assertEqual(self.tmux("show-buffer"), "Check-020")
        self.assertFalse((self.root / "received").exists())
        self.tmux("set", "-g", "@native-scroll-wheel", "live")
        os.write(self.master, b"\x02[")
        self.wait_for(lambda: self.state("%1"), "copy-mode:0")
        self.assertIn("Visible text", self.tmux("capture-pane", "-p"))

    def test_drag_and_bypass(self):
        self.fixture()
        for event in (b"\x1b[<0;1;1M", b"\x1b[<32;3;1M", b"\x1b[<32;7;1M", b"\x1b[<0;7;1m"):
            os.write(self.master, event)
            self.drain(0.07)
        self.assertIn("Visibl", self.tmux("show-buffer"))
        log = self.root / "received"
        self.assertFalse(log.exists())
        self.tmux("set", "-g", "@native-scroll-codex", "off")
        os.write(self.master, UP + DOWN)
        self.wait_for(lambda: log.read_bytes() if log.exists() else b"", UP + DOWN)

    def test_drag_inside_history_in_emacs_mode(self):
        self.fixture()
        self.tmux("set", "-g", "@native-scroll-wheel", "reader")
        self.tmux("setw", "mode-keys", "emacs")
        os.write(self.master, UP * 3)
        self.expect(b"[3/")
        # Messages occupy three lines each. Row 16 contains Check-117.
        for event in (b"\x1b[<0;1;16M", b"\x1b[<32;3;16M", b"\x1b[<32;10;16M", b"\x1b[<0;10;16m"):
            os.write(self.master, event)
            self.drain(0.08)
        self.wait_for(lambda: self.tmux("list-buffers", "-F", "#{buffer_name}"), "buffer0")
        self.assertEqual(self.tmux("show-buffer"), "Check-117")
        self.assertFalse((self.root / "received").exists())
