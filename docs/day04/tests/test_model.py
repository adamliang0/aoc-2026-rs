import sys
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from model import (
    COLORS,
    SAMPLES,
    Feedback,
    Inspection,
    check_attempt,
    check_minimum,
    fewest_instructions,
    hint_for,
    inspect_barcode,
)


class ModelValuesTests(unittest.TestCase):
    def test_colors_and_sample_order(self):
        self.assertEqual(COLORS, "roygbv")
        self.assertEqual(
            SAMPLES,
            ("?rv", "rgbrgbrgbr", "o??v???y", "??bg?v??", "??b?????", "???"),
        )

    def test_dataclass_defaults(self):
        self.assertEqual(Inspection("?"), Inspection("?", None, None))
        self.assertEqual(
            Feedback(False, "Try again"), Feedback(False, "Try again", None, ())
        )

    def test_dataclasses_are_frozen(self):
        for value, field in (
            (Inspection("?"), "pattern"),
            (Feedback(True, "OK"), "ok"),
        ):
            with self.subTest(value=value), self.assertRaises(FrozenInstanceError):
                setattr(value, field, None)


class InspectionTests(unittest.TestCase):
    def test_first_chronological_conflict_not_lowest_first_index(self):
        # Slot 1 conflicts at index 3 before slot 0 conflicts at index 4.
        self.assertEqual(inspect_barcode("rgrbg", 2), Inspection(None, (1, 3), 1))

    def test_conflict_keeps_first_known_index_despite_repeated_matches(self):
        self.assertEqual(inspect_barcode("r?rg", 1), Inspection(None, (0, 3), 0))

    def test_unknowns_are_not_conflict_witnesses(self):
        self.assertEqual(inspect_barcode("?r?g", 2), Inspection(None, (1, 3), 1))
        self.assertEqual(inspect_barcode("?r?r", 2), Inspection("?r"))

    def test_unconstrained_slots_remain_unknown(self):
        for text, length, pattern in (
            ("???", 1, "?"),
            ("???", 3, "???"),
            ("o??v???y", 5, "o?yv?"),
            ("??bg?v??", 4, "?vbg"),
            ("??b?????", 3, "??b"),
        ):
            with self.subTest(text=text, length=length):
                self.assertEqual(inspect_barcode(text, length), Inspection(pattern))

    def test_partial_final_repeat_is_allowed(self):
        self.assertEqual(inspect_barcode("?rv", 2), Inspection("vr"))
        self.assertEqual(inspect_barcode("rgbrgbrgbr", 3), Inspection("rgb"))
        self.assertEqual(inspect_barcode("rgrgr", 2), Inspection("rg"))

    def test_full_length_always_preserves_barcode_constraints(self):
        for text in SAMPLES:
            with self.subTest(text=text):
                self.assertEqual(inspect_barcode(text, len(text)), Inspection(text))


class FewestInstructionsTests(unittest.TestCase):
    def test_all_sample_minima_and_total(self):
        minima = [fewest_instructions(text) for text in SAMPLES]
        self.assertEqual(minima, [2, 3, 5, 4, 1, 1])
        self.assertEqual(sum(minima), 16)

    def test_empty_matches_rust(self):
        self.assertEqual(fewest_instructions(""), 0)

    def test_single_slot_barcodes(self):
        for text in (*COLORS, "?", "????", "r?r?r"):
            with self.subTest(text=text):
                self.assertEqual(fewest_instructions(text), 1)

    def test_a_pattern_can_require_the_full_length(self):
        self.assertEqual(fewest_instructions("roygbv"), 6)


