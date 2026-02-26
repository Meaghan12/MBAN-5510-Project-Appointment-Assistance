"""
Appointment Assistance System — CLI entry point.

Usage:
    Interactive:   python main.py
    Single run:    python main.py --request "I need to reschedule APT-1001 to March 15"
"""

import argparse
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv

from app.graph import build_graph
from app.middleware import mask_pii


# ── pretty-print helpers ──────────────────────────────────────────────
SEPARATOR = "=" * 56


def print_header(run_id: str) -> None:
    print()
    print(SEPARATOR)
    print("   APPOINTMENT ASSISTANCE SYSTEM")
    print(f"   Run ID    : {run_id}")
    print(f"   Timestamp : {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print(SEPARATOR)


def print_result(result: dict) -> None:
    """Display the final output, response, and execution trace."""
    print()
    print(SEPARATOR)
    print("   FINAL OUTPUT")
    print(SEPARATOR)
    print(f"   Status   : {result.get('status', 'UNKNOWN')}")
    print(f"   Response : {result.get('final_response', 'N/A')}")
    print()

    trace = result.get("execution_trace", [])
    if trace:
        print("   Execution Trace:")
        for i, entry in enumerate(trace, 1):
            print(f"     {i}. {entry}")
    print(SEPARATOR)
    print()


# ── main ──────────────────────────────────────────────────────────────
def main() -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Appointment Assistance System (MBAN 5510 Final Project)"
    )
    parser.add_argument(
        "--request", "-r",
        type=str,
        default="",
        help="Patient request text (omit for interactive mode)",
    )
    parser.add_argument(
        "--patient-id", "-p",
        type=str,
        default="",
        help="Patient ID (optional)",
    )
    args = parser.parse_args()

    # Collect input
    if args.request:
        user_input = args.request
        patient_id = args.patient_id
    else:
        print("\n  -- Interactive Mode --")
        user_input = input("  Enter patient request: ").strip()
        patient_id = input("  Patient ID (optional, press Enter to skip): ").strip()

    if not user_input:
        print("  No request provided. Exiting.")
        return

    run_id = f"RUN-{uuid.uuid4().hex[:8]}"
    print_header(run_id)

    # Build graph and run
    workflow = build_graph()

    initial_state = {
        "user_input": user_input,
        "patient_id": patient_id,
        "intent": "",
        "appointment_id": "",
        "appointment_type": "",
        "new_date": "",
        "new_time": "",
        "risk_level": "normal",
        "status": "",
        "action_result": "",
        "draft_response": "",
        "final_response": "",
        "review_action": "",
        "execution_trace": [],
        "run_id": run_id,
    }

    result = workflow.invoke(initial_state)
    print_result(result)


if __name__ == "__main__":
    main()
