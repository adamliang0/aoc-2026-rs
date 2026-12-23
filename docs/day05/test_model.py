"""Behavioral, replay, and live Rust-conformance tests (stdlib only).

Run: python3 -m unittest discover -s docs/day05 -p test_model.py
The Rust tests compile an include!-based harness in a temporary directory; they
never execute the repository's main, require Cargo, or modify repository files.
"""

import json
import random
import shutil
import subprocess
import tempfile
import unittest
from collections import deque
from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import Any, cast

if __package__:
    from docs.day05.model import (
        ApplyError,
        Button,
        Event,
        apply_button,
        parse_buttons,
        search,
        shortest_path,
    )
else:
    from model import (
        ApplyError,
        Button,
        Event,
        apply_button,
        parse_buttons,
        search,
        shortest_path,
    )


I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
ROOT = Path(__file__).resolve().parents[2]
RUST_SOURCE = ROOT / "crates/aoc/src/bin/day05.rs"
REPOSITORY_INPUT = ROOT / "inputs/2026/day05.txt"
EXAMPLE = "[9] [*9] [/2] [1->9] [oct] [bksp]"
DIGITS = " ".join(f"[{digit}]" for digit in range(10))
EXAMPLE_METHODS = {
    0: "",
    1: "[9] [oct] [bksp]",
    2: "[9] [/2] [/2]",
    4: "[9] [/2]",
    5: "[9] [oct] [/2]",
    8: "[9] [*9] [bksp]",
    9: "[9]",
    11: "[9] [oct]",
    13: "[9] [oct] [oct]",
    36: "[9] [/2] [*9]",
    40: "[9] [*9] [/2]",
    49: "[9] [9] [/2]",
    81: "[9] [*9]",
    89: "[9] [*9] [1->9]",
    99: "[9] [9]",
    119: "[9] [oct] [9]",
    121: "[9] [*9] [oct]",
    143: "[9] [9] [oct]",
    729: "[9] [*9] [*9]",
    819: "[9] [*9] [9]",
    891: "[9] [9] [*9]",
    999: "[9] [9] [9]",
}


def apply(raw, display):
    return apply_button(parse_buttons(raw)[0], display)


