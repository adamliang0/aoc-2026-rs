# Day 05 

> From button sequences to reachable displays

A microwave starts at `0`. Its buttons transform the displayed integer. The challenge is not to find one clever sequence: it is to find **every distinct reachable value**, then sum those values once each.

This guide develops the solution from a mutable simulation to a pure transition function, then from three rounds of set expansion to one breadth-first search (BFS) for both parts. The source of truth is [`crates/aoc/src/bin/day05.rs`](../../crates/aoc/src/bin/day05.rs). The Python companion is an instrumented teaching replica, **not Rust compiled for the browser**.

## Run the local companion

**Companion status:** the Streamlit interface, traced Python model, and Python tests are separate companion work. The commands and UI tour below describe that intended companion; they are not a claim that every file or feature has already landed. The Rust solver and its tests already exist.

Run these commands **from the repository root**, once `docs/day05/app.py`, `model.py`, and `requirements.txt` are available. Python **3.12+** is recommended; **3.13** is the companion's reported tested baseline. The planned requirements pin `streamlit==1.69.0` and `graphviz==0.21`.

```sh
uv venv --python 3.13 docs/day05/.venv
uv pip install --python docs/day05/.venv/bin/python -r docs/day05/requirements.txt
docs/day05/.venv/bin/python -m streamlit run docs/day05/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Open the local URL printed by Streamlit, normally `http://127.0.0.1:8501`. Stop the server with `Ctrl+C`. Explicit interpreter paths keep this environment separate from the repository's other Python work; activation is unnecessary.

Without `uv`, replace the first two commands with:

```sh
python3.13 -m venv docs/day05/.venv
docs/day05/.venv/bin/python -m pip install -r docs/day05/requirements.txt
```

This is a **local Python server**, not a static HTML file you can double-click or host without Python. No hosted service or API key is required to run the companion. The launch command binds to loopback and disables Streamlit usage analytics. Installing Python or dependencies may require network access; normal local exploration does not require submitting puzzle input to a hosted service.

## Read-through map

