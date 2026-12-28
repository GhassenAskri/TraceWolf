import unittest

from error_analysis.display import section, success_table


class DisplayTest(unittest.TestCase):
    def test_success_table_counts_only_a_score_of_1_as_a_success(self):
        conversations = [{"reward_info": {"reward": score}} for score in (1.0, 0.0, 0.5, 1.0)]
        self.assertIn("| a | 4 | 2 | 2 (50%) |", success_table({"a": ("", conversations)}))

    def test_section_stops_at_the_next_title(self):
        rules = "# Rules\n\n## Book\n\nAsk first.\n\n## Cancel\n\nRefuse.\n"
        self.assertEqual(section(rules, "Book"), "Ask first.")
        self.assertEqual(section(rules, "Cancel"), "Refuse.")


if __name__ == "__main__":
    unittest.main()