class AttemptTests(unittest.TestCase):
    def test_slot_is_checked_before_x_or_pattern(self):
        expected = Feedback(
            False,
            "Try the slot again. Divide index 3 by 2. What’s the remainder?",
        )
        for answer in ("X", "rg", "not a pattern"):
            with self.subTest(answer=answer):
                self.assertEqual(check_attempt("rgrbg", 2, "0", answer), expected)

    def test_slot_answer_must_be_the_canonical_trimmed_string(self):
        for slot_answer in ("", "00", "+0", "0.0", "0e0", "1"):
            with self.subTest(slot_answer=slot_answer):
                feedback = check_attempt("?rv", 2, slot_answer, "vr")
                self.assertFalse(feedback.ok)
                self.assertIn("Divide index 2 by 2", feedback.message)
                self.assertIsNone(feedback.printed)
                self.assertEqual(feedback.highlights, ())
        self.assertTrue(check_attempt("?rv", 2, " \t0\n", "vr").ok)

    def test_x_accepts_a_conflict_with_both_indices_highlighted(self):
        self.assertEqual(
            check_attempt("rgrbg", 2, " 1 ", " X "),
            Feedback(
                True,
                "✓ Correct. 3 % 2 = 1. Indices 1 and 3 both use slot 1, "
                "but need g and b. Try the next length.",
                highlights=(1, 3),
            ),
        )

    def test_x_is_rejected_for_a_feasible_length(self):
        self.assertEqual(
            check_attempt("?rv", 2, "0", "x"),
            Feedback(
                False,
                "2 % 2 = 0 is right. No slot has conflicting letters. "
                "Try writing the pattern, using any color for an unconstrained slot.",
            ),
        )
        self.assertFalse(check_attempt("???", 1, "0", "X").ok)

    def test_wrong_pattern_length_or_characters(self):
        for answer in ("", "r", "rrr", "r?", "rx", "r g", "r1", "??", "r\ng"):
            with self.subTest(answer=answer):
                self.assertEqual(
                    check_attempt("?rv", 2, "0", answer),
                    Feedback(
                        False,
                        "Enter 2 color letters without spaces, or X for impossible.",
                    ),
                )

    def test_pattern_prompt_uses_singular_for_one_slot(self):
        self.assertEqual(
            check_attempt("???", 1, "0", "?"),
            Feedback(
                False, "Enter 1 color letter without spaces, or X for impossible."
            ),
        )

    def test_normalized_pattern_repeats_and_truncates(self):
        self.assertEqual(
            check_attempt("?rv", 2, "0", " \tVR\n"),
            Feedback(
                True,
                "✓ 2 % 2 = 0. Your pattern matches every visible letter. "
                "Compare with the shorter lengths above.",
                printed="vrv",
            ),
        )

    def test_sample_patterns_and_previews(self):
        for text, length, pattern, printed in (
            ("?rv", 2, "vr", "vrv"),
            ("rgbrgbrgbr", 3, "rgb", "rgbrgbrgbr"),
            ("o??v???y", 5, "ovyvo", "ovyvoovy"),
            ("??bg?v??", 4, "bvbg", "bvbgbvbg"),
            ("??b?????", 1, "b", "bbbbbbbb"),
            ("???", 1, "r", "rrr"),
        ):
            with self.subTest(text=text):
                slot = (len(text) - 1) % length
                feedback = check_attempt(text, length, str(slot), pattern)
                self.assertTrue(feedback.ok)
                self.assertEqual(feedback.printed, printed)
                self.assertEqual(feedback.highlights, ())
                self.assertIn(f"{len(text) - 1} % {length} = {slot}", feedback.message)

    def test_every_color_can_fill_an_unconstrained_slot(self):
        for color in COLORS:
            with self.subTest(color=color):
                feedback = check_attempt("???", 2, "0", color * 2)
                self.assertTrue(feedback.ok)
                self.assertEqual(feedback.printed, color * 3)

    def test_valid_but_nonminimal_pattern_is_accepted(self):
        self.assertTrue(check_attempt("?rv", 3, "2", "orv").ok)

    def test_mismatch_still_provides_preview_and_first_highlight(self):
        self.assertEqual(
            check_attempt("rgrbg", 2, "1", "rg"),
            Feedback(
                False,
                "Index 3 needs b, but slot 1 prints g. "
                "Check the other letters using that slot.",
                printed="rgrgr",
                highlights=(3,),
            ),
        )

    def test_mismatch_skips_unknowns_and_can_highlight_index_zero(self):
        feedback = check_attempt("?rv", 2, "0", "rr")
        self.assertEqual(feedback.printed, "rrr")
        self.assertEqual(feedback.highlights, (2,))
        self.assertIn("Index 2 needs v, but slot 0 prints r", feedback.message)
        feedback = check_attempt("rgbrgbrgbr", 3, "0", "bbb")
        self.assertFalse(feedback.ok)
        self.assertEqual(feedback.highlights, (0,))
        self.assertEqual(feedback.printed, "b" * 10)


