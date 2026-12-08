/// Helper to count occurences
fn count_occurences(data: &[u16]) -> Vec<u32> {
    let mut counts = vec![0u32; std::u16::MAX as usize + 1];

    for &x in data {
        counts[x as usize] += 1
    }

    counts
}

fn most_common(counts: &[u32], k: usize) -> Vec<u16> {
    let mut pairs: Vec<(u32, u16)> = counts
        .iter()
        .enumerate()
        .filter(|&(_, &count)| count > 0)
        .map(|(value, &count)| (count, value as u16))
        .collect();

    pairs.sort_unstable_by(|a,b| b.0.cmp(&a.0).then(a.1.cmp(&b.1)));

    pairs.into_iter().take(k).map(|(_,value)| value).collect()
}


fn main() {
    let input = std::fs::read_to_string("inputs/2026/day01.txt").unwrap();

    let data: Vec<u16> = input.lines().filter_map(|line| line.parse::<u16>().ok()).collect();

    let counts = count_occurences(&data);
    let top = most_common(&counts, 3);
    // is this a problematic operation as we need to mult 3 u16 together
    let ans = top.iter().fold(1u32, |acc, &x| acc * x as u32);

    println!("{:?}", ans)
}
