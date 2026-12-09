use std::collections::HashMap;

fn find_most_common(counts: &HashMap<u16,u32>, k: usize) -> Vec<u16> {
    let mut pairs: Vec<(u16,u32)> = counts
        .iter()
        .map(|(&id, &count)| (id, count))
        .collect();

    pairs.sort_unstable_by(|a,b| {
        b.1.cmp(&a.1)
            .then_with(|| a.0.cmp(&b.0))
    });

    pairs.into_iter().take(k).map(|(id,_)| id).collect()
}

fn find_least_common(counts: &HashMap<u16,u32>, k: usize) -> Vec<u16> {
    let mut pairs: Vec<(u16,u32)> = counts
        .iter()
        .map(|(&id, &count)| (id, count))
        .collect();

    pairs.sort_unstable_by(|a,b| {
        a.1.cmp(&b.1)
            .then_with(|| a.0.cmp(&b.0))
    });

    pairs.into_iter().take(k).map(|(id,_)| id).collect()
}

fn product_of_numbers(nums: &Vec<u16>) -> u32 {
    nums.iter().fold(1u32, |acc, &x| acc * x as u32)
}

/// Approach: I imported the data as using the fs package and split it by line and parsed each item to u16 (numbers are 3 digit length in size so wont go over u16). We then took the vector of U16 integers and created a hash map by iterating through the vec, and maintained a count for each unique integer.
/// I using the shared hashmap, i created a helper for extracting least and most common. In the helpers, we converted the hashmap to pairs of id, count in order to sort. Once done, I used sort_unstable_by to compare the counts first (largest first), then by the numbers themselves (smallest first). To extract he least common, I copied the function down and changed it to compare the counts prioritizing smallest first `a.1.cmp(&b.1)`.
/// Once that was done and we have the 3 numbers, i iterated over the 3 and using fold with an intial value of 1u32, multipled each value into the accumulator. This have me the answer.
///
fn main() {
    let input = std::fs::read_to_string("inputs/2026/day01.txt").unwrap();

    let data: Vec<u16> = input.lines().filter_map(|line| line.parse::<u16>().ok()).collect();

    let counts: HashMap<u16, u32> = data
        .iter()
        .fold(HashMap::new(), |mut counts, &value| {
            *counts.entry(value).or_insert(0) += 1;
            counts
        });

    let most_common = find_most_common(&counts, 3);
    let least_common = find_least_common(&counts, 3);

    let product_most_common = product_of_numbers(&most_common);
    let product_least_common = product_of_numbers(&least_common);

    println!("{:?}", product_most_common);
    println!("{:?}", product_least_common);
}
