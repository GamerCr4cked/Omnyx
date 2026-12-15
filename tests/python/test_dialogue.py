from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game.sdk.dialogue import DialogueError, DialogueSession, load_dialogue
from game.sdk.schema import WorldError


class DialogueSessionTests(unittest.TestCase):
    def test_line_progression_and_finish(self) -> None:
        session = DialogueSession({"lines": [
            {"speaker": "narrator", "text": "First"},
            {"speaker": "ren", "text": "Second"},
        ]})
        self.assertEqual(session.current.text, "First")
        self.assertEqual(session.advance().text, "Second")
        self.assertIsNone(session.advance())
        self.assertTrue(session.finished)

    def test_choice_branch_and_choice_flag(self) -> None:
        session = DialogueSession({"lines": [
            {"speaker": "ren", "text": "Choose", "choices": [
                {"text": "Tell the truth", "goto": "truth", "set": {"honest": True}},
                {"text": "Stay quiet", "goto": "quiet"},
            ]},
            {"label": "truth", "speaker": "narrator", "text": "Truth: {flag:honest}"},
            {"label": "quiet", "speaker": "narrator", "text": "Silence"},
        ]})
        self.assertEqual(len(session.current.choices), 2)
        self.assertEqual(session.advance(0).text, "Truth: True")
        self.assertTrue(session.state["flags"]["honest"])

    def test_conditions_filter_lines_and_choices(self) -> None:
        session = DialogueSession({"lines": [
            {"text": "Hidden", "if": {"flags": {"ready": True}}},
            {"text": "Visible", "choices": [
                {"text": "Locked", "if": {"items": {"key": ">=1"}}, "goto": "end"},
                {"text": "Continue", "goto": "end"},
            ]},
            {"label": "end", "text": "Done"},
        ]})
        self.assertEqual(session.current.text, "Visible")
        self.assertEqual([choice.text for choice in session.current.choices], ["Continue"])

    def test_tokens_and_inline_flag_conditionals(self) -> None:
        session = DialogueSession(
            {"lines": [{"text": "{player}: {party}; {item:rope}; "
                        "{if flag:rescued}Safe{else}Lost{end}"}]},
            {"flags": {"rescued": True}, "items": {"rope": 2}},
            player_name="Ren",
            party_names=("Mira", "Bram"),
        )
        self.assertEqual(session.current.text, "Ren: Mira, Bram; 2; Safe")

    def test_line_set_is_applied_once_before_expansion(self) -> None:
        session = DialogueSession({"lines": [
            {"text": "Flag {flag:met}", "set": {"met": True}},
            {"text": "Again {flag:met}"},
        ]})
        self.assertEqual(session.current.text, "Flag True")
        self.assertTrue(session.state["flags"]["met"])
        self.assertEqual(session.advance().text, "Again True")

    def test_bad_labels_and_choice_indices_are_rejected(self) -> None:
        with self.assertRaises(DialogueError):
            DialogueSession({"lines": [{"text": "Go", "goto": "missing"}]})
        session = DialogueSession({"lines": [
            {"text": "Pick", "choices": [{"text": "A", "goto": "end"}]},
            {"label": "end", "text": "Done"},
        ]})
        with self.assertRaises(IndexError):
            session.advance(3)

    def test_malformed_dialogue_is_rejected(self) -> None:
        with self.assertRaises(DialogueError):
            DialogueSession({"lines": "not-a-list"})
        with self.assertRaises(DialogueError):
            DialogueSession({"lines": [{"choices": "not-a-list"}]})

    def test_dialogue_file_loader_validates_package_identity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "dialogue").mkdir()
            (root / "dialogue" / "greeting.json").write_text(
                json.dumps({"id": "greeting", "lines": [{"text": "Hello"}]}),
                encoding="utf-8",
            )
            self.assertEqual(load_dialogue(root, "greeting")["id"], "greeting")
            with self.assertRaises(WorldError):
                load_dialogue(root, "../greeting")


if __name__ == "__main__":
    unittest.main()
