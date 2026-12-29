"""Local, instrumented companion to the Rust Day 05 solver. Run with Streamlit."""

from __future__ import annotations

import csv
import io
import json
import re
from collections import Counter
from pathlib import Path

import streamlit as st
from model import SearchResult, parse_buttons, search, shortest_path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUST_PATH = ROOT / "crates/aoc/src/bin/day05.rs"
INPUT_PATH = ROOT / "inputs/2026/day05.txt"
EXAMPLE = "[9] [*9] [/2] [1->9] [oct] [bksp]"
PRESETS = {
    "Worked example": EXAMPLE,
    "One button, two questions": "[1]",
    "Cycles and resets": "[1] [bksp] [*0] [*1]",
    "An illegal intermediate": "[10000] [/2]",
    "Every decimal digit": "[0] [1] [2] [3] [4] [5] [6] [7] [8] [9]",
    "Overflow is not a malformed button": "[9] [*9223372036854775807]",
}
if INPUT_PATH.is_file():
    PRESETS["Repository input (local)"] = INPUT_PATH.read_text().strip()
PART_ONE = "Part 1 · Three presses"
PART_TWO = "Part 2 · Four digits"
TRACE_LIMIT = 600

STYLE = """
<style>
.stApp { background: #f7f6f1; }
[data-testid="stSidebar"] { background: #eeeee5; }
.block-container { max-width: 1240px; padding-top: 4.5rem; padding-bottom: 4rem; }
h1, h2, h3 { letter-spacing: -0.035em; }
.hero { padding: 2rem 2.2rem; border-radius: 22px; background: #142f32;
        color: #f5f5e9; margin-bottom: 1.4rem; }
.hero .eyebrow { color: #a4d8bd; font: 700 .76rem monospace;
                 letter-spacing: .14em; text-transform: uppercase; }
.hero h1 { color: #f5f5e9; font-size: clamp(2rem, 4vw, 3.2rem);
           padding: .6rem 0; line-height: 1.08; }
.hero p { max-width: 740px; color: #d8e6de; margin-bottom: 0; font-size: 1.05rem; }
[data-testid="stMetric"] { background: #fff; border: 1px solid #dedfd3;
    border-radius: 12px; padding: .9rem 1rem; }
[data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
.flow { padding: 1rem; border: 1px solid #d2dfd5; border-radius: 12px;
        background: #eaf2e9; font: 600 .95rem monospace; line-height: 1.8; }
</style>
"""


@st.cache_data(show_spinner=False, max_entries=8)
def run_search(text: str, presses: int | None, display: int | None) -> SearchResult:
    return search(text, presses, display, trace_limit=TRACE_LIMIT)


def load_preset() -> None:
    st.session_state["buttons_input"] = PRESETS[st.session_state["preset"]]


def move_trace(delta: int, maximum: int) -> None:
    st.session_state["trace_step"] = min(
        maximum, max(0, st.session_state["trace_step"] + delta)
    )


def set_trace(value: int) -> None:
    st.session_state["trace_step"] = value


def discovery_graph(
    result: SearchResult, values: list[int], highlight: int | None
) -> str:
    """Only first-discovery edges: a tree, not every edge in the state graph."""
    nodes = set(values)
    lines = [
        "digraph discoveries {",
        'rankdir=LR; bgcolor="transparent";',
        'graph [pad="0.2", nodesep="0.25", ranksep="0.6"];',
        (
            'node [shape=box, style="rounded,filled", fontname="monospace", '
            'fillcolor="#eff4ed", color="#9eb7a8", fontcolor="#173b38"];'
        ),
        'edge [fontname="monospace", fontsize=10, color="#789288"];',
    ]
    for value in values:
        color = "#ffdc9e" if value == highlight else "#eff4ed"
        lines.append(f"{json.dumps(str(value))} [fillcolor={json.dumps(color)}];")
        if value in result.parents:
            parent, button = result.parents[value]
            if parent in nodes:
                lines.append(
                    f"{json.dumps(str(parent))} -> {json.dumps(str(value))} "
                    f"[label={json.dumps(button)}];"
                )
    return "\n".join([*lines, "}"])


