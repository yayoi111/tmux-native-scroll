"""Check interactive shell integration using stand-ins, without calling AI services."""

import os
from pathlib import Path
import pty
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SHELLS = (["bash", "--norc", "--noprofile"], ["zsh", "-f"])


class ShellTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.log = self.home / "calls"
        for name in ("codex", "claude"):
            stub = self.home / name
            stub.write_text("""#!/bin/sh
{
    printf '%s %s' "$(basename "$0")" "$CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN"
    for arg do printf '<%s>' "$arg"; done
    printf '\\n'
} >> "$LOG"
""")
            stub.chmod(0o755)

    def run_shell(self, shell, script, *, tmux=True, interactive=True):
        env = {
            "HOME": str(self.home), "TERM": "xterm-256color",
            "PATH": str(self.home) + os.pathsep + os.environ["PATH"],
            "LOG": str(self.log), "PLUGIN": str(ROOT / "scroll.sh"),
        }
        if tmux:
            env["TMUX"] = "/tmp/test,0,0"
        self.log.write_text("")
        master, slave = pty.openpty()
        try:
            subprocess.run(
                [*shell, "-ic" if interactive else "-c", script],
                stdin=slave, stdout=slave, stderr=subprocess.PIPE,
                env=env, timeout=5, check=True, text=True,
            )
        finally:
            os.close(slave)
            os.close(master)
        return self.log.read_text().splitlines()

    def test_interactive_and_escape_hatches(self):
        for shell in SHELLS:
            with self.subTest(shell=shell[0]):
                actual = self.run_shell(shell, """
                    source "$PLUGIN"
                    source "$PLUGIN"
                    codex resume 'two words'
                    codex --no-alt-screen
                    codex -c tui.alternate_screen=always
                    codex exec 'two words'
                    codex < /dev/null
                    command codex
                    claude --resume
                    command claude
                    CLAUDE_CODE_NO_FLICKER=1 claude
                    claude -p hello
                """)
                self.assertEqual(actual, [
                    "codex <--no-alt-screen><resume><two words>",
                    "codex <--no-alt-screen>",
                    "codex <-c><tui.alternate_screen=always>",
                    "codex <exec><two words>", "codex ", "codex ",
                    "claude 1<--resume>", "claude ", "claude ", "claude <-p><hello>",
                ])

    def test_shell_scope(self):
        for shell in SHELLS:
            with self.subTest(shell=shell[0]):
                for opts in ({"tmux": False}, {"interactive": False}):
                    actual = self.run_shell(shell, 'source "$PLUGIN"; codex; claude', **opts)
                    self.assertEqual(actual, ["codex ", "claude "])

    def test_existing_alias_and_function(self):
        for shell in SHELLS:
            with self.subTest(shell=shell[0]):
                actual = self.run_shell(shell, """
                    alias codex='codex original'
                    claude() { command claude original; }
                    source "$PLUGIN"
                    eval 'codex'
                    claude
                """)
                self.assertEqual(actual, ["codex <original>", "claude <original>"])
