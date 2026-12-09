"""The claim K of a submission: `collatz_golf` with C = 2^2^K. Score x = log2 K = log2 log2 log2 C."""
import math
import re

_POW = re.compile(r"^2\s*\^\s*([0-9]{1,4})$")
_DEC = re.compile(r"^(0|[1-9][0-9]{0,399})$")
MAX_EXP = 1000


def parse_k(text):
    """`2^e` or a decimal natural number -> int."""
    t = text.strip()
    m = _POW.match(t)
    if m:
        e = int(m.group(1))
        if e > MAX_EXP:
            raise ValueError(f"exponent above {MAX_EXP}")
        return 1 << e
    if _DEC.match(t):
        return int(t)
    raise ValueError("write `2^e` or a decimal number")


def render_k(k):
    """Canonical Lean text of K in the statement: `2 ^ e` for powers of two from 4 up, else decimal."""
    if k >= 4 and k & (k - 1) == 0:
        return f"2 ^ {k.bit_length() - 1}"
    return str(k)


def tower_x(k):
    """log2 K, exact for powers of two; -inf for K = 0."""
    if k <= 0:
        return float("-inf")
    if k & (k - 1) == 0:
        return float(k.bit_length() - 1)
    shift = max(0, k.bit_length() - 60)
    return math.log2(k >> shift) + shift
