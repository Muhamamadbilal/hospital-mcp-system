"""Hospital MCP server.

Exposes hospital operations as MCP tools over stdio. The caller's role and ID are
passed by the client as environment variables when it starts this process:

    HOSPITAL_ROLE=Doctor HOSPITAL_USER_ID=doc3 python mcp_server.py

Access control is enforced here, on the server, in two layers:
  1. Tool level: only the tools allowed for the caller's role are registered,
     so the model never sees (and cannot call) the others.
  2. Record level: e.g. a doctor can only read their own patients' records.
"""
import json
import os
import uuid
from datetime import date, datetime

from data import SLOTS, load_appointments, load_db, public, save_appointments

try:  # MCP Python SDK v2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # MCP Python SDK v1
    from mcp.server.fastmcp import FastMCP as _Server

CALLER = {
    "role": os.environ.get("HOSPITAL_ROLE", ""),
    "id": os.environ.get("HOSPITAL_USER_ID", ""),
}

ALL_ROLES = {"Admin", "Doctor", "Receptionist"}


# ---------------------------------------------------------------- helpers
def _out(payload) -> str:
    return json.dumps(payload, indent=2, default=str)


def _error(message: str) -> str:
    return _out({"error": message})


def _norm_id(raw: str, prefix: str) -> str:
    raw = str(raw).strip().lower().replace(" ", "")
    return raw if raw.startswith(prefix) else f"{prefix}{raw}"


def _get_patient(patient_id: str):
    pid = _norm_id(patient_id, "pat")
    return next((p for p in load_db()["patients"] if p["id"] == pid), None)


def _get_doctor(doctor_id: str):
    did = _norm_id(doctor_id, "doc")
    return next((d for d in load_db()["doctors"] if d["id"] == did), None)


def _doctor_card(d: dict) -> dict:
    d = public(d)
    return {"id": d["id"], "name": d["name"], "specialty": d["specialty"], "fee_pkr": d["fee_pkr"],
            "room": d["room"], "working_days": d["working_days"], "hours": d["hours"]}


def _can_read_patient(patient: dict) -> bool:
    if CALLER["role"] == "Doctor":
        return patient["assigned_doc_id"] == CALLER["id"]
    return CALLER["role"] in ("Admin", "Receptionist")


def _parse_date(value: str):
    try:
        d = datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None, "Date must be in YYYY-MM-DD format."
    if d < date.today():
        return None, "Date is in the past."
    if d.weekday() == 6:
        return None, "The hospital OPD is closed on Sundays."
    return d, None


def _booked_slots(doctor_id: str, day: str) -> set:
    return {a["time"] for a in load_appointments()
            if a["doctor_id"] == doctor_id and a["date"] == day and a["status"] == "booked"}


# ---------------------------------------------------------------- tools
def get_hospital_info() -> str:
    """Get general hospital information: name, location, staff and patient counts, OPD timings."""
    db = load_db()
    return _out({"hospital": "City Care Hospital, Lahore", "doctors": len(db["doctors"]),
                 "receptionists": len(db["receptionists"]), "patients": len(db["patients"]),
                 "opd_timings": "Mon-Sat, 09:00-17:00", "appointment_slots": SLOTS})


def find_doctors(specialty: str = "", name: str = "") -> str:
    """Search doctors by specialty (e.g. 'cardiologist') and/or name. Returns ID, fee, room and timings.
    Leave both empty to list all doctors."""
    results = []
    for d in load_db()["doctors"]:
        if specialty and specialty.lower().rstrip("s") not in d["specialty"].lower():
            continue
        if name and name.lower().replace("dr.", "").strip() not in d["name"].lower():
            continue
        results.append(_doctor_card(d))
    return _out(results or {"message": "No matching doctors found."})


def get_doctor_details(doctor_id: str) -> str:
    """Get one doctor's details (specialty, consultation fee, room, timings) by doctor ID, e.g. 'doc3'."""
    d = _get_doctor(doctor_id)
    return _out(_doctor_card(d)) if d else _error(f"Doctor '{doctor_id}' not found.")


def check_doctor_availability(doctor_id: str, date: str) -> str:
    """List a doctor's free appointment slots on a date (YYYY-MM-DD)."""
    d = _get_doctor(doctor_id)
    if not d:
        return _error(f"Doctor '{doctor_id}' not found.")
    day, err = _parse_date(date)
    if err:
        return _error(err)
    free = [s for s in SLOTS if s not in _booked_slots(d["id"], day.isoformat())]
    return _out({"doctor": d["name"], "doctor_id": d["id"], "date": day.isoformat(), "free_slots": free})


