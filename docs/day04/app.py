"""Interactive Streamlit version of the Day 04 barcode worksheet."""

from html import escape

import streamlit as st
from model import (
    SAMPLES,
    Feedback,
    check_attempt,
    check_minimum,
    hint_for,
    inspect_barcode,
)

STYLES = """
<style>
.workshop-scroll { overflow-x: auto; padding: 3px; }
.workshop-strip {
    width: 100%; border-spacing: 4px; table-layout: fixed;
    font: bold 15px ui-monospace, monospace; text-align: center;
}
.workshop-strip th { width: 4em; text-align: left; font-weight: normal; }
.workshop-strip td { padding: 6px 0; border-radius: 5px; }
.workshop-strip .workshop-color { background: #eef1ef; color: #15383e; }
.workshop-strip .workshop-r { background: #ff9289; }
.workshop-strip .workshop-o { background: #ffbb75; }
.workshop-strip .workshop-y { background: #ffe47a; }
.workshop-strip .workshop-g { background: #78dfb3; }
.workshop-strip .workshop-b { background: #8ecaff; }
.workshop-strip .workshop-v { background: #d3baff; }
.workshop-strip .workshop-slot { background: #eef1ef; color: #15383e; }
.workshop-strip .workshop-blank {
    background: #fff9dc; color: #745a12; outline: 1px solid #b89b45;
}
.workshop-strip .workshop-highlight { outline: 2px solid #b22d24; outline-offset: 1px; }
.workshop-strip .workshop-start { border-left: 3px solid #087362; }
.workshop-example { padding: 20px; border-radius: 14px; background: #15383e; color: white; }
.workshop-example p { margin-bottom: 0; }
.workshop-eyebrow { font: bold 12px ui-monospace, monospace; text-transform: uppercase; letter-spacing: .1em; }
</style>
"""


