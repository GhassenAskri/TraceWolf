import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from error_analysis.open_coding import JudgeNote, JudgeNotes, first_check, judge, run


def conversation(id="c1"):
    return {
        "id": id,
        "task_id": id,
        "reward_info": {"reward": 0.0},
        "messages": [
            {"role": "user", "content": "Cancel my flight, it is my friend's birthday."},
            {"role": "assistant", "content": "Done, it is cancelled."},
        ],
    }


class FakeLLM:
    """Answers like the OpenAI client, always with the same notes."""

    def __init__(self, notes, status="completed"):
        self.answer = SimpleNamespace(status=status, output_parsed=JudgeNotes(notes=notes))
        self.requests = []
        self.responses = SimpleNamespace(parse=self.parse)

    def parse(self, **request):
        self.requests.append(request)
        return self.answer


NOTE = JudgeNote(step=1, did="It cancelled for a birthday.", should_have="It should have refused.")


class OpenCodingTest(unittest.TestCase):
    def test_note_has_the_format_of_the_design_paper(self):
        notes = judge(FakeLLM([NOTE]), "m", "Rules", conversation())
        self.assertEqual(
            notes,
            [
                {
                    "id": "c1-0",
                    "trace_id": "c1",
                    "span_id": "1",
                    "text": "It cancelled for a birthday. It should have refused.",
                }
            ],
        )

    def test_judge_gets_the_rules_and_the_steps_but_not_the_score(self):
        llm = FakeLLM([])
        judge(llm, "m", "Only for health reasons.", conversation())
        self.assertIn("Only for health reasons.", llm.requests[0]["input"])
        self.assertIn("Step 1 [assistant]\nDone, it is cancelled.", llm.requests[0]["input"])
        self.assertNotIn("reward", llm.requests[0]["input"])

    def test_note_on_a_customer_step_or_an_unknown_step_is_refused(self):
        for step in (0, 2, -1):
            with self.assertRaises(ValueError):
                judge(FakeLLM([NOTE.model_copy(update={"step": step})]), "m", "", conversation())

    def test_incomplete_answer_is_an_error_and_not_zero_notes(self):
        with self.assertRaises(ValueError):
            judge(FakeLLM([], status="incomplete"), "m", "", conversation())

    def test_run_saves_each_conversation_once_and_retries_failures(self):
        conversations = [conversation("c1"), conversation("c2")]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "results" / "notes.jsonl"
            self.assertEqual(run(FakeLLM([], status="failed"), "m", "", conversations, [0], path), 1)
            self.assertEqual(run(FakeLLM([NOTE]), "m", "", conversations, [0], path), 0)
            llm = FakeLLM([])
            run(llm, "m", "", conversations, [0, 1], path)
            self.assertEqual(len(llm.requests), 1)
            lines = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([(x["trace_id"], len(x["notes"])) for x in lines], [("c1", 1), ("c2", 0)])
            with self.assertRaises(ValueError):
                run(llm, "another", "", conversations, [0, 1], path)

    def test_first_check_is_always_the_same_with_one_conversation_per_task(self):
        conversations = [{"task_id": str(n % 50)} for n in range(200)]
        numbers = first_check(conversations)
        self.assertEqual(numbers, first_check(conversations))
        self.assertEqual(len({conversations[n]["task_id"] for n in numbers}), 20)


if __name__ == "__main__":
    unittest.main()