def sidebar() -> tuple[str, int | None, int | None]:
    with st.sidebar:
        st.caption("AOC 2026 / DAY 05")
        st.title("Set up the microwave")
        st.selectbox(
            "Button preset", list(PRESETS), key="preset", on_change=load_preset
        )
        if "buttons_input" not in st.session_state:
            st.session_state["buttons_input"] = PRESETS[st.session_state["preset"]]
        text = st.text_area(
            "Buttons",
            key="buttons_input",
            height=125,
            max_chars=4096,
            help="Separate bracketed tokens with whitespace. Edit any preset directly.",
        )
        mode = st.radio("Which question?", [PART_ONE, PART_TWO], key="mode")
        experiment = st.checkbox("Adjust the puzzle limits", key="experiment")
        if mode == PART_ONE:
            presses = st.slider("Press budget", 0, 6, 3) if experiment else 3
            display = None
            st.caption(f"At most {presses} presses. No display cap; i64 still applies.")
        else:
            digits = st.slider("Display digits", 1, 4, 4) if experiment else 4
            presses, display = None, 10**digits - 1
            st.caption(
                f"Unlimited presses. Every result must have magnitude ≤ {display:,}."
            )
        st.divider()
        st.markdown(
            "**A state is a value, not a history.**\n\nThe same display has the same next moves, no matter how you got there."
        )
        st.caption("Local Python teaching replica • Rust remains the source of truth")
        with st.expander("Safety & fidelity"):
            st.markdown(
                "The UI accepts up to 24 buttons and stops at 20,000 stored states "
                "or 250,000 attempted presses. A stopped search is marked incomplete, "
                "never shown as a final answer. Only the first 600 events are recorded.\n\n"
                "Four digits means magnitude: −9999 to 9999. The sign does not "
                "count. Leading zeros normalize, just as in the Rust implementation."
            )
    return text, presses, display


def render_totals(result: SearchResult) -> None:
    st.caption("SEARCH TOTALS · replay position below does not change these totals")
    if not result.complete:
        st.warning(
            f"Incomplete exploration: {result.stop_reason} safety budget reached. "
            "Discovered values and paths are valid, but the final reachable set and sum are unknown."
        )
    columns = st.columns(4)
    columns[0].metric(
        "Distinct displays" if result.complete else "Displays so far",
        f"{len(result.values):,}",
    )
    columns[1].metric(
        "Distinct-value sum",
        f"{sum(result.values):,}" if result.complete else "Not final",
    )
    columns[2].metric("Button attempts", f"{result.stats['attempts']:,}")
    columns[3].metric(
        "Longest shortest path", f"{max(result.depths.values()):,} presses"
    )
    st.caption(
        "Zero is included. Each value contributes once, even if many sequences reach it. "
        + (
            "The queue was exhausted within the selected limits."
            if result.complete
            else "Counters show only the work completed so far."
        )
    )


def event_description(event) -> tuple[str, str]:
    if event.kind == "expand":
        return (
            "Expand a display",
            f"Pop {event.source} at depth {event.depth}. Try every button from this value.",
        )
    if event.kind == "depth_limit":
        return (
            "Press budget reached",
            f"Pop {event.source} at depth {event.depth}, but do not apply any more buttons.",
        )
    expression = f"{event.source} → {event.button} → {event.target if event.target is not None else 'i64 overflow'}"
    if event.kind == "new":
        return (
            "New display · enqueue once",
            f"{expression}. First visit: shortest depth {event.depth + 1}.",
        )
    if event.kind == "seen":
        return (
            "Already seen · no new work",
            f"{expression}. Keep the existing discovery; do not enqueue it again.",
        )
    reason = {
        "max_display": "the result exceeds the display's allowed magnitude",
        "overflow": "the numeric result cannot fit i64, so it cannot fit this bounded display",
        "max_states": "the UI's stored-state safety budget was reached",
    }.get(event.reason, event.reason)
    return "Rejected · no transition", f"{expression}: {reason}."