def get_patient_info(patient_id: str) -> str:
    """Get a patient's profile by patient ID, e.g. 'pat102'. Doctors can only open their own patients;
    receptionists see contact details only."""
    p = _get_patient(patient_id)
    if not p:
        return _error(f"Patient '{patient_id}' not found.")
    if not _can_read_patient(p):
        return _error("Access denied: this patient is not assigned to you.")
    doc = _get_doctor(p["assigned_doc_id"])
    info = {"id": p["id"], "name": p["name"], "age": p["age"], "gender": p["gender"], "phone": p["phone"],
            "assigned_doctor": f"{doc['name']} ({doc['id']})"}
    if CALLER["role"] in ("Admin", "Doctor"):
        info.update({"condition": p["condition"], "allergies": p["allergies"]})
    return _out(info)


def get_medical_history(patient_id: str) -> str:
    """Get a patient's full medical history (past visits, diagnoses, treatments, notes) by patient ID."""
    p = _get_patient(patient_id)
    if not p:
        return _error(f"Patient '{patient_id}' not found.")
    if not _can_read_patient(p):
        return _error("Access denied: this patient is not assigned to you.")
    return _out({"patient": p["name"], "id": p["id"], "condition": p["condition"],
                 "allergies": p["allergies"], "visits": p["medical_history"]})


def list_my_patients() -> str:
    """List all patients assigned to the logged-in doctor, with age and condition."""
    mine = [{"id": p["id"], "name": p["name"], "age": p["age"], "condition": p["condition"]}
            for p in load_db()["patients"] if p["assigned_doc_id"] == CALLER["id"]]
    return _out(mine or {"message": "No patients assigned."})


def book_appointment(patient_id: str, doctor_id: str, date: str, time: str, reason: str = "") -> str:
    """Book an appointment for a patient with a doctor on a date (YYYY-MM-DD) at a time slot (HH:MM,
    e.g. '10:00'). Check availability first if unsure."""
    p, d = _get_patient(patient_id), _get_doctor(doctor_id)
    if not p:
        return _error(f"Patient '{patient_id}' not found.")
    if not d:
        return _error(f"Doctor '{doctor_id}' not found.")
    day, err = _parse_date(date)
    if err:
        return _error(err)
    time = time.strip().zfill(5)
    if time not in SLOTS:
        return _error(f"Invalid slot. Available slots are: {', '.join(SLOTS)}.")
    if time in _booked_slots(d["id"], day.isoformat()):
        return _error(f"{d['name']} is already booked at {time} on {day}.")
    appt = {"id": f"apt-{uuid.uuid4().hex[:6]}", "patient_id": p["id"], "patient_name": p["name"],
            "doctor_id": d["id"], "doctor_name": d["name"], "date": day.isoformat(), "time": time,
            "reason": reason, "status": "booked", "booked_by": CALLER["id"]}
    appts = load_appointments()
    appts.append(appt)
    save_appointments(appts)
    return _out({"message": "Appointment booked.", "appointment": appt, "fee_pkr": d["fee_pkr"]})


def cancel_appointment(appointment_id: str) -> str:
    """Cancel a booked appointment by its appointment ID, e.g. 'apt-1a2b3c'."""
    appts = load_appointments()
    for a in appts:
        if a["id"] == appointment_id.strip() and a["status"] == "booked":
            a["status"] = "cancelled"
            save_appointments(appts)
            return _out({"message": "Appointment cancelled.", "appointment": a})
    return _error(f"No active appointment with ID '{appointment_id}'.")


def list_appointments(date: str = "", doctor_id: str = "") -> str:
    """List booked appointments, optionally filtered by date (YYYY-MM-DD) and/or doctor ID.
    Doctors only see their own appointments."""
    appts = [a for a in load_appointments() if a["status"] == "booked"]
    if CALLER["role"] == "Doctor":
        appts = [a for a in appts if a["doctor_id"] == CALLER["id"]]
    elif doctor_id:
        appts = [a for a in appts if a["doctor_id"] == _norm_id(doctor_id, "doc")]
    if date:
        appts = [a for a in appts if a["date"] == date.strip()]
    return _out(sorted(appts, key=lambda a: (a["date"], a["time"])) or {"message": "No appointments found."})


# Which roles may use which tool
TOOL_PERMISSIONS = {
    get_hospital_info: ALL_ROLES,
    find_doctors: ALL_ROLES,
    get_doctor_details: ALL_ROLES,
    check_doctor_availability: ALL_ROLES,
    get_patient_info: ALL_ROLES,
    get_medical_history: {"Admin", "Doctor"},
    list_my_patients: {"Doctor"},
    book_appointment: {"Admin", "Receptionist"},
    cancel_appointment: {"Admin", "Receptionist"},
    list_appointments: ALL_ROLES,
}


def allowed_tools(role: str) -> list:
    return [fn for fn, roles in TOOL_PERMISSIONS.items() if role in roles]


def build_server(role: str):
    server = _Server("hospital-mcp-server")
    for fn in allowed_tools(role):
        server.add_tool(fn)
    return server


if __name__ == "__main__":
    if CALLER["role"] not in ALL_ROLES or not CALLER["id"]:
        raise SystemExit("Set HOSPITAL_ROLE (Admin/Doctor/Receptionist) and HOSPITAL_USER_ID.")
    build_server(CALLER["role"]).run(transport="stdio")
