

fn main() {
    let input = std::fs::read_to_string("inputs/2026/day02.txt").unwrap();

    let waypoint: Vec<char> = "roygbv".chars().collect();

    // input.chars().for_each(|ch| println!("{ch}"));
    let mut distance = 0;
    for ch in input.chars() {

        if !waypoint.contains(&ch) {
            continue
        }

        // loop through the input taking one char at at time.
        // maintain a distance count
        //
        // for each char in the input program, we would take the distance and then mod it by the length of "roygbv" or 6
        // we'd check to see if the character at this index in "roygbv" is equal to the one in the program.
        // if not, we would increment the distance.

        // o(6)
        while waypoint[distance % waypoint.len()] != ch {
            distance += 1;
        }

        distance += 1;
        println!("found waypoint {distance}")

    }

    println!("{:?}", distance)
}
