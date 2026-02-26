# Appointment Assistance System

**Author:** Meaghan Ryan
**Course:** MBAN 5510 — Agentic AI
**Date:** February 2026

---

## Overview

A middleware-driven appointment-assistance system built with **LangGraph** that handles patient requests for rescheduling, cancelling, and retrieving preparation instructions. The system implements safety checks, PII masking, and a Human-in-the-Loop (HITL) review stage before finalising any patient-facing response.

## Architecture

### Workflow Graph

```
intake ──> safety_check ──> validate ──> process ──> draft_response ──> human_review ──> finalize
                |               |
                v               v
           escalation        need_info
```

### Middleware Components

| Node (Middleware)  | Purpose | LangChain Concept |
|--------------------|---------|-------------------|
| **safety_check**   | Detects emergency keywords in the request; routes to escalation when risk is found | OpenAIModerationMiddleware |
| **validate**       | Ensures required fields (appointment ID, date, etc.) are present before processing | ContextEditingMiddleware |
| **human_review**   | Pauses execution; reviewer can approve or edit the draft response | HumanInTheLoopMiddleware |
| **PII masking**    | Applied inside the trace logger — masks patient IDs, phone numbers, emails, SSNs in all log output | PIIMiddleware |

### State Management

A LangGraph `TypedDict` (`AppointmentState`) carries all workflow data through the graph. The `execution_trace` field uses the `operator.add` reducer so each node appends trace entries without overwriting previous ones.

### Terminal Statuses

| Status | Meaning |
|--------|---------|
| `READY` | Request processed successfully; final response available |
| `NEED_INFO` | Required information is missing; patient is asked to provide it |
| `ESCALATE` | Emergency indicators detected; patient directed to seek immediate care |

### Design Decisions

1. **No HITL on emergency path** — Escalation uses a hardcoded safety message and bypasses human review to avoid any delay in emergency situations.
2. **LLM for classification only** — The LLM (GPT-4o-mini) handles intent classification and response drafting. Business logic, safety checks, and routing use deterministic code.
3. **Structured output** — Intent classification uses a Pydantic model with `with_structured_output()` for reliable entity extraction.
4. **PII masking in logs only** — Patient-facing responses include appointment details (needed for the interaction); execution traces mask all PII.
5. **Local data store** — Appointments are stored in an in-memory dict for demonstration. In production this would connect to a database.

---

## Setup

### Requirements

- Python 3.10+
- An OpenAI API key

### Installation

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | Yes | Your OpenAI API key (never commit this) |

---

## Usage

### Interactive Mode

```bash
python main.py
```

You will be prompted to enter a patient request and optional patient ID.

### Command-Line Mode

```bash
python main.py --request "I need to reschedule my MRI appointment APT-1001 to March 15th"
```

### Example Scenarios

**1. Reschedule (normal path)**
```bash
python main.py -r "I need to reschedule my MRI appointment APT-1001 to March 15th"
```
Expected: Intent = reschedule → safety OK → validate OK → process → draft → HITL → Status: READY

**2. Cancel (normal path)**
```bash
python main.py -r "Please cancel my cardiology follow-up appointment APT-1002"
```
Expected: Intent = cancel → safety OK → validate OK → process → draft → HITL → Status: READY

**3. Preparation instructions**
```bash
python main.py -r "What should I do to prepare for my CT scan appointment APT-1003?"
```
Expected: Intent = prep_instructions → safety OK → validate OK → process → draft → HITL → Status: READY

**4. Escalation (emergency)**
```bash
python main.py -r "I am having severe chest pain, should I still come to my appointment?"
```
Expected: Intent detected → safety = emergency → escalation (hardcoded response) → Status: ESCALATE

**5. Missing information**
```bash
python main.py -r "I want to reschedule my appointment"
```
Expected: Intent = reschedule → safety OK → validate = missing appointment ID → Status: NEED_INFO

### Sample Output

```
========================================================
   APPOINTMENT ASSISTANCE SYSTEM
   Run ID    : RUN-a1b2c3d4
   Timestamp : 2026-02-23 15:30:00 UTC
========================================================

========================================================
   HUMAN-IN-THE-LOOP REVIEW
========================================================

  Draft response to patient:
  "Your MRI Scan appointment (APT-1001) with Dr. Emily Smith has been
   rescheduled from March 5, 2026 to March 15, 2026."

  [A]pprove  /  [E]dit  > A

========================================================
   FINAL OUTPUT
========================================================
   Status   : READY
   Response : Your MRI Scan appointment (APT-1001) with Dr. Emily Smith ...

   Execution Trace:
     1. [2026-02-23 15:30:00] intake | intent=reschedule, apt_id=APT-1001, risk=normal
     2. [2026-02-23 15:30:00] safety_check | risk_level=normal
     3. [2026-02-23 15:30:00] validate | all required fields present
     4. [2026-02-23 15:30:01] process | rescheduled APT-1001 -> 2026-03-15
     5. [2026-02-23 15:30:01] draft_response | generated
     6. [2026-02-23 15:30:05] human_review | approved
     7. [2026-02-23 15:30:05] finalize | status=READY
========================================================
```

---

## Human-in-the-Loop (HITL) Workflow

After the system generates a draft patient response, execution pauses for a human reviewer:

1. The draft is displayed in the terminal.
2. The reviewer chooses:
   - **[A]pprove** — the draft becomes the final response unchanged.
   - **[E]dit** — the reviewer types a revised response, which becomes the final output.
3. The review action (approved/edited) is recorded in the execution trace.

> **Note:** Emergency escalation bypasses HITL and uses a hardcoded safety message to avoid any response delay.

---

## Running Tests

```bash
python -m tests.test_scenarios
```

Tests cover the data layer (find, reschedule, cancel, prep instructions) and middleware (safety keyword detection, PII masking) without requiring an OpenAI API key.

---

## Test Data

The system ships with four sample appointments:

| ID | Patient | Type | Date | Doctor |
|----|---------|------|------|--------|
| APT-1001 | Alice Johnson (PAT-2001) | MRI Scan | 2026-03-05 | Dr. Emily Smith |
| APT-1002 | Bob Williams (PAT-2002) | Follow-up Consultation | 2026-03-07 | Dr. Raj Patel |
| APT-1003 | Carol Davis (PAT-2003) | CT Scan | 2026-03-10 | Dr. Emily Smith |
| APT-1004 | Alice Johnson (PAT-2001) | Blood Work | 2026-03-12 | Dr. Lisa Chen |

---

## LinkedIn Demo

[▶ Watch the demo on LinkedIn](https://www.linkedin.com/posts/meaghan-r-b32783356_agenticai-langgraph-healthcareinnovation-activity-7432647307155791872-xJi4?utm_source=share&utm_medium=member_desktop&rcm=ACoAAFi_VpYBAvN7BLH2EogSvLqGOLXpiTe2pwc)

---

## Project Structure

```
├── main.py               # CLI entry point
├── app/
│   ├── __init__.py
│   ├── data.py           # Local appointment data and helpers
│   ├── state.py          # LangGraph state definition
│   ├── middleware.py      # Safety check, PII masking, trace logger
│   ├── nodes.py          # All graph node functions
│   └── graph.py          # StateGraph construction
├── tests/
│   └── test_scenarios.py # Unit tests (no API key required)
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```
