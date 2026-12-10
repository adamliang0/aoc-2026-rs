fn main() {
    let input = std::fs::read_to_string("inputs/2026/day03.txt").unwrap();

    let grid: Vec<Vec<char>> = input.lines().map(|line| line.chars().collect()).collect();

    let mut count: u32 = 0;

    for (i_0, row) in grid.iter().enumerate() {
        for (j_0, &top_left) in row.iter().enumerate() {
            if top_left != '#' {
                continue
            }

            for (j_1, &top_right) in row.iter().enumerate().skip(j_0 + 1) {
                // scan right from j_0
                if top_right != '#' {
                    continue
                }

                // assuming we found somthing
                let side = j_1 - j_0;

                let Some(bottom_row) = grid.get(i_0 + side) else {
                    continue;
                };

                if bottom_row.get(j_1) == Some(&'#') && bottom_row.get(j_0) == Some(&'#') {
                    count+=1
                }
            }
        }
    }

    println!("{:?}", count)
}
