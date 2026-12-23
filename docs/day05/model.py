"""A stdlib-only, traceable replica of ``crates/aoc/src/bin/day05.rs``.

Searches start at zero and visit each display once, in FIFO order. ``complete``
means exhaustive *within the requested press/display bounds*, not within the
browser safety budgets. An incomplete result contains only confirmed reachable
values and still has valid shortest paths. Trace storage never limits the search.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass
from itertools import islice

__all__ = [
    "ApplyError",
    "Button",
    "Event",
    "SearchResult",
    "apply_button",
    "parse_buttons",
    "search",
    "shortest_path",
]

_I64_MIN = -(1 << 63)
_I64_MAX = (1 << 63) - 1
_U64_MASK = (1 << 64) - 1
# Rust str::split_whitespace uses Unicode White_Space; Python str.split also
# treats U+001C..U+001F as whitespace, which would accept extra malformed input.
_WHITESPACE = re.compile(
    "[\u0009-\u000d \u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+"
)


class ApplyError(ValueError):
    """A Rust application error; only numeric overflow may be skipped by a cap."""

    def __init__(self, message: str, *, overflow: bool = False) -> None:
        super().__init__(message)
        self.overflow = overflow


@dataclass(frozen=True)
class Button:
    """A button's original token and its normalized, signed-i64 operands."""

    raw: str
    kind: str
    operand: int = 0
    replacement: int = 0


@dataclass(frozen=True)
class Event:
    """A queue snapshot AFTER a pop or individual button attempt.

    ``depth`` always belongs to ``source``, even for a new target. Rejection
    reasons are ``max_display``, ``overflow``, or ``max_states``; other event
    reasons are empty. Queue previews contain at most the first eight displays.
    """

    kind: str
    source: int
    depth: int
    button: str = ""
    target: int | None = None
    reason: str = ""
    queue_preview: tuple[int, ...] = ()
    queue_size: int = 0
    visited_count: int = 0


@dataclass
class SearchResult:
    """BFS discoveries, shortest-path predecessors, trace, and completion status.

    Stats count attempted applications, non-depth-limited pops (``expanded``),
    discoveries excluding zero (``new``), already visited targets (``seen``),
    rejections, and the peak pending queue size. Thus attempts = new + seen +
    rejected. ``stop_reason`` is ``exhausted``, ``max_states``, or ``max_attempts``.
    """

    buttons: tuple[Button, ...]
    values: set[int]
    depths: dict[int, int]
    parents: dict[int, tuple[int, str]]
    events: list[Event]
    stats: dict[str, int]
    complete: bool
    stop_reason: str
    trace_truncated: bool


def _parse_i64(text: str) -> int:
    """Parse ASCII decimal exactly, including Rust's first-error precedence.

    Incremental parsing avoids Python's large-decimal-string limit and detects
    overflow before a *later* invalid character, just like Rust's i64 parser.
    """
    negative = text.startswith("-")
    digits = text[1:] if text.startswith(("+", "-")) else text
    if not digits:
        raise ApplyError("button result is not a valid i64")
    limit = -_I64_MIN if negative else _I64_MAX
    value = 0
    for character in digits:
        digit = ord(character) - ord("0")
        if not 0 <= digit <= 9:
            raise ApplyError("button result is not a valid i64")
        value = value * 10 + digit
        if value > limit:
            raise ApplyError("button result is not a valid i64", overflow=True)
    return -value if negative else value


def _number(text: str, raw: str) -> int:
    try:
        return _parse_i64(text)
    except ApplyError:
        raise ValueError(f"invalid number in button {raw}: {text}") from None


def parse_buttons(text: str) -> tuple[Button, ...]:
    """Parse whitespace-separated Rust button tokens, retaining raw spellings.

    Zero divisors are parse errors; negative divisors parse but fail on apply.
    Numeric operands accept one optional ASCII sign and ASCII digits only.
    """
    buttons = []
    for raw in filter(None, _WHITESPACE.split(text)):
        if not (raw.startswith("[") and raw.endswith("]")):
            raise ValueError(f"unrecognized button: {raw}")
        contents = raw[1:-1]
        if contents in ("oct", "bksp"):
            button = Button(raw, contents)
        elif contents.startswith("/"):
            divisor = _number(contents[1:], raw)
            if divisor == 0:
                raise ValueError(f"invalid zero divisor in button {raw}")
            button = Button(raw, "divide", divisor)
        elif contents.startswith("*"):
            button = Button(raw, "multiply", _number(contents[1:], raw))
        elif "->" in contents:
            source, target = contents.split("->", 1)
            button = Button(raw, "replace", _number(source, raw), _number(target, raw))
        else:
            button = Button(raw, "append", _number(contents, raw))
        buttons.append(button)
    return tuple(buttons)


