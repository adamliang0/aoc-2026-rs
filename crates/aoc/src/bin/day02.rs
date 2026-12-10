use std::{collections::HashMap};

const WAYPOINTS: [char; 6] = ['r', 'o', 'y', 'g', 'b', 'v'];

fn get_distance(input: &String) -> u32 {
    // input.chars().for_each(|ch| println!("{ch}"));
    let mut distance: u32 = 0;
    let mut previous = 'r';

    for ch in input.chars() {

        if !WAYPOINTS.contains(&ch) {
            continue
        }

        // loop through the input taking one char at at time.
        // maintain a distance count
        //
        // for each char in the input program, we would take the distance and then mod it by the length of "roygbv" or 6
        // we'd check to see if the character at this index in "roygbv" is equal to the one in the program.
        // if not, we would increment the distance.

        // o(6)

        let Some(steps) = steps_to_next_point(previous, ch) else {
            continue;
        };

        distance += u32::from(steps);
        previous = ch;
    }

    distance as u32
}

fn steps_to_next_point(prev: char, next: char) -> Option<u8> {
    let n = WAYPOINTS.len();
    let prev_pos = WAYPOINTS.iter().position(|&ch| ch == prev)?;
    let next_pos = WAYPOINTS.iter().position(|&ch| ch == next)?;

    let steps = (next_pos + n - prev_pos) % n;

    Some(if steps == 0 { n } else { steps } as u8)
}

fn get_pos(i: usize) -> usize {
    (WAYPOINTS.len() - i) % WAYPOINTS.len()
}


fn main() {
    let input = std::fs::read_to_string("inputs/2026/day02.txt").unwrap();

    // Solution 1
    let distance = get_distance(&input);

    println!("{distance}");

    // Solution 2: rearrange the program chars so that the robot would move as far as possible.
    let counts: HashMap<char, u32> = input.chars().fold(HashMap::new(), |mut counts, value| {
        if !WAYPOINTS.contains(&value) {
            return counts;
        }
        *counts.entry(value).or_insert(0) += 1;
        counts
    });


    let mut distance = 0;
    let mut previous = 'r';

    for i in 0..WAYPOINTS.len() {
        let pos = get_pos(i);
        let ch = WAYPOINTS[pos];

        let Some(count) = counts.get(&ch) else {
            continue;
        };



        distance += steps_to_next_point(previous, ch).unwrap() as u32;
        distance += 6 * (count - 1);

        previous = ch
    }

    println!("{distance}")

}
