"""
Local test data for the appointment-assistance system.
Contains sample appointments and preparation instructions.
"""

# ---------------------------------------------------------------------------
# Appointment records (keyed by appointment_id for O(1) lookup)
# ---------------------------------------------------------------------------
APPOINTMENTS: dict[str, dict] = {
    "APT-1001": {
        "appointment_id": "APT-1001",
        "patient_id": "PAT-2001",
        "patient_name": "Alice Johnson",
        "type": "MRI Scan",
        "date": "2026-03-05",
        "time": "10:00 AM",
        "doctor": "Dr. Emily Smith",
        "department": "Radiology",
        "status": "scheduled",
    },
    "APT-1002": {
        "appointment_id": "APT-1002",
        "patient_id": "PAT-2002",
        "patient_name": "Bob Williams",
        "type": "Follow-up Consultation",
        "date": "2026-03-07",
        "time": "2:30 PM",
        "doctor": "Dr. Raj Patel",
        "department": "Cardiology",
        "status": "scheduled",
    },
    "APT-1003": {
        "appointment_id": "APT-1003",
        "patient_id": "PAT-2003",
        "patient_name": "Carol Davis",
        "type": "CT Scan",
        "date": "2026-03-10",
        "time": "9:00 AM",
        "doctor": "Dr. Emily Smith",
        "department": "Radiology",
        "status": "scheduled",
    },
    "APT-1004": {
        "appointment_id": "APT-1004",
        "patient_id": "PAT-2001",
        "patient_name": "Alice Johnson",
        "type": "Blood Work",
        "date": "2026-03-12",
        "time": "8:00 AM",
        "doctor": "Dr. Lisa Chen",
        "department": "Laboratory",
        "status": "scheduled",
    },
}

# ---------------------------------------------------------------------------
# Preparation instructions by appointment type
# ---------------------------------------------------------------------------
PREP_INSTRUCTIONS: dict[str, str] = {
    "MRI Scan": (
        "1. Do not eat or drink for 4 hours before the scan.\n"
        "2. Remove all metal objects (jewelry, piercings, watches).\n"
        "3. Wear comfortable, loose-fitting clothing without metal fasteners.\n"
        "4. Inform staff if you have any implants or claustrophobia.\n"
        "5. Arrive 15 minutes early to complete paperwork."
    ),
    "CT Scan": (
        "1. Do not eat for 2 hours before the scan.\n"
        "2. Stay hydrated — drink water unless instructed otherwise.\n"
        "3. Inform staff of any allergies, especially to contrast dye.\n"
        "4. Wear comfortable clothing; you may be given a gown.\n"
        "5. Arrive 15 minutes early to complete paperwork."
    ),
    "Blood Work": (
        "1. Fast for 8-12 hours before the blood draw (water is OK).\n"
        "2. Stay hydrated to make the draw easier.\n"
        "3. Continue taking prescribed medications unless told otherwise.\n"
        "4. Bring a list of current medications.\n"
        "5. Wear a short-sleeved shirt or sleeves that roll up easily."
    ),
    "Follow-up Consultation": (
        "1. Bring any recent test results or imaging reports.\n"
        "2. Prepare a list of questions or concerns for the doctor.\n"
        "3. Bring a current list of all medications and dosages.\n"
        "4. Arrive 10 minutes early to update registration if needed.\n"
        "5. No special dietary or clothing requirements."
    ),
}


# ---------------------------------------------------------------------------
# Fully-booked dates — rescheduling to these dates will be declined
# ---------------------------------------------------------------------------
BLOCKED_DATES: set[str] = {
    "2026-03-20",   # system maintenance / fully booked
    "2026-03-25",   # bank holiday
    "2026-04-01",   # fully booked
    "2026-04-10",   # fully booked
}


# ---------------------------------------------------------------------------
# Data-access helpers
# ---------------------------------------------------------------------------
def is_date_available(date: str) -> bool:
    """Return True if the requested date is not fully booked.
    Handles multiple date formats the LLM may return (e.g. 'March 20th',
    'March 20', '2026-03-20', '20 March 2026').
    """
    import re
    from datetime import datetime

    if not date:
        return True

    # Strip ordinal suffixes: 20th → 20, 21st → 21, etc.
    normalised = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", date.strip())

    # Try common formats
    for fmt in (
        "%Y-%m-%d",       # 2026-03-20
        "%B %d %Y",       # March 20 2026
        "%B %d, %Y",      # March 20, 2026
        "%d %B %Y",       # 20 March 2026
        "%B %d",          # March 20  (no year — we'll assume 2026)
        "%d %B",          # 20 March  (no year)
    ):
        try:
            dt = datetime.strptime(normalised, fmt)
            # If no year in the format string, assume 2026
            if dt.year == 1900:
                dt = dt.replace(year=2026)
            iso = dt.strftime("%Y-%m-%d")
            return iso not in BLOCKED_DATES
        except ValueError:
            continue

    # If we can't parse the date, allow it (fail-open)
    return True



def find_appointment(appointment_id: str) -> dict | None:
    """Look up an appointment by its ID."""
    return APPOINTMENTS.get(appointment_id)



def find_appointments_by_patient(patient_id: str) -> list[dict]:
    """Return all appointments for a given patient."""
    return [a for a in APPOINTMENTS.values() if a["patient_id"] == patient_id]


def reschedule_appointment(
    appointment_id: str, new_date: str, new_time: str = ""
) -> bool:
    """Update the date (and optionally time) of an appointment."""
    if appointment_id in APPOINTMENTS:
        APPOINTMENTS[appointment_id]["date"] = new_date
        if new_time:
            APPOINTMENTS[appointment_id]["time"] = new_time
        return True
    return False


def cancel_appointment(appointment_id: str) -> bool:
    """Mark an appointment as cancelled."""
    if appointment_id in APPOINTMENTS:
        APPOINTMENTS[appointment_id]["status"] = "cancelled"
        return True
    return False


def get_prep_instructions(appointment_type: str) -> str | None:
    """Return preparation instructions for a given appointment type."""
    return PREP_INSTRUCTIONS.get(appointment_type)
