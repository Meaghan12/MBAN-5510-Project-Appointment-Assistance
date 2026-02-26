"""
Middleware utilities for the appointment-assistance system.

Provides:
- Safety / moderation check  (maps to OpenAIModerationMiddleware concept)
- PII masking for logs        (maps to PIIMiddleware concept)
- Trace-entry helper
"""

import re
from datetime import datetime, timezone

# ---------------------------------------------------------------------------
# Safety check  (keyword-based moderation)
# ---------------------------------------------------------------------------
EMERGENCY_KEYWORDS: list[str] = [
    "chest pain",
    "difficulty breathing",
    "shortness of breath",
    "severe bleeding",
    "unconscious",
    "unresponsive",
    "heart attack",
    "stroke symptoms",
    "seizure",
    "allergic reaction",
    "anaphylaxis",
    "suicidal",
    "overdose",
    "choking",
]


def check_safety(text: str) -> str:
    """Return a risk level based on emergency keyword detection.

    Returns:
        "emergency" if any emergency keyword is found, else "normal".
    """
    lower = text.lower()
    for kw in EMERGENCY_KEYWORDS:
        if kw in lower:
            return "emergency"
    return "normal"


# ---------------------------------------------------------------------------
# PII masking for execution-trace output
# ---------------------------------------------------------------------------
def mask_pii(text: str) -> str:
    """Replace common PII patterns with masked placeholders."""
    # Email addresses
    text = re.sub(r"[\w.-]+@[\w.-]+\.\w+", "[EMAIL]", text)
    # Phone numbers  (xxx-xxx-xxxx or xxxxxxxxxx)
    text = re.sub(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b", "[PHONE]", text)
    # SSN pattern
    text = re.sub(r"\b\d{3}-\d{2}-\d{4}\b", "[SSN]", text)
    # Patient IDs
    text = re.sub(r"PAT-\d{4}", "PAT-****", text)
    return text


# ---------------------------------------------------------------------------
# Trace helper
# ---------------------------------------------------------------------------
def make_trace_entry(node_name: str, detail: str) -> str:
    """Build a timestamped, PII-masked trace entry."""
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    raw = f"[{ts}] {node_name} | {detail}"
    return mask_pii(raw)
