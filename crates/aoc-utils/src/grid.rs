//! A small 2D grid of values, indexed by `(x, y)` where `x` is the column
//! and `y` is the row.
//!
//! Most Advent of Code puzzles are easiest to express on a grid, so this type
//! provides the handful of operations that come up again and again:
//! construction, indexing, and neighbor iteration.
//!
//! # Example
//!
//! ```
//! use aoc_utils::Grid;
//!
//! let grid = Grid::from_str(".#\n.#", |c| c == '.');
//! assert_eq!(grid.width(), 2);
//! assert_eq!(grid.height(), 2);
//! assert!(grid.at(0, 0));
//! assert!(!grid.at(1, 0));
//! ```

/// A point on the grid.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub struct Point {
    pub x: usize,
    pub y: usize,
}

/// A 2D grid of values stored in row-major order.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct Grid<T> {
    data: Vec<T>,
    width: usize,
}

impl<T> Grid<T> {
    /// Build a grid from a flat, row-major vector of values and a width.
    ///
    /// # Panics
    ///
    /// Panics if `width` is zero for nonempty data, or if the data does not
    /// contain a whole number of rows.
    pub fn new(data: Vec<T>, width: usize) -> Self {
        if width == 0 {
            assert!(
                data.is_empty(),
                "grid width must be positive for nonempty data"
            );
        } else {
            assert_eq!(
                data.len() % width,
                0,
                "grid data must contain complete rows"
            );
        }
        Self { data, width }
    }

    /// Build a grid by mapping a function over every character of a string,
    /// one row per line. Newlines are stripped.
    ///
    /// # Panics
    ///
    /// Panics if the rows have different lengths.
    pub fn from_str(s: &str, f: impl Fn(char) -> T) -> Self {
        let rows: Vec<Vec<T>> = s
            .lines()
            .map(|l| l.chars().map(|c| f(c)).collect())
            .collect();
        Self::from_rows(rows)
    }

    /// Build a grid from an iterator of rows, where each row is a string.
    ///
    /// # Panics
    ///
    /// Panics if the rows have different lengths.
    pub fn from_lines(
        lines: impl IntoIterator<Item = impl AsRef<str>>,
        f: impl Fn(char) -> T,
    ) -> Self {
        let rows: Vec<Vec<T>> = lines
            .into_iter()
            .map(|l| l.as_ref().chars().map(|c| f(c)).collect())
            .collect();
        Self::from_rows(rows)
    }

    fn from_rows(rows: Vec<Vec<T>>) -> Self {
        let width = rows.first().map_or(0, |r| r.len());
        assert!(
            rows.iter().all(|row| row.len() == width),
            "grid rows must all have the same length"
        );
        let data: Vec<T> = rows.into_iter().flatten().collect();
        Self::new(data, width)
    }

    /// The number of columns.
    pub fn width(&self) -> usize {
        self.width
    }

    /// The number of rows.
    pub fn height(&self) -> usize {
        if self.width == 0 {
            0
        } else {
            self.data.len() / self.width
        }
    }

    /// Get a reference to an element by coordinates, or `None` if out of bounds.
    pub fn get(&self, x: usize, y: usize) -> Option<&T> {
        if x >= self.width() || y >= self.height() {
            return None;
        }

        self.data.get(y * self.width + x)
    }

    /// Get a mutable reference to an element by coordinates, or `None` if out of bounds.
    pub fn get_mut(&mut self, x: usize, y: usize) -> Option<&mut T> {
        if x >= self.width() || y >= self.height() {
            return None;
        }

        self.data.get_mut(y * self.width + x)
    }

    /// Get an element by coordinates.
    ///
    /// # Panics
    ///
    /// Panics if either coordinate is out of bounds.
    pub fn at(&self, x: usize, y: usize) -> &T {
        assert!(
            x < self.width() && y < self.height(),
            "grid coordinates ({x}, {y}) out of bounds for {}x{} grid",
            self.width(),
            self.height()
        );
        &self.data[y * self.width + x]
    }

    /// Iterate over the rows, each as a slice.
    pub fn rows(&self) -> impl Iterator<Item = &[T]> {
        self.data.chunks(self.width.max(1))
    }

    /// Iterate over the columns, each as a Vec.
    pub fn columns(&self) -> impl Iterator<Item = Vec<&T>> {
        (0..self.width).map(move |x| self.data.iter().skip(x).step_by(self.width).collect())
    }