def strip_html(
    text: str,
    *,
    length: int | None = None,
    blank: int | None = None,
    printed: str | None = None,
    highlights: tuple[int, ...] = (),
    label: str = "Given",
) -> str:
    """Keep letters and indices visible so the colors aren't the only cues."""

    def row(name: str, values: list[str], kind: str) -> str:
        cells = []
        for i, value in enumerate(values):
            classes = []
            if kind == "color":
                classes.append("workshop-color")
                if value in "roygbv":
                    classes.append(f"workshop-{value}")
                if i in highlights:
                    classes.append("workshop-highlight")
                if name == "Print" and length and i and i % length == 0:
                    classes.append("workshop-start")
            elif kind == "slot":
                classes.append("workshop-blank" if i == blank else "workshop-slot")
            cells.append(f'<td class="{" ".join(classes)}">{escape(value)}</td>')
        return f'<tr><th scope="row">{escape(name)}</th>{"".join(cells)}</tr>'

    rows = [row("Index", [str(i) for i in range(len(text))], "index")]
    rows.append(row(label, list(text), "color"))
    if length is not None:
        rows.append(
            row(
                "Slot",
                ["_" if i == blank else str(i % length) for i in range(len(text))],
                "slot",
            )
        )
    if printed is not None:
        rows.append(row("Print", list(printed), "color"))
    return (
        '<div class="workshop-scroll">'
        f'<table class="workshop-strip" style="min-width: {72 + 32 * len(text)}px" '
        'aria-label="Barcode indices, colors, and slots"><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )


def worksheet(text: str) -> dict:
    return st.session_state.setdefault("worksheets", {}).setdefault(
        text, {"attempts": {}, "minimum": {"answer": "", "feedback": None}}
    )


def attempt_state(text: str, length: int) -> dict:
    return worksheet(text)["attempts"].setdefault(
        length, {"slot": "", "answer": "", "feedback": None, "hint": False}
    )


def key_prefix(text: str, length: int | None = None) -> str:
    prefix = f"day04:{text}:"
    return prefix if length is None else f"{prefix}length:{length}:"


def save_attempt(text: str, length: int) -> dict:
    state = attempt_state(text, length)
    prefix = key_prefix(text, length)
    slot, answer = (
        st.session_state[prefix + "slot"],
        st.session_state[prefix + "answer"],
    )
    if (slot, answer) != (state["slot"], state["answer"]):
        state["feedback"] = None
    state.update(slot=slot, answer=answer)
    return state


def submit_attempt(text: str, length: int) -> None:
    state = save_attempt(text, length)
    state["feedback"] = check_attempt(text, length, state["slot"], state["answer"])
    if state["feedback"].ok:
        state["hint"] = False


def toggle_hint(text: str, length: int) -> None:
    state = save_attempt(text, length)
    state["hint"] = not state["hint"]


def submit_minimum(text: str) -> None:
    state = worksheet(text)["minimum"]
    state["answer"] = st.session_state[key_prefix(text) + "minimum"]
    state["feedback"] = check_minimum(text, state["answer"])


def reset_barcode(text: str) -> None:
    st.session_state["worksheets"].pop(text, None)
    prefix = key_prefix(text)
    for key in list(st.session_state):
        if key.startswith(prefix):
            del st.session_state[key]


def show_feedback(feedback: Feedback | None) -> None:
    if feedback is not None:
        (st.success if feedback.ok else st.warning)(feedback.message)


def render_attempt(text: str, length: int) -> None:
    state = attempt_state(text, length)
    prefix = key_prefix(text, length)
    result = inspect_barcode(text, length)
    blank = result.pair[1] if result.pair is not None else len(text) - 1
    feedback = state["feedback"]

    # Widget keys are cleaned up when a different barcode is selected. Keep the
    # submitted answers separately and restore them before creating the widgets.
    st.session_state.setdefault(prefix + "slot", state["slot"])
    st.session_state.setdefault(prefix + "answer", state["answer"])

    with st.form(prefix + "form"):
        slots = "one slot" if length == 1 else f"slots 0 to {length - 1}"
        st.subheader(f"Length {length} · {slots}")
        st.html(
            strip_html(
                text,
                length=length,
                blank=blank,
                printed=feedback.printed if feedback else None,
                highlights=feedback.highlights if feedback else (),
            )
        )
        slot_column, pattern_column = st.columns([1, 2])
        slot_column.text_input(
            f"Slot at index {blank}",
            key=prefix + "slot",
            placeholder="_",
            help=f"Fill the blank above: what is {blank} % {length}?",
        )
        pattern_column.text_input(
            "Pattern or X",
            key=prefix + "answer",
            placeholder="r o y g b v (no spaces), or X",
            help=f"Enter {length} color letters, or X if a slot needs two different colors.",
        )
        check_column, hint_column = st.columns(2)
        check_column.form_submit_button(
            "Check",
            key=prefix + "check",
            type="primary",
            on_click=submit_attempt,
            args=(text, length),
        )
        hint_column.form_submit_button(
            "Hide hint" if state["hint"] else "Hint",
            key=prefix + "hint",
            on_click=toggle_hint,
            args=(text, length),
        )
        if state["hint"]:
            st.info(hint_for(text, length))
        show_feedback(feedback)


def render_minimum(text: str) -> None:
    state = worksheet(text)["minimum"]
    prefix = key_prefix(text)
    st.session_state.setdefault(prefix + "minimum", state["answer"])
    with st.form(prefix + "minimum-form"):
        st.subheader("What would Rust return?")
        st.write("Several lengths may work. Which one costs the least?")
        st.text_input("Fewest instructions", key=prefix + "minimum", placeholder="_")
        st.form_submit_button(
            "Check minimum",
            key=prefix + "check-minimum",
            type="primary",
            on_click=submit_minimum,
            args=(text,),
        )
        show_feedback(state["feedback"])


def main() -> None:
    st.set_page_config(page_title="Day 04 · Barcode workshop", page_icon="🌈")
    st.html(STYLES)
    st.caption("DAY 04 / PERILOUS PIER")
    text = st.selectbox("Barcode", SAMPLES, key="barcode")
    st.title("How short can the pattern be?")
    st.write(
        "You pay for the pattern once. The printer repeats it for free and stops "
        "at the end of the barcode. Every visible letter must match. A **?** accepts any color."
    )
    st.html(
        '<aside class="workshop-example">'
        '<div class="workshop-eyebrow">Worked example · pattern rg</div>'
        + strip_html("rgrgr", length=2, label="Print")
        + "<p>Two instructions print five letters. Slot 0 always prints <b>r</b>, "
        "and slot 1 always prints <b>g</b>. At index 4 we’re back at slot 0 "
        "because <code>4 % 2 = 0</code>.</p></aside>"
    )
    st.header("Your turn")
    st.write(
        "Fill in the missing slot number in each row. Then type a pattern using "
        "`r o y g b v`, or type **X** if one slot would need two different colors. "
        "Try lengths in order. Stop at the first match or keep comparing."
    )
    with st.expander("How does this relate to the Rust loops?"):
        st.markdown(
            "Rust tries `period` values from `1..=len`, shortest first. For each "
            "candidate, it groups indices with the same slot number: `index % period`.\n\n"
            "`skip(offset).step_by(period)` visits one slot’s positions. For period "
            "3, slot 1 visits indices 1, 4, 7, … . Rust ignores `?` and checks that "
            "all remaining colors in that slot agree.\n\n"
            "A disagreement rejects this length. Otherwise, `.find(...)` returns "
            "the first working length. You’re building a pattern to see why it "
            "works; Rust only needs to rule out conflicts."
        )
    for length in range(1, len(text) + 1):
        render_attempt(text, length)
    render_minimum(text)
    st.button("Clear this barcode", on_click=reset_barcode, args=(text,))
    st.caption(
        "Checked answers and hints are kept separately for each barcode until you clear it or reload the page."
    )


if __name__ == "__main__":
    main()
