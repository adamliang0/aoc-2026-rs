use std::{
    collections::{HashSet, VecDeque},
    num::IntErrorKind,
};

use aoc_utils::read_input;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Button {
    Octal,
    Append(i64),
    Replace { from: i64, to: i64 },
    Divide(i64),
    Multiply(i64),
    Backspace,
}

#[derive(Debug)]
enum ApplyError {
    Overflow(&'static str),
    Invalid(&'static str),
}

impl std::str::FromStr for Button {
    type Err = String;

    fn from_str(raw: &str) -> Result<Self, Self::Err> {
        let contents = raw
            .strip_prefix('[')
            .and_then(|s| s.strip_suffix(']'))
            .ok_or_else(|| format!("unrecognized button: {raw}"))?;

        let button = if contents == "oct" {
            Self::Octal
        } else if contents == "bksp" {
            Self::Backspace
        } else if let Some(divisor) = contents.strip_prefix('/') {
            let divisor = parse_number(divisor, raw)?;
            if divisor == 0 {
                return Err(format!("invalid zero divisor in button {raw}"));
            }
            Self::Divide(divisor)
        } else if let Some(value) = contents.strip_prefix('*') {
            Self::Multiply(parse_number(value, raw)?)
        } else if let Some((from, to)) = contents.split_once("->") {
            Self::Replace {
                from: parse_number(from, raw)?,
                to: parse_number(to, raw)?,
            }
        } else {
            Self::Append(parse_number(contents, raw)?)
        };

        Ok(button)
    }
}

fn parse_number(s: &str, raw: &str) -> Result<i64, String> {
    s.parse()
        .map_err(|_| format!("invalid number in button {raw}: {s}"))
}

impl Button {
    fn apply(self, display: i64) -> Result<i64, ApplyError> {
        let updated = match self {
            Self::Octal => format!("{display:o}"),
            Self::Append(value) => format!("{display}{value}"),
            Self::Replace { from, to } => display
                .to_string()
                .replace(&from.to_string(), &to.to_string()),
            Self::Divide(divisor) => {
                if divisor <= 0 {
                    return Err(ApplyError::Invalid("divisor must be positive"));
                }
                return Ok(display.div_euclid(divisor));
            }
            Self::Multiply(value) => {
                return display
                    .checked_mul(value)
                    .ok_or(ApplyError::Overflow("display overflow while multiplying"));
            }
            Self::Backspace => return Ok(display / 10),
        };

        updated.parse::<i64>().map_err(|error| match error.kind() {
            IntErrorKind::PosOverflow | IntErrorKind::NegOverflow => {
                ApplyError::Overflow("button result is not a valid i64")
            }
            _ => ApplyError::Invalid("button result is not a valid i64"),
        })
    }
}

fn reachable_displays(
    input: &str,
    max_presses: Option<usize>,
    max_display: Option<i64>,
) -> Result<HashSet<i64>, String> {
    if matches!(max_display, Some(limit) if limit < 0) {
        return Err("display limit must be non-negative".into());
    }
    if max_presses.is_none() && max_display.is_none() {
        return Err("unlimited presses require a display limit".into());
    }

    let buttons = input
        .split_whitespace()
        .map(str::parse::<Button>)
        .collect::<Result<Vec<_>, _>>()?;
    let mut displays = HashSet::from([0]);
    let mut queue = VecDeque::from([(0, 0)]);

    while let Some((display, presses)) = queue.pop_front() {
        if matches!(max_presses, Some(limit) if presses >= limit) {
            continue;
        }

        for &button in &buttons {
            let updated = match button.apply(display) {
                Ok(updated) => updated,
                Err(ApplyError::Overflow(_)) if max_display.is_some() => continue,
                Err(ApplyError::Overflow(message) | ApplyError::Invalid(message)) => {
                    return Err(message.into());
                }
            };

            if matches!(max_display, Some(limit) if updated < -limit || updated > limit) {
                continue;
            }
            if displays.insert(updated) {
                // FIFO order guarantees the first visit uses the fewest presses.
                queue.push_back((updated, presses + 1));
            }
        }
    }

    Ok(displays)
}

fn main() {
    let input = read_input(2026, 5);

    let ans: i128 = reachable_displays(&input, Some(3), None)
        .unwrap()
        .into_iter()
        .map(i128::from)
        .sum();

    println!("Part 1: {ans}");

    let ans: i128 = reachable_displays(&input, None, Some(9_999))
        .unwrap()
        .into_iter()
        .map(i128::from)
        .sum();

    println!("Part 2: {ans}");
}

#[cfg(test)]
mod tests {
    use super::{Button, reachable_displays};
    use std::collections::HashSet;

    fn solve(input: &str) -> Result<i128, String> {
        Ok(reachable_displays(input, Some(3), None)?
            .into_iter()
            .map(i128::from)
            .sum())
    }

    const EXAMPLE_BUTTONS: &str = "[9] [*9] [/2] [1->9] [oct] [bksp]";
    const EXAMPLE_METHODS: &[(i64, &str)] = &[
        (0, ""),
        (1, "[9] [oct] [bksp]"),
        (2, "[9] [/2] [/2]"),
        (4, "[9] [/2]"),
        (5, "[9] [oct] [/2]"),
        (8, "[9] [*9] [bksp]"),
        (9, "[9]"),
        (11, "[9] [oct]"),
        (13, "[9] [oct] [oct]"),
        (36, "[9] [/2] [*9]"),
        (40, "[9] [*9] [/2]"),
        (49, "[9] [9] [/2]"),
        (81, "[9] [*9]"),
        (89, "[9] [*9] [1->9]"),
        (99, "[9] [9]"),
        (119, "[9] [oct] [9]"),
        (121, "[9] [*9] [oct]"),
        (143, "[9] [9] [oct]"),
        (729, "[9] [*9] [*9]"),
        (819, "[9] [*9] [9]"),
        (891, "[9] [9] [*9]"),
        (999, "[9] [9] [9]"),
    ];

    #[test]
    fn example_methods_produce_listed_numbers() {
        for &(expected, sequence) in EXAMPLE_METHODS {
            let mut display = 0;
            for raw in sequence.split_whitespace() {
                display = raw.parse::<Button>().unwrap().apply(display).unwrap();
            }
            assert_eq!(display, expected, "sequence: {sequence}");
        }
    }

    #[test]
    fn example_reachable_displays_match_list_exactly() {
        let expected: HashSet<_> = EXAMPLE_METHODS.iter().map(|&(value, _)| value).collect();
        assert_eq!(
            reachable_displays(EXAMPLE_BUTTONS, Some(3), None).unwrap(),
            expected
        );
    }

    #[test]
    fn example_distinct_numbers_sum_to_4268() {
        assert_eq!(solve(EXAMPLE_BUTTONS).unwrap(), 4268);
    }

    #[test]
    fn reachable_displays_respects_press_limit() {
        assert_eq!(
            reachable_displays(EXAMPLE_BUTTONS, Some(0), None).unwrap(),
            HashSet::from([0])
        );
        assert_eq!(
            reachable_displays(EXAMPLE_BUTTONS, Some(1), None).unwrap(),
            HashSet::from([0, 9])
        );
        assert_eq!(
            reachable_displays(EXAMPLE_BUTTONS, Some(2), None).unwrap(),
            HashSet::from([0, 4, 9, 11, 81, 99])
        );
    }

    #[test]
    fn display_limit_accepts_four_digits_but_rejects_five() {
        let input = "[9999] [10000]";
        assert_eq!(
            reachable_displays(input, Some(1), None).unwrap(),
            HashSet::from([0, 9999, 10000])
        );
        assert_eq!(
            reachable_displays(input, Some(1), Some(9_999)).unwrap(),
            HashSet::from([0, 9999])
        );
    }

    #[test]
    fn rejected_presses_keep_existing_displays() {
        assert_eq!(
            reachable_displays("[99]", Some(3), Some(9_999)).unwrap(),
            HashSet::from([0, 99, 9999])
        );
    }

    #[test]
    fn display_limit_does_not_change_press_limit() {
        assert_eq!(
            reachable_displays("[1]", Some(3), Some(9_999)).unwrap(),
            HashSet::from([0, 1, 11, 111])
        );
    }

    #[test]
    fn display_limit_rejects_oversized_intermediate_values() {
        let input = "[10000] [/2]";
        assert!(
            reachable_displays(input, Some(3), None)
                .unwrap()
                .contains(&5000)
        );
        assert_eq!(
            reachable_displays(input, Some(3), Some(9_999)).unwrap(),
            HashSet::from([0])
        );
    }

    #[test]
    fn display_limit_applies_to_all_button_results() {
        for (input, value) in [
            ("[9999] [*2]", 9999),
            ("[9999] [oct]", 9999),
            ("[1111] [1->99]", 1111),
        ] {
            assert_eq!(
                reachable_displays(input, Some(2), Some(9_999)).unwrap(),
                HashSet::from([0, value]),
                "{input}"
            );
        }
    }

    #[test]
    fn display_limit_rejects_numeric_overflow_without_stopping_search() {
        for input in [
            "[9] [*9223372036854775807]",
            "[9] [9223372036854775807]",
            "[9] [9->9223372036854775807]",
        ] {
            assert_eq!(
                reachable_displays(input, Some(3), Some(9_999)).unwrap(),
                HashSet::from([0, 9, 99, 999]),
                "{input}"
            );
            assert!(reachable_displays(input, Some(3), None).is_err(), "{input}");
        }
    }

    #[test]
    fn display_limit_does_not_hide_invalid_button_errors() {
        for input in ["oct", "[nope]", "[1->]", "[/0]", "[/-2]", "[-1]"] {
            assert!(
                reachable_displays(input, Some(3), Some(9_999)).is_err(),
                "accepted {input}"
            );
        }
    }

    #[test]
    fn display_limit_checks_negative_magnitudes() {
        assert_eq!(
            reachable_displays("[9999] [*-1]", Some(3), Some(9_999)).unwrap(),
            HashSet::from([0, 9999, -9999])
        );
        assert_eq!(
            reachable_displays("[9999] [*-2]", Some(2), Some(9_999)).unwrap(),
            HashSet::from([0, 9999])
        );
    }

    #[test]
    fn display_limit_must_be_non_negative() {
        assert!(reachable_displays("[1]", Some(3), Some(-1)).is_err());
        assert_eq!(
            reachable_displays("[1]", Some(3), Some(0)).unwrap(),
            HashSet::from([0])
        );
    }

    #[test]
    fn unlimited_search_reaches_values_beyond_three_presses() {
        assert_eq!(
            reachable_displays("[1]", None, Some(9_999)).unwrap(),
            HashSet::from([0, 1, 11, 111, 1111])
        );
    }

    #[test]
    fn unlimited_search_terminates_despite_cycles() {
        assert_eq!(
            reachable_displays("[1] [bksp] [*0] [*1]", None, Some(9_999)).unwrap(),
            HashSet::from([0, 1, 11, 111, 1111])
        );
    }

    #[test]
    fn unlimited_search_handles_no_new_displays() {
        for input in ["", "[0]", "[*1]", "[oct]", "[bksp]"] {
            assert_eq!(
                reachable_displays(input, None, Some(9_999)).unwrap(),
                HashSet::from([0]),
                "{input}"
            );
        }
    }

    #[test]
    fn unlimited_search_can_reach_every_four_digit_value() {
        let input = "[0] [1] [2] [3] [4] [5] [6] [7] [8] [9]";
        let expected: HashSet<_> = (0..=9_999).collect();
        assert_eq!(
            reachable_displays(input, None, Some(9_999)).unwrap(),
            expected
        );
    }

    #[test]
    fn unlimited_search_still_rejects_oversized_intermediates() {
        assert_eq!(
            reachable_displays("[10000] [/2]", None, Some(9_999)).unwrap(),
            HashSet::from([0])
        );
    }

    #[test]
    fn unlimited_search_requires_a_display_limit() {
        assert!(reachable_displays("[1]", None, None).is_err());
    }

    #[test]
    fn limited_search_uses_the_shortest_path_to_each_display() {
        let displays = reachable_displays("[1] [2] [12]", Some(2), None).unwrap();
        assert!(displays.contains(&1212));
        assert!(!displays.contains(&121212));
    }

    #[test]
    fn parses_all_button_kinds() {
        for (raw, expected) in [
            ("[oct]", Button::Octal),
            ("[42]", Button::Append(42)),
            ("[1->9]", Button::Replace { from: 1, to: 9 }),
            ("[/3]", Button::Divide(3)),
            ("[*5]", Button::Multiply(5)),
            ("[bksp]", Button::Backspace),
        ] {
            assert_eq!(raw.parse::<Button>().unwrap(), expected, "{raw}");
        }
    }

    #[test]
    fn rejects_malformed_buttons() {
        for raw in ["oct", "[nope]", "[1->]", "[/0]", "[/abc]"] {
            assert!(raw.parse::<Button>().is_err(), "accepted {raw}");
        }
    }

    #[test]
    fn apply_updates_display_across_sequence() {
        let display = Button::Append(12).apply(0).unwrap();
        assert_eq!(display, 12);
        assert_eq!(Button::Divide(3).apply(display).unwrap(), 4);
    }

    #[test]
    fn apply_handles_each_button_kind() {
        for (start, raw, expected) in [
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
            (i64::MIN, "[bksp]", -922337203685477580),
            (i64::MAX, "[bksp]", 922337203685477580),
        ] {
            let actual = raw.parse::<Button>().unwrap().apply(start).unwrap();
            assert_eq!(actual, expected, "{raw} applied to {start}");
        }
    }

    #[test]
    fn apply_reports_display_overflow() {
        for raw in ["[*2]", "[1]", "[oct]"] {
            assert!(raw.parse::<Button>().unwrap().apply(i64::MAX).is_err());
        }
    }

    #[test]
    fn apply_rejects_non_positive_divisors() {
        for divisor in [0, -2] {
            assert!(Button::Divide(divisor).apply(8).is_err());
        }
    }

    #[test]
    fn solve_is_independent_of_button_order() {
        assert_eq!(solve("[bksp] [oct] [1->9] [/2] [*9] [9]").unwrap(), 4268);
    }

    #[test]
    fn solve_with_no_buttons_is_zero() {
        assert_eq!(solve("").unwrap(), 0);
    }

    #[test]
    fn solve_includes_shorter_sequences_and_repeated_presses() {
        // The distinct results are 0, 1, 11, and 111.
        assert_eq!(solve("[1]").unwrap(), 123);
    }

    #[test]
    fn solve_counts_each_display_only_once() {
        assert_eq!(solve("[1] [1] [1] [1]").unwrap(), 123);
    }

    #[test]
    fn solve_propagates_button_errors() {
        assert!(solve("[9223372036854775807] [*2] [bksp]").is_err());
    }
}
