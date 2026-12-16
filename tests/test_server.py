"""Unit tests for the MCP tools and access control (no LLM needed).   Run: pytest -q"""
import json
import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

os.environ["HOSPITAL_APPOINTMENTS_FILE"] = str(Path(tempfile.mkdtemp()) / "appts.json")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mcp_server as srv  # noqa: E402
from data import authenticate, load_db  # noqa: E402

DB = load_db()
OWN = next(p for p in DB["patients"] if p["assigned_doc_id"] == "doc3")
OTHER = next(p for p in DB["patients"] if p["assigned_doc_id"] != "doc3")


def as_user(role, uid):
    srv.CALLER.update(role=role, id=uid)


def weekday_ahead(n=2):
    d = date.today() + timedelta(days=n)
    return (d + timedelta(days=1) if d.weekday() == 6 else d).isoformat()


def test_data_is_stable():
    assert len(DB["doctors"]) == 20 and len(DB["receptionists"]) == 5 and len(DB["patients"]) == 100
    assert load_db()["patients"][0]["name"] == DB["patients"][0]["name"]


def test_passwords_hashed_and_login():
    assert "Demo@123" not in json.dumps(DB)
    assert authenticate("Doctor", "doc3", "Demo@123")
    assert not authenticate("Doctor", "doc3", "wrong")
    assert not authenticate("Admin", "doc3", "Demo@123")


def test_tools_per_role():
    names = lambda role: {f.__name__ for f in srv.allowed_tools(role)}  # noqa: E731
    assert len(srv.TOOL_PERMISSIONS) == 10 and len(names("Admin")) == 9
    assert "book_appointment" not in names("Doctor")
    assert "get_medical_history" not in names("Receptionist")
    assert "list_my_patients" in names("Doctor")


def test_doctor_sees_only_own_patients():
    as_user("Doctor", "doc3")
    assert OWN["name"] in srv.get_medical_history(OWN["id"])
    assert "Access denied" in srv.get_medical_history(OTHER["id"])
    assert "Access denied" in srv.get_patient_info(OTHER["id"])
    mine = json.loads(srv.list_my_patients())
    assert all(p["id"] in {x["id"] for x in DB["patients"] if x["assigned_doc_id"] == "doc3"} for p in mine)


def test_receptionist_gets_no_clinical_data():
    as_user("Receptionist", "rec1")
    info = json.loads(srv.get_patient_info(OWN["id"]))
    assert "condition" not in info and "phone" in info


def test_booking_flow():
    as_user("Receptionist", "rec1")
    day = weekday_ahead()
    assert "10:00" in json.loads(srv.check_doctor_availability("doc4", day))["free_slots"]
    booked = json.loads(srv.book_appointment("pat120", "doc4", day, "10:00", "follow-up"))
    assert booked["message"] == "Appointment booked."
    assert "already booked" in srv.book_appointment("pat121", "doc4", day, "10:00")
    assert "10:00" not in json.loads(srv.check_doctor_availability("doc4", day))["free_slots"]
    as_user("Doctor", "doc4")
    assert any(a["patient_id"] == "pat120" for a in json.loads(srv.list_appointments(day)))
    as_user("Receptionist", "rec1")
    assert "cancelled" in srv.cancel_appointment(booked["appointment"]["id"])


def test_input_validation():
    as_user("Receptionist", "rec1")
    assert "past" in srv.book_appointment("pat120", "doc4", "2020-01-01", "10:00")
    assert "Invalid slot" in srv.book_appointment("pat120", "doc4", weekday_ahead(), "13:00")
    assert "not found" in srv.get_doctor_details("doc99")
    assert json.loads(srv.get_doctor_details("3"))["id"] == "doc3"  # accepts bare numbers
