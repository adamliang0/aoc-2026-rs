//! Shared helpers for Advent of Code solutions.
//!
//! The goal is to keep each day's solution focused on the puzzle logic:
//!
//! - [`read_input`] / [`read_lines`] load `inputs/<year>/day<NN>.txt`.
//! - [`Grid`] is a small 2D grid type with neighbor iteration.
//! - [`Timer`] times a solution so you can see where the time goes.
//!
//! # Example
//!
//! ```
//! use aoc::{read_lines, Grid};
//!
//! let lines = vec![String::from("..."), String::from(".##")];
//! let grid: Grid<char> = Grid::from_lines(lines, |c| c);
//! assert_eq!(grid.width(), 3);
//! ```

mod grid;
mod timer;

pub use grid::{Grid, Point};
pub use timer::Timer;

use std::fs;
use std::path::PathBuf;

/// Resolve the path to an input file for the given year and day,
/// e.g. `inputs/2026/day01.txt`.
///
/// Paths are resolved relative to the repository root, which is found by
/// walking up from this crate's manifest directory until a directory that
/// contains an `inputs` folder is found.
pub fn input_path(year: u32, day: u32) -> PathBuf {
    let manifest_dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));

    // Walk up from crates/aoc until we find the repo root (the dir with `inputs/`).
    let mut dir = manifest_dir.to_path_buf();
    let root = loop {
        if dir.join("inputs").is_dir() {
            break dir;
        }
        if !dir.pop() {
            panic!("could not locate repository root (no `inputs/` directory found)");
        }
    };

    root.join("inputs").join(format!("{year}")).join(format!("day{day:02}.txt"))
}

/// Read and return the contents of the input file for the given year and day.
pub fn read_input(year: u32, day: u32) -> String {
    fs::read_to_string(input_path(year, day))
        .unwrap_or_else(|err| panic!("missing input file: {err}"))
}

/// Read the input and split it into lines (without the trailing newline).
pub fn read_lines(year: u32, day: u32) -> Vec<String> {
    read_input(year, day).lines().map(|line| line.to_string()).collect()
}