fn main() {
    let input = match std::fs::read_to_string("inputs/2026/day01.txt") {
        Ok(input) => input,
        Err(error) => {
            eprintln!("Error reading file: {error}");
            return;
        }
    };

    println!("{input}")
}
