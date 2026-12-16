"""Synthetic hospital data layer.

Data is generated once with a fixed random seed and saved to JSON, so names, fees
and IDs stay the same across restarts. Appointments are stored in a separate file
so bookings made by the agent persist.
"""
import hashlib
import json
import os
import random
from datetime import date, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_FILE = BASE_DIR / "hospital_db.json"
APPOINTMENTS_FILE = Path(os.environ.get("HOSPITAL_APPOINTMENTS_FILE", BASE_DIR / "appointments.json"))

SEED = 42
DEMO_PASSWORD = "Demo@123"  # demo only; stored as salted PBKDF2 hashes, never in plain text

SPECIALTIES = ["Cardiologist", "Neurologist", "Orthopedic", "Pediatrician", "Dermatologist",
               "General Surgeon", "Gynecologist", "Ophthalmologist", "ENT Specialist", "Psychiatrist"]
FIRST_NAMES = ["Ahmed", "Ayesha", "Usman", "Sana", "Bilal", "Fatima", "Ali", "Zainab", "Hassan", "Amina",
               "Hamza", "Maryam", "Omar", "Hira", "Tariq", "Nida", "Imran", "Khadija", "Saad", "Sadia"]
LAST_NAMES = ["Khan", "Malik", "Tariq", "Mehmood", "Butt", "Chaudhry", "Ali", "Sheikh", "Qureshi",
              "Awan", "Raza", "Siddiqui", "Farooq", "Baig", "Ejaz"]
CONDITIONS = {
    "High Blood Pressure": ["Amlodipine 5 mg", "Low-salt diet"],
    "Chronic Migraine": ["Sumatriptan 50 mg", "Sleep hygiene plan"],
    "Knee Joint Pain": ["Physiotherapy", "Ibuprofen 400 mg"],
    "Type 2 Diabetes": ["Metformin 500 mg", "HbA1c every 3 months"],
    "Asthma": ["Salbutamol inhaler", "Avoid dust exposure"],
    "Skin Allergy": ["Cetirizine 10 mg", "Hydrocortisone cream"],
    "Gastric Ulcer": ["Omeprazole 20 mg", "Avoid NSAIDs"],
    "Anxiety Disorder": ["CBT sessions", "Sertraline 50 mg"],
    "Viral Fever": ["Paracetamol 500 mg", "Fluids and rest"],
    "Backache": ["Physiotherapy", "Posture correction"],
}
SLOTS = ["09:00", "10:00", "11:00", "12:00", "14:00", "15:00", "16:00"]


def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()


def _user_record(rng: random.Random) -> dict:
    salt = "%032x" % rng.getrandbits(128)
    return {"salt": salt, "password_hash": hash_password(DEMO_PASSWORD, salt)}


def generate_data() -> dict:
    rng = random.Random(SEED)

    admins = [{"id": "admin", "name": "System Administrator", **_user_record(rng)}]

    doctors = []
    for i in range(1, 21):
        doctors.append({
            "id": f"doc{i}",
            "name": f"Dr. {rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            "specialty": SPECIALTIES[(i - 1) % len(SPECIALTIES)],
            "fee_pkr": rng.randint(20, 55) * 100,
            "room": f"Room {100 + i}",
            "working_days": "Mon-Sat",
            "hours": "09:00-17:00",
            **_user_record(rng),
        })

    receptionists = []
    for i in range(1, 6):
        receptionists.append({
            "id": f"rec{i}",
            "name": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            "shift": "Morning" if i % 2 else "Evening",
            **_user_record(rng),
        })

    patients = []
    for i in range(101, 201):
        condition = rng.choice(list(CONDITIONS))
        doc = rng.choice(doctors)
        history = []
        for v in range(rng.randint(1, 3)):
            visit_day = date(2026, 1, 5) + timedelta(days=rng.randint(0, 300))
            history.append({
                "date": visit_day.isoformat(),
                "diagnosis": condition,
                "treatment": rng.choice(CONDITIONS[condition]),
                "notes": rng.choice(["Stable", "Improving", "Follow-up advised", "Needs review"]),
            })
        patients.append({
            "id": f"pat{i}",
            "name": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
            "age": rng.randint(18, 75),
            "gender": rng.choice(["Male", "Female"]),
            "phone": f"03{rng.randint(0, 4)}{rng.randint(1000000, 9999999)}",
            "condition": condition,
            "allergies": rng.choice(["None", "Penicillin", "Peanuts", "Dust", "Sulfa drugs"]),
            "assigned_doc_id": doc["id"],
            "medical_history": sorted(history, key=lambda h: h["date"]),
        })

    return {"admins": admins, "doctors": doctors, "receptionists": receptionists, "patients": patients}


def load_db() -> dict:
    """Load the database, creating it on first run."""
    if not DB_FILE.exists():
        DB_FILE.write_text(json.dumps(generate_data(), indent=2))
    return json.loads(DB_FILE.read_text())


def load_appointments() -> list:
    if not APPOINTMENTS_FILE.exists():
        return []
    return json.loads(APPOINTMENTS_FILE.read_text())


def save_appointments(appointments: list) -> None:
    tmp = APPOINTMENTS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(appointments, indent=2))
    os.replace(tmp, APPOINTMENTS_FILE)


def authenticate(role: str, user_id: str, password: str) -> bool:
    """Check a login against the salted password hashes."""
    table = {"Admin": "admins", "Doctor": "doctors", "Receptionist": "receptionists"}.get(role)
    if not table:
        return False
    user = next((u for u in load_db()[table] if u["id"].lower() == user_id.strip().lower()), None)
    return bool(user) and hash_password(password, user["salt"]) == user["password_hash"]


def public(record: dict) -> dict:
    """Remove credential fields before a record leaves the data layer."""
    return {k: v for k, v in record.items() if k not in ("salt", "password_hash")}
