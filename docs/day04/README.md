# Day 04 · Barcode workshop

A Streamlit version of the interactive worksheet in `index.html`, based on
[Perilous Pier](instruction.md). The original HTML remains available as a static
version; the Rust puzzle solution is unchanged.

## Run

From the repository root, using [uv](https://docs.astral.sh/uv/):

```sh
uv run --package aoc-day04 streamlit run docs/day04/app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`). The
workspace uses Python 3.14 or newer; uv manages the Python environment and the
Streamlit dependency declared in this directory's `pyproject.toml`.

## Use

- Choose one of the six example barcodes.
- For each candidate pattern length, fill in the missing slot (`index % length`).
- Enter a pattern using `r o y g b v` without spaces, or `X` if two known colors
  would have to share one slot. Select **Check** to validate both answers.
- Use **Hint** for guidance. Pattern checks show the repeated, truncated output;
  conflicting cells are outlined and identified in the feedback.
- Answer **What would Rust return?** with the shortest working length.
- Checked answers and hint visibility survive switching between barcodes within
  the browser session. **Clear this barcode** resets only the selected barcode.
  Reloading the page starts a new session.

Forms send their input when **Check**, **Hint**, or **Check minimum** is selected;
submit a draft before switching barcodes if you want to keep it.

## Test

From the repository root:

```sh
uv run --package aoc-day04 python -m unittest discover -s docs/day04/tests -v
```

The tests cover the pure barcode rules in `model.py` and Streamlit interactions
with `AppTest`, including feedback, hints, per-barcode progress, and reset.
No additional test dependencies are needed.
