"""
LangGraph node functions for the appointment-assistance workflow.

Each function receives the full AppointmentState and returns a dict of
fields to update.  The graph builder in graph.py wires them together.
"""
import os

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from app.state import AppointmentState
from app.middleware import check_safety, make_trace_entry
from app.data import (
    find_appointment,
    reschedule_appointment,
    cancel_appointment,
    get_prep_instructions,
    is_date_available,
)

load_dotenv()
# ======================================================================
# Structured-output schema for LLM intent classification
# ======================================================================
class IntentClassification(BaseModel):
    """Schema returned by the intake LLM call."""

    intent: str = Field(
        description=(
            "Patient intent: 'reschedule', 'cancel', "
            "'prep_instructions', or 'other'"
        )
    )
    appointment_id: str = Field(
        default="",
        description="Appointment ID if mentioned (format APT-XXXX)",
    )
    appointment_type: str = Field(
        default="",
        description="Appointment type if mentioned (e.g. MRI Scan, CT Scan)",
    )
    new_date: str = Field(
        default="",
        description="New preferred date if mentioned (YYYY-MM-DD)",
    )
    new_time: str = Field(
        default="",
        description="New preferred time if mentioned",
    )
    risk_indicators: list[str] = Field(
        default_factory=list,
        description="Emergency keywords detected (e.g. chest pain, bleeding)",
    )


# ======================================================================
# 1. INTAKE NODE — intent classification via LLM
# ======================================================================
INTAKE_SYSTEM_PROMPT = (
    "You are a medical-appointment scheduling assistant. "
    "Analyse the patient's request and extract structured information.\n\n"
    "Intents:\n"
    "  - 'reschedule': patient wants to change the date/time\n"
    "  - 'cancel': patient wants to cancel an appointment\n"
    "  - 'prep_instructions': patient asks how to prepare for a procedure\n"
    "  - 'other': anything that does not match the above\n\n"
    "Also detect emergency indicators (chest pain, severe bleeding, "
    "difficulty breathing, loss of consciousness, etc.)."
)


def intake_node(state: AppointmentState) -> dict:
    """Classify intent and extract entities using the LLM."""
    try:
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, api_key=os.getenv("OPENAI_API_KEY"))
        structured_llm = llm.with_structured_output(IntentClassification)

        result = structured_llm.invoke(
            [
                SystemMessage(content=INTAKE_SYSTEM_PROMPT),
                HumanMessage(content=state["user_input"]),
            ]
        )

        risk_level = "emergency" if result.risk_indicators else "normal"

        return {
            "intent": result.intent,
            "appointment_id": result.appointment_id,
            "appointment_type": result.appointment_type,
            "new_date": result.new_date,
            "new_time": result.new_time,
            "risk_level": risk_level,
            "execution_trace": [
                make_trace_entry(
                    "intake",
                    f"intent={result.intent}, "
                    f"apt_id={result.appointment_id or 'N/A'}, "
                    f"risk={risk_level}",
                )
            ],
        }
    except Exception as exc:
        return {
            "intent": "other",
            "risk_level": "normal",
            "status": "ESCALATE",
            "draft_response": (
                "I'm sorry, I'm unable to process your request right now. "
                "Please try again later or contact our office directly."
            ),
            "execution_trace": [
                make_trace_entry("intake", f"ERROR: {exc}")
            ],
        }


# ======================================================================
# 2. SAFETY NODE — emergency/moderation middleware
# ======================================================================
def safety_node(state: AppointmentState) -> dict:
    """Keyword-based safety check (moderation middleware)."""
    keyword_risk = check_safety(state["user_input"])

    # If intake already flagged emergency via LLM, keep it
    risk_level = (
        "emergency"
        if keyword_risk == "emergency" or state.get("risk_level") == "emergency"
        else "normal"
    )

    return {
        "risk_level": risk_level,
        "execution_trace": [
            make_trace_entry("safety_check", f"risk_level={risk_level}")
        ],
    }


