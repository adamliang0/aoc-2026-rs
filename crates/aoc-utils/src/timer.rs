//! A tiny stopwatch for timing a solution, so you can see where the time goes.
//!
//! # Example
//!
//! ```
//! use aoc::Timer;
//!
//! let timer = Timer::start();
//! // ... do some work ...
//! println!("took {:?}", timer.elapsed());
//! ```

use std::time::{Duration, Instant};

/// A simple stopwatch.
#[derive(Debug, Clone, Copy)]
pub struct Timer {
    start: Instant,
}

impl Timer {
    /// Start a new timer.
    pub fn start() -> Self {
        Self { start: Instant::now() }
    }

    /// Time elapsed since the timer was started.
    pub fn elapsed(&self) -> Duration {
        self.start.elapsed()
    }

    /// Time elapsed since the timer was started, formatted for printing.
    pub fn elapsed_fmt(&self) -> String {
        format!("{:.2?}", self.elapsed())
    }
}
