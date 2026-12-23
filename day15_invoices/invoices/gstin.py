"""GSTIN = 15 characters: 2-digit state code + 10-char PAN + entity no. + 'Z' + check character.

The last character is a checksum over the first 14 (base-36, alternating weights 1 and 2),
so a single mistyped or mis-OCR'd character is caught.
"""

import re

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PATTERN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        v = CHARS.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return CHARS[(36 - total % 36) % 36]


def is_valid(gstin: str | None) -> bool:
    return bool(gstin) and bool(PATTERN.match(gstin)) and check_char(gstin[:14]) == gstin[14]


def state_code(gstin: str) -> str:
    return gstin[:2]
