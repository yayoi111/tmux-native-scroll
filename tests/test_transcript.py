import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts import transcript
from scripts.reader import body_height


class TranscriptTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.session = "00000000-0000-0000-0000-000000000001"
        (self.home / "sessions").mkdir()
        self.path = self.home / "sessions" / f"rollout-{self.session}.jsonl"
        self.path.touch()
        self.db = sqlite3.connect(self.home / "state_5.sqlite")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE threads (id, rollout_path, cwd, name, archived)")
        self.db.execute("INSERT INTO threads VALUES (?, ?, '/test/project', 'Topic', 0)",
                        (self.session, str(self.path)))
        self.db.commit()

    def test_match_same_directory_and_name(self):
        for title in ("Topic", "⠋ Topic | project", "[ . ] Action Required | Topic | project"):
            self.assertEqual(transcript.codex_path(self.home, "/test/project", title), self.path)
        self.assertIsNone(transcript.codex_path(self.home, "/other/project", "Topic"))
        self.assertIsNone(transcript.codex_path(self.home, "/test/project", "Another topic"))
        self.db.execute("INSERT INTO threads SELECT * FROM threads")
        self.db.commit()
        self.assertIsNone(transcript.codex_path(self.home, "/test/project", "Topic"))

    def test_never_follow_a_rollout_outside_sessions(self):
        self.path.unlink()
        self.path.symlink_to(self.home / "state_5.sqlite")
        self.assertIsNone(transcript.codex_path(self.home, "/test/project", "Topic"))

    def test_visible_messages_only_and_no_terminal_control(self):
        def event(role, text):
            item = {"type": role, "content": [{"type": "Text", "text": text}]}
            return {"type": "event_msg", "payload": {"type": "item_completed", "item": item}}
        entries = [
            event("UserMessage", "こんにちは"),
            event("AgentMessage", "answer\x1b]52;abc\x07"),
            event("Reasoning", "hidden"),
            event("CommandExecution", "hidden"),
            {"type": "response_item", "payload": {"role": "developer", "text": "hidden"}},
        ]
        self.path.write_text("\n".join(json.dumps(e) for e in entries) + '\n{"unfinished"')
        result = transcript.transcript(self.path).decode()
        self.assertIn("こんにちは", result)
        self.assertIn("answer", result)
        self.assertNotIn("hidden", result)
        self.assertNotIn("\x1b]", result)
        self.assertNotIn("\x07", result)

    def test_multiline_composer_stays_outside_view(self):
        self.assertEqual(body_height(["› Old", "reply", "", "─", "› Draft", "second", "─", "busy"]), 3)
