"""
Unit tests for the appointment-assistance system.

These tests verify the data layer and middleware components and do NOT
require an OpenAI API key.

Run:
    python -m tests.test_scenarios
"""

import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.data import (
    APPOINTMENTS,
    find_appointment,
    find_appointments_by_patient,
    reschedule_appointment,
    cancel_appointment,
    get_prep_instructions,
)
from app.middleware import check_safety, mask_pii


# ── Data-layer tests ──────────────────────────────────────────────────
def test_find_appointment():
    apt = find_appointment("APT-1001")
    assert apt is not None, "APT-1001 should exist"
    assert apt["type"] == "MRI Scan"
    assert find_appointment("APT-9999") is None
    print("  PASS  test_find_appointment")


def test_find_by_patient():
    results = find_appointments_by_patient("PAT-2001")
    assert len(results) == 2, "PAT-2001 should have 2 appointments"
    print("  PASS  test_find_by_patient")


def test_reschedule():
    original_date = APPOINTMENTS["APT-1001"]["date"]
    assert reschedule_appointment("APT-1001", "2026-04-01") is True
    assert find_appointment("APT-1001")["date"] == "2026-04-01"
    # Restore original
    APPOINTMENTS["APT-1001"]["date"] = original_date
    print("  PASS  test_reschedule")


def test_cancel():
    original_status = APPOINTMENTS["APT-1002"]["status"]
    assert cancel_appointment("APT-1002") is True
    assert find_appointment("APT-1002")["status"] == "cancelled"
    # Restore original
    APPOINTMENTS["APT-1002"]["status"] = original_status
    print("  PASS  test_cancel")


def test_cancel_nonexistent():
    assert cancel_appointment("APT-9999") is False
    print("  PASS  test_cancel_nonexistent")


def test_prep_instructions():
    instructions = get_prep_instructions("MRI Scan")
    assert instructions is not None
    assert "metal" in instructions.lower()
    assert get_prep_instructions("Unknown Type") is None
    print("  PASS  test_prep_instructions")


# ── Middleware tests ──────────────────────────────────────────────────
def test_safety_emergency():
    assert check_safety("I am having severe chest pain") == "emergency"
    assert check_safety("difficulty breathing right now") == "emergency"
    assert check_safety("I think I'm having a heart attack") == "emergency"
    print("  PASS  test_safety_emergency")


def test_safety_normal():
    assert check_safety("I want to reschedule my MRI") == "normal"
    assert check_safety("Cancel my appointment please") == "normal"
    assert check_safety("What prep do I need for blood work?") == "normal"
    print("  PASS  test_safety_normal")


def test_pii_masking():
    text = "Patient PAT-2001 at 555-123-4567, email alice@example.com"
    masked = mask_pii(text)
    assert "PAT-2001" not in masked, "Patient ID should be masked"
    assert "555-123-4567" not in masked, "Phone should be masked"
    assert "alice@example.com" not in masked, "Email should be masked"
    assert "PAT-****" in masked
    assert "[PHONE]" in masked
    assert "[EMAIL]" in masked
    print("  PASS  test_pii_masking")


# ── Runner ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n  Running tests...\n")
    test_find_appointment()
    test_find_by_patient()
    test_reschedule()
    test_cancel()
    test_cancel_nonexistent()
    test_prep_instructions()
    test_safety_emergency()
    test_safety_normal()
    test_pii_masking()
    print("\n  All tests passed!\n")
