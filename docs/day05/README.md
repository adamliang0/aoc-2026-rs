# Day 05 · The microwave state lab

> From button sequences to reachable displays

A microwave starts at `0`. A handful of buttons — append, multiply, divide, replace — transforms the integer on its display, one press at a time. The puzzle sneaks up on you: it does not ask for one clever sequence that lands on a target. It asks for **every distinct reachable value**, and then asks you to sum each of those values once.

This guide grows the solution the way you would discover it yourself: from a mutable simulation to a pure transition function, and from three rounds of set expansion to a single breadth-first search (BFS) that answers both parts with one engine. The source of truth is [`crates/aoc/src/bin/day05.rs`](../../crates/aoc/src/bin/day05.rs). The Python companion is an instrumented teaching replica — **not Rust compiled for the browser** — so every step of the search can be read like a page of working notes.

## Run the local companion

The companion is implemented in [`app.py`](app.py), backed by the traced [`model.py`](model.py). It runs in this repository's **uv workspace**, whose members include the `docs/dayNN` projects. The member [`pyproject.toml`](pyproject.toml) declares package `aoc-day05`, requires **Python 3.14+**, and depends on `streamlit` and `graphviz>=0.21`. The validated workspace environment uses **Python 3.14**; dependency versions are resolved in the workspace's shared `uv.lock`.

Run this **from the repository root**:

```sh
uv run --package aoc-day05 streamlit run docs/day05/app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

`uv run --package aoc-day05` selects the companion and synchronizes the shared workspace environment as needed. No separate environment setup or activation is necessary. Open the local URL Streamlit prints — normally `http://127.0.0.1:8501` — and stop the server with `Ctrl+C`.

This is a **local Python server**, not a static HTML file you can double-click or host without Python. No hosted service and no API key is required — normal exploration keeps your puzzle input local. The launch command binds to loopback and disables Streamlit usage analytics; installing Python and dependencies may require network access.

If your editor reports that it cannot import `streamlit` while the `uv run` command works, select the repository's `.venv` interpreter. The package runs on Python 3.14+; an editor still pointing at an unrelated Python 3.10 environment cannot see its installed dependencies.

## Read-through map

