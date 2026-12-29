"""Widget-level tests; run through the aoc-day05 uv workspace package."""

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).with_name("app.py")
PART_ONE = "Part 1 · Three presses"
PART_TWO = "Part 2 · Four digits"


def widget(elements, key):
    return next(element for element in elements if element.key == key)


def metric(app, label):
    return next(element.value for element in app.metric if element.label == label)


class AppTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=20).run()
        self.assertHealthy()

    def assertHealthy(self):
        self.assertFalse(self.app.exception, str(self.app.exception))

    def preset(self, label):
        widget(self.app.selectbox, "preset").select(label).run()
        self.assertHealthy()

    def part_two(self):
        widget(self.app.radio, "mode").set_value(PART_TWO).run()
        self.assertHealthy()

    def test_default_example(self):
        self.assertEqual(metric(self.app, "Distinct displays"), "22")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "4,268")
        self.assertEqual(metric(self.app, "Button attempts"), "36")

    def test_unlimited_mode_finds_fourth_press(self):
        self.preset("One button, two questions")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "123")
        self.part_two()
        self.assertEqual(metric(self.app, "Distinct displays"), "5")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "1,234")
        self.assertEqual(metric(self.app, "Longest shortest path"), "4 presses")

    def test_target_and_path_reset_together_when_switching_parts(self):
        self.preset("One button, two questions")
        self.assertEqual(widget(self.app.selectbox, "target_value").value, 111)
        self.part_two()
        self.assertEqual(widget(self.app.selectbox, "target_value").value, 1111)
        self.assertEqual(metric(self.app, "Minimum button presses"), "4")
        widget(self.app.radio, "mode").set_value(PART_ONE).run()
        self.assertHealthy()
        self.assertEqual(widget(self.app.selectbox, "target_value").value, 111)
        self.assertEqual(metric(self.app, "Minimum button presses"), "3")

    def test_replay_moves_and_resets_after_input_change(self):
        widget(self.app.button, "next_event").click().run()
        self.assertHealthy()
        self.assertEqual(widget(self.app.slider, "trace_step").value, 1)
        self.preset("One button, two questions")
        self.assertEqual(widget(self.app.slider, "trace_step").value, 0)

    def test_cycles_finish(self):
        self.preset("Cycles and resets")
        self.part_two()
        self.assertEqual(metric(self.app, "Distinct displays"), "5")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "1,234")

    def test_illegal_intermediate_is_never_used(self):
        self.preset("An illegal intermediate")
        self.assertGreater(int(metric(self.app, "Distinct displays")), 1)
        self.part_two()
        self.assertEqual(metric(self.app, "Distinct displays"), "1")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "0")

    def test_overflow_error_recovers_in_bounded_mode(self):
        self.preset("Overflow is not a malformed button")
        self.assertTrue(self.app.error)
        self.part_two()
        self.assertFalse(self.app.error)
        self.assertEqual(metric(self.app, "Distinct displays"), "5")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "11,106")

    def test_malformed_input_is_reported_and_can_be_fixed(self):
        widget(self.app.text_area, "buttons_input").input("[/0]").run()
        self.assertHealthy()
        self.assertIn("invalid zero divisor", self.app.error[0].value)
        widget(self.app.text_area, "buttons_input").input("[1]").run()
        self.assertHealthy()
        self.assertFalse(self.app.error)
        self.assertEqual(metric(self.app, "Distinct-value sum"), "123")

    def test_all_ten_thousand_states_and_trace_preview(self):
        self.preset("Every decimal digit")
        self.part_two()
        self.assertEqual(metric(self.app, "Distinct displays"), "10,000")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "49,995,000")
        self.assertTrue(
            any("Replay window" in element.value for element in self.app.info)
        )
        self.assertEqual(widget(self.app.slider, "trace_step").max, 600)

    def test_target_selection_includes_the_empty_sequence(self):
        widget(self.app.selectbox, "target_value").select(0).run()
        self.assertHealthy()
        self.assertEqual(metric(self.app, "Minimum button presses"), "0")
        self.assertTrue(
            any("empty sequence" in element.value for element in self.app.success)
        )

    def test_empty_filter_does_not_change_totals(self):
        widget(self.app.text_input, "value_filter").input("not a number").run()
        self.assertHealthy()
        self.assertEqual(metric(self.app, "Distinct displays"), "22")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "4,268")

    def test_zero_press_budget(self):
        widget(self.app.checkbox, "experiment").check().run()
        next(
            element for element in self.app.slider if element.label == "Press budget"
        ).set_value(0).run()
        self.assertHealthy()
        self.assertEqual(metric(self.app, "Distinct displays"), "1")
        self.assertEqual(metric(self.app, "Distinct-value sum"), "0")
        self.assertEqual(metric(self.app, "Button attempts"), "0")

    def test_safety_budget_never_displays_a_final_sum(self):
        widget(self.app.checkbox, "experiment").check().run()
        next(
            element for element in self.app.slider if element.label == "Press budget"
        ).set_value(6).run()
        widget(self.app.text_area, "buttons_input").input(
            " ".join(f"[{digit}]" for digit in range(1, 21))
        ).run()
        self.assertHealthy()
        self.assertTrue(
            any(
                "Incomplete exploration" in element.value
                for element in self.app.warning
            )
        )
        self.assertEqual(metric(self.app, "Distinct-value sum"), "Not final")
        self.assertEqual(metric(self.app, "Displays so far"), "20,000")


if __name__ == "__main__":
    unittest.main()
