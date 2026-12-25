import json
import tempfile
import unittest
from pathlib import Path

from error_analysis.conversations import load, steps

CONVERSATION = {
    "task_id": "1",
    "messages": [
        {"role": "user", "content": "Is there a flight at 10?"},
        {
            "role": "assistant",
            "content": "Let me check.",
            "tool_calls": [{"name": "search", "arguments": {"to": "Málaga", "seats": 2}}],
        },
        {"role": "tool", "content": "[]"},
        {"role": "assistant", "content": "No flight found.", "tool_calls": None},
    ],
}


class ConversationsTest(unittest.TestCase):
    def test_steps_keep_the_order_and_split_text_from_tool_calls(self):
        self.assertEqual(
            [(s["step"], s["kind"], s["text"]) for s in steps(CONVERSATION)],
            [
                (0, "user", "Is there a flight at 10?"),
                (1, "assistant", "Let me check."),
                (2, "tool call", 'search(to="Málaga", seats=2)'),
                (3, "tool result", "[]"),
                (4, "assistant", "No flight found."),
            ],
        )

    def test_load_returns_the_rules_and_the_conversations(self):
        data = {"info": {"environment_info": {"policy": "Be kind."}}, "simulations": [CONVERSATION]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "results.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load(path), ("Be kind.", [CONVERSATION]))


if __name__ == "__main__":
    unittest.main()