class MinimumTests(unittest.TestCase):
    def test_all_sample_minimum_answers_succeed(self):
        for text, minimum in zip(SAMPLES, (2, 3, 5, 4, 1, 1)):
            with self.subTest(text=text):
                feedback = check_minimum(text, str(minimum))
                self.assertTrue(feedback.ok)
                self.assertIn(f"Rust returns {minimum}", feedback.message)
                self.assertIsNone(feedback.printed)
                self.assertEqual(feedback.highlights, ())

    def test_minimum_success_messages(self):
        self.assertEqual(
            check_minimum("???", "1"),
            Feedback(
                True,
                "✓ Correct! Rust returns 1. One instruction is the cheapest possible.",
            ),
        )
        self.assertEqual(
            check_minimum("?rv", "2"),
            Feedback(
                True,
                "✓ Correct! Rust returns 2. "
                "Every shorter length forces two different letters into one slot.",
            ),
        )

    def test_accepts_trimmed_decimal_integers(self):
        self.assertTrue(check_minimum("?rv", " \t+02\n").ok)

    def test_invalid_or_out_of_range_answers(self):
        for answer in (
            "",
            " ",
            "0",
            "-1",
            "11",
            "1.5",
            "1.0",
            "1e0",
            "0x1",
            "1_0",
            "١",
            "X",
        ):
            with self.subTest(answer=answer):
                self.assertEqual(
                    check_minimum("??????????", answer),
                    Feedback(False, "Choose one of the lengths above."),
                )

    def test_conflicting_length_is_rejected(self):
        self.assertEqual(
            check_minimum("?rv", "1"),
            Feedback(
                False,
                "Length 1 has a conflict. "
                "Look for two different letters sharing a slot.",
            ),
        )
        # Feasibility is not monotonic: length 4 conflicts even though 3 works.
        self.assertIn("has a conflict", check_minimum("rgbrgbrgbr", "4").message)

    def test_feasible_but_longer_length_is_rejected(self):
        self.assertEqual(
            check_minimum("?rv", "3"),
            Feedback(
                False,
                "That works, but a shorter pattern works too. "
                "Look back at the earlier rows.",
            ),
        )

    def test_empty_barcode_has_no_selectable_minimum(self):
        self.assertEqual(
            check_minimum("", "0"), Feedback(False, "Choose one of the lengths above.")
        )


class HintTests(unittest.TestCase):
    def test_conflict_hint_uses_first_chronological_pair(self):
        self.assertEqual(
            hint_for("rgrbg", 2),
            "Count from 0 to 1, then restart at 0. Compare indices 1 and 3. "
            "Could the same instruction print both?",
        )

    def test_feasible_hint_explains_unconstrained_slots(self):
        self.assertEqual(
            hint_for("???", 1),
            "Count from 0 to 0, then restart at 0. "
            "Read down each slot group. Copy the known letter into that slot. "
            "If you only see ?, choose any color.",
        )


class ValidationTests(unittest.TestCase):
    def test_inspect_rejects_invalid_barcodes(self):
        for text in ("", "R", "r g", "r\n", "rx", "🔴", None, 123, ["r"]):
            with self.subTest(text=text), self.assertRaises(ValueError):
                inspect_barcode(text, 1)

    def test_inspect_rejects_invalid_lengths(self):
        for length in (0, -1, 4, 1.0, "1", True, False, None):
            with self.subTest(length=length), self.assertRaises(ValueError):
                inspect_barcode("?rv", length)

    def test_other_helpers_reject_invalid_barcodes(self):
        for helper in (
            lambda text: fewest_instructions(text),
            lambda text: check_attempt(text, 1, "0", "r"),
            lambda text: check_minimum(text, "1"),
            lambda text: hint_for(text, 1),
        ):
            with self.subTest(helper=helper), self.assertRaises(ValueError):
                helper("r!")

    def test_attempt_and_hint_validate_barcode_and_length(self):
        for text, length in (("", 1), ("?rv", 0), ("?rv", 4)):
            with self.subTest(text=text, length=length):
                with self.assertRaises(ValueError):
                    check_attempt(text, length, "0", "X")
                with self.assertRaises(ValueError):
                    hint_for(text, length)


if __name__ == "__main__":
    unittest.main()