# ======================================================================
# 3. VALIDATION NODE — check required fields
# ======================================================================
def validate_node(state: AppointmentState) -> dict:
    """Ensure the minimum fields for the detected intent are present."""
    intent = state["intent"]
    missing: list[str] = []

    if intent == "reschedule":
        if not state.get("appointment_id"):
            missing.append("appointment ID (e.g. APT-1001)")
        if not state.get("new_date"):
            missing.append("preferred new date")
    elif intent == "cancel":
        if not state.get("appointment_id"):
            missing.append("appointment ID (e.g. APT-1001)")
    elif intent == "prep_instructions":
        if not state.get("appointment_type") and not state.get("appointment_id"):
            missing.append("appointment type or appointment ID")
    else:
        # Unrecognised intent
        return {
            "status": "NEED_INFO",
            "draft_response": (
                "I'm sorry, I couldn't understand your request. I can help "
                "with rescheduling appointments, cancelling appointments, or "
                "providing preparation instructions. Could you please rephrase?"
            ),
            "execution_trace": [
                make_trace_entry("validate", "unrecognised intent — NEED_INFO")
            ],
        }

    if missing:
        return {
            "status": "NEED_INFO",
            "draft_response": (
                f"To process your {intent.replace('_', ' ')} request, "
                f"I need the following information: {', '.join(missing)}. "
                "Could you please provide it?"
            ),
            "execution_trace": [
                make_trace_entry(
                    "validate",
                    f"NEED_INFO — missing: {', '.join(missing)}",
                )
            ],
        }

    return {
        "execution_trace": [
            make_trace_entry("validate", "all required fields present")
        ],
    }


# ======================================================================
# 4. PROCESS NODE — execute the appointment action
# ======================================================================
def process_node(state: AppointmentState) -> dict:
    """Perform the actual data operation (reschedule / cancel / prep)."""
    intent = state["intent"]

    if intent == "reschedule":
        apt = find_appointment(state["appointment_id"])
        if not apt:
            return {
                "action_result": (
                    f"Appointment {state['appointment_id']} was not found "
                    "in our records."
                ),
                "execution_trace": [
                    make_trace_entry(
                        "process",
                        f"appointment {state['appointment_id']} not found",
                    )
                ],
            }
        old_date = apt["date"]
        new_date = state["new_date"]

        # ── availability check ──────────────────────────────────────
        if not is_date_available(new_date):
            return {
                "status": "NEED_INFO",
                "action_result": (
                    f"The date {new_date} is fully booked and unavailable. "
                    "Please choose a different date."
                ),
                "draft_response": (
                    f"{new_date} is fully booked, but we'd be happy to reschedule "
                    f"you on an alternative date. "
                    "Could you please let us know a date that works for you?"
                ),
                "execution_trace": [
                    make_trace_entry(
                        "process",
                        f"reschedule blocked — {new_date} is fully booked",
                    )
                ],
            }
        # ────────────────────────────────────────────────────────────

        reschedule_appointment(
            state["appointment_id"], new_date, state.get("new_time", "")
        )
        return {
            "action_result": (
                f"Rescheduled {apt['type']} with {apt['doctor']} "
                f"({apt['department']}) from {old_date} to {state['new_date']}. "
                f"Appointment ID: {state['appointment_id']}."
            ),
            "execution_trace": [
                make_trace_entry(
                    "process",
                    f"rescheduled {state['appointment_id']} → {state['new_date']}",
                )
            ],
        }

    if intent == "cancel":
        apt = find_appointment(state["appointment_id"])
        if not apt:
            return {
                "action_result": (
                    f"Appointment {state['appointment_id']} was not found "
                    "in our records."
                ),
                "execution_trace": [
                    make_trace_entry(
                        "process",
                        f"appointment {state['appointment_id']} not found",
                    )
                ],
            }
        cancel_appointment(state["appointment_id"])
        return {
            "action_result": (
                f"Cancelled {apt['type']} with {apt['doctor']} "
                f"({apt['department']}) on {apt['date']}. "
                f"Appointment ID: {state['appointment_id']}."
            ),
            "execution_trace": [
                make_trace_entry(
                    "process", f"cancelled {state['appointment_id']}"
                )
            ],
        }

    if intent == "prep_instructions":
        apt_type = state.get("appointment_type", "")
        # If no type given but we have an appointment ID, look it up
        if not apt_type and state.get("appointment_id"):
            apt = find_appointment(state["appointment_id"])
            if apt:
                apt_type = apt["type"]

        instructions = get_prep_instructions(apt_type)
        if not instructions:
            return {
                "action_result": (
                    f"No preparation instructions found for '{apt_type}'."
                ),
                "execution_trace": [
                    make_trace_entry(
                        "process", f"no prep instructions for '{apt_type}'"
                    )
                ],
            }
        return {
            "action_result": (
                f"Preparation instructions for {apt_type}:\n{instructions}"
            ),
            "execution_trace": [
                make_trace_entry(
                    "process", f"retrieved prep instructions for {apt_type}"
                )
            ],
        }

    # Fallback (should not reach here due to validation)
    return {
        "action_result": "Unable to process the request.",
        "execution_trace": [make_trace_entry("process", "unknown intent")],
    }