1. [Define the state and the two questions](#1-define-the-state-and-the-two-questions).
2. [Read the actual button semantics](#2-button-semantics-follow-the-rust-not-the-label).
3. [Build the original three-round solution](#3-evolution-mutable-microwave-to-cumulative-sets).
4. [Unify both parts with BFS](#4-one-bfs-for-both-parts).
5. [Check correctness and Rust design choices](#5-why-the-search-is-correct).
6. [Compare engineering costs](#7-costs-and-alternatives).
7. [Try experiments and explore the interface](#8-guided-experiments).

## 1. Define the state and the two questions

For this implementation, a state is just an `i64` display value — nothing more. The initial state is `0`, reachable with **zero presses**, a detail that will matter more than it looks. A button can be pressed as often as you like; there is no inventory of single-use buttons, only an unlimited supply of each.

The two parts differ in exactly one dimension each, and the solver expresses both differences as arguments:

| Part   | Press budget                      | Display restriction                                                      | Exact Rust call                                |
| ------ | --------------------------------- | ------------------------------------------------------------------------ | ---------------------------------------------- |
| Part 1 | **At most three**, including zero | No puzzle-specific magnitude cap                                         | `reachable_displays(&input, Some(3), None)`    |
| Part 2 | Unlimited                         | Every intermediate display must be between `-9999` and `9999`, inclusive | `reachable_displays(&input, None, Some(9999))` |

Pause on the asymmetry. `None` for the part-1 display limit does **not** mean arbitrary-precision arithmetic — values must still fit in an `i64`. And part 2 removes the press budget, not the numeric representation or the restriction on intermediate states. The cap constrains the _journey_, not just the destination; keep that thought, because section 4 will show what it buys.

### Count values, not sequences

With only `[1]`, the part-1 states form a small ladder:

```text
presses:  0     1     2      3
value:    0  →  1  →  11  →  111
```

The answer is `0 + 1 + 11 + 111 = 123`. It is not just `111`, because the question says **at most** three presses — every value you could stop at counts, including the ones reached early.

Now duplicate the button: `[1] [1]`. Each press has two choices, but both choices have the same effect. More sequences do not create more values. Likewise, `[bksp]`, `[*0]`, and many other sequences can walk back to `0`; the value still contributes only once. Sequences multiply; values do not. The whole puzzle lives in that distinction.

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

The input is split with `split_whitespace()`, and each token must be one complete bracketed button: write `[1] [2]`, not `[1][2]`, and never put a space inside a token.

The labels look like a calculator; the parser is the one telling the truth. After removing one opening `[` and closing `]`, `FromStr` checks in this order:

1. Exact `oct`.
2. Exact `bksp`.
3. A `/` prefix.
4. A `*` prefix.
5. A `->` separator, using `split_once`.
6. Otherwise, an append operand.

Numeric operands are parsed as **decimal `i64` integers**. This is not a general expression parser. `[001]` stores `Append(1)`, not a literal three-character suffix. Replacement operands normalize the same way: `[01->02]` means replace the decimal text `1` with `2`.

| Button   | Actual transformation                                                                             | Example                                                          |
| -------- | ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| `[n]`    | Format the display and operand as decimal text, concatenate, then parse as decimal `i64`          | `[34]`: `12 → 1234`; `[12]`: `0 → 12` because `"012"` normalizes |
| `[a->b]` | Replace **all non-overlapping occurrences** of decimal text `a` with decimal text `b`, then parse | `[12->3]`: `1212 → 33`                                           |
| `[*n]`   | `display.checked_mul(n)`                                                                          | `[*9]`: `7 → 63`                                                 |
| `[/n]`   | Require `n > 0`, then use `display.div_euclid(n)`                                                 | `[/3]`: `8 → 2`, but `-8 → -3`                                   |
| `[bksp]` | Integer `display / 10`, truncating toward zero                                                    | `123 → 12`; `-123 → -12`; `-1 → 0`                               |
| `[oct]`  | Format in octal, then parse those digits as a **decimal** integer                                 | `64 → "100" → 100`; `9 → "11" → 11`                              |

Two of these rows deserve a second read, because both are deliberately strange.

The octal button does not convert a decimal string back from base eight. It changes the displayed digits to their octal form and then treats those digits as **decimal**: `64` becomes the text `"100"`, and the number `100`. Worse — enjoy this — on a **negative `i64`**, Rust's octal formatting uses the **64-bit two's-complement representation**, not a minus sign followed by the octal magnitude. That enormous string of digits overflows when parsed as a decimal `i64`, and the Python replica must reproduce the behavior rather than simply call Python's signed `oct()`.

Division and backspace also disagree on negatives. With a positive divisor, `div_euclid` is floor division; ordinary Rust integer `/` truncates toward zero. A Python replica can use floor division for the former, but must implement truncation toward zero for backspace — `-123 // 10` yields `-13`, the wrong answer.

### Errors are not all rejected presses

`Button::apply(self, display: i64) -> Result<i64, ApplyError>` distinguishes a result that is merely too large from an operation that does not make sense. The search then interprets those two kinds of failure according to its constraints:

| Situation                                                   | With a display cap, including part 2         | Without a display cap, including part 1 |
| ----------------------------------------------------------- | -------------------------------------------- | --------------------------------------- |
| Valid `i64` result within the allowed magnitude             | Consider it for discovery                    | Consider it for discovery               |
| Valid `i64` result outside the allowed magnitude            | Reject this press; do not enqueue its result | No magnitude restriction to apply       |
| Numeric result overflows `i64`                              | Reject this press and continue               | Return an error                         |
| Malformed token, invalid operand, or invalid transformation | Return an error, not a rejected press        | Return an error                         |

The boundaries to memorize:

- `[/0]` is rejected **during parsing**. `[/-2]` parses as a button but is invalid **when applied**, because divisors must be positive.
- `[-1]` parses as an append operand, but from the initial `0` it constructs `"0-1"`, which is not an integer. That is an invalid transformation, not an overflow to ignore.
- An operand outside `i64` is a parse error even in bounded mode. Bounded overflow rejection concerns a **computed result**, not malformed or unrepresentable input operands.
- String-based results are parsed as `i64`. `IntErrorKind::PosOverflow` and `NegOverflow` become `ApplyError::Overflow`; other parse failures become `ApplyError::Invalid`.
- Multiplication uses `checked_mul`, so overflow becomes an explicit error instead of wrapping or depending on build-mode overflow checks.
- All buttons are parsed before traversal. Application-time errors arise only when an eligible state is actually expanded. A zero-press search still parses its tokens but never applies them.

An error means the function returns `Err` — **not a partially valid answer**. `main` calls `unwrap()`, so an unexpected error stops the executable rather than printing a misleading partial sum.

## 3. Evolution: mutable `Microwave` to cumulative sets

### First, separate one press from the whole search

A mutable `Microwave` is the natural first model: it owns a display, and pressing a button updates that display. It mirrors the physical device, and it is the easiest thing to reason about when you are following one sequence.

Branching is where it creaks. To try several buttons from the same value, a mutable design must reset, copy, or reconstruct the device before each branch — and forgetting the reset makes the next branch quietly start from the previous branch's result.

The current design makes the relationship explicit instead:

```rust
fn apply(self, display: i64) -> Result<i64, ApplyError>
```

The button receives the old value and returns a new one. It mutates no shared display state, so independent branches are independent _by construction_, and one-button tests become trivial to write.

To be fair to the alternative: this is not a claim that mutation is bad, or that a stateful device cannot work. It is a claim that a single integer is the whole state for this question — the future depends only on the current value and the chosen button. The payoff is clearer data flow, **not borrow-checker contortions**.

### The original part-1 idea: expand a cumulative set three times

Let `S_r` contain every value reachable in at most `r` presses. The recursion writes itself:

```text
S_0 = {0}
S_(r+1) = S_r ∪ {apply(button, value) : value ∈ S_r, button ∈ buttons}
```

A schematic Rust version of this earlier strategy:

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

Three details carry the correctness:

1. **Seed with `0`.** The empty sequence is a legitimate way to reach a value, and the sum must include it.
2. **Keep the previous values.** Cloning into `next` makes the set cumulative: after round three it contains lengths zero through three, not only length three.
3. **Read an old snapshot; write a new one.** Newly discovered values must not be expanded during the same round — otherwise one "round" could sneak in arbitrarily many presses. The separate sets enforce that semantic boundary, and incidentally avoid mutating a set while iterating it.

The `HashSet` merges duplicate **values**, whether they came from repeated buttons, different sequences, or a cycle. Much of the sequence-tree duplication evaporates here.

The waste that remains is different: every round reprocesses all previously known values, and every round clones the accumulated set. At a fixed depth of three, that is an excellent simplicity trade. At unlimited depth, repeatedly cloning and rescanning until nothing changes is harder to defend — when a queue can record exactly what still needs work.

## 4. One BFS for both parts

Reframe the problem as a graph: each display value is a vertex, each valid press a directed edge. Reachability, with an optional depth limit and an optional magnitude limit.

The current helper exposes those two independent choices directly:

```rust
fn reachable_displays(
    input: &str,
    max_presses: Option<usize>,
    max_display: Option<i64>,
) -> Result<HashSet<i64>, String>
```

`Some(limit)` enables a constraint; `None` disables it. A negative display limit is an error, and the helper also rejects the pair `(None, None)`: unlimited presses require an explicit finite display universe, rather than trusting the enormous `i64` range to keep an unrestricted exploration practical.

### Parse once, then maintain two collections

```rust
let buttons = input
    .split_whitespace()
    .map(str::parse::<Button>)
    .collect::<Result<Vec<_>, _>>()?;

let mut displays = HashSet::from([0]);
let mut queue = VecDeque::from([(0, 0)]);
```

Each collection answers exactly one question:

- `displays` — **have we already discovered this integer?**
- `queue` — **which discovered values still need consideration?** Each item is `(display, presses)`.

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

The order is the design: **apply → classify errors → check magnitude → deduplicate → enqueue**. An out-of-bounds intermediate must never reach the queue, or the cap would constrain only the destination and not the journey section 1 warned about.

### Part 1: shortest-first traversal makes value-only visited safe

FIFO order processes depth `0`, then `1`, then `2`, then `3`. The first discovery of a value therefore always uses the fewest presses possible — if `12` was first reached in one press, arriving again in two presses cannot offer more remaining budget.

That is why the visited set stores only the `display` while the queue carries `(display, presses)`. A value first discovered at depth three stays in the answer but is never expanded. The depth boundary means **stop expanding**, not "remove this value."

The part-1 configuration is exactly:

```rust
reachable_displays(&input, Some(3), None)
```

### Part 2: infinitely many sequences, finitely many states

The configuration is exactly:

```rust
reachable_displays(&input, None, Some(9999))
```

There may be infinitely many sequences — pressing `[*1]` forever is one example — but the permitted numeric state space is finite:

- With nonnegative states only, `0..=9999` contains **10,000** possibilities.
- If negatives are admitted, `-9999..=9999` contains **19,999** possibilities. Count zero once.

The cap covers **magnitude**, not string length. The minus sign does not count as a digit, and leading zeros normalize away during integer parsing: `0`, `00`, and `0000` are not distinct numeric vertices. The code compares `updated < -limit || updated > limit`, sidestepping an absolute-value calculation on a possible `i64::MIN`.

From there the argument closes: every discovered value is enqueued once, cycles point only to already-seen values, and the queue must eventually empty. When it does, the reachable set is closed under every admissible transition.

### Why final-value filtering would be wrong

Try `[10000] [/2]` in part 2. It is tempting to allow `0 → 10000 → 5000` and keep the final four-digit value — after all, the answer _ends_ legal. But that path is illegal: its first step exceeds the display cap. The correct reachable set is **only `{0}`**.

A rejected press can be modeled as a self-loop: the device stays at the old value. For these **at-most-depth or unlimited reachability** questions, ignoring that loop is safe, because a self-loop can discover no new value and improve no shortest path. Be careful, though — this reasoning would not survive a question that counts sequences, or one requiring you to press a button _exactly_ a given number of times.

## 5. Why the search is correct

Six invariants, checkable against both the Rust source and an instrumented trace:

1. **Soundness:** every member of `displays` has a legal path from `0`. The seed has the empty path; new members arise only from legal transitions whose result passes the magnitude check, so every intermediate on that path passes too.
2. **Single enqueue:** `HashSet::insert` returns `true` only on first discovery. Only that branch queues the value, so cycles and converging paths never schedule duplicate work.
3. **Shortest first visit:** FIFO processing of unit-cost presses keeps queue depths nondecreasing, so each stored depth is the shortest distance to that value.
4. **Budget safety:** part 1 expands only states with depth below three, and replacing a later arrival with an earlier one can only leave _more_ budget remaining. Value-only deduplication loses no legal suffix.
5. **Completeness:** follow any legal path one edge at a time. Its predecessor is eventually expanded if its depth permits another press, and the successor is then either discovered or already known at an equally short or shorter depth. Induction covers every reachable value.
6. **Termination:** the bounded-depth search has a finite button set and finite depth; the unlimited-depth search has a finite admitted display universe and queues each value once.

These arguments describe a **successful complete run**. Invalid operations return an error rather than establishing a final reachable set.

### Why not swap the queue for a DFS stack?

For unlimited reachability with a finite state space, a visited-set DFS works fine. It is the depth limit that breaks it: a plain value-only visited set can mark a value along a long path — leaving no budget — and later suppress a shorter route to the same value.

Concretely, with `[1] [2] [12]` and a two-press limit, DFS might visit `12` via `0 → 1 → 12` first. If it then ignores the direct `0 → 12`, it can miss `0 → 12 → 1212`. BFS never has this problem. A depth-limited DFS could still be made correct — with best-depth tracking and re-expansion whenever it finds a shorter arrival, or some suitably enlarged state representation — but why pay for that complexity when the queue is already right?

### When is the display not enough state?

Deduplicating by value relies on history-independent buttons. Change the machine — give a button a cooldown, make buttons single-use, let behavior depend on the previous press or on some hidden counter crossing a threshold — and two identical displays can have different futures. Those hidden variables must become part of the search state. "Same display" is an equivalence relation for _this solver's_ future behavior, not a universal rule for puzzles.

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

A display is bounded by `i64::MIN = -9223372036854775808` and `i64::MAX = 9223372036854775807`. Part 1 has no magnitude cap, so before summation each value is widened:

```rust
let ans: i128 = reachable_displays(&input, Some(3), None)
    .unwrap()
    .into_iter()
    .map(i128::from)
    .sum();
```

Part 2 uses the same aggregation with `(None, Some(9999))`. Casting only _after_ an `i64` sum would be too late to prevent aggregate overflow.

Is `i128` always enough? Yes, even for a distinct subset of the entire `i64` universe: each sign group holds at most `2^63` values, each of magnitude at most `2^63`, so each sign group's total magnitude is at most `2^126`, comfortably inside `i128`. Every subset sum — and every partial sum in arbitrary `HashSet` iteration order — lies between the all-negative and all-positive totals.

`HashSet` order is unspecified, and that is fine. Changing input button order can change discovery order and which equally short path gets displayed, but never the complete reachable set or the sum for a successful run.

## 7. Costs and alternatives

First, the notation:

- `B` is the number of input buttons, including duplicates;
- `D` is a finite depth limit;
- `S_r` is the cumulative set after round `r`;
- `V` is the number of discovered values, `V_expanded` those actually expanded, and `Q` the maximum pending queue size;
- `C_button` represents transition work — formatting, replacement, allocation, and parsing where needed.

| Approach                                    | Work                                                                                                                     | Storage and engineering tradeoff                                                                                                                                                                                                   |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Enumerate all sequences / sequence prefixes | `O(sum(B^d, d=0..D))` tree nodes; transition work proportional to `C_button * sum(B^d, d=1..D)` when prefixes are shared | Easy to reason about at tiny depth. A DFS generator needs `O(D)` path space plus `O(V)` to deduplicate answers; keeping every sequence costs much more. Repeatedly replaying each sequence from scratch adds depth-dependent work. |
| Cumulative `HashSet` rounds                 | Roughly `O(B * C_button * sum(size(S_r), r=0..D-1))`, plus repeated set scanning/cloning                                 | Simple for three rounds, but old values are expanded again and two set snapshots coexist. Scanning/cloning costs also depend on allocated capacity.                                                                                |
| `HashSet` + FIFO BFS                        | **Expected `O(V_expanded * B * C_button)`** with expected constant-time hash operations                                  | **`O(V + Q)` auxiliary storage in Rust**, besides parsed input and temporary transition strings. Each value is expanded at most once; no full paths or trace are stored by the Rust solver.                                        |

These are models, not claims about exact `HashSet` bytes. Hash-table capacity, allocator behavior, integer alignment, and runtime/library versions all shape actual memory use.

One more honest caveat: although `i64` gives numeric operations a fixed representational bound, button costs are not identical. Multiply and divide avoid the strings that append, octal, and replace require. Replacement can expand a short display into a much longer temporary string before the final parse rejects it. Those lengths remain bounded by the `i64` operands and source representation, but allocations and character processing are real engineering costs.

### A small cost comparison, without pretending it is a benchmark

For `[1] [1]` in part 1, these counts are **derived by hand**, not captured timings:

| Strategy                | Button applications    | Explanation                                                          |
| ----------------------- | ---------------------- | -------------------------------------------------------------------- |
| Full sequence tree      | `2 + 4 + 8 = 14`       | Distinct button choices produce duplicate values.                    |
| Three cumulative rounds | `2 × (1 + 2 + 3) = 12` | Expand cumulative sets of sizes one, two, and three.                 |
| BFS                     | `2 × 3 = 6`            | Expand `0`, `1`, and `11` once each; retain but do not expand `111`. |

All three produce `{0, 1, 11, 111}` — same answer, different amounts of work. The **Engineering costs** tab reports actual BFS work in the **Python model**: attempts, expanded states, already-seen results, rejected presses, and peak queue size, with a histogram of discoveries by minimum depth. The naive sequence-tree total is a formula, while the cumulative-round count is computed from the depth histogram for a complete finite-depth run; neither comparison executes a second traversal.

These operation counters explain algorithmic work; they are **not Rust runtime benchmarks**. Trace construction, UI reruns, graph rendering, and Python overhead also affect demo latency, and no wall-clock timings or Rust-versus-Python speedup are asserted here.

### Why not optimize further?

| Alternative                    | When it helps                                                                                                                                         | Why it is not automatically better here                                                                                                                                                                                      |
| ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Bitmap / indexed visited array | Part 2 has a compact known universe: 10,000 nonnegative values or 19,999 signed values, with an offset for negatives. Direct indexing avoids hashing. | Requires range/index bookkeeping and a separate plan for part 1's sparse `i64` values. A bitmap records membership, not automatically depth, parents, or frontier order. `HashSet` keeps one implementation easy to inspect. |
| Parallel button expansion      | Large, expensive independent transitions might justify it.                                                                                            | This frontier is small and membership discovery is shared. Scheduling, synchronization, merging, and preserving shortest-layer semantics can cost more than the saved work. Measure first.                                   |
| Mutable device objects         | Good for a rich interactive device with additional persistent state.                                                                                  | Unnecessary resets/copies complicate independent branches when one integer already captures the state.                                                                                                                       |
| Keep every path                | Useful if the goal is to count or list sequences.                                                                                                     | Unnecessary for distinct-value sums; store one parent per discovered value only if shortest-path explanation is needed.                                                                                                      |

For this puzzle, the engineering win is removing repeated work while keeping a single small traversal — not maximizing implementation cleverness.

## 8. Guided experiments

Use these as mental traces, Rust test ideas, or inputs in the companion. Choose a preset and edit its tokens as needed; button tokens must be separated by whitespace.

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

The ten-append-button experiment rewards a real proof rather than a guess. Any nonnegative value up to `9999` has a decimal representation of at most four digits, and appending those digits one at a time reaches it without any prefix exceeding the cap. Conversely, the cap excludes everything larger, and these buttons cannot produce negatives. That proves the expected closure — no need to squint at a large preview table and hope.

## 9. Reading the companion

The sidebar sets the input and rules; four tabs explain different aspects of the same search. The totals above the tabs are independent of the selected replay position.

### Sidebar: choose a question, then change one thing

Start with **Worked example**, **One button, two questions**, or **Cycles and resets**. Other presets cover an illegal intermediate, all ten decimal append buttons, and numeric overflow. **Repository input (local)** appears only when `inputs/2026/day05.txt` exists; examples need no download or credentials.

The **Buttons** text area is editable, with a limit of **4096 characters** and **24 buttons**. Invalid input or transformations produce an error with guidance to fix the tokens or choose another preset; they are not silently ignored.

The part selector uses the puzzle's defaults: three presses for part 1, four-digit magnitude for part 2. Check **Adjust the puzzle limits** to explore a part-1 press budget from **0 through 6**, or a part-2 digit limit from **1 through 4**. These experiments change the companion's arguments, not the Rust executable's defaults. Changing input or limits resets the trace position and target selection.

### 01 · Search lab

The replay slider and **Start / Back / Next / End of trace** controls move through queue-pop and attempted-press events. Inspect the source depth, button, candidate result, and **new**, **seen**, or **rejected** outcome. A seen result still counts as an attempted press; it just creates no queue entry. Invalid operations stop the search with an error rather than becoming ordinary rejection events.

Each recorded event stores the exact queue size and visited count **after that event**, plus the **first eight queued values** in FIFO order. The preview is the front of the queue, not its tail, and a short preview does not imply a short queue.

The **First-discovery tree** follows the replay and draws at most its first **45 discovered nodes**. It contains only first-visit parent edges, not every transition: omitted seen edges can hide cycles and alternative equally short routes. The event-log expander shows the recorded prefix of up to **600 events**. Moving to the end of that prefix does not mean a large search has finished there; search totals are computed independently of replay storage.

The values table accepts a text filter and shows the first **200 matching rows**, sorted numerically, with minimum press counts. Filtering does not change the search or totals. The CSV download exports **all discovered values and their minimum depths**, not just the filtered preview. An incomplete search is explicitly labeled in both the download control and its filename.

### 02 · Find a path

Choose any discovered value from the target dropdown. The model stores one predecessor per first visit, so it reconstructs **one shortest button sequence**, not every possible sequence. Target `0` demonstrates the empty sequence with zero presses.

The full button sequence is shown as text. Its path graph previews the first **45 presses** and its table the first **200 presses**; those display limits do not truncate the underlying sequence. Parent and path storage are teaching additions, not fields in the Rust solver.

### 03 · Engineering costs

Read actual BFS counters for expanded states, duplicate arrivals, rejected presses, and peak queue size alongside the overall attempt count. The depth histogram shows how many new values were first discovered at each minimum press count.

The design comparison deliberately distinguishes three kinds of number:

- **Sequence enumeration:** the unpruned tree's edge count is a formula, not an executed brute-force search. Unlimited mode offers a finite-horizon slider for this thought experiment.
- **Cumulative sets:** for a complete finite-depth run, the app computes attempted presses from `B` times the cumulative set sizes, using the actual minimum-depth histogram. Otherwise it shows the general formula. It does not clone and rerun the sets just to display the comparison.
- **Current BFS:** attempts are actual work from this run, explicitly marked partial if a safety budget stopped exploration.

The tradeoffs table connects those counts to pure transitions, hashing versus bitmaps, FIFO bookkeeping, string allocations, error handling, parent/trace overhead, and the decision not to parallelize. These are operation counts and complexity explanations, not runtime benchmarks or byte-accurate memory measurements.

### 04 · Rust & reasoning

The tab reads the **actual Rust source from disk**, separating parsing/button application from the BFS and the two calls. It also offers a download of this full README and a full-writeup expander. The Python model explains the Rust implementation; it does not replace it or compile it for the browser.

### Safety limits and completeness

The interface and model enforce these safeguards:

| Limit                                        | Purpose                                         | Effect on the answer                                                              |
| -------------------------------------------- | ----------------------------------------------- | --------------------------------------------------------------------------------- |
| **24 buttons / 4096 input characters**       | Keep interactive inputs manageable              | Over-limit input is not accepted by the UI; this is not a Rust parser constraint. |
| **20,000 discovered states**                 | Bound model storage and interactive work        | Hitting the limit before completion makes the search **incomplete**.              |
| **250,000 attempted button applications**    | Bound computation, especially with many buttons | Hitting the limit before completion makes the search **incomplete**.              |
| **600 stored trace events**                  | Bound explanatory event storage and rendering   | Can truncate the visible trace while computation continues to completion.         |
| Queue, graph, path, and table preview limits | Keep the page readable                          | Limit presentation, not the underlying complete search or reconstructed sequence. |

The state and attempt ceilings are **demo safeguards** — not puzzle rules, and not extra constraints in `reachable_displays`. Even though part 2 admits at most 19,999 states, many buttons can still exhaust the attempt budget; and part 1 can exceed a demo state budget given sufficiently large input.

If a safety ceiling stops traversal with work remaining, the UI labels it **Incomplete exploration**, shows confirmed discoveries, and displays **Not final** instead of a final sum. If only the trace or preview is truncated and traversal finishes, the reachable set and sum remain complete. "Trace truncated" and "search incomplete" are different conditions, and the UI keeps them distinct.

Python instrumentation has extra memory costs: events, graph parents, path reconstruction, and previews all live outside the Rust solver's `O(V + Q)` set-and-queue accounting. Trace truncation is necessary for teaching usability — it is not evidence that BFS itself stores every attempted path.

## 10. Tests, recorded results, and trust boundaries

From the repository root:

```sh
# Full companion suite: model, live Rust conformance, and AppTest widgets
uv run --package aoc-day05 python -m unittest discover -s docs/day05 -p 'test_*.py'

# Model/conformance only: the test module does not import Streamlit
uv run --package aoc-day05 python -m unittest discover -s docs/day05 -p test_model.py

# Rust source-of-truth tests
cargo test -p aoc --bin day05
```

Validated in the **Python 3.14 workspace environment**:

- **66 Python tests pass:** **53 model tests**, including **8 live Rust conformance tests**, plus **13 Streamlit AppTest widget tests**.
- Type checking passes against the workspace `.venv` with `ty`.
- **31 Rust tests pass**, covering the official example and its individual sequences, all button variants, depth boundaries, duplicates, empty input, negative arithmetic, magnitude checks, overflow/error distinctions, cycles, shortest-path handling, and the full four-digit nonnegative universe.

The validation layers exercise different boundaries:

- **[`test_model.py`](test_model.py):** transitions and search are tested independently of Streamlit using Python's standard library. Cases cover normalized operands, Rust-compatible whitespace and numeric parsing, two's-complement octal behavior, floor versus truncating division, `i64` boundaries, shortest paths, exact event/queue snapshots, and independent trace/computation budgets. Running through `uv` still synchronizes the package's declared dependencies; the model tests themselves do not need to import Streamlit.
- **Live Rust conformance:** eight tests compare the replica with the actual Rust implementation, including full reachable sets, errors, all 10,000 nonnegative four-digit states, and both modes on repository input when available. This layer requires the Rust toolchain. Python integers are arbitrary precision, so the replica explicitly enforces Rust's `i64` boundaries; matching only the happy-path sample would not establish equivalence.
- **[`test_app.py`](test_app.py):** AppTest exercises the default example, the fourth press in unlimited mode, cycles, illegal intermediates, overflow/error recovery, malformed-input recovery, all 10,000 states, trace reset after input changes, the empty path, filtering without changing totals, zero presses, and budget exhaustion with **Not final** rather than a final sum.

A real-browser smoke check also verified the rendered app, replay advancement, switching between parts, the cost chart and counters, and the shortest-path graph. It caught a stale target-selector label when changing parts; explicitly resetting the widget's session-state value fixed the mismatch, and an additional widget regression test covers the reset. A [verified browser screenshot](preview.png) shows the four-press path to `9999` with the worked-example part-2 search selected.

For that worked example, the completed part-2 search discovers **8,040 values**, sums to **35,332,647**, and tries **48,240 button applications** (`8,040 × 6`). The maximum minimum distance is **15 presses**. That is an observed property of this reachable graph, not a hardcoded press limit: longer sequences still exist through cycles, but they do not discover new states. These counters describe algorithmic work, not measured Rust runtime.

Previously verified outputs for **this checkout's current local input**:

| Part   | Recorded sum |
| ------ | -----------: |
| Part 1 |      `25445` |
| Part 2 |   `38265882` |

These are input-specific regression references — **not universal Advent of Code answers** — and they are separate from the official example's part-1 sum of `4268`. They are recorded results, not timings, and not a claim that the local-input executable was rerun for this documentation change.

Which leaves the lesson worth carrying past day 05: **model the smallest state that determines the future, merge equivalent states, and process each state only when it can contribute new work**. A pure button transition plus shortest-first traversal turns a rapidly branching sequence problem into a small, testable reachability computation — and that pattern will outlive this microwave.