def render_lab(result: SearchResult) -> None:
    st.header("Watch the queue, not the sequence tree")
    st.markdown(
        "The queue holds **discovered but not yet processed** values. Pop one value, "
        "try every button, reject anything that cannot fit, and enqueue only genuinely new values. "
        "A rejected press leaves the original value reachable; no extra self-loop is needed."
    )
    st.markdown(
        '<div class="flow">pop display → apply button → check bounds → seen? → enqueue only if new</div>',
        unsafe_allow_html=True,
    )
    event_count = len(result.events)
    if not event_count:
        st.info("No events were recorded; the initial display is 0.")
        return
    if result.trace_truncated:
        st.info(
            f"Replay window: first {event_count:,} events only. Search totals and paths cover "
            "the entire computation, not just this preview. The window ending does not mean the queue is empty."
        )
    st.slider(
        "Replay event",
        0,
        event_count,
        key="trace_step",
        help="An event is a queue pop or one attempted button press; it is not an extra press on one shared microwave.",
    )
    controls = st.columns(4)
    controls[0].button("↤ Start", on_click=set_trace, args=(0,), width="stretch")
    controls[1].button(
        "← Back", on_click=move_trace, args=(-1, event_count), width="stretch"
    )
    controls[2].button(
        "Next →",
        key="next_event",
        on_click=move_trace,
        args=(1, event_count),
        width="stretch",
    )
    controls[3].button(
        "End of trace ↦", on_click=set_trace, args=(event_count,), width="stretch"
    )
    step = st.session_state["trace_step"]
    prefix = result.events[:step]
    if step:
        event = prefix[-1]
        title, explanation = event_description(event)
        left, right = st.columns([1.6, 1])
        with left:
            st.subheader(title)
            st.write(explanation)
            st.caption(
                f"Replay event {step} / {event_count} · source depth {event.depth}"
            )
        queue_preview, queue_size, visited = (
            event.queue_preview,
            event.queue_size,
            event.visited_count,
        )
        highlight = event.target if event.kind == "new" else event.source
    else:
        left, right = st.columns([1.6, 1])
        with left:
            st.subheader("Start with the empty sequence")
            st.write(
                "The display is 0. It is already visited and is the first value in the queue."
            )
        queue_preview, queue_size, visited, highlight = (0,), 1, 1, 0
    with right:
        st.code(
            "front → " + (" → ".join(map(str, queue_preview)) or "∅"), language="text"
        )
        st.caption(
            f"Queue: {queue_size:,} waiting · Visited: {visited:,} values. Preview shows at most the first 8 queued values, after this event."
        )
    discovered = [
        0,
        *(
            event.target
            for event in prefix
            if event.kind == "new" and event.target is not None
        ),
    ]
    st.subheader("First-discovery tree")
    st.graphviz_chart(
        discovery_graph(result, discovered[:45], highlight), width="stretch"
    )
    st.caption(
        f"Showing {min(45, len(discovered))} of {len(discovered):,} values discovered so far in the replay. "
        "Only the first 45 tree nodes are drawn; duplicate and rejected edges are in the event log. "
        "This is not a plot of every button sequence."
    )
    with st.expander("Event log (recorded prefix)"):
        st.dataframe(
            [
                {
                    "Event": index + 1,
                    "Action": event.kind,
                    "From": str(event.source),
                    "Source depth": event.depth,
                    "Button": event.button,
                    "To": "" if event.target is None else str(event.target),
                    "Reason": event.reason,
                    "Queue": event.queue_size,
                    "Visited": event.visited_count,
                }
                for index, event in enumerate(result.events)
            ],
            hide_index=True,
            width="stretch",
        )
    st.divider()
    st.subheader(
        "Explore the complete result"
        if result.complete
        else "Explore confirmed discoveries (incomplete)"
    )
    value_filter = st.text_input(
        "Filter display values", placeholder="For example: 99", key="value_filter"
    )
    values = sorted(value for value in result.values if value_filter in str(value))
    st.dataframe(
        [
            {"Display": str(value), "Minimum presses": result.depths[value]}
            for value in values[:200]
        ],
        hide_index=True,
        width="stretch",
        height=260,
    )
    st.caption(
        f"Showing the first {min(200, len(values)):,} of {len(values):,} matching values. Rendering is capped; discovery is not."
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["display", "minimum_presses"])
    writer.writerows((value, result.depths[value]) for value in sorted(result.values))
    label = (
        "Download all discovered displays (CSV)"
        if result.complete
        else "Download partial discoveries (CSV)"
    )
    filename = (
        "day05-displays.csv" if result.complete else "day05-INCOMPLETE-displays.csv"
    )
    st.download_button(
        label,
        output.getvalue(),
        filename,
        "text/csv",
        help="All discovered values, not just filtered rows. An incomplete search is explicitly identified in the filename.",
        key="download_values",
    )


