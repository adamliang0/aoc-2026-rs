fn main() {
    let input = std::fs::read_to_string("inputs/2026/day01.txt");

    if let Ok(contents) = input {
        for line in contents.lines() {
            println!("{line}")
        }
    }
}
