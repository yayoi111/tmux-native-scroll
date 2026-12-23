"""Drive a real tmux client through a disposable pseudo-terminal."""

import fcntl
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
        socket = str(Path(temp.name) / "test.sock")
        self.env = dict(os.environ, TERM="xterm-256color", SHELL="/bin/sh")
        self.env.pop("TMUX", None)
        self.env.pop("TMUX_PANE", None)
        self.command = ["tmux", "-S", socket, "-f", "/dev/null"]
        self.tmux("new-session", "-d", "-x", "100", "-y", "25", "-s", "test", HISTORY)
        self.addCleanup(self.tmux, "kill-server")
        self.tmux("set", "-g", "mouse", "on")
        self.tmux("setw", "-g", "mode-keys", "vi")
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
        end = time.monotonic() + delay
        while time.monotonic() < end:
            if select.select([self.master], [], [], max(0, end - time.monotonic()))[0]:
                os.read(self.master, 65536)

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

    def test_steps_bursts_and_return_to_prompt(self):
        for table in ("vi", "emacs"):
            with self.subTest(table=table):
                self.tmux("setw", "mode-keys", table)
                self.wheel(UP, 1)
                self.wheel(UP, 2)
                self.wheel(DOWN, 1)
                self.wheel(DOWN, None)
                self.wheel(UP * 32, 32)
                self.wheel(DOWN * 32, None)

    def test_reload_and_live_setting(self):
        self.tmux("source-file", str(ROOT / "scroll.conf"))
        self.tmux("set", "-g", "@native-scroll-lines", "3")
        self.wheel(UP, 3)
        self.wheel(UP, 6)
        self.wheel(DOWN, 3)
        self.tmux("set", "-g", "@native-scroll-lines", "bad")
        self.wheel(DOWN, 2)
        self.wheel(DOWN * 2, None)

    def test_pane_under_pointer_keeps_keyboard_focus_elsewhere(self):
        self.tmux("split-window", "-h", HISTORY)
        self.wheel(UP * 4, 4)
        self.assertEqual(self.state("%1"), ":")
        self.assertEqual(self.tmux("display", "-p", "#{pane_id}"), "%1")
        self.wheel(DOWN * 4, None)
        self.assertEqual(self.tmux("display", "-p", "#{pane_id}"), "%1")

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

    def test_alt_screen_without_mouse(self):
        self.tmux("new-window", r"seq 1 500; printf '\033[?1049h'; sleep 60")
        self.wait_for(lambda: self.tmux("display", "-p", "#{alternate_on}"), "1")
        self.wheel(UP, 1, "%1")
        self.wheel(DOWN, None, "%1")

    def test_no_history_does_not_trap_input(self):
        self.tmux("new-window", "sleep 60")
        self.wheel(UP * 2, None, "%1")