def render_paths(result: SearchResult) -> None:
    st.header("Show me how that value is reachable")
    st.markdown(
        "The Rust solver only needs the set. This teaching model additionally stores a predecessor "
        "for each first visit, so we can reconstruct **one shortest sequence**. It does not claim to enumerate every sequence."
    )
    values = sorted(result.values)
    target = st.selectbox(
        "Reachable target", values, format_func=str, key="target_value"
    )
    path = shortest_path(result, target)
    st.metric("Minimum button presses", len(path))
    if not path:
        st.success("0 is reachable without pressing anything: the empty sequence.")
    else:
        st.code(" ".join(button for _, button, _ in path), language="text")
        st.dataframe(
            [
                {
                    "Press": index + 1,
                    "Before": str(source),
                    "Button": button,
                    "After": str(updated),
                }
                for index, (source, button, updated) in enumerate(path[:200])
            ],
            hide_index=True,
            width="stretch",
        )
        path_values = [0, *(updated for _, _, updated in path[:45])]
        st.graphviz_chart(discovery_graph(result, path_values, target), width="stretch")
        if len(path) > 45:
            st.caption(
                "Graph: first 45 presses only. Table: first 200. The sequence above is complete."
            )
    st.info(
        "Why FIFO matters for part 1: the first route to any value is a shortest route. "
        "A later arrival has no more remaining presses, so discarding it cannot lose a reachable result. "
        "A depth-first search with a value-only visited set would not have this guarantee."
    )


