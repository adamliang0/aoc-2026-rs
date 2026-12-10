use aoc_utils::{Grid, read_input};

const MARKER: char = '#';

/// Count axis-aligned squares whose four corners match `marker`.
/// Cells along the edges and inside the square do not need to match.
fn count_squares(grid: &Grid<char>) -> usize {
    let mut count = 0;

    for y in 0..grid.height() {
        for x in 0..grid.width() {
            if grid.at(x, y) != &MARKER {
                continue;
            }

            let max_side = (grid.width() - x - 1).min(grid.height() - y - 1);
            for side in 1..=max_side {
                if grid.at(x + side, y) == &MARKER
                    && grid.at(x, y + side) == &MARKER
                    && grid.at(x + side, y + side) == &MARKER
                {
                    count += 1;
                }
            }
        }
    }

    count
}

fn count_rotated_squares(grid: &Grid<char>) -> usize {
    unimplemented!()
}

fn main() {
    let input = read_input(2026, 3);
    let grid = Grid::from_str(&input, |c| c);

    println!("{}", count_squares(&grid));
}