    /// The eight neighbors of the coordinate `(x, y)`, excluding the point
    /// itself, as `(Point, &T)` pairs. Out-of-bounds neighbors are skipped.
    /// Returns no neighbors if `(x, y)` is out of bounds.
    pub fn neighbors(&self, x: usize, y: usize) -> impl Iterator<Item = (Point, &T)> {
        const DIRS: [(isize, isize); 8] = [
            (-1, -1),
            (0, -1),
            (1, -1),
            (-1, 0),
            (1, 0),
            (-1, 1),
            (0, 1),
            (1, 1),
        ];
        DIRS.into_iter().filter_map(move |(dx, dy)| {
            if x >= self.width() || y >= self.height() {
                return None;
            }
            let nx = x.checked_add_signed(dx)?;
            let ny = y.checked_add_signed(dy)?;
            self.get(nx, ny).map(|v| (Point { x: nx, y: ny }, v))
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn access_checks_both_coordinates() {
        let mut grid = Grid::new(vec![1, 2, 3, 4], 2);
        assert_eq!(grid.get(1, 1), Some(&4));
        assert_eq!(grid.at(1, 1), &4);
        *grid.get_mut(1, 1).unwrap() = 5;
        assert_eq!(grid.at(1, 1), &5);

        for (x, y) in [(2, 0), (0, 2), (usize::MAX, 0), (0, usize::MAX)] {
            assert_eq!(grid.get(x, y), None);
            assert_eq!(grid.get_mut(x, y), None);
        }
        assert_eq!(grid.at(0, 1), &3);
    }

    #[test]
    #[should_panic(expected = "out of bounds")]
    fn at_rejects_column_that_would_alias_next_row() {
        Grid::new(vec![1, 2, 3, 4], 2).at(2, 0);
    }

    #[test]
    #[should_panic(expected = "out of bounds")]
    fn at_rejects_extreme_row() {
        Grid::new(vec![1, 2, 3, 4], 2).at(0, usize::MAX);
    }

    #[test]
    #[should_panic(expected = "grid width must be positive")]
    fn rejects_nonempty_data_with_zero_width() {
        Grid::new(vec![1], 0);
    }

    #[test]
    #[should_panic(expected = "complete rows")]
    fn rejects_incomplete_rows() {
        Grid::new(vec![1, 2, 3], 2);
    }

    #[test]
    #[should_panic(expected = "same length")]
    fn rejects_ragged_string_rows_even_with_divisible_total_length() {
        Grid::from_str("ab\nc\ndef", |c| c);
    }

    #[test]
    #[should_panic(expected = "same length")]
    fn rejects_ragged_lines_with_empty_first_row() {
        Grid::from_lines(["", "ab"], |c| c);
    }

    #[test]
    fn empty_grids_are_safe_to_access_and_iterate() {
        for mut grid in [
            Grid::<char>::new(vec![], 0),
            Grid::new(vec![], 3),
            Grid::from_str("", |c| c),
            Grid::from_lines(["", ""], |c| c),
        ] {
            assert_eq!(grid.height(), 0);
            assert_eq!(grid.get(0, 0), None);
            assert_eq!(grid.get_mut(0, 0), None);
            assert_eq!(grid.rows().count(), 0);
            assert!(grid.columns().all(|column| column.is_empty()));
            assert_eq!(grid.neighbors(0, 0).count(), 0);
        }
    }

    #[test]
    fn neighbors_stay_within_bounds() {
        let grid = Grid::from_str("abc\ndef\nghi", |c| c);
        let corner: Vec<_> = grid.neighbors(0, 0).map(|(p, v)| (p, *v)).collect();
        assert_eq!(
            corner,
            vec![
                (Point { x: 1, y: 0 }, 'b'),
                (Point { x: 0, y: 1 }, 'd'),
                (Point { x: 1, y: 1 }, 'e'),
            ]
        );
        assert_eq!(grid.neighbors(1, 1).count(), 8);
        assert_eq!(grid.neighbors(2, 2).count(), 3);
        for (x, y) in [(3, 0), (0, 3), (usize::MAX, 0), (0, usize::MAX)] {
            assert_eq!(grid.neighbors(x, y).count(), 0);
        }
    }
}