def render_costs(result: SearchResult, presses: int | None) -> None:
    st.header("What does each design actually cost?")
    st.caption(
        "Operation counts from this run, not wall-clock benchmarks or byte-accurate memory measurements."
    )
    columns = st.columns(4)
    for column, (label, key) in zip(
        columns,
        [
            ("States expanded", "expanded"),
            ("Duplicate arrivals", "seen"),
            ("Rejected presses", "rejected"),
            ("Peak queue", "peak_queue"),
        ],
    ):
        column.metric(label, f"{result.stats[key]:,}")
    counts = Counter(result.depths.values())
    st.subheader("New values by minimum press count")
    st.bar_chart(
        {
            "Presses": sorted(counts),
            "New displays": [counts[depth] for depth in sorted(counts)],
        },
        x="Presses",
        y="New displays",
        height=230,
        color="#37866a",
    )
    if presses is None:
        st.write(
            "An unlimited sequence tree never finishes in the presence of cycles. BFS finishes when there are no unexplored values left."
        )
        horizon = st.slider(
            "Finite horizon for the sequence-tree thought experiment",
            1,
            12,
            6,
            key="cost_horizon",
        )
    else:
        horizon = presses
    branching = len(result.buttons)
    sequence_attempts = sum(branching**depth for depth in range(1, horizon + 1))
    st.markdown(
        f"With **{branching} buttons** and a hypothetical depth of **{horizon}**, the unpruned sequence tree has **{sequence_attempts:,} button edges**. This is a formula, not work the app executes."
    )
    cumulative = None
    if presses is not None and result.complete:
        cumulative = branching * sum(
            sum(count for depth, count in counts.items() if depth <= round_)
            for round_ in range(presses)
        )
    st.dataframe(
        [
            {
                "Design": "Enumerate sequences",
                "Work": f"{sequence_attempts:,} at depth ≤ {horizon}",
                "Memory / complexity": "DFS can use O(depth) stack, but repeats values",
                "Engineering tradeoff": "Smallest brute force; cannot exhaust unlimited cyclic sequences",
            },
            {
                "Design": "Cumulative HashSet rounds",
                "Work": f"{cumulative:,} attempts"
                if cumulative is not None
                else "B × sum of cumulative set sizes over rounds",
                "Memory / complexity": "Copies the cumulative set; re-expands older values",
                "Engineering tradeoff": "Clear for 3 rounds; closure detection needed for part 2",
            },
            {
                "Design": "Visited set + FIFO queue (current)",
                "Work": f"{result.stats['attempts']:,} attempts"
                + (" (partial)" if not result.complete else ""),
                "Memory / complexity": "Expected O(Vexpanded × B × Cbutton); O(V + Q) storage",
                "Engineering tradeoff": "A little more bookkeeping; shortest visits and natural termination",
            },
        ],
        hide_index=True,
        width="stretch",
    )
    st.caption(
        "The cumulative-round count uses this graph's actual minimum depths and the same transition rules. For invalid/oversized transitions it assumes a rejected edge is simply skipped. The sequence count ignores pruning and duplicate values."
    )
    st.markdown("""
### Pay for what the problem needs

| Decision | Benefit | Cost / when to reconsider |
| --- | --- | --- |
| A pure `Button::apply` | Each branch starts from an explicit value; easy unit tests | Does not model an entire physical appliance, which this puzzle does not need |
| `HashSet<i64>` | One general implementation for sparse part 1 and bounded part 2 | Hashing and bucket overhead; a bitmap could be compact for fixed `0..9999` |
| `VecDeque<(i64, usize)>` | FIFO shortest-first visits with cheap queue ends | Stores depth for part 1 even though unlimited part 2 does not need a cutoff |
| Decimal strings for append / replace / octal | Directly expresses the displayed-digit rules | Allocations and parsing; `Cbutton` is not literally constant for arbitrary text |
| Typed overflow vs invalid errors | A full display refuses a press without hiding malformed operations | More error plumbing than treating every failure identically |
| Predecessors and trace **in this app only** | Explain exactly why a value was found or rejected | Extra O(V) parent storage plus a bounded trace; not part of the Rust solver's required storage |
| No parallelism | Predictable traversal, simple ownership, no shared visited-set synchronization | Benchmark a real bottleneck before adding scheduling and coordination |

`V` is the number of discovered states, `Q` the peak queue size, and `B` the number of buttons.
For nonnegative four-digit values, `V ≤ 10,000`; with the current signed magnitude rule, `V ≤ 19,999`.
The finite state bound—not Rust's speed—is what makes part 2 terminate.
""")


def browser_guide(guide: str) -> str:
    """Repository file links work in Markdown viewers, not as Streamlit routes."""
    return re.sub(r"\[([^\]]+)\]\((?!#|https?://)[^)]+\)", r"\1", guide)