1. [Define the state and the two questions](#1-define-the-state-and-the-two-questions).
2. [Read the actual button semantics](#2-button-semantics-follow-the-rust-not-the-label).
3. [Build the original three-round solution](#3-evolution-mutable-microwave-to-cumulative-sets).
4. [Unify both parts with BFS](#4-one-bfs-for-both-parts).
5. [Check correctness and Rust design choices](#5-why-the-search-is-correct).
6. [Compare engineering costs](#7-costs-and-alternatives).
7. [Try experiments and interpret the planned UI](#8-guided-experiments).

## 1. Define the state and the two questions

For this implementation, a state is just an `i64` display value. The initial state is `0`, reachable with **zero presses**. A button can be pressed repeatedly; there is no inventory of single-use buttons.

| Part   | Press budget                      | Display restriction                                                      | Exact Rust call                                |
| ------ | --------------------------------- | ------------------------------------------------------------------------ | ---------------------------------------------- |
| Part 1 | **At most three**, including zero | No puzzle-specific magnitude cap                                         | `reachable_displays(&input, Some(3), None)`    |
| Part 2 | Unlimited                         | Every intermediate display must be between `-9999` and `9999`, inclusive | `reachable_displays(&input, None, Some(9999))` |

`None` for the part-1 display limit does **not** mean arbitrary-precision arithmetic: values must still fit in `i64`. Part 2 removes the press budget, not the numeric representation or intermediate-state restriction.

### Count values, not sequences

With only `[1]`, the part-1 states are:

```text
presses:  0     1     2      3
value:    0  →  1  →  11  →  111
```

The answer is `0 + 1 + 11 + 111 = 123`. It is not just `111`, because the question says **at most** three presses.

Now duplicate the button: `[1] [1]`. There are two choices at each press, but both choices have the same effect. More sequences do not create more values. Similarly, `[bksp]`, `[*0]`, and many other sequences can revisit `0`; it still contributes only once.

For the official example:

```text
[9] [*9] [/2] [1->9] [oct] [bksp]
```

Part 1 reaches exactly these **22 values**, with sum **4268**:

```text
0, 1, 2, 4, 5, 8, 9, 11, 13, 36, 40,
49, 81, 89, 99, 119, 121, 143, 729, 819, 891, 999
```

## 2. Button semantics: follow the Rust, not the label

The input is split with `split_whitespace()`. Each token must be one complete bracketed button: write `[1] [2]`, not `[1][2]`, and do not put spaces inside a token.

After removing one opening `[` and closing `]`, `FromStr` checks in this order:

1. Exact `oct`.
2. Exact `bksp`.
3. A `/` prefix.
4. A `*` prefix.
5. A `->` separator, using `split_once`.
6. Otherwise, an append operand.

Numeric operands are parsed as **decimal `i64` integers**. This is not a general expression parser. For example, `[001]` stores `Append(1)`, not a literal three-character suffix. Replacement operands are normalized the same way: `[01->02]` means replace the decimal text `1` with `2`.

| Button   | Actual transformation                                                                             | Example                                                          |
| -------- | ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| `[n]`    | Format the display and operand as decimal text, concatenate, then parse as decimal `i64`          | `[34]`: `12 → 1234`; `[12]`: `0 → 12` because `"012"` normalizes |
| `[a->b]` | Replace **all non-overlapping occurrences** of decimal text `a` with decimal text `b`, then parse | `[12->3]`: `1212 → 33`                                           |
| `[*n]`   | `display.checked_mul(n)`                                                                          | `[*9]`: `7 → 63`                                                 |
| `[/n]`   | Require `n > 0`, then use `display.div_euclid(n)`                                                 | `[/3]`: `8 → 2`, but `-8 → -3`                                   |
| `[bksp]` | Integer `display / 10`, truncating toward zero                                                    | `123 → 12`; `-123 → -12`; `-1 → 0`                               |
| `[oct]`  | Format in octal, then parse those digits as a **decimal** integer                                 | `64 → "100" → 100`; `9 → "11" → 11`                              |

The octal button is deliberately surprising: it does not convert a decimal string back from base eight. It changes the displayed digits and then treats those digits as decimal. On a **negative `i64`**, Rust octal formatting uses its **64-bit two's-complement representation**, not a minus sign followed by the octal magnitude. That long octal string overflows when parsed as decimal `i64`; the Python replica must reproduce that behavior rather than simply call Python's signed `oct()`.

Division and backspace also differ on negatives. With a positive divisor, `div_euclid` is floor division. Ordinary Rust integer `/` truncates toward zero. A Python replica can use floor division for the former, but must implement truncation toward zero for backspace; `-123 // 10` would be the wrong result.

### Errors are not all rejected presses

`Button::apply(self, display: i64) -> Result<i64, ApplyError>` distinguishes numeric overflow from an invalid operation. The search then interprets those errors according to its constraints:

| Situation                                                   | With a display cap, including part 2         | Without a display cap, including part 1 |
| ----------------------------------------------------------- | -------------------------------------------- | --------------------------------------- |
| Valid `i64` result within the allowed magnitude             | Consider it for discovery                    | Consider it for discovery               |
| Valid `i64` result outside the allowed magnitude            | Reject this press; do not enqueue its result | No magnitude restriction to apply       |
| Numeric result overflows `i64`                              | Reject this press and continue               | Return an error                         |
| Malformed token, invalid operand, or invalid transformation | Return an error, not a rejected press        | Return an error                         |

Important boundaries:

- `[/0]` is rejected **during parsing**. `[/-2]` parses as a button but is invalid **when applied**, because divisors must be positive.
- `[-1]` parses as an append operand, but from the initial `0` it constructs `"0-1"`, which is not an integer. That is an invalid transformation, not an overflow to ignore.
- An operand outside `i64` is a parse error even in bounded mode. Bounded overflow rejection concerns a **computed result**, not malformed or unrepresentable input operands.
- String-based results are parsed as `i64`. `IntErrorKind::PosOverflow` and `NegOverflow` become `ApplyError::Overflow`; other parse failures become `ApplyError::Invalid`.
- Multiplication uses `checked_mul`, so overflow becomes an explicit error instead of wrapping or depending on build-mode overflow checks.
- All buttons are parsed before traversal. Application-time errors arise only when an eligible state is actually expanded. For example, a zero-press search still parses its tokens but does not apply them.

An error means the function returns `Err`, **not a partially valid answer**. `main` calls `unwrap()`, so an unexpected error stops the executable rather than printing a partial sum.

## 3. Evolution: mutable `Microwave` to cumulative sets

### First, separate one press from the whole search

A mutable `Microwave` is a natural first model: it owns a display, and pressing a button updates that display. It mirrors the physical device and is convenient for following one sequence.

Branching is less natural. To try several buttons from the same value, a mutable design must reset, copy, or reconstruct the device before each branch. Forgetting the reset makes the next branch start from the previous branch's result.

The current design makes the relationship explicit:

```rust
fn apply(self, display: i64) -> Result<i64, ApplyError>
```

The button receives the old value and returns a new one. It does not mutate shared display state. This makes independent branches independent by construction and makes one-button tests easy to write.

This is not a claim that mutation is bad or that a stateful device cannot work. It is a smaller model for this question: future behavior depends only on the current value and the chosen button. The benefit is clearer data flow, **not borrow-checker contortions**.

### The original part-1 idea: expand a cumulative set three times

Let `S_r` contain every value reachable in at most `r` presses. Then:

```text
S_0 = {0}
S_(r+1) = S_r ∪ {apply(button, value) : value ∈ S_r, button ∈ buttons}
```

A schematic Rust version of this earlier strategy is:

```rust
let mut displays = HashSet::from([0]);

for _ in 0..3 {
    let mut next = displays.clone();
    for &display in &displays {
        for &button in &buttons {
            next.insert(button.apply(display)?);
        }
    }
    displays = next;
}
```

This fragment illustrates successful transitions and ordinary error propagation; it is not the current bounded-search implementation.

There are three important details:

1. **Seed with `0`.** The empty sequence is a legitimate way to reach a value.
2. **Keep the previous values.** Cloning into `next` makes the set cumulative: after round three it contains lengths zero through three, not only length three.
3. **Read an old snapshot; write a new one.** Newly discovered values must not be expanded during the same round. Otherwise one “round” could accidentally include arbitrarily many presses. Separate sets enforce that semantic boundary, as well as avoiding mutation during iteration.

The `HashSet` merges duplicate **values**, whether they came from repeated buttons, different sequences, or a cycle. This already eliminates much of the sequence-tree duplication.

The remaining waste is different: every round reprocesses all previously known values, and every round clones the accumulated set. For a fixed depth of three, that may be an excellent simplicity tradeoff. For unlimited presses, repeatedly cloning and rescanning until no values change is harder to justify when a queue can record exactly what still needs work.

## 4. One BFS for both parts

Treat each display value as a graph vertex and each valid press as a directed edge. We need graph reachability, with an optional depth limit and an optional magnitude limit.

The current helper exposes those independent choices directly:

```rust
fn reachable_displays(
    input: &str,
    max_presses: Option<usize>,
    max_display: Option<i64>,
) -> Result<HashSet<i64>, String>
```

`Some(limit)` enables a constraint; `None` disables that constraint. A negative display limit is an error. The helper also rejects `(None, None)`: unlimited presses require an explicit finite display universe, rather than relying on the enormous `i64` range to make an unrestricted exploration practical.

### Parse once, then maintain two collections

```rust
let buttons = input
    .split_whitespace()
    .map(str::parse::<Button>)
    .collect::<Result<Vec<_>, _>>()?;

let mut displays = HashSet::from([0]);
let mut queue = VecDeque::from([(0, 0)]);
```

- `displays` answers: **have we already discovered this integer?**
- `queue` answers: **which discovered values still need consideration?** Each item is `(display, presses)`.

The traversal in the Rust source is:

```rust
while let Some((display, presses)) = queue.pop_front() {
    if matches!(max_presses, Some(limit) if presses >= limit) {
        continue;
    }

    for &button in &buttons {
        let updated = match button.apply(display) {
            Ok(updated) => updated,
            Err(ApplyError::Overflow(_)) if max_display.is_some() => continue,
            Err(ApplyError::Overflow(message) | ApplyError::Invalid(message)) => {
                return Err(message.into());
            }
        };

        if matches!(max_display, Some(limit) if updated < -limit || updated > limit) {
            continue;
        }
        if displays.insert(updated) {
            queue.push_back((updated, presses + 1));
        }
    }
}
```

The order matters: **apply → classify errors → check magnitude → deduplicate → enqueue**. An out-of-bounds intermediate must never enter the queue.

### Part 1: shortest-first traversal makes value-only visited safe

FIFO order processes depths `0`, then `1`, then `2`, then `3`. The first discovery of a value therefore uses the fewest presses possible. If `12` was first reached in one press, reaching it again in two presses cannot offer more remaining budget.

That is why the visited set stores only `display`, even though the queue stores `(display, presses)`. A value first discovered at depth three remains in the answer but is not expanded further. The boundary means **stop expanding**, not “remove this value.”

The part-1 configuration is exactly:

```rust
reachable_displays(&input, Some(3), None)
```

### Part 2: infinitely many sequences, finitely many states

The configuration is exactly:

```rust
reachable_displays(&input, None, Some(9999))
```

There may be infinitely many sequences—pressing `[*1]` forever is one example—but the permitted numeric state space is finite:

- With nonnegative states only, `0..=9999` contains **10,000** possibilities.
- If negatives are admitted, `-9999..=9999` contains **19,999** possibilities. Count zero once.

The cap covers **magnitude**, not string length. The minus sign does not count as a digit. Leading zeros normalize during integer parsing and do not create separate states: `0`, `00`, and `0000` are not distinct numeric vertices. The code compares `updated < -limit || updated > limit`, avoiding an absolute-value calculation on a possible `i64::MIN`.

Every discovered value is enqueued once. Cycles point to already-seen values, so eventually the queue empties. At that point the reachable set is closed under all admissible transitions.

### Why final-value filtering would be wrong

Try `[10000] [/2]` in part 2. It is tempting to allow `0 → 10000 → 5000` and keep the final four-digit value. That path is illegal: its first step exceeds the display cap. The correct reachable set is **only `{0}`**.

A rejected press can be modeled as a self-loop: the device remains at the old value. For these **at-most-depth or unlimited reachability** questions, ignoring that loop is safe. It cannot discover another value or improve a shortest path. This would not automatically preserve the number of sequences or a requirement to use exactly a given number of presses.

## 5. Why the search is correct

These are useful invariants to check against both the Rust source and an instrumented trace:

1. **Soundness:** every member of `displays` has a legal path from `0`. The seed has the empty path; new members arise only from legal transitions whose result passes the magnitude check. Every intermediate state on that path therefore passes too.
2. **Single enqueue:** `HashSet::insert` returns `true` only on first discovery. Only that branch queues the value, so cycles and converging paths do not repeatedly schedule work.
3. **Shortest first visit:** FIFO processing of unit-cost presses makes queue depths nondecreasing. Each stored depth is the shortest distance to that value.
4. **Budget safety:** part 1 expands only states with depth below three. Replacing a later arrival by an earlier arrival cannot reduce the remaining budget, so value-only deduplication loses no legal suffix.
5. **Completeness:** follow any legal path one edge at a time. Its predecessor is eventually expanded if its depth permits another press. The successor is then either discovered or already known at an equally short or shorter depth. Induction covers every reachable value.
6. **Termination:** the bounded-depth search has a finite button set and finite depth. The unlimited-depth search has a finite admitted display universe and queues each value once.

These arguments describe a **successful complete run**. Invalid operations return an error instead of establishing a final reachable set.

### Why not swap the queue for a DFS stack?

For unlimited reachability with a finite state space, a visited-set DFS can work. With a depth limit, a plain value-only visited set can be wrong: DFS might first mark a value along a long path, leaving no budget, and later suppress a shorter route.

For example, with `[1] [2] [12]` and a two-press limit, DFS could visit `12` via `0 → 1 → 12` first. If it then ignores the direct `0 → 12`, it can miss `0 → 12 → 1212`. BFS avoids this issue. A depth-limited DFS would instead need best-depth tracking and re-expansion when it finds a shorter arrival, or another appropriately enlarged state representation.

### When is the display not enough state?

Deduplicating by value relies on history-independent buttons. If a button has a cooldown, is single-use, depends on the previous button, or changes behavior after a counter reaches a threshold, identical displays can have different futures. Those hidden variables must become part of the search state. “Same display” is an equivalence relation for this solver's future behavior, not a universal rule for puzzles.

## 6. Why these Rust choices fit

| Rust feature              | Role in this solution                                                                                                                                                                      |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `enum Button`             | A sum type: a button is exactly one operation, carrying only its relevant operands. `Replace { from, to }` is clearer than a generic operator string plus loosely related fields.          |
| Exhaustive `match`        | Forces `apply` to handle every enum variant. Adding a new button kind points the compiler at missing behavior.                                                                             |
| `#[derive(Clone, Copy)]`  | Buttons contain only a tag and small integer payloads, so passing a button by value is convenient. This does not copy a heap-owned device or an entire search state.                       |
| `FromStr` and `Result`    | Parsing has one typed entry point and reports malformed input explicitly. `collect::<Result<Vec<_>, _>>()` collects all buttons on success or returns an error; `?` propagates that error. |
| `for &button in &buttons` | `&buttons` borrows the vector instead of consuming it on the first expansion. The `&button` pattern copies each `Copy` element out of its reference, matching `apply(self, ...)`.          |
| `HashSet<i64>`            | Encodes numeric uniqueness. `insert` both attempts insertion and reports whether the value is new, avoiding a separate `contains` lookup.                                                  |
| `VecDeque`                | `push_back` plus `pop_front` provides FIFO traversal. End operations are expected/amortized constant-time; growth can allocate. Removing the first item of a `Vec` would shift the rest.   |
| `Option` limits           | Keeps press and magnitude constraints independent without magic sentinel numbers or duplicated traversal implementations.                                                                  |
| `Result<_, ApplyError>`   | Keeps a failed transition distinct from an ordinary integer result, and separates overflow rejection from invalid-operation errors.                                                        |
| Pure `Button::apply`      | Branches share immutable input, not mutable device state. The search owns the mutation of its set and queue.                                                                               |

### Numeric representation and the final sum

A display is bounded by `i64::MIN = -9223372036854775808` and `i64::MAX = 9223372036854775807`. Before summation, each value is widened:

```rust
let ans: i128 = reachable_displays(&input, Some(3), None)
    .unwrap()
    .into_iter()
    .map(i128::from)
    .sum();
```

Part 2 uses the same aggregation with `(None, Some(9999))`. Casting only _after_ an `i64` sum would be too late to prevent aggregate overflow.

`i128` is sufficient even for a distinct subset of the entire `i64` universe: each sign group has at most `2^63` values, each of magnitude at most `2^63`, so each sign group's total magnitude is at most `2^126`, inside `i128`. Every subset sum—and every partial sum in arbitrary `HashSet` iteration order—lies between the all-negative and all-positive totals.

`HashSet` order is unspecified. Changing input button order can change discovery order and which equally short path is displayed, but not the complete reachable set or sum for a successful run.

## 7. Costs and alternatives

Let:

- `B` be the number of input buttons, including duplicates;
- `D` be a finite depth limit;
- `S_r` be the cumulative set after round `r`;
- `V` be the number of discovered values, `V_expanded` those actually expanded, and `Q` the maximum pending queue size;
- `C_button` represent transition work, including formatting, replacement, allocation, and parsing where needed.

| Approach                                    | Work                                                                                                                     | Storage and engineering tradeoff                                                                                                                                                                                                   |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Enumerate all sequences / sequence prefixes | `O(sum(B^d, d=0..D))` tree nodes; transition work proportional to `C_button * sum(B^d, d=1..D)` when prefixes are shared | Easy to reason about at tiny depth. A DFS generator needs `O(D)` path space plus `O(V)` to deduplicate answers; keeping every sequence costs much more. Repeatedly replaying each sequence from scratch adds depth-dependent work. |
| Cumulative `HashSet` rounds                 | Roughly `O(B * C_button * sum(size(S_r), r=0..D-1))`, plus repeated set scanning/cloning                                 | Simple for three rounds, but old values are expanded again and two set snapshots coexist. Scanning/cloning costs also depend on allocated capacity.                                                                                |
| `HashSet` + FIFO BFS                        | **Expected `O(V_expanded * B * C_button)`** with expected constant-time hash operations                                  | **`O(V + Q)` auxiliary storage in Rust**, besides parsed input and temporary transition strings. Each value is expanded at most once; no full paths or trace are stored by the Rust solver.                                        |

These are models, not claims about exact `HashSet` bytes. Hash-table capacity, allocator behavior, integer alignment, and runtime/library versions affect actual memory use.

Although `i64` gives numeric operations a fixed representational bound, button costs are not identical. Multiply and divide avoid the strings used by append, octal, and replace. Replacement can expand a short display into a much longer temporary string before the final parse rejects it. Those lengths are still bounded by the `i64` operands and source representation, but allocations and character processing remain real engineering costs.

### A small cost comparison, without pretending it is a benchmark

For `[1] [1]` in part 1, the following counts are **derived by hand**, not captured timings:

| Strategy                | Button applications    | Explanation                                                          |
| ----------------------- | ---------------------- | -------------------------------------------------------------------- |
| Full sequence tree      | `2 + 4 + 8 = 14`       | Distinct button choices produce duplicate values.                    |
| Three cumulative rounds | `2 × (1 + 2 + 3) = 12` | Expand cumulative sets of sizes one, two, and three.                 |
| BFS                     | `2 × 3 = 6`            | Expand `0`, `1`, and `11` once each; retain but do not expand `111`. |

All three produce `{0, 1, 11, 111}`. The planned cost panel should measure attempts, expanded states, discoveries, already-seen results, rejected presses, and queue size in the **Python model**. Those operation counters explain algorithmic work; they are **not Rust runtime benchmarks**. Trace construction, UI reruns, graph rendering, and Python overhead also affect demo latency. No wall-clock timings or Rust-versus-Python speedup are asserted here.

### Why not optimize further?

| Alternative                    | When it helps                                                                                                                                         | Why it is not automatically better here                                                                                                                                                                                      |
| ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Bitmap / indexed visited array | Part 2 has a compact known universe: 10,000 nonnegative values or 19,999 signed values, with an offset for negatives. Direct indexing avoids hashing. | Requires range/index bookkeeping and a separate plan for part 1's sparse `i64` values. A bitmap records membership, not automatically depth, parents, or frontier order. `HashSet` keeps one implementation easy to inspect. |
| Parallel button expansion      | Large, expensive independent transitions might justify it.                                                                                            | This frontier is small and membership discovery is shared. Scheduling, synchronization, merging, and preserving shortest-layer semantics can cost more than the saved work. Measure first.                                   |
| Mutable device objects         | Good for a rich interactive device with additional persistent state.                                                                                  | Unnecessary resets/copies complicate independent branches when one integer already captures the state.                                                                                                                       |
| Keep every path                | Useful if the goal is to count or list sequences.                                                                                                     | Unnecessary for distinct-value sums; store one parent per discovered value only if shortest-path explanation is needed.                                                                                                      |

For this puzzle, the engineering win is removing repeated work while keeping a single small traversal—not maximizing implementation cleverness.

## 8. Guided experiments

Use these as mental traces, Rust test ideas, or presets in the planned companion. Button tokens must be separated by whitespace.

| Input                                     | Select              | Expected observation                                                                                 | Lesson                                                         |
| ----------------------------------------- | ------------------- | ---------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| `[1]`                                     | Part 1, then part 2 | Part 1: `{0, 1, 11, 111}`, sum `123`. Part 2 adds `1111`, sum `1234`.                                | A depth cap and a display cap answer different questions.      |
| `[1] [1]`                                 | Part 1              | Same four values as one append button; more attempted transitions.                                   | Duplicate sequences are not duplicate states.                  |
| `[10000] [/2]`                            | Part 2              | Only `{0}`. By contrast, part 1 can reach `5000`.                                                    | Oversized intermediates cannot be repaired later.              |
| `[1] [bksp] [*0]`                         | Part 2              | `{0, 1, 11, 111, 1111}`; backspace and reset create cycles without endless work.                     | Visited-state pruning makes cycles harmless.                   |
| `[0] [1] [2] [3] [4] [5] [6] [7] [8] [9]` | Part 2              | Exactly `0..=9999`: 10,000 values, sum `49,995,000`.                                                 | Unlimited sequences can have a small finite closure.           |
| `[9999] [*-1]`                            | Part 2              | `{0, 9999, -9999}`.                                                                                  | The cap includes negative magnitudes; the sign is not a digit. |
| `[9] [*9223372036854775807]`              | Part 2, then part 1 | Bounded mode rejects overflowing products and reaches `{0, 9, 99, 999, 9999}`; uncapped mode errors. | Overflow policy is constraint-dependent.                       |
| `[1->]`, `[/0]`, or `[-1]`                | Either part         | An error, not a successful empty result. Parsing versus application fails at different stages.       | Invalid input must not masquerade as an oversized press.       |

For the ten-append-button experiment, any nonnegative value up to `9999` has a decimal representation of at most four digits. Appending those digits reaches it without exceeding the cap at an earlier prefix. Conversely, the cap excludes anything larger, and these buttons cannot make negatives. This proves the expected closure, rather than guessing it from a large preview table.

## 9. Reading the planned companion

The intended interface combines the following views. This is a tour of the **planned teaching workflow**, not a browser-validation report.

1. **Sidebar input and part selection.** Start with the official example or `[1]`, then try cycles, invalid operations, and oversized intermediates. A current-input preset should be available only if the input exists locally; no download or credential should be needed just to use the examples.
2. **Step trace.** Inspect the popped `(display, presses)`, queue snapshot, button, candidate result, and status: **new**, **seen**, or **rejected**. Invalid operations are errors, not another ordinary rejection category. In a complete run, an already-seen result is still an attempted press, but creates no queue entry.
3. **First-visit graph and shortest path.** First-discovery parent edges show how each value was first reached. Since the model follows BFS, following those parents gives a shortest button sequence. This graph is not the full transition graph: omitted seen edges can hide cycles or alternative equally short routes. Parent and graph storage are demo additions, not fields in the Rust solver.
4. **Cost comparison.** Compare operation counters for sequence enumeration, cumulative expansion, and BFS under matching rules. A partial or separately capped comparison must be labeled rather than presented as complete comparable work.
5. **Rust source and write-up.** Use the actual source alongside this narrative. The interface may show the narrative after the title/run section or put the whole README in an expander; neither changes the algorithm.

### Safety limits and completeness

The main demo's intended safeguards are:

| Limit                                     | Purpose                                         | Effect on the answer                                                      |
| ----------------------------------------- | ----------------------------------------------- | ------------------------------------------------------------------------- |
| **20,000 discovered states**              | Bound model storage and interactive work        | Hitting the limit before completion makes the search **incomplete**.      |
| **250,000 attempted button applications** | Bound computation, especially with many buttons | Hitting the limit before completion makes the search **incomplete**.      |
| **600 stored trace events**               | Bound explanatory event storage and rendering   | May truncate the visible trace while computation continues to completion. |
| Graph, queue, or table preview limits     | Keep the page readable                          | Limit presentation, not the underlying complete search.                   |

The state and attempt ceilings are **demo safeguards**, not puzzle rules and not extra constraints in `reachable_displays`. Even though part 2 has at most 19,999 admitted states, many buttons can still exhaust the attempt budget. Part 1 can also exceed a demo state budget with sufficiently large input.

If a safety ceiling stops traversal with work remaining, show the observed states and diagnostics as **partial exploration**, not a final answer or final sum. If only the trace or preview is truncated and traversal finishes, the reachable set and sum can still be complete. “Trace truncated” and “search incomplete” are different conditions.

Python instrumentation has extra memory costs: events, graph parents, path reconstruction, and previews are outside the Rust solver's `O(V + Q)` set-and-queue accounting. Trace truncation is necessary for teaching usability, not evidence that BFS itself stores every attempted path.

## 10. Tests, recorded results, and trust boundaries

From the repository root:

```sh
# Rust source-of-truth tests
cargo test -p aoc --bin day05

# Companion's separate standard-library model tests, once present
docs/day05/.venv/bin/python -m unittest discover -s docs/day05 -p "test_*.py"
```

The current Rust file has **31 passing tests**, covering the official example and its individual sequences, all button variants, depth boundaries, duplicates, empty input, negative arithmetic, magnitude checks, overflow/error distinctions, cycles, shortest-path handling, and the full four-digit nonnegative universe. The Rust tests were run while preparing this guide; that does not certify the companion UI or Python implementation.

The planned validation layers are:

- **Python model tests using `unittest`:** test transitions and search independently of Streamlit, including normalization, two's-complement octal behavior, floor versus truncating division, bounded overflow rejection, and incomplete-run labeling.
- **Cross-language Rust harness:** compare the replica's outcomes with the Rust solver on shared cases. This is planned validation, not a claim that such a harness already exists or has passed. Python integers are arbitrary precision, so the replica must explicitly enforce Rust's `i64` boundaries; matching only the happy-path sample would not establish equivalence.
- **UI checks:** verify that a truncated trace does not silently stop a complete search, that incomplete results never appear as final sums, and that selected shortest paths correspond to actual button transitions.

Previously verified outputs for **this checkout's current local input** are:

| Part   | Recorded sum |
| ------ | -----------: |
| Part 1 |      `25445` |
| Part 2 |   `38265882` |

These are input-specific regression references, **not universal Advent of Code answers**, and are separate from the official example's part-1 sum `4268`. They are recorded results, not timings or a claim that the local-input executable was rerun for this documentation change.

The central lesson is reusable: **model the smallest state that determines the future, merge equivalent states, and process each state only when it can contribute new work**. Here, a pure button transition plus shortest-first traversal turns a rapidly branching sequence problem into a small, testable reachability computation.
