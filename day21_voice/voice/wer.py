"""Word error rate: (substitutions + deletions + insertions) / words in the reference.

0.0 = perfect transcript. Used to measure how well STT handles Tamil and code-mixed speech,
instead of judging it by ear.
"""

import re
import unicodedata


def normalise(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text.lower())
    return re.findall(r"[\w\u0B80-\u0BFF]+", text)  # keep Tamil vowel signs inside words (Day 9 lesson)


def wer(reference: str, hypothesis: str) -> float:
    ref, hyp = normalise(reference), normalise(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    # Levenshtein distance over words, one row at a time
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, start=1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, start=1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return round(prev[-1] / len(ref), 3)
