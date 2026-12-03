"""Marking typed number answers.

Pupils type answers the way they would write them in an exercise book, so a
few forms are accepted as the same number:

- a minus sign typed as "-" or the maths sign "−" (or an en dash);
- spaces around the number, between a minus sign and the digits, and as a
  thousands separator ("1 500");
- a comma as the decimal separator ("5,5" is 5.5). A comma followed by exactly
  three digits after a non-zero whole part ("1,500") is read as a thousands
  separator instead, as it would be written in Ghana;
- a unit or sign after the number ("96°", "21 cedis", "45%", "3 cm"), and a
  currency sign before it ("GH₵21", "₵21").

Anything else - two numbers, a fraction, a letter in the middle - is not a
number, and is marked wrong rather than guessed at.
"""

import math
import re
from typing import Optional

_MINUS = str.maketrans({"−": "-", "–": "-", "—": "-", "﹣": "-", "－": "-"})
_CURRENCY_PREFIX = re.compile(r"^(?:gh₵|ghs|ghc|gh¢|₵|¢|\$|₦)(?=[-+]?[\d.,])", re.IGNORECASE)
_NUMBER = re.compile(r"^([-+]?)(\d[\d,]*|\d*)(?:\.(\d+))?(.*)$")
# What may follow the number: letters (a unit word), degree, percent,
# currency signs and full stops ("cm." at the end of a sentence).
_UNIT = re.compile(r"^[^\W\d_]*[°º%₵¢.]*[^\W\d_]*\.?$")


def parse_number(text) -> Optional[float]:
    if text is None:
        return None
    if isinstance(text, bool):
        return None
    if isinstance(text, (int, float)):
        return float(text) if math.isfinite(text) else None
    s = str(text).translate(_MINUS)
    s = s.strip()
    # Thousands written with spaces: "1 500", "12 000 000".
    s = re.sub(r"(?<!\d)(\d{1,3}(?:\s\d{3})+)(?![\d,.])", lambda m: re.sub(r"\s", "", m.group(1)), s)
    # Spaces next to anything but a digit go ("- 5", "21 cedis", "GH₵ 21");
    # a space between two digits ("5 6") means two numbers, so it's wrong.
    s = re.sub(r"(?<!\d)\s+|\s+(?!\d)", "", s)
    if not s or re.search(r"\s", s):
        return None
    s = _CURRENCY_PREFIX.sub("", s)
    match = _NUMBER.match(s)
    if not match:
        return None
    sign, whole, fraction, rest = match.groups()
    if not whole and fraction is None:
        return None
    if rest and not _UNIT.match(rest):
        return None

    if "," in whole:
        if fraction is not None:
            # "1,500.25": commas can only be thousands separators.
            if not re.fullmatch(r"\d{1,3}(,\d{3})+", whole):
                return None
            whole = whole.replace(",", "")
        elif whole.count(",") == 1:
            head, tail = whole.split(",")
            if not head or not tail:
                return None
            if len(tail) == 3 and head.lstrip("0"):
                whole = head + tail  # thousands: "1,500"
            else:
                whole, fraction = head, tail  # decimal comma: "5,5", "5,50", "0,125"
        elif re.fullmatch(r"\d{1,3}(,\d{3})+", whole):
            whole = whole.replace(",", "")
        else:
            return None

    number = f"{sign or ''}{whole or '0'}" + (f".{fraction}" if fraction is not None else "")
    try:
        value = float(number)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def numeric_correct(given, answer: float, tolerance: float) -> bool:
    value = parse_number(given)
    if value is None:
        return False
    # A hair of slack for floating point, so 4.14 vs 4.1429 with 0.005 is
    # decided by the maths, not by rounding in the last binary digit.
    return abs(value - float(answer)) <= float(tolerance or 0) + 1e-9
