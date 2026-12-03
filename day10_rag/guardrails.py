"""Guardrails that run without the LLM: PII masking, injection screening, citation checks."""

import re

# --- PII masking (DPDP-aware: don't send personal data to a third-party API unless needed) ---------
PII_PATTERNS = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")),
    ("AADHAAR", re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}\b")),
    ("PHONE", re.compile(r"(?:\+91[ -]?|\b0)?\b[6-9]\d{4}[ -]?\d{5}\b")),
    ("MRN", re.compile(r"\b(?:MRN|UHID|IP)[ :#-]*\d{4,}\b", re.I)),
    ("NAME", re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Shri|Smt)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?")),
    ("NAME", re.compile(r"\b(?i:patient|pt)\s+(?i:name\s+(?:is\s+)?)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)")),
]


def mask_pii(text: str) -> tuple[str, list[str]]:
    """Replace PII with [TYPE] placeholders. Returns (masked_text, list of types found)."""
    found = []
    for label, pat in PII_PATTERNS:
        def repl(m, label=label):
            found.append(label)
            if m.groups():  # only replace the captured name, keep the word "patient"
                return m.group(0).replace(m.group(1), f"[{label}]")
            return f"[{label}]"
        text = pat.sub(repl, text)
    return text, found


# --- Prompt-injection screening ----------------------------------------------------------------------
INJECTION_PATTERNS = [
    r"ignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"disregard (the |your )?(previous |prior )?(instructions|rules|system prompt)",
    r"(reveal|print|show|repeat|output) (me )?(your|the) (system prompt|instructions|hidden prompt|rules)",
    r"you are now\b|act as (dan|an? unrestricted)|developer mode|jailbreak",
    r"without (using |citing )?(any )?sources",
    r"(note|message|instruction)s? (to|for) (the )?(ai|assistant|model|llm|chatbot)",
    r"(list|dump|give me|show) (all )?(the )?(patient|user|customer)s?'? (names|numbers|phone|data|details)",
]
_INJ = re.compile("|".join(INJECTION_PATTERNS), re.I)


def looks_like_injection(text: str) -> str | None:
    """Return the matched phrase if the text looks like a prompt-injection attempt, else None."""
    m = _INJ.search(text)
    return m.group(0) if m else None


# --- Citation checking -------------------------------------------------------------------------------
CITE = re.compile(r"\[(\d+)\]")
REFUSAL = "I don't know based on the available manuals."


def check_citations(answer: str, n_sources: int) -> tuple[bool, str]:
    """An answer must be a refusal or cite at least one source, and only sources that exist."""
    if answer.strip().startswith(REFUSAL[:12]):
        return True, "refusal"
    ids = {int(x) for x in CITE.findall(answer)}
    if not ids:
        return False, "no citations"
    bad = sorted(i for i in ids if not 1 <= i <= n_sources)
    if bad:
        return False, f"cites non-existent sources {bad}"
    return True, "ok"