def render_rust() -> None:
    st.header("Why this shape works well in Rust")
    st.markdown("""
1. **Model the alternatives with an enum.** A button is exactly one operation, with its own operands. An exhaustive `match` keeps application logic together.
2. **Parse once with `FromStr`.** `collect::<Result<Vec<_>, _>>()?` stops on malformed input before the search; parsing is not repeated for every state.
3. **Pass small values, borrow collections.** `Button` is `Copy`; `for &button in &buttons` borrows the vector and copies each small enum. `apply(self, display)` returns a value instead of resetting a shared microwave.
4. **Use the collections' contracts.** `HashSet::insert` tells us whether discovery is new. `VecDeque` supplies FIFO order, which is a correctness property for the part-1 press budget.
5. **Make numeric rules explicit.** `checked_mul` prevents wrapping, `div_euclid` floors for a positive divisor, `/ 10` truncates for backspace, and `i128` holds the aggregate of distinct `i64` values.

Rust is a good fit because these types make state, ownership, and failures explicit with only the standard library. BFS would also work in other languages: Rust does not magically remove exponential sequence growth. Python and Streamlit are used here for presentation, not as a replacement for the solver.
""")
    source = RUST_PATH.read_text()
    with st.expander("Actual Rust source · parsing and button application"):
        st.code(source.split("fn reachable_displays(", 1)[0], language="rust")
    with st.expander("Actual Rust source · BFS and the two calls", expanded=True):
        st.code(
            "fn reachable_displays("
            + source.split("fn reachable_displays(", 1)[1].split("#[cfg(test)]", 1)[0],
            language="rust",
        )
    guide = (HERE / "README.md").read_text()
    st.download_button(
        "Download the full writeup", guide, "day05-writeup.md", "text/markdown"
    )
    with st.expander("Full writeup · from the first idea to the engineering tradeoffs"):
        st.markdown(browser_guide(guide))
    st.caption(
        "The Python model is checked against the Rust implementation using full sorted reachable sets, including both modes on the repository input when available. See test_model.py and test_app.py."
    )


def main() -> None:
    st.set_page_config(
        page_title="Day 05 · Microwave state lab", page_icon="♨️", layout="wide"
    )
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown(
        """<section class="hero"><div class="eyebrow">Advent of Code 2026 / Day 05 / Engineering notebook</div><h1>Infinite sequences.<br>Finite displays.</h1><p>A button press is a transition. A display is a state. Explore why three presses need a budget—and why four digits let us stop without one.</p></section>""",
        unsafe_allow_html=True,
    )
    text, presses, display = sidebar()
    signature = (text, presses, display)
    search_changed = st.session_state.get("search_signature") != signature
    if search_changed:
        st.session_state["search_signature"] = signature
        st.session_state["trace_step"] = 0
    try:
        if len(parse_buttons(text)) > 24:
            raise ValueError(
                "The interactive lab supports at most 24 buttons; reduce the input to keep it responsive."
            )
        with st.spinner("Exploring reachable displays…"):
            result = run_search(text, presses, display)
    except ValueError as error:
        st.error(f"Cannot complete this search: {error}")
        st.info(
            "Fix the button input or select a different preset. Invalid transformations remain errors, just as in Rust; they are not silently ignored."
        )
        with st.expander("Read the implementation guide"):
            st.markdown(browser_guide((HERE / "README.md").read_text()))
        return
    if search_changed or st.session_state.get("target_value") not in result.values:
        st.session_state["target_value"] = max(result.values)
    render_totals(result)
    lab, paths, costs, rust = st.tabs(
        [
            "01 · Search lab",
            "02 · Find a path",
            "03 · Engineering costs",
            "04 · Rust & reasoning",
        ]
    )
    with lab:
        render_lab(result)
    with paths:
        render_paths(result)
    with costs:
        render_costs(result, presses)
    with rust:
        render_rust()
    st.divider()
    st.caption(
        "Try [1] in both modes: three presses reach 111, while a four-digit display also reaches 1111. Then add [bksp] and watch duplicate detection break the cycle."
    )


if __name__ == "__main__":
    main()