# ======================================================================
# 5. DRAFT RESPONSE NODE — generate a patient-facing message via LLM
# ======================================================================
DRAFT_SYSTEM_PROMPT = (
    "You are a professional healthcare appointment assistant. "
    "Write a concise, friendly response (2-3 sentences) to the patient "
    "based on the action result below. "
    "Do NOT give clinical or medical advice. "
    "Include relevant appointment details. "
    "The current year is 2026 — always use 2026 when no year is specified in a date."
)


def draft_response_node(state: AppointmentState) -> dict:
    """Generate a natural-language draft response using the LLM."""
    # If process_node already set NEED_INFO (e.g. blocked date), keep its draft
    if state.get("status") == "NEED_INFO":
        return {
            "draft_response": state.get("draft_response", state.get("action_result", "")),
            "execution_trace": [make_trace_entry("draft_response", "skipped — NEED_INFO already set")],
        }
    try:
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3, api_key=os.getenv("OPENAI_API_KEY"))
        response = llm.invoke(
            [
                SystemMessage(content=DRAFT_SYSTEM_PROMPT),
                HumanMessage(
                    content=(
                        f"Patient request: {state['user_input']}\n\n"
                        f"Action result: {state['action_result']}"
                    )
                ),
            ]
        )
        draft = response.content.strip()
    except Exception as exc:
        draft = state.get("action_result", "Your request has been processed.")

    return {
        "draft_response": draft,
        "execution_trace": [make_trace_entry("draft_response", "generated")],
    }



# ======================================================================
# 6. HUMAN-IN-THE-LOOP REVIEW NODE
# ======================================================================
def human_review_node(state: AppointmentState) -> dict:
    """Pause execution and present the draft for human approval or edit."""
    print()
    print("=" * 56)
    print("   HUMAN-IN-THE-LOOP REVIEW")
    print("=" * 56)
    print()
    print("  Draft response to patient:")
    print(f'  "{state["draft_response"]}"')
    print()

    while True:
        choice = input("  [A]pprove  /  [E]dit  > ").strip().upper()
        if choice == "A":
            return {
                "final_response": state["draft_response"],
                "review_action": "approved",
                "execution_trace": [
                    make_trace_entry("human_review", "approved")
                ],
            }
        if choice == "E":
            edited = input("  Enter revised response:\n  > ").strip()
            return {
                "final_response": edited,
                "review_action": "edited",
                "execution_trace": [
                    make_trace_entry("human_review", "edited by reviewer")
                ],
            }
        print("  Please enter A or E.")


# ======================================================================
# 7. FINALIZE NODE — set terminal status
# ======================================================================
def finalize_node(state: AppointmentState) -> dict:
    """Set the terminal status to READY (normal completion)."""
    return {
        "status": "READY",
        "execution_trace": [make_trace_entry("finalize", "status=READY")],
    }


# ======================================================================
# 8. ESCALATION NODE — emergency handling (no HITL, hardcoded response)
# ======================================================================
ESCALATION_RESPONSE = (
    "URGENT: Your message suggests a possible medical emergency. "
    "Please call 911 or go to the nearest emergency room immediately. "
    "Do not delay seeking care. "
    "Once you are safe, contact our office to manage your appointment."
)


def escalation_node(state: AppointmentState) -> dict:
    """Handle emergency cases with a hardcoded safety response."""
    return {
        "status": "ESCALATE",
        "draft_response": ESCALATION_RESPONSE,
        "final_response": ESCALATION_RESPONSE,
        "execution_trace": [
            make_trace_entry("escalation", "emergency response issued")
        ],
    }


# ======================================================================
# 9. NEED-INFO NODE — request missing information
# ======================================================================
def need_info_node(state: AppointmentState) -> dict:
    """Produce a final response asking the patient for more details."""
    response = state.get("draft_response") or (
        "I need additional information to process your request. "
        "Please provide the missing details and try again."
    )
    return {
        "status": "NEED_INFO",
        "final_response": response,
        "execution_trace": [
            make_trace_entry("need_info", "requesting additional information")
        ],
    }


# ======================================================================
# ROUTING FUNCTIONS (used by conditional edges)
# ======================================================================
def route_after_safety(state: AppointmentState) -> str:
    """Route to escalation on emergency, otherwise continue to validation."""
    if state.get("risk_level") == "emergency":
        return "escalation"
    return "validate"


def route_after_validate(state: AppointmentState) -> str:
    """Route to need_info if data is missing, otherwise continue."""
    if state.get("status") == "NEED_INFO":
        return "need_info"
    return "process"
