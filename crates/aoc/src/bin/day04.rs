use aoc_utils::read_input;

fn fewest_instructions_reprint(barcode: &str) -> usize {
    let colors: Vec<char> = barcode.chars().collect();

    let len = colors.len();
    if len == 0 {
        return 0;
    }

    // Try pattern lengths from shortest to longest. The first match wins.
    (1..=len)
        .find(|&period| {
            // Imagine wrapping the barcode into rows of width `period`.
            // Each column must use one color across all repeats.
            (0..period).all(|offset| {
                // For period 3, column 1 visits indices 1, 4, 7, ...
                // Ignore '?' because we can fill it in to match the column.
                // For example, with `colors = ['?', 'b', 'b', 'a']`,
                // `period = 3` and `offset = 1`, this iterator yields `['b']`.
                // The `known` iterator contains the non-'?' colors for this column.
                let mut known = colors
                    .iter()
                    .skip(offset)
                    .step_by(period)

                    .filter(|&&color| color != '?');

                match known.next() {
                    // For example, in a column containing `['?', 'b', 'b']`,
                    // filtering out '?' leaves `['b', 'b']`: the first `b` is
                    // the reference color, and `known.all(...)` checks that
                    // every remaining known color matches it.

                    Some(first) => known.all(|color| color == first),
                    // All entries are '?', so any color works.
                    None => true,
                }
            })
        })
        .unwrap_or(len)
}

fn main() {
    let input = read_input(2026, 4);

    // Part 1
    let total_instructions: usize = input.lines().map(fewest_instructions_reprint).sum();

    // Part 2
    let updated_input: String = input.lines().collect();
    let updated_total_instructions = fewest_instructions_reprint(&updated_input);

    println!("Part 1:\t{total_instructions}");
    println!("Part 2:\t{updated_total_instructions}");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fewest_instructions_reprint_five_instructions() {
        assert_eq!(fewest_instructions_reprint("o??v???y"), 5);
    }

    #[test]
    fn fewest_instructions_reprint_four_instructions() {
        assert_eq!(fewest_instructions_reprint("??bg?v??"), 4);
    }

    #[test]
    fn fewest_instructions_reprint_one_visible_character() {
        assert_eq!(fewest_instructions_reprint("??b?????"), 1);
    }

    #[test]
    fn fewest_instructions_reprint_fully_illegible() {
        assert_eq!(fewest_instructions_reprint("???"), 1);
    }
}
