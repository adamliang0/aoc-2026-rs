"""Pure barcode rules and worksheet feedback, ported from index.html."""

from dataclasses import dataclass
from re import fullmatch

COLORS = "roygbv"
SAMPLES = ("?rv", "rgbrgbrgbr", "o??v???y", "??bg?v??", "??b?????", "???")


@dataclass(frozen=True)
class Inspection:
    pattern: str | None
    pair: tuple[int, int] | None = None
    slot: int | None = None


@dataclass(frozen=True)
class Feedback:
    ok: bool
    message: str
    printed: str | None = None
    highlights: tuple[int, ...] = ()


def _validate_barcode(text: str, *, allow_empty: bool = False) -> None:
    if (
        not isinstance(text, str)
        or (not text and not allow_empty)
        or any(color not in COLORS + "?" for color in text)
    ):
        raise ValueError("A barcode must contain only r, o, y, g, b, v, or ?.")


def inspect_barcode(text: str, length: int) -> Inspection:
    """Return slot constraints or the first conflict encountered left to right."""
    _validate_barcode(text)
    if type(length) is not int or not 1 <= length <= len(text):
        raise ValueError("Length must be an integer from 1 to the barcode length.")

    pattern = ["?"] * length
    first = [0] * length
    for i, color in enumerate(text):
        if color == "?":
            continue
        slot = i % length
        if pattern[slot] == "?":
            pattern[slot] = color
            first[slot] = i
        elif pattern[slot] != color:
            return Inspection(None, pair=(first[slot], i), slot=slot)
    return Inspection("".join(pattern))


def fewest_instructions(text: str) -> int:
    """Find the first feasible length; an empty barcode needs no instructions."""
    _validate_barcode(text, allow_empty=True)
    for length in range(1, len(text) + 1):
        if inspect_barcode(text, length).pair is None:
            return length
    return 0


def check_attempt(text: str, length: int, slot_answer: str, answer: str) -> Feedback:
    result = inspect_barcode(text, length)
    blank = result.pair[1] if result.pair is not None else len(text) - 1
    slot = blank % length
    equation = f"{blank} % {length} = {slot}"
    if slot_answer.strip() != str(slot):
        return Feedback(
            False,
            f"Try the slot again. Divide index {blank} by {length}. "
            "What’s the remainder?",
        )

    pattern = answer.strip().lower()
    if pattern == "x":
        if result.pair is None:
            return Feedback(
                False,
                f"{equation} is right. No slot has conflicting letters. "
                "Try writing the pattern, using any color for an unconstrained slot.",
            )
        a, b = result.pair
        return Feedback(
            True,
            f"✓ Correct. {equation}. Indices {a} and {b} both use slot {slot}, "
            f"but need {text[a]} and {text[b]}. Try the next length.",
            highlights=result.pair,
        )

    if len(pattern) != length or any(color not in COLORS for color in pattern):
        return Feedback(
            False,
            f"Enter {length} color letter{'s' if length != 1 else ''} "
            "without spaces, or X for impossible.",
        )

    printed = (pattern * ((len(text) + length - 1) // length))[: len(text)]
    for i, (given, color) in enumerate(zip(text, printed)):
        if given != "?" and given != color:
            return Feedback(
                False,
                f"Index {i} needs {given}, but slot {i % length} prints {color}. "
                "Check the other letters using that slot.",
                printed=printed,
                highlights=(i,),
            )
    return Feedback(
        True,
        f"✓ {equation}. Your pattern matches every visible letter. "
        "Compare with the shorter lengths above.",
        printed=printed,
    )


def check_minimum(text: str, answer: str) -> Feedback:
    """Check a decimal integer answer; an empty barcode has no selectable length."""
    _validate_barcode(text, allow_empty=True)
    try:
        value = int(answer, 10)
    except ValueError:
        value = 0
    if not fullmatch(r"[+-]?[0-9]+", answer.strip()) or not 1 <= value <= len(text):
        return Feedback(False, "Choose one of the lengths above.")

    minimum = fewest_instructions(text)
    if value == minimum:
        detail = (
            "One instruction is the cheapest possible."
            if minimum == 1
            else "Every shorter length forces two different letters into one slot."
        )
        return Feedback(True, f"✓ Correct! Rust returns {minimum}. {detail}")
    if inspect_barcode(text, value).pair is not None:
        return Feedback(
            False,
            f"Length {value} has a conflict. "
            "Look for two different letters sharing a slot.",
        )
    return Feedback(
        False,
        "That works, but a shorter pattern works too. Look back at the earlier rows.",
    )


def hint_for(text: str, length: int) -> str:
    result = inspect_barcode(text, length)
    prefix = f"Count from 0 to {length - 1}, then restart at 0. "
    if result.pair is not None:
        a, b = result.pair
        return (
            prefix + f"Compare indices {a} and {b}. "
            "Could the same instruction print both?"
        )
    return (
        prefix + "Read down each slot group. Copy the known letter into that slot. "
        "If you only see ?, choose any color."
    )
