"""The shell helper toggles tmux and never replaces the codex executable."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ShellTests(unittest.TestCase):
    def test_helper(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(PATH=os.environ["PATH"], HOME=home, TMUX="/tmp/mock,1,1",
                       PLUGIN=str(ROOT / "scroll.sh"))
            for shell in (["bash", "--norc", "--noprofile"], ["zsh", "-f"]):
                with self.subTest(shell=shell[0]):
                    command = """
                        tmux() { printf '%s\\n' "$*"; }
                        codex() { echo existing; }
                        source "$PLUGIN"
                        codex
                        tmux-scroll off
                        tmux-scroll on
                        tmux-scroll live
                        tmux-scroll reader
                    """
                    result = subprocess.run([*shell, "-ic", command], env=env,
                                            capture_output=True, text=True, check=True)
                    self.assertIn("existing", result.stdout)
                    self.assertIn("set-option -g @native-scroll-codex off", result.stdout)
                    self.assertIn("set-option -g @native-scroll-codex on", result.stdout)
                    self.assertIn("set-option -g @native-scroll-wheel live", result.stdout)
                    self.assertIn("set-option -g @native-scroll-wheel reader", result.stdout)
                    for opts in (["-c"], ["-ic"]):
                        script = ('unset TMUX; ' if opts == ["-ic"] else '') + \
                                 'source "$PLUGIN"; ! typeset -f tmux-scroll'
                        subprocess.run([*shell, *opts, script], env=env,
                                       capture_output=True, check=True)