def apply_button(button: Button, display: int) -> int:
    """Apply a button with Rust i64 arithmetic, formatting, and parsing rules."""
    if type(display) is not int:
        raise TypeError("display must be an integer")
    if not _I64_MIN <= display <= _I64_MAX:
        raise ApplyError("display is outside i64", overflow=True)

    if button.kind == "divide":
        if button.operand <= 0:
            raise ApplyError("divisor must be positive")
        return display // button.operand
    if button.kind == "multiply":
        updated = display * button.operand
        if not _I64_MIN <= updated <= _I64_MAX:
            raise ApplyError("display overflow while multiplying", overflow=True)
        return updated
    if button.kind == "bksp":
        # Avoid floating point and Python's flooring division for negatives.
        return -(abs(display) // 10) if display < 0 else display // 10
    if button.kind == "oct":
        updated_text = format(display & _U64_MASK, "o")
    elif button.kind == "append":
        updated_text = f"{display}{button.operand}"
    elif button.kind == "replace":
        updated_text = str(display).replace(
            str(button.operand), str(button.replacement)
        )
    else:
        raise ApplyError(f"unrecognized button kind: {button.kind}")
    return _parse_i64(updated_text)


def _nonnegative_integer(name: str, value: int) -> None:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")


def search(
    text: str,
    max_presses: int | None,
    max_display: int | None,
    *,
    max_states: int = 20000,
    max_attempts: int = 250000,
    trace_limit: int = 600,
) -> SearchResult:
    """Find reachable displays, preserving Rust's discovery and error semantics.

    The display bound is inclusive and applies to magnitude after every press.
    Overflow is rejected only with a display bound; invalid applications always
    raise ApplyError. Bounds/budgets must be non-negative integers (not booleans),
    max_states must be at least one, and max_display must fit a signed i64.

    A state budget rejects the first otherwise-new target that would exceed it,
    logs ``rejected/max_states``, and stops. An attempt budget stops immediately
    before the next required attempt. Merely reaching an exact budget does not
    stop an otherwise finished search. Zero counts as one stored state.
    """
    if max_presses is not None:
        _nonnegative_integer("max_presses", max_presses)
    if max_display is not None:
        _nonnegative_integer("max_display", max_display)
        if max_display > _I64_MAX:
            raise ValueError("max_display must fit a signed i64")
    if max_presses is None and max_display is None:
        raise ValueError("unlimited presses require a display limit")
    for name, value in (
        ("max_states", max_states),
        ("max_attempts", max_attempts),
        ("trace_limit", trace_limit),
    ):
        _nonnegative_integer(name, value)
    if max_states == 0:
        raise ValueError("max_states must be at least one")

    result = SearchResult(
        buttons=parse_buttons(text),
        values={0},
        depths={0: 0},
        parents={},
        events=[],
        stats={
            "attempts": 0,
            "expanded": 0,
            "new": 0,
            "seen": 0,
            "rejected": 0,
            "peak_queue": 1,
        },
        complete=False,
        stop_reason="",
        trace_truncated=False,
    )
    queue = deque([0])

    def record(
        kind: str,
        source: int,
        depth: int,
        button: str = "",
        target: int | None = None,
        reason: str = "",
    ) -> None:
        if len(result.events) < trace_limit:
            result.events.append(
                Event(
                    kind,
                    source,
                    depth,
                    button,
                    target,
                    reason,
                    tuple(islice(queue, 8)),
                    len(queue),
                    len(result.values),
                )
            )
        else:
            result.trace_truncated = True

    while queue:
        source = queue.popleft()
        depth = result.depths[source]
        if max_presses is not None and depth >= max_presses:
            record("depth_limit", source, depth)
            continue
        result.stats["expanded"] += 1
        record("expand", source, depth)
        for button in result.buttons:
            if result.stats["attempts"] >= max_attempts:
                result.stop_reason = "max_attempts"
                return result
            result.stats["attempts"] += 1
            try:
                target = apply_button(button, source)
            except ApplyError as error:
                if not error.overflow or max_display is None:
                    raise
                result.stats["rejected"] += 1
                record("rejected", source, depth, button.raw, reason="overflow")
                continue
            if max_display is not None and abs(target) > max_display:
                result.stats["rejected"] += 1
                record("rejected", source, depth, button.raw, target, "max_display")
            elif target in result.values:
                result.stats["seen"] += 1
                record("seen", source, depth, button.raw, target)
            elif len(result.values) >= max_states:
                result.stats["rejected"] += 1
                record("rejected", source, depth, button.raw, target, "max_states")
                result.stop_reason = "max_states"
                return result
            else:
                result.values.add(target)
                result.depths[target] = depth + 1
                result.parents[target] = (source, button.raw)
                queue.append(target)
                result.stats["new"] += 1
                result.stats["peak_queue"] = max(result.stats["peak_queue"], len(queue))
                record("new", source, depth, button.raw, target)
    result.complete = True
    result.stop_reason = "exhausted"
    return result


def shortest_path(result: SearchResult, target: int) -> list[tuple[int, str, int]]:
    """Return a shortest discovered route from zero; raise ValueError if absent."""
    if target not in result.values:
        raise ValueError(f"target {target} was not discovered")
    path = []
    while target != 0:
        source, raw = result.parents[target]
        path.append((source, raw, target))
        target = source
    path.reverse()
    return path
