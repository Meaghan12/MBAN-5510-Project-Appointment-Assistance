"""
LangGraph state definition for the appointment-assistance workflow.
"""

import operator
from typing import Annotated, TypedDict


class AppointmentState(TypedDict):
    """Shared state passed through every node in the workflow graph.

    Fields updated by different middleware nodes accumulate into a single
    state dict.  ``execution_trace`` uses the ``operator.add`` reducer so
    that each node can append entries without overwriting previous ones.
    """

    # --- input ---
    user_input: str
    patient_id: str

    # --- intent classification (set by intake node) ---
    intent: str              # reschedule | cancel | prep_instructions | other
    appointment_id: str
    appointment_type: str
    new_date: str
    new_time: str

    # --- safety (set by safety node) ---
    risk_level: str          # normal | elevated | emergency

    # --- workflow control ---
    status: str              # READY | NEED_INFO | ESCALATE
    action_result: str       # outcome of the DB operation

    # --- response ---
    draft_response: str
    final_response: str
    review_action: str       # approved | edited

    # --- observability (append-only via operator.add) ---
    execution_trace: Annotated[list[str], operator.add]
    run_id: str
