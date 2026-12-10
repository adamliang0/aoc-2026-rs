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

//          0 1 2 3
// row 0    . A . .
// row 1    . . . B
// row 2    C . . .
// row 3    . . D .

fn count_rotated_squares(grid: &Grid<char>) -> usize {
    unimplemented!()
}

fn main() {
    let input = read_input(2026, 3);
    let grid = Grid::from_str(&input, |c| c);

    println!("{}", count_squares(&grid));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn count_rotated_squares_axis_aligned() {
        let grid = Grid::from_str("#...#\n.....\n.....\n.....\n#...#", |c| c);

        assert_eq!(count_rotated_squares(&grid), 1);
    }

    #[test]
    fn count_rotated_squares_tilted() {
        let grid = Grid::from_str(".#...\n....#\n.....\n#....\n...#.", |c| c);

        assert_eq!(count_rotated_squares(&grid), 1);
    }

    #[test]
    fn count_rotated_squares_diamond() {
        let grid = Grid::from_str("..#..\n.....\n#...#\n.....\n..#..", |c| c);

        assert_eq!(count_rotated_squares(&grid), 1);
    }

    #[test]
    fn count_rotated_squares_larger_tilted() {
        let grid = Grid::from_str(
            "....#..\n.......\n#......\n.......\n......#\n.......\n..#....",
            |c| c,
        );

        assert_eq!(count_rotated_squares(&grid), 1);
    }
}
