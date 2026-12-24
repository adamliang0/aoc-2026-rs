import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree

from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import strip_html
from model import SAMPLES

APP = Path(__file__).resolve().parents[1] / "app.py"


class StripTests(unittest.TestCase):
    def test_blank_slots_colors_conflicts_and_repeat_boundaries(self):
        root = ElementTree.fromstring(
            strip_html("?rv", length=2, blank=2, printed="rrr", highlights=(2,))
        )
        rows = root.findall("./table/tbody/tr")
        self.assertEqual(
            [row.find("th").text for row in rows], ["Index", "Given", "Slot", "Print"]
        )
        self.assertEqual([cell.text for cell in rows[2].findall("td")], ["0", "1", "_"])
        given = rows[1].findall("td")
        printed = rows[3].findall("td")
        self.assertIn("workshop-v", given[2].get("class"))
        self.assertIn("workshop-highlight", given[2].get("class"))
        self.assertIn("workshop-highlight", printed[2].get("class"))
        self.assertIn("workshop-start", printed[2].get("class"))
        self.assertNotIn("workshop-start", printed[0].get("class"))
        self.assertNotIn("workshop-start", printed[1].get("class"))

    def test_labels_and_values_are_escaped(self):
        root = ElementTree.fromstring(strip_html("<&", label="<Given>"))
        rows = root.findall("./table/tbody/tr")
        self.assertEqual(rows[1].find("th").text, "<Given>")
        self.assertEqual([cell.text for cell in rows[1].findall("td")], ["<", "&"])


class WorksheetTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP)).run()
        self.assert_no_exception()

    def assert_no_exception(self):
        self.assertEqual(list(self.app.exception), [])

    def prefix(self, text="?rv", length=None):
        prefix = f"day04:{text}:"
        return prefix if length is None else f"{prefix}length:{length}:"

    def select(self, text):
        self.app.selectbox("barcode").select(text).run()
        self.assert_no_exception()

    def attempt(self, length, slot, answer, text="?rv"):
        prefix = self.prefix(text, length)
        self.app.text_input(prefix + "slot").input(slot)
        self.app.text_input(prefix + "answer").input(answer)
        self.app.button(prefix + "check").click().run()
        self.assert_no_exception()
        return self.state(text)["attempts"][length]["feedback"]

    def state(self, text="?rv"):
        return self.app.session_state["worksheets"][text]

    def minimum(self, answer, text="?rv"):
        prefix = self.prefix(text)
        self.app.text_input(prefix + "minimum").input(answer)
        self.app.button(prefix + "check-minimum").click().run()
        self.assert_no_exception()
        return self.state(text)["minimum"]["feedback"]

    def clear(self):
        next(
            button for button in self.app.button if button.label == "Clear this barcode"
        ).click().run()
        self.assert_no_exception()

    def test_initial_worksheet(self):
        self.assertEqual(self.app.selectbox("barcode").value, "?rv")
        self.assertEqual(self.app.selectbox("barcode").options, list(SAMPLES))
        self.assertEqual(len(self.app.text_input), 7)
        self.assertEqual(len(self.app.success), 0)
        self.assertEqual(len(self.app.warning), 0)
        self.assertIn("How short can the pattern be?", self.app.title[0].value)

    def test_every_example_renders_all_candidate_lengths(self):
        for text in SAMPLES:
            with self.subTest(text=text):
                self.select(text)
                self.assertEqual(len(self.app.text_input), 2 * len(text) + 1)
                self.assertEqual(len(self.state(text)["attempts"]), len(text))

    def test_slot_error_and_correct_impossible_answer(self):
        feedback = self.attempt(1, "1", "X")
        self.assertFalse(feedback.ok)
        self.assertIn("Try the slot again", self.app.warning[0].value)
        feedback = self.attempt(1, "0", " X ")
        self.assertTrue(feedback.ok)
        self.assertEqual(feedback.highlights, (1, 2))
        self.assertIn("Indices 1 and 2", self.app.success[0].value)
        self.assertEqual(len(self.app.warning), 0)

    def test_pattern_validation_preview_and_rechecking(self):
        self.assertFalse(self.attempt(2, "0", "X").ok)
        self.assertIn("No slot has conflicting letters", self.app.warning[0].value)
        self.assertFalse(self.attempt(2, "0", "r?").ok)
        self.assertIn("Enter 2 color letters", self.app.warning[0].value)
        feedback = self.attempt(2, "0", "rr")
        self.assertFalse(feedback.ok)
        self.assertEqual(feedback.printed, "rrr")
        self.assertEqual(feedback.highlights, (2,))
        feedback = self.attempt(2, "0", " VR ")
        self.assertTrue(feedback.ok)
        self.assertEqual(feedback.printed, "vrv")
        self.assertEqual(len(self.app.warning), 0)
        self.assertEqual(len(self.app.success), 1)

    def test_all_sample_patterns_work(self):
        for text, length, pattern in (
            ("?rv", 2, "vr"),
            ("rgbrgbrgbr", 3, "rgb"),
            ("o??v???y", 5, "ovyvo"),
            ("??bg?v??", 4, "bvbg"),
            ("??b?????", 1, "b"),
            ("???", 1, "r"),
        ):
            with self.subTest(text=text):
                self.select(text)
                feedback = self.attempt(
                    length, str((len(text) - 1) % length), pattern, text
                )
                self.assertTrue(feedback.ok)
                self.assertEqual(len(feedback.printed), len(text))

    def test_hints_toggle_and_hide_after_success(self):
        prefix = self.prefix(length=1)
        self.app.button(prefix + "hint").click().run()
        self.assert_no_exception()
        self.assertTrue(self.state()["attempts"][1]["hint"])
        self.assertIn("Compare indices 1 and 2", self.app.info[0].value)
        self.assertEqual(self.app.button(prefix + "hint").label, "Hide hint")
        self.app.button(prefix + "hint").click().run()
        self.assertFalse(self.state()["attempts"][1]["hint"])
        self.assertEqual(len(self.app.info), 0)
        self.app.button(prefix + "hint").click().run()
        self.attempt(1, "0", "X")
        self.assertFalse(self.state()["attempts"][1]["hint"])
        self.assertEqual(len(self.app.info), 0)

    def test_hint_submission_clears_feedback_when_answers_change(self):
        self.attempt(2, "0", "vr")
        prefix = self.prefix(length=2)
        self.app.text_input(prefix + "answer").input("rr")
        self.app.button(prefix + "hint").click().run()
        self.assert_no_exception()
        state = self.state()["attempts"][2]
        self.assertEqual(state["answer"], "rr")
        self.assertIsNone(state["feedback"])
        self.assertTrue(state["hint"])
        self.assertEqual(len(self.app.success), 0)

    def test_minimum_validation(self):
        self.assertFalse(self.minimum("").ok)
        self.assertIn("Choose one of the lengths", self.app.warning[0].value)
        self.assertFalse(self.minimum("1").ok)
        self.assertIn("has a conflict", self.app.warning[0].value)
        self.assertFalse(self.minimum("3").ok)
        self.assertIn("a shorter pattern works", self.app.warning[0].value)
        self.assertTrue(self.minimum("2").ok)
        self.assertIn("Rust returns 2", self.app.success[0].value)
        self.assertEqual(len(self.app.warning), 0)

    def test_progress_survives_switching_barcodes(self):
        self.attempt(2, "0", "vr")
        self.minimum("2")
        self.app.button(self.prefix(length=1) + "hint").click().run()
        self.select("???")
        self.attempt(1, "0", "g", "???")
        self.select("?rv")
        prefix = self.prefix(length=2)
        self.assertEqual(self.app.text_input(prefix + "slot").value, "0")
        self.assertEqual(self.app.text_input(prefix + "answer").value, "vr")
        self.assertEqual(self.app.text_input(self.prefix() + "minimum").value, "2")
        self.assertEqual(len(self.app.success), 2)
        self.assertTrue(self.state()["attempts"][1]["hint"])
        self.select("???")
        self.assertEqual(
            self.app.text_input(self.prefix("???", 1) + "answer").value, "g"
        )
        self.assertTrue(self.state("???")["attempts"][1]["feedback"].ok)

    def test_clear_resets_only_the_selected_barcode(self):
        self.attempt(2, "0", "vr")
        self.minimum("2")
        self.app.button(self.prefix(length=1) + "hint").click().run()
        self.select("???")
        self.attempt(1, "0", "b", "???")
        self.select("?rv")
        self.clear()
        self.assertTrue(all(widget.value == "" for widget in self.app.text_input))
        self.assertEqual(len(self.app.success), 0)
        self.assertEqual(len(self.app.warning), 0)
        self.assertEqual(len(self.app.info), 0)
        self.assertTrue(
            all(
                state["feedback"] is None for state in self.state()["attempts"].values()
            )
        )
        self.select("???")
        self.assertEqual(
            self.app.text_input(self.prefix("???", 1) + "answer").value, "b"
        )
        self.assertEqual(len(self.app.success), 1)


if __name__ == "__main__":
    unittest.main()
