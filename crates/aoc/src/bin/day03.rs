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

fn count_rotated_squares(grid: &Grid<char>) -> u32 {
    let mut count = 0u32;

    for ay in 0..grid.height() {
        for ax in 0..grid.width() {
            if grid.at(ax, ay) != &MARKER {
                continue;
            }
            // once we found the first tree, we search for the top-right tree.

            for by in ay..grid.height() {
                for bx in ax + 1..grid.width() {
                    if grid.at(bx, by) != &MARKER {
                        continue;
                    }

                    // assume we found the second tree.
                    let offset_x = bx - ax;
                    let offset_y = by - ay;

                    if offset_y > ax || offset_x >= grid.height() - by {
                        continue;
                    }

                    let (cx, cy) = (ax - offset_y, ay + offset_x);
                    let (dx, dy) = (bx - offset_y, by + offset_x);

                    if grid.at(cx, cy) == &MARKER && grid.at(dx, dy) == &MARKER {
                        count += 1;
                    }
                }
            }
        }
    }

    count
}

fn main() {
    let input = read_input(2026, 3);
    let grid = Grid::from_str(&input, |c| c);

    println!("{}", count_squares(&grid));
    println!("{}", count_rotated_squares(&grid));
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

    #[test]
    fn count_rotated_squares_six_axis_aligned() {
        let grid = Grid::from_str(
            "#..#..#\n.......\n.......\n#..#..#\n.......\n.......\n#..#..#",
            |c| c,
        );

        assert_eq!(count_rotated_squares(&grid), 6);
    }

    #[test]
    fn count_rotated_squares_six_tilted() {
        let grid = Grid::from_str(
            "..#....\n....#..\n.#....#\n...#...\n#....#.\n..#....\n....#..",
            |c| c,
        );

        assert_eq!(count_rotated_squares(&grid), 6);
    }

    #[test]
    fn count_rotated_squares_five_mixed() {
        let grid = Grid::from_str("#.###\n.##.#\n##.##\n.#.#.\n.##.#", |c| c);

        assert_eq!(count_rotated_squares(&grid), 5);
    }

    #[test]
    fn count_rotated_squares_fully_marked() {
        let grid = Grid::from_str(
            "#######\n#######\n#######\n#######\n#######\n#######\n#######",
            |c| c,
        );

        assert_eq!(count_rotated_squares(&grid), 196);
    }
}