class ParseTests(unittest.TestCase):
    def test_empty_and_rust_whitespace(self):
        self.assertEqual(parse_buttons(" \t\n\r\u0085\u00a0\u3000"), ())
        whitespace = "\t\n\v\f\r \u0085\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
        for separator in whitespace:
            with self.subTest(separator=repr(separator)):
                self.assertEqual(
                    [b.raw for b in parse_buttons(f"[1]{separator}[2]")], ["[1]", "[2]"]
                )

    def test_all_button_kinds(self):
        self.assertEqual(
            parse_buttons("[oct] [42] [1->9] [/3] [*5] [bksp]"),
            (
                Button("[oct]", "oct"),
                Button("[42]", "append", 42),
                Button("[1->9]", "replace", 1, 9),
                Button("[/3]", "divide", 3),
                Button("[*5]", "multiply", 5),
                Button("[bksp]", "bksp"),
            ),
        )

    def test_raw_spelling_and_operand_normalization(self):
        buttons = parse_buttons("[+00012] [001->+0009] [*-00] [/+003] [-0]")
        self.assertIsInstance(buttons, tuple)
        self.assertEqual(
            [b.raw for b in buttons],
            ["[+00012]", "[001->+0009]", "[*-00]", "[/+003]", "[-0]"],
        )
        self.assertEqual(
            [apply_button(b, 121) for b in buttons], [12112, 929, 0, 40, 1210]
        )
        with self.assertRaises(FrozenInstanceError):
            cast(Any, buttons[0]).raw = "changed"

    def test_i64_operand_boundaries(self):
        buttons = parse_buttons(
            f"[{I64_MIN}] [{I64_MAX}] [*{I64_MIN}] [{I64_MIN}->{I64_MAX}]"
        )
        self.assertEqual(
            [b.operand for b in buttons], [I64_MIN, I64_MAX, I64_MIN, I64_MIN]
        )
        self.assertEqual(buttons[-1].replacement, I64_MAX)
        for number in (I64_MIN - 1, I64_MAX + 1):
            for raw in (
                f"[{number}]",
                f"[*{number}]",
                f"[/{number}]",
                f"[{number}->1]",
                f"[1->{number}]",
            ):
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    parse_buttons(raw)

    def test_arbitrarily_many_leading_zeros(self):
        self.assertEqual(parse_buttons("[+" + "0" * 6000 + "12]")[0].operand, 12)
        self.assertEqual(parse_buttons("[-" + "0" * 6000 + "]")[0].operand, 0)

    def test_ascii_numbers_only(self):
        for number in (
            "",
            "+",
            "-",
            "1_000",
            "１",
            "١",
            "²",
            "−1",
            "1.0",
            "0x10",
            "++1",
            "--1",
            "+-1",
            "1\x00",
        ):
            for raw in (
                f"[{number}]",
                f"[*{number}]",
                f"[/{number}]",
                f"[{number}->1]",
                f"[1->{number}]",
            ):
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    parse_buttons(raw)

    def test_malformed_tokens(self):
        for raw in (
            "oct",
            "[nope]",
            "[1->]",
            "[->1]",
            "[1->2->3]",
            "[/abc]",
            "[*]",
            "[]",
            "[",
            "]",
            "[[1]]",
            "[1][2]",
            "[ 1]",
            "[1 ]",
            "[Oct]",
            "[BKSP]",
            "[1] trailing",
            "[1\n2]",
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_buttons(raw)

    def test_python_only_whitespace_is_not_accepted(self):
        for separator in ("\x1c", "\x1d", "\x1e", "\x1f", "\u200b", "\ufeff"):
            with self.subTest(separator=repr(separator)), self.assertRaises(ValueError):
                parse_buttons(f"[1]{separator}[2]")

    def test_zero_divisor_is_parse_error_but_negative_is_not(self):
        for raw in ("[/0]", "[/+0]", "[/-0]", "[/000]"):
            with (
                self.subTest(raw=raw),
                self.assertRaisesRegex(ValueError, "zero divisor"),
            ):
                parse_buttons(raw)
        self.assertEqual(parse_buttons("[/-2]")[0].operand, -2)


class ApplyTests(unittest.TestCase):
    def assert_apply_error(self, raw, display, overflow):
        with self.assertRaises(ApplyError) as caught:
            apply(raw, display)
        self.assertIsInstance(caught.exception, ValueError)
        self.assertIs(caught.exception.overflow, overflow)

    def test_all_22_rust_example_methods(self):
        for expected, sequence in EXAMPLE_METHODS.items():
            with self.subTest(expected=expected):
                display = 0
                for button in parse_buttons(sequence):
                    display = apply_button(button, display)
                self.assertEqual(display, expected)

    def test_all_rust_apply_examples(self):
        for source, raw, target in (
            (0, "[12]", 12),
            (12, "[34]", 1234),
            (64, "[oct]", 100),
            (1212, "[12->3]", 33),
            (101, "[0->5]", 151),
            (8, "[/3]", 2),
            (-8, "[/3]", -3),
            (7, "[*9]", 63),
            (123, "[bksp]", 12),
            (1, "[bksp]", 0),
            (0, "[bksp]", 0),
            (-1, "[bksp]", 0),
            (-123, "[bksp]", -12),
            (I64_MIN, "[bksp]", -922337203685477580),
            (I64_MAX, "[bksp]", 922337203685477580),
        ):
            with self.subTest(source=source, raw=raw):
                self.assertEqual(apply(raw, source), target)

    def test_division_floors_with_positive_divisors(self):
        for source in (I64_MIN, -100, -9, -1, 0, 1, 9, 100, I64_MAX):
            for divisor in (1, 2, 3, I64_MAX):
                with self.subTest(source=source, divisor=divisor):
                    self.assertEqual(apply(f"[/{divisor}]", source), source // divisor)
        self.assert_apply_error("[/-2]", 8, False)
        with self.assertRaises(ApplyError) as caught:
            apply_button(Button("[/0]", "divide", 0), 8)
        self.assertFalse(caught.exception.overflow)

    def test_backspace_uses_integer_truncation_not_float_or_floor(self):
        for source in (
            I64_MIN,
            I64_MIN + 1,
            -101,
            -10,
            -9,
            -1,
            0,
            1,
            9,
            10,
            101,
            I64_MAX,
        ):
            with self.subTest(source=source):
                expected = (abs(source) // 10) * (-1 if source < 0 else 1)
                self.assertEqual(apply("[bksp]", source), expected)

    def test_negative_octal_is_unsigned_64_bit_twos_complement(self):
        for source in (-1, -8, I64_MIN):
            with self.subTest(source=source):
                self.assert_apply_error("[oct]", source, True)
        self.assertEqual(apply("[oct]", 0), 0)
        self.assertEqual(apply("[oct]", 9), 11)
        self.assertEqual(apply("[oct]", 64), 100)
        self.assert_apply_error("[oct]", I64_MAX, True)

    def test_checked_multiplication_boundaries(self):
        for source, operand, expected in (
            (I64_MIN, 1, I64_MIN),
            (I64_MAX, 1, I64_MAX),
            (I64_MIN, 0, 0),
            (I64_MAX, -1, -I64_MAX),
            (-1, I64_MAX, -I64_MAX),
            (1, I64_MIN, I64_MIN),
            (0, I64_MIN, 0),
        ):
            with self.subTest(source=source, operand=operand):
                self.assertEqual(apply(f"[*{operand}]", source), expected)
        for source, operand in (
            (I64_MIN, -1),
            (I64_MIN, 2),
            (I64_MAX, 2),
            (-1, I64_MIN),
        ):
            with self.subTest(source=source, operand=operand):
                self.assert_apply_error(f"[*{operand}]", source, True)

    def test_append_i64_boundaries(self):
        self.assertEqual(apply("[7]", 922337203685477580), I64_MAX)
        self.assertEqual(apply("[8]", -922337203685477580), I64_MIN)
        self.assertEqual(apply(f"[{I64_MAX}]", 0), I64_MAX)
        self.assertEqual(apply("[+0002]", -12), -122)
        for raw, source in (
            ("[8]", 922337203685477580),
            ("[9]", -922337203685477580),
            ("[0]", I64_MAX),
            ("[0]", I64_MIN),
        ):
            with self.subTest(raw=raw, source=source):
                self.assert_apply_error(raw, source, True)

    def test_replacement_is_normalized_global_nonoverlapping_text(self):
        for raw, source, expected in (
            ("[11->2]", 111, 21),
            ("[12->3]", 121212, 333),
            ("[+001->0002]", 101, 202),
            ("[-12->3]", -1212, 312),
            ("[1->-2]", 1, -2),
            ("[0->-1]", 0, -1),
            ("[1->-0]", 111, 0),
            ("[-0->+05]", 100, 155),
            ("[9->2]", -100, -100),
            ("[0->1]", -100, -111),
        ):
            with self.subTest(raw=raw, source=source):
                self.assertEqual(apply(raw, source), expected)
        self.assertEqual(apply(f"[{I64_MIN}->{I64_MAX}]", I64_MIN), I64_MAX)
        self.assertEqual(apply(f"[1->{I64_MIN}]", 1), I64_MIN)
        self.assert_apply_error(f"[1->{I64_MAX}]", 11, True)

    def test_invalid_results_are_not_overflow(self):
        for raw, source in (
            ("[-1]", 0),
            ("[-1]", 1),
            ("[-1]", -1),
            (f"[{I64_MIN}]", 0),
            ("[1->-2]", 11),
            ("[0->-1]", 101),
            ("[-1]", I64_MAX),
            ("[-1]", I64_MIN),
        ):
            with self.subTest(raw=raw, source=source):
                self.assert_apply_error(raw, source, False)

    def test_public_display_argument_must_fit_i64(self):
        for source in (I64_MIN - 1, I64_MAX + 1):
            with self.subTest(source=source):
                self.assert_apply_error("[*0]", source, True)
        for source in (True, 1.5, "1"):
            with self.subTest(source=source), self.assertRaises(TypeError):
                apply("[bksp]", source)


class SearchTests(unittest.TestCase):
    def test_exact_22_displays_and_sum_4268(self):
        result = search(EXAMPLE, 3, None)
        self.assertEqual(result.values, set(EXAMPLE_METHODS))
        self.assertEqual(len(result.values), 22)
        self.assertEqual(sum(result.values), 4268)
        self.assertTrue(result.complete)
        self.assertEqual(result.stop_reason, "exhausted")

    def test_rust_press_limits(self):
        for presses, expected in ((0, {0}), (1, {0, 9}), (2, {0, 4, 9, 11, 81, 99})):
            with self.subTest(presses=presses):
                result = search(EXAMPLE, presses, None)
                self.assertEqual(result.values, expected)
                self.assertTrue(
                    all(depth <= presses for depth in result.depths.values())
                )

    def test_shorter_sequences_repeated_presses_and_duplicates(self):
        for text in ("[1]", "[1] [1] [1] [1]"):
            with self.subTest(text=text):
                result = search(text, 3, None)
                self.assertEqual(result.values, {0, 1, 11, 111})
                self.assertEqual(sum(result.values), 123)
                self.assertEqual(result.stats["new"], 3)

    def test_button_order_changes_ties_not_values(self):
        reverse = " ".join(reversed(EXAMPLE.split()))
        self.assertEqual(
            search(EXAMPLE, 3, None).values, search(reverse, 3, None).values
        )
        first = search("[1] [01]", 1, None)
        second = search("[01] [1]", 1, None)
        self.assertEqual(first.parents[1], (0, "[1]"))
        self.assertEqual(second.parents[1], (0, "[01]"))

    def test_inclusive_display_cap_and_zero_cap(self):
        self.assertEqual(search("[9999] [10000]", 1, None).values, {0, 9999, 10000})
        self.assertEqual(search("[9999] [10000]", 1, 9999).values, {0, 9999})
        self.assertEqual(search("[1]", None, 0).values, {0})
        self.assertEqual(search("[99]", 3, 9999).values, {0, 99, 9999})
        self.assertEqual(search("[1]", 3, 9999).values, {0, 1, 11, 111})

    def test_oversized_intermediates_never_enter_the_queue(self):
        self.assertIn(5000, search("[10000] [/2]", 3, None).values)
        for presses in (3, None):
            with self.subTest(presses=presses):
                result = search("[10000] [/2]", presses, 9999)
                self.assertEqual(result.values, {0})
                self.assertNotIn(10000, result.depths)
                self.assertFalse(
                    any(e.kind == "new" and e.target == 10000 for e in result.events)
                )

    def test_cap_applies_to_every_operation(self):
        for text in ("[9999] [*2]", "[9999] [oct]", "[1111] [1->99]"):
            with self.subTest(text=text):
                expected = 1111 if "1111" in text else 9999
                self.assertEqual(search(text, 2, 9999).values, {0, expected})

    def test_overflow_skipped_only_with_display_bound(self):
        for text in (f"[9] [*{I64_MAX}]", f"[9] [{I64_MAX}]", f"[9] [9->{I64_MAX}]"):
            with self.subTest(text=text):
                result = search(text, 3, 9999)
                self.assertEqual(result.values, {0, 9, 99, 999})
                self.assertTrue(any(e.reason == "overflow" for e in result.events))
                with self.assertRaises(ApplyError) as caught:
                    search(text, 3, None)
                self.assertTrue(caught.exception.overflow)

    def test_invalid_results_are_fatal_even_with_a_cap(self):
        for text in ("[/-2]", "[-1]", "[1] [1->-2]"):
            for cap in (None, 0, 9999):
                # With a zero cap, [1] never becomes a source, so its later
                # replacement cannot generate an invalid result.
                if text == "[1] [1->-2]" and cap == 0:
                    continue
                with (
                    self.subTest(text=text, cap=cap),
                    self.assertRaises(ApplyError) as caught,
                ):
                    search(text, 3, cap)
                self.assertFalse(caught.exception.overflow)
        self.assertEqual(search("[-1] [/-2]", 0, 9999).values, {0})
        for text in ("oct", "[nope]", "[1->]", "[/0]"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                search(text, 0, 9999)

    def test_negative_magnitude_inclusive_and_sign_not_counted(self):
        self.assertEqual(search("[9999] [*-1]", 3, 9999).values, {0, 9999, -9999})
        self.assertEqual(search("[9999] [*-2]", 2, 9999).values, {0, 9999})
        self.assertEqual(search("[0->-9999] [*2]", 2, 9999).values, {0, -9999})
        self.assertEqual(search("[0->-9999] [/2]", 2, 9999).values, {0, -9999, -5000})

    def test_unlimited_cycles_terminate_and_discover_beyond_three_presses(self):
        for text in ("[1]", "[1] [bksp] [*0] [*1]"):
            with self.subTest(text=text):
                result = search(text, None, 9999)
                self.assertEqual(result.values, {0, 1, 11, 111, 1111})
                self.assertEqual(result.depths[1111], 4)
                self.assertTrue(result.complete)

    def test_no_new_displays(self):
        for text in ("", "[0]", "[*1]", "[oct]", "[bksp]"):
            with self.subTest(text=text):
                result = search(text, None, 9999)
                self.assertEqual(result.values, {0})
                self.assertEqual(sum(result.values), 0)
                self.assertTrue(result.complete)
                self.assertEqual(result.parents, {})

    def test_all_10000_four_digit_displays(self):
        result = search(DIGITS, None, 9999)
        self.assertEqual(result.values, set(range(10000)))
        self.assertEqual(sum(result.values), 49995000)
        self.assertEqual(result.stats["attempts"], 100000)
        self.assertEqual(result.stats["expanded"], 10000)
        self.assertEqual(result.stats["new"], 9999)
        self.assertEqual(result.stats["rejected"], 90000)
        self.assertEqual(result.stats["seen"], 1)
        self.assertTrue(result.complete)
        self.assertTrue(result.trace_truncated)
        self.assertEqual(len(result.events), 600)
        for value in (0, 1, 10, 99, 100, 999, 1000, 9999):
            self.assertEqual(result.depths[value], 0 if value == 0 else len(str(value)))

    def test_shortest_discovery_not_longer_duplicate_path(self):
        result = search("[1] [2] [12]", 2, None)
        self.assertIn(1212, result.values)
        self.assertNotIn(121212, result.values)
        self.assertEqual(result.depths[12], 1)
        self.assertEqual(result.parents[12], (0, "[12]"))
        self.assertEqual(
            shortest_path(result, 1212), [(0, "[12]", 12), (12, "[12]", 1212)]
        )

    def test_python_sum_preserves_rust_i128_accumulation(self):
        result = search(f"[{I64_MAX}] [{I64_MAX - 1}]", 1, None)
        self.assertEqual(sum(result.values), 18446744073709551613)
        self.assertGreater(sum(result.values), I64_MAX)

    def test_signed_i64_extremes_and_cap_type(self):
        self.assertEqual(search(f"[0->{I64_MIN}]", 1, None).values, {0, I64_MIN})
        self.assertEqual(search(f"[0->{I64_MIN}]", 1, I64_MAX).values, {0})
        self.assertEqual(search(f"[{I64_MAX}]", 1, I64_MAX).values, {0, I64_MAX})

    def test_invalid_search_arguments(self):
        for presses, cap in (
            (None, None),
            (-1, None),
            (1, -1),
            (None, -1),
            (1, I64_MAX + 1),
            (True, 9),
            (1, False),
            (1.5, 9),
            (1, "9"),
        ):
            with self.subTest(presses=presses, cap=cap), self.assertRaises(ValueError):
                search("[1]", cast(Any, presses), cast(Any, cap))
        for kwargs in (
            {"max_states": 0},
            {"max_states": -1},
            {"max_states": True},
            {"max_attempts": -1},
            {"max_attempts": 1.5},
            {"trace_limit": -1},
            {"trace_limit": False},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                search("[1]", 1, None, **cast(Any, kwargs))

    def test_paths_replay_are_shortest_and_preserve_raw_buttons(self):
        result = search(EXAMPLE, 3, None)
        for target in result.values:
            with self.subTest(target=target):
                path = shortest_path(result, target)
                self.assertEqual(len(path), result.depths[target])
                display = 0
                for source, raw, updated in path:
                    self.assertEqual(source, display)
                    self.assertEqual(apply(raw, source), updated)
                    self.assertEqual(result.depths[updated], result.depths[source] + 1)
                    display = updated
                self.assertEqual(display, target)
        self.assertEqual(shortest_path(result, 0), [])
        with self.assertRaises(ValueError):
            shortest_path(result, 10000)
        normalized = search("[+001]", 2, None)
        self.assertEqual(
            shortest_path(normalized, 11), [(0, "[+001]", 1), (1, "[+001]", 11)]
        )


class BudgetAndTraceTests(unittest.TestCase):
    def assert_replay(self, result, *, max_presses, max_display, max_states=20000):
        """Independently replay every event and verify queue, parents, and stats."""
        self.assertFalse(result.trace_truncated)
        queue = deque([0])
        visited = {0}
        depths = {0: 0}
        parents = {}
        stats = {
            "attempts": 0,
            "expanded": 0,
            "new": 0,
            "seen": 0,
            "rejected": 0,
            "peak_queue": 1,
        }
        active = None
        button_index = 0
        for event in result.events:
            self.assertIsInstance(event, Event)
            self.assertIn(
                event.kind, {"expand", "depth_limit", "new", "seen", "rejected"}
            )
            if event.kind in {"expand", "depth_limit"}:
                if active is not None:
                    self.assertEqual(button_index, len(result.buttons))
                self.assertEqual(queue.popleft(), event.source)
                self.assertEqual(event.button, "")
                self.assertIsNone(event.target)
                self.assertEqual(event.reason, "")
                limited = (
                    max_presses is not None and depths[event.source] >= max_presses
                )
                self.assertEqual(event.kind == "depth_limit", limited)
                active = None if limited else event.source
                button_index = 0
                if not limited:
                    stats["expanded"] += 1
            else:
                self.assertEqual(event.source, active)
                self.assertEqual(event.button, result.buttons[button_index].raw)
                button_index += 1
                stats["attempts"] += 1
                stats[event.kind] += 1
                if event.reason == "overflow":
                    self.assertEqual(event.kind, "rejected")
                    self.assertIsNotNone(max_display)
                    self.assertIsNone(event.target)
                    with self.assertRaises(ApplyError) as caught:
                        apply(event.button, event.source)
                    self.assertTrue(caught.exception.overflow)
                else:
                    self.assertEqual(apply(event.button, event.source), event.target)
                    if event.kind == "new":
                        self.assertEqual(event.reason, "")
                        self.assertNotIn(event.target, visited)
                        visited.add(event.target)
                        depths[event.target] = event.depth + 1
                        parents[event.target] = (event.source, event.button)
                        queue.append(event.target)
                        stats["peak_queue"] = max(stats["peak_queue"], len(queue))
                    elif event.kind == "seen":
                        self.assertEqual(event.reason, "")
                        self.assertIn(event.target, visited)
                    elif event.reason == "max_display":
                        self.assertGreater(abs(event.target), max_display)
                    else:
                        self.assertEqual(event.reason, "max_states")
                        self.assertNotIn(event.target, visited)
                        self.assertEqual(len(visited), max_states)
                        self.assertFalse(result.complete)
            self.assertEqual(event.depth, depths[event.source])
            self.assertEqual(event.queue_preview, tuple(list(queue)[:8]))
            self.assertEqual(event.queue_size, len(queue))
            self.assertEqual(event.visited_count, len(visited))
            if max_display is not None:
                self.assertTrue(all(abs(value) <= max_display for value in visited))
        if result.complete:
            self.assertFalse(queue)
            if active is not None:
                self.assertEqual(button_index, len(result.buttons))
        self.assertEqual(result.values, visited)
        self.assertEqual(result.depths, depths)
        self.assertEqual(result.parents, parents)
        self.assertEqual(result.stats, stats)
        self.assertEqual(
            stats["attempts"], stats["new"] + stats["seen"] + stats["rejected"]
        )
        self.assertEqual(stats["new"], len(result.values) - 1)

    def test_replay_of_complete_searches_and_all_event_kinds(self):
        cases = (
            (EXAMPLE, 3, None),
            (DIGITS, None, 99),
            ("[10000] [/2]", None, 9999),
            (f"[9] [*{I64_MAX}]", 3, 9999),
            ("[1] [bksp] [*0]", None, 9999),
            ("", 0, None),
            ("", None, 0),
        )
        kinds = set()
        for text, presses, cap in cases:
            with self.subTest(text=text, presses=presses, cap=cap):
                result = search(text, presses, cap, trace_limit=20000)
                self.assert_replay(result, max_presses=presses, max_display=cap)
                kinds.update(event.kind for event in result.events)
        self.assertEqual(kinds, {"expand", "depth_limit", "new", "seen", "rejected"})

    def test_exact_pop_and_attempt_order_and_after_event_snapshots(self):
        result = search("[1] [2]", 1, None)
        self.assertEqual(
            [
                (
                    e.kind,
                    e.source,
                    e.depth,
                    e.button,
                    e.target,
                    e.queue_preview,
                    e.queue_size,
                    e.visited_count,
                )
                for e in result.events
            ],
            [
                ("expand", 0, 0, "", None, (), 0, 1),
                ("new", 0, 0, "[1]", 1, (1,), 1, 2),
                ("new", 0, 0, "[2]", 2, (1, 2), 2, 3),
                ("depth_limit", 1, 1, "", None, (2,), 1, 3),
                ("depth_limit", 2, 1, "", None, (), 0, 3),
            ],
        )
        self.assertEqual(
            result.stats,
            {
                "attempts": 2,
                "expanded": 1,
                "new": 2,
                "seen": 0,
                "rejected": 0,
                "peak_queue": 2,
            },
        )
        with self.assertRaises(FrozenInstanceError):
            cast(Any, result.events[0]).kind = "seen"

    def test_queue_preview_is_first_eight_not_last_eight(self):
        result = search(DIGITS, 2, None, trace_limit=2000)
        event = next(e for e in result.events if e.kind == "new" and e.target == 9)
        self.assertEqual(event.queue_preview, tuple(range(1, 9)))
        self.assertEqual(event.queue_size, 9)
        self.assert_replay(result, max_presses=2, max_display=None)

    def test_state_budget_returns_incomplete_and_valid_paths(self):
        result = search(DIGITS, None, 9999, max_states=12, trace_limit=1000)
        self.assertFalse(result.complete)
        self.assertEqual(result.stop_reason, "max_states")
        self.assertEqual(len(result.values), 12)
        self.assertEqual(result.events[-1].reason, "max_states")
        self.assertNotIn(result.events[-1].target, result.values)
        self.assert_replay(result, max_presses=None, max_display=9999, max_states=12)
        for target in result.values:
            self.assertEqual(len(shortest_path(result, target)), result.depths[target])

    def test_attempt_budget_returns_incomplete_mid_expansion(self):
        result = search("[1] [2]", None, 9999, max_attempts=3, trace_limit=1000)
        self.assertFalse(result.complete)
        self.assertEqual(result.stop_reason, "max_attempts")
        self.assertEqual(result.stats["attempts"], 3)
        self.assertEqual(result.values, {0, 1, 2, 11})
        self.assert_replay(result, max_presses=None, max_display=9999)

    def test_zero_attempts_one_state_and_exact_budget_edges(self):
        incomplete = search("[1]", 1, None, max_attempts=0)
        self.assertFalse(incomplete.complete)
        self.assertEqual(incomplete.stop_reason, "max_attempts")
        self.assertEqual(incomplete.values, {0})
        self.assert_replay(incomplete, max_presses=1, max_display=None)
        state_limited = search("[1]", 1, None, max_states=1)
        self.assertFalse(state_limited.complete)
        self.assert_replay(state_limited, max_presses=1, max_display=None, max_states=1)
        for text, presses, cap, kwargs in (
            ("", None, 0, {"max_attempts": 0, "max_states": 1}),
            ("[1]", 0, None, {"max_attempts": 0, "max_states": 1}),
            ("[0] [*1]", None, 0, {"max_attempts": 2, "max_states": 1}),
            ("[1]", 1, None, {"max_attempts": 1, "max_states": 2}),
        ):
            with self.subTest(text=text, presses=presses, kwargs=kwargs):
                result = search(text, presses, cap, **kwargs)
                self.assertTrue(result.complete)
                self.assertEqual(result.stop_reason, "exhausted")
                self.assert_replay(
                    result,
                    max_presses=presses,
                    max_display=cap,
                    max_states=kwargs["max_states"],
                )

    def test_trace_limit_is_independent_from_computation_and_completion(self):
        full = search(EXAMPLE, 3, None, trace_limit=10000)
        for limit in (
            0,
            1,
            2,
            20,
            len(full.events) - 1,
            len(full.events),
            len(full.events) + 1,
        ):
            with self.subTest(limit=limit):
                limited = search(EXAMPLE, 3, None, trace_limit=limit)
                for field in (
                    "buttons",
                    "values",
                    "depths",
                    "parents",
                    "stats",
                    "complete",
                    "stop_reason",
                ):
                    self.assertEqual(getattr(limited, field), getattr(full, field))
                self.assertEqual(limited.events, full.events[:limit])
                self.assertEqual(limited.trace_truncated, limit < len(full.events))
        for budget in ({"max_states": 3}, {"max_attempts": 3}):
            full = search(DIGITS, None, 9999, trace_limit=1000, **budget)
            empty = search(DIGITS, None, 9999, trace_limit=0, **budget)
            self.assertFalse(empty.complete)
            self.assertTrue(empty.trace_truncated)
            self.assertEqual(empty.events, [])
            for field in ("values", "depths", "parents", "stats", "stop_reason"):
                self.assertEqual(getattr(empty, field), getattr(full, field))

    def test_result_objects_do_not_share_mutable_state(self):
        first = search("[1]", 1, None)
        second = search("[1]", 1, None)
        first.values.clear()
        first.depths.clear()
        first.parents.clear()
        first.events.clear()
        first.stats.clear()
        self.assertEqual(second.values, {0, 1})
        self.assertEqual(second.depths, {0: 0, 1: 1})
        self.assertEqual(second.parents, {1: (0, "[1]")})
        self.assertEqual(len(second.events), 3)
        self.assertEqual(second.stats["attempts"], 1)


class RustConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rustc = shutil.which("rustc")
        if rustc is None:
            raise unittest.SkipTest(
                "rustc is unavailable; Python behavioral tests still run"
            )
        if not RUST_SOURCE.is_file():
            raise AssertionError(f"missing current Rust implementation: {RUST_SOURCE}")
        temporary = tempfile.TemporaryDirectory(prefix="day05-conformance-")
        cls.addClassCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        cls.binary = directory / "day05-harness"
        harness = directory / "harness.rs"
        # Alias this harness crate so the included source's existing import
        # resolves, without Cargo or the real input-reading dependency.
        harness.write_text(
            r"""
extern crate self as aoc_utils;

pub fn read_input(_: u32, _: u32) -> String {
    panic!("the conformance harness must never execute the Rust main")
}

#[allow(dead_code)]
mod day05 {
    include!(__SOURCE__);

    pub fn reachable(input: &str, presses: Option<usize>, cap: Option<i64>)
        -> Result<Vec<i64>, String>
    {
        let mut values: Vec<_> = reachable_displays(input, presses, cap)?
            .into_iter().collect();
        values.sort_unstable();
        Ok(values)
    }

    pub fn apply_raw(raw: &str, display: i64) -> String {
        match raw.parse::<Button>() {
            Err(_) => "parse_error".into(),
            Ok(button) => match button.apply(display) {
                Ok(value) => format!("ok\t{value}"),
                Err(ApplyError::Overflow(_)) => "overflow".into(),
                Err(ApplyError::Invalid(_)) => "invalid".into(),
            },
        }
    }
}

fn main() {
    use std::io::Read;
    let args: Vec<_> = std::env::args().collect();
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).unwrap();
    if args[1] == "apply" {
        println!("{}", day05::apply_raw(&input, args[2].parse().unwrap()));
        return;
    }
    let presses = if args[2] == "none" { None } else { Some(args[2].parse().unwrap()) };
    let cap = if args[3] == "none" { None } else { Some(args[3].parse().unwrap()) };
    match day05::reachable(&input, presses, cap) {
        Err(message) => println!("error\t{message}"),
        Ok(values) => {
            println!("ok");
            for value in values { println!("{value}"); }
        }
    }
}
""".replace("__SOURCE__", json.dumps(str(RUST_SOURCE))),
            encoding="utf-8",
        )
        compiled = subprocess.run(
            [rustc, "--edition=2021", "-O", str(harness), "-o", str(cls.binary)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if compiled.returncode:
            raise AssertionError(
                f"Rust conformance harness failed to compile:\n{compiled.stderr}"
            )

    def rust(self, mode, text, *arguments):
        completed = subprocess.run(
            [str(self.binary), mode, *map(str, arguments)],
            input=text,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return completed.stdout.splitlines()

    def assert_rust_set(self, text, presses, cap):
        lines = self.rust(
            "search",
            text,
            "none" if presses is None else presses,
            "none" if cap is None else cap,
        )
        self.assertEqual(lines[0], "ok", lines)
        expected = [int(value) for value in lines[1:]]
        self.assertEqual(
            expected, sorted(set(expected)), "Rust must exchange the full sorted set"
        )
        actual = search(text, presses, cap)
        self.assertTrue(actual.complete, actual.stop_reason)
        self.assertEqual(sorted(actual.values), expected)
        self.assertEqual(sum(actual.values), sum(expected))

    def test_full_sets_for_rust_examples_and_bounds(self):
        cases = [(EXAMPLE, presses, None) for presses in (0, 1, 2, 3)] + [
            (EXAMPLE, None, 9999),
            ("[9999] [10000]", 1, None),
            ("[9999] [10000]", 1, 9999),
            ("[99]", 3, 9999),
            ("[1]", 3, 9999),
            ("[10000] [/2]", 3, None),
            ("[10000] [/2]", 3, 9999),
            ("[10000] [/2]", None, 9999),
            ("[9999] [*2]", 2, 9999),
            ("[9999] [oct]", 2, 9999),
            ("[1111] [1->99]", 2, 9999),
            ("[9999] [*-1]", 3, 9999),
            ("[9999] [*-2]", 2, 9999),
            ("[0->-9] [/2] [bksp]", None, 99),
            ("[1] [bksp] [*0] [*1]", None, 9999),
            ("[1] [2] [12]", 2, None),
            ("[+001] [*+02] [0001->+003] [/+02]", 3, 9999),
            ("", None, 0),
            ("[0]", None, 0),
            (f"[0->{I64_MIN}]", 1, None),
            (f"[0->{I64_MIN}]", 1, I64_MAX),
            (f"[{I64_MAX}] [{I64_MAX - 1}]", 1, None),
        ]
        for text, presses, cap in cases:
            with self.subTest(text=text, presses=presses, cap=cap):
                self.assert_rust_set(text, presses, cap)

    def test_full_10000_value_set(self):
        self.assert_rust_set(DIGITS, None, 9999)

    def test_repository_input_both_parts_if_present(self):
        if not REPOSITORY_INPUT.is_file():
            self.skipTest("repository input is not present")
        text = REPOSITORY_INPUT.read_text(encoding="utf-8")
        self.assert_rust_set(text, 3, None)
        self.assert_rust_set(text, None, 9999)

    def test_overflow_skip_full_sets(self):
        for text in (
            f"[9] [*{I64_MAX}]",
            f"[9] [{I64_MAX}]",
            f"[9] [9->{I64_MAX}]",
            "[0->-9] [oct] [*0]",
        ):
            with self.subTest(text=text):
                self.assert_rust_set(text, 3, 9999)

    def test_search_errors_are_not_silently_skipped(self):
        cases = [
            ("[1]", None, None),
            ("[1]", 3, -1),
            ("oct", 0, 9999),
            ("[nope]", 3, 9999),
            ("[1->]", 3, 9999),
            ("[/0]", 0, 9999),
            ("[/-2]", 3, 9999),
            ("[-1]", 3, 9999),
            ("[1] [1->-2]", 3, 9999),
            (f"[9] [*{I64_MAX}]", 3, None),
            (f"[9] [{I64_MAX}]", 3, None),
            (f"[9] [9->{I64_MAX}]", 3, None),
            ("[0->-9] [oct]", 2, None),
        ]
        for text, presses, cap in cases:
            with self.subTest(text=text, presses=presses, cap=cap):
                lines = self.rust(
                    "search",
                    text,
                    "none" if presses is None else presses,
                    "none" if cap is None else cap,
                )
                self.assertTrue(lines[0].startswith("error\t"), lines)
                with self.assertRaises(ValueError):
                    search(text, presses, cap)

    def test_individual_applications_and_error_categories(self):
        cases = [
            (raw, display)
            for raw in (
                "[oct]",
                "[bksp]",
                "[/3]",
                "[*-1]",
                "[*2]",
                "[0]",
                "[9]",
                "[-1]",
                "[1->-2]",
                "[9->9223372036854775807]",
            )
            for display in (I64_MIN, -123, -1, 0, 1, 9, 11, 64, I64_MAX)
        ] + [
            ("[7]", 922337203685477580),
            ("[8]", -922337203685477580),
            ("[8]", 922337203685477580),
            ("[9]", -922337203685477580),
            (f"[1->{I64_MIN}]", 1),
            (f"[{I64_MIN}->{I64_MAX}]", I64_MIN),
            ("[+001->-0002]", 1),
            ("[/-2]", 8),
        ]
        for raw, display in cases:
            with self.subTest(raw=raw, display=display):
                expected = self.rust("apply", raw, display)[0]
                try:
                    actual = f"ok\t{apply(raw, display)}"
                except ApplyError as error:
                    actual = "overflow" if error.overflow else "invalid"
                self.assertEqual(actual, expected)

    def test_malformed_and_normalized_parsing_matches_rust(self):
        tokens = [
            "oct",
            "[]",
            "[+1]",
            "[-0]",
            "[00001]",
            "[1_0]",
            "[１]",
            "[١]",
            "[−1]",
            "[+]",
            "[--1]",
            "[/0]",
            "[/-0]",
            "[/+003]",
            "[1->]",
            "[1->2->3]",
            "[1][2]",
            f"[{I64_MAX + 1}]",
            f"[{I64_MIN - 1}]",
            "[" + "0" * 6000 + "1]",
        ]
        for raw in tokens:
            with self.subTest(raw=raw[:80]):
                expected = self.rust("apply", raw, 0)[0]
                try:
                    buttons = parse_buttons(raw)
                except ValueError:
                    self.assertEqual(expected, "parse_error")
                else:
                    self.assertNotEqual(expected, "parse_error")
                    try:
                        actual = f"ok\t{apply_button(buttons[0], 0)}"
                    except ApplyError as error:
                        actual = "overflow" if error.overflow else "invalid"
                    self.assertEqual(actual, expected)
        for separator in ("\u0085", "\u3000", "\x1c", "\x1f", "\ufeff"):
            text = f"[1]{separator}[2]"
            with self.subTest(separator=repr(separator)):
                lines = self.rust("search", text, 1, "none")
                if lines[0] == "ok":
                    self.assertEqual(
                        sorted(search(text, 1, None).values),
                        [int(v) for v in lines[1:]],
                    )
                else:
                    with self.assertRaises(ValueError):
                        parse_buttons(text)

    def test_deterministic_small_button_sets(self):
        rng = random.Random(5)
        choices = [
            "[0]",
            "[1]",
            "[2]",
            "[9]",
            "[oct]",
            "[bksp]",
            "[*0]",
            "[*1]",
            "[*2]",
            "[/2]",
            "[/3]",
            "[1->0]",
            "[0->5]",
        ]
        for case in range(16):
            text = " ".join(rng.sample(choices, rng.randint(1, 5)))
            presses, cap = (3, None) if case % 2 else (None, 99)
            with self.subTest(text=text, presses=presses, cap=cap):
                self.assert_rust_set(text, presses, cap)


if __name__ == "__main__":
    unittest.main()
