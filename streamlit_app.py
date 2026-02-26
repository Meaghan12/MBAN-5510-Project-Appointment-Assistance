"""
Appointment Assistance System — Streamlit Demo
MBAN 5510 Final Project | Meaghan Ryan

Runs the real LangGraph workflow but replaces the terminal input()
call in human_review_node with a native Streamlit Approve/Edit UI.
"""

import uuid
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

# Load .env from the project folder explicitly
_here = Path(__file__).parent
load_dotenv(_here / ".env", override=True)

# ── page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Appointment Assistance System",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* gradient header */
.hero {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    border-radius: 16px;
    padding: 2rem 2.5rem;
    margin-bottom: 1.5rem;
    border: 1px solid rgba(99,179,237,0.2);
}
.hero h1 { color: #ebf8ff; font-size: 2rem; font-weight: 700; margin: 0; }
.hero p  { color: #90cdf4; font-size: 0.95rem; margin: 0.4rem 0 0 0; }

/* status badges */
.badge {
    display: inline-block;
    padding: 0.35rem 1rem;
    border-radius: 999px;
    font-weight: 600;
    font-size: 0.9rem;
    letter-spacing: 0.05em;
}
.badge-ready    { background:#c6f6d5; color:#22543d; }
.badge-need     { background:#fefcbf; color:#744210; }
.badge-escalate { background:#fed7d7; color:#742a2a; }

/* cards */
.card {
    background: #f7fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 1.2rem 1.4rem;
    margin-bottom: 1rem;
}

/* workflow node pills */
.node-done    { background:#c6f6d5; color:#22543d; border-radius:8px; padding:4px 10px; font-size:0.8rem; font-weight:600; display:inline-block; margin:3px; }
.node-skipped { background:#fed7d7; color:#742a2a; border-radius:8px; padding:4px 10px; font-size:0.8rem; font-weight:600; display:inline-block; margin:3px; }
.node-pending { background:#e2e8f0; color:#4a5568; border-radius:8px; padding:4px 10px; font-size:0.8rem; font-weight:600; display:inline-block; margin:3px; }

/* trace entry */
.trace-entry {
    font-family: 'Courier New', monospace;
    font-size: 0.78rem;
    background: #1a202c;
    color: #68d391;
    padding: 0.3rem 0.6rem;
    border-radius: 4px;
    margin: 2px 0;
}

/* sidebar sample buttons */
.stButton > button {
    width: 100%;
    text-align: left;
    border-radius: 8px;
    font-size: 0.82rem;
}

/* divider */
hr { border: none; border-top: 1px solid #e2e8f0; margin: 1.2rem 0; }
</style>
""", unsafe_allow_html=True)


# ── session state initialisation ─────────────────────────────────────────────
def _init_state():
    defaults = {
        "phase": "input",        # input | hitl | done
        "partial_result": None,
        "final_result": None,
        "run_id": "",
        "user_input": "",
        "patient_id": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()


# ── sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🏥 Appointment Assistance")
    st.markdown("**MBAN 5510 — Agentic AI**")
    st.markdown("**Author:** Meaghan Ryan")
    st.markdown("**Date:** February 2026")
    st.divider()

    st.markdown("#### 💡 Try a sample request")

    samples = [
        ("🔁 Reschedule MRI",
         "I need to reschedule my MRI appointment APT-1001 to March 15th",
         "PAT-2001"),
        ("❌ Cancel cardiology",
         "Please cancel my cardiology follow-up appointment APT-1002",
         "PAT-2002"),
        ("📋 CT scan prep",
         "What should I do to prepare for my CT scan appointment APT-1003?",
         "PAT-2003"),
        ("🚨 Emergency (chest pain)",
         "I am having severe chest pain, should I still come to my appointment?",
         ""),
        ("❓ Missing info",
         "I want to reschedule my appointment",
         ""),
    ]

    for label, req, pid in samples:
        if st.button(label, key=f"btn_{label}"):
            st.session_state.user_input = req
            st.session_state.patient_id = pid
            st.session_state.phase = "input"
            st.session_state.partial_result = None
            st.session_state.final_result = None
            st.rerun()

    st.divider()
    st.markdown("#### 📂 Test Appointments")
    st.markdown("""
| ID | Patient | Type |
|----|---------|------|
| APT-1001 | Alice J. | MRI Scan |
| APT-1002 | Bob W. | Follow-up |
| APT-1003 | Carol D. | CT Scan |
| APT-1004 | Alice J. | Blood Work |
""")


# ── hero header ───────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero">
  <h1>🏥 Appointment Assistance System</h1>
  <p>LangGraph · Middleware Pipeline · Human-in-the-Loop · PII Masking · Safety Escalation</p>
</div>
""", unsafe_allow_html=True)


# ── workflow diagram ──────────────────────────────────────────────────────────
def render_workflow(result=None):
    """Show node pills coloured by which path was taken."""
    trace_str = " ".join(result.get("execution_trace", [])) if result else ""
    status = result.get("status", "") if result else ""

    def pill(node, label):
        if not result:
            css = "node-pending"
        elif node in trace_str:
            css = "node-done"
        else:
            css = "node-skipped"
        return f'<span class="{css}">{label}</span>'

    # Determine which branch was taken
    is_emergency = status == "ESCALATE" and "escalation" in trace_str
    is_need_info = status == "NEED_INFO"

    nodes_html = (
        pill("intake", "1 · intake")
        + " → "
        + pill("safety_check", "2 · safety_check")
        + " → "
    )

    if is_emergency:
        nodes_html += pill("escalation", "3 · escalation") + " 🔴"
    elif is_need_info:
        nodes_html += (
            pill("validate", "3 · validate")
            + " → "
            + pill("need_info", "4 · need_info") + " 🟡"
        )
    else:
        nodes_html += (
            pill("validate", "3 · validate")
            + " → "
            + pill("process", "4 · process")
            + " → "
            + pill("draft_response", "5 · draft_response")
            + " → "
            + pill("human_review", "6 · human_review")
            + " → "
            + pill("finalize", "7 · finalize") + " 🟢"
        )

    st.markdown(f"""
    <div class="card">
      <strong>Workflow Path</strong><br><br>
      {nodes_html}
    </div>
    """, unsafe_allow_html=True)


# ── helpers ──────────────────────────────────────────────────────────────────
def _get_compiled_graph():
    """Compile the LangGraph once per session and reuse across all requests."""
    if "_compiled_graph" in st.session_state:
        return st.session_state["_compiled_graph"]

    import app.nodes as nodes_module

    def hitl_passthrough(state):
        return {
            "final_response": state.get("draft_response", ""),
            "review_action": "pending",
        }

    # Patch before compiling so the graph is built with the passthrough
    original_hr = nodes_module.human_review_node
    nodes_module.human_review_node = hitl_passthrough
    try:
        from app.graph import build_graph
        workflow = build_graph()
    finally:
        nodes_module.human_review_node = original_hr

    st.session_state["_compiled_graph"] = workflow
    return workflow


def _run_graph_to_draft(user_input: str, patient_id: str):
    """
    Run the cached compiled graph with a 30-second timeout.
    HITL is handled by Streamlit; the graph uses a passthrough node.
    """
    workflow = _get_compiled_graph()
    run_id = f"RUN-{uuid.uuid4().hex[:8]}"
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

    result_holder = {}
    error_holder = {}

    def _invoke():
        try:
            result_holder["result"] = workflow.invoke(initial_state)
        except Exception as exc:
            error_holder["error"] = exc

    t = threading.Thread(target=_invoke, daemon=True)
    t.start()
    t.join(timeout=30)

    if t.is_alive():
        raise TimeoutError(
            "The request timed out after 30 seconds. "
            "Please check your internet connection and API key, then try again."
        )
    if "error" in error_holder:
        raise error_holder["error"]

    result = result_holder["result"]
    # If process_node blocked the date, propagate NEED_INFO so Streamlit
    # skips HITL and goes straight to the final output screen
    if "fully booked" in result.get("action_result", ""):
        result["status"] = "NEED_INFO"
        result["final_response"] = result.get("draft_response", "")
    result["run_id"] = run_id
    return result



# ── phase: INPUT ─────────────────────────────────────────────────────────────
if st.session_state.phase == "input":
    render_workflow()

    st.markdown("### 📝 Patient Request")
    col1, col2 = st.columns([3, 1])
    with col1:
        user_input = st.text_area(
            "Enter the patient's message:",
            value=st.session_state.user_input,
            height=100,
            placeholder="e.g. I need to reschedule my MRI appointment APT-1001 to March 15th",
            key="input_text",
        )
    with col2:
        patient_id = st.text_input(
            "Patient ID (optional):",
            value=st.session_state.patient_id,
            placeholder="e.g. PAT-2001",
            key="input_pid",
        )
        st.markdown("<br>", unsafe_allow_html=True)
        submit = st.button("▶ Submit Request", type="primary", use_container_width=True)

    if submit:
        if not user_input.strip():
            st.warning("Please enter a patient request.")
        elif not os.getenv("OPENAI_API_KEY"):
            st.error("⚠️ OPENAI_API_KEY not found. Please check your .env file.")
        else:
            st.session_state.user_input = user_input.strip()
            st.session_state.patient_id = patient_id.strip()

            with st.spinner("🤖 Running LangGraph workflow…"):
                try:
                    result = _run_graph_to_draft(
                        st.session_state.user_input,
                        st.session_state.patient_id,
                    )
                    st.session_state.partial_result = result
                    st.session_state.run_id = result.get("run_id", "")

                    status = result.get("status", "")
                    # Emergency and need_info bypass HITL
                    if status in ("ESCALATE", "NEED_INFO"):
                        st.session_state.phase = "done"
                        st.session_state.final_result = result
                    else:
                        st.session_state.phase = "hitl"
                except Exception as exc:
                    st.error(f"❌ Error running graph: {exc}")

            st.rerun()


# ── phase: HITL ───────────────────────────────────────────────────────────────
elif st.session_state.phase == "hitl":
    result = st.session_state.partial_result

    render_workflow(result)

    st.markdown("---")
    st.markdown("### 👩‍⚕️ Human-in-the-Loop Review")
    st.info("The system has generated a draft response. Please review and approve or edit it before it is sent to the patient.")

    draft = result.get("draft_response", "")

    st.markdown(f"""
    <div class="card">
      <strong>Draft response to patient:</strong><br><br>
      <em>"{draft}"</em>
    </div>
    """, unsafe_allow_html=True)

    col_a, col_b = st.columns(2)

    with col_a:
        if st.button("✅ Approve — send this response", type="primary", use_container_width=True):
            result["final_response"] = draft
            result["review_action"] = "approved"
            result["status"] = "READY"
            from app.middleware import make_trace_entry
            result["execution_trace"] = list(result.get("execution_trace", [])) + [
                make_trace_entry("human_review", "approved via Streamlit UI"),
                make_trace_entry("finalize", "status=READY"),
            ]
            st.session_state.final_result = result
            st.session_state.phase = "done"
            st.rerun()

    with col_b:
        with st.expander("✏️ Edit the response instead"):
            edited = st.text_area("Your revised response:", value=draft, height=120, key="edit_area")
            if st.button("💾 Save edited response", use_container_width=True):
                from app.middleware import make_trace_entry
                result["final_response"] = edited
                result["review_action"] = "edited"
                result["status"] = "READY"
                result["execution_trace"] = list(result.get("execution_trace", [])) + [
                    make_trace_entry("human_review", "edited by reviewer via Streamlit UI"),
                    make_trace_entry("finalize", "status=READY"),
                ]
                st.session_state.final_result = result
                st.session_state.phase = "done"
                st.rerun()


# ── phase: DONE ───────────────────────────────────────────────────────────────
elif st.session_state.phase == "done":
    result = st.session_state.final_result
    status = result.get("status", "UNKNOWN")

    render_workflow(result)

    st.markdown("---")
    st.markdown("### 📋 Final Output")

    # Status badge
    badge_map = {
        "READY":    ("badge-ready",    "🟢 READY"),
        "NEED_INFO":("badge-need",     "🟡 NEED_INFO"),
        "ESCALATE": ("badge-escalate", "🔴 ESCALATE"),
    }
    css_cls, label = badge_map.get(status, ("badge-need", status))
    st.markdown(f'<span class="badge {css_cls}">{label}</span>', unsafe_allow_html=True)
    st.markdown("<br>", unsafe_allow_html=True)

    col_left, col_right = st.columns([3, 2])

    with col_left:
        final_resp = result.get("final_response", "—")
        review_action = result.get("review_action", "")
        review_tag = ""
        if review_action == "approved":
            review_tag = " &nbsp;<small style='color:#48bb78'>✔ approved by reviewer</small>"
        elif review_action == "edited":
            review_tag = " &nbsp;<small style='color:#ed8936'>✏ edited by reviewer</small>"

        st.markdown(f"""
        <div class="card">
          <strong>Response to patient{review_tag}:</strong><br><br>
          {final_resp}
        </div>
        """, unsafe_allow_html=True)

        # Run metadata
        run_id = result.get("run_id", st.session_state.run_id)
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        st.markdown(f"""
        <div style="font-size:0.78rem; color:#718096; margin-top:0.5rem;">
          Run ID: <code>{run_id}</code> &nbsp;|&nbsp; {ts}
        </div>
        """, unsafe_allow_html=True)

    with col_right:
        st.markdown("**Execution Trace (PII masked):**")
        trace = result.get("execution_trace", [])
        if trace:
            trace_html = "".join(
                f'<div class="trace-entry">{i+1}. {entry}</div>'
                for i, entry in enumerate(trace)
            )
            st.markdown(trace_html, unsafe_allow_html=True)
        else:
            st.markdown("*No trace entries.*")

    st.markdown("---")
    if st.button("🔄 Start a new request", use_container_width=False):
        for k in ["phase", "partial_result", "final_result", "run_id", "user_input", "patient_id"]:
            st.session_state.pop(k, None)
        _init_state()
        st.rerun()
