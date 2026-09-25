import os
import json
import random

DATABASE_FILE = "hospital_knowledge.txt"

def generate_strict_hospital_data():
    specialties = ["Cardiologist", "Neurologist", "Orthopedic", "Pediatrician", "Dermatologist", "General Surgeon", "Gynecologist", "Ophthalmologist", "ENT Specialist", "Psychiatrist"]
    first_names = ["Ahmed", "Ayesha", "Usman", "Sana", "Bilal", "Fatima", "Ali", "Zainab", "Hassan", "Amina", "Hamza", "Maryam", "Omar", "Hira", "Tariq", "Nida", "Imran", "Khadija", "Saad", "Sadia"]
    last_names = ["Khan", "Malik", "Tariq", "Mehmood", "Butt", "Chaudhry", "Ali", "Sheikh", "Qureshi", "Awan", "Raza", "Siddiqui", "Farooq", "Baig", "Ejaz"]
    conditions = ["High Blood Pressure", "Chronic Migraine", "Knee Joint Pain", "Type 2 Diabetes", "Asthma", "Skin Allergy", "Gastric Ulcer", "Anxiety Disorder", "Viral Fever", "Backache"]

    admins = [
        {"id": "admin", "name": "System Administrator", "role": "SuperAdmin"}
    ]

    # Exactly 20 Doctors
    doctors = []
    for i in range(1, 21):
        doc_id = f"doc{i}"
        name = f"Dr. {random.choice(first_names)} {random.choice(last_names)}"
        spec = specialties[(i - 1) % len(specialties)]
        fee = f"PKR {random.randint(20, 55) * 100:,}"
        room = f"Room {100 + i}"
        schedule = "Mon-Sat (9 AM - 4 PM)"
        doctors.append({"id": doc_id, "name": name, "specialty": spec, "fee": fee, "room": room, "schedule": schedule})

    # Exactly 5 Receptionists
    receptionists = []
    for i in range(1, 6):
        rec_id = f"rec{i}"
        name = f"Receptionist {random.choice(first_names)}"
        receptionists.append({"id": rec_id, "name": name, "shift": "Morning" if i % 2 != 0 else "Evening"})

    # Exactly 100 Patients (pat101 to pat200) mapped to specific doctors
    patients = []
    for i in range(101, 201):
        pat_id = f"pat{i}"
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        age = random.randint(18, 75)
        condition = random.choice(conditions)
        assigned_doc = random.choice(doctors)
        patients.append({
            "id": pat_id, 
            "name": name, 
            "age": age, 
            "condition": condition, 
            "assigned_doc_id": assigned_doc["id"],
            "assigned_doc_name": assigned_doc["name"]
        })

    return {
        "admins": admins,
        "doctors": doctors,
        "receptionists": receptionists,
        "patients": patients
    }

def load_database():
    fresh_data = generate_strict_hospital_data()
    with open(DATABASE_FILE, "w") as f:
        json.dump(fresh_data, f, indent=4)
    return fresh_data

db = load_database()

class HospitalMCPServer:
    """MCP Server strictly managing 1 Admin, 20 Doctors, 5 Receptionists, and 100 Patients."""
    
    @staticmethod
    def get_hospital_info():
        return f"City Care Hospital, Lahore. Active Status: {len(db['admins'])} Admin, {len(db['doctors'])} Doctors, {len(db['receptionists'])} Receptionists, {len(db['patients'])} Patients."

    @staticmethod
    def get_doctor_fee(doc_id):
        for doc in db["doctors"]:
            if doc["id"].lower() == doc_id.lower():
                return f"Doctor: {doc['name']} ({doc['specialty']}) | Consultancy Fee: {doc['fee']} | Room: {doc['room']} | Timing: {doc['schedule']}"
        return "Doctor ID not found in system."

    @staticmethod
    def get_patient_info(pat_id):
        for pat in db["patients"]:
            if pat["id"].lower() == pat_id.lower():
                return f"Patient ID: {pat['id']} | Name: {pat['name']} | Age: {pat['age']} | Condition: {pat['condition']} | Assigned Doctor: {pat['assigned_doc_name']}"
        return "Patient ID not found in system."

    @staticmethod
    def get_patients_for_doctor(doc_id):
        return [pat for pat in db["patients"] if pat["assigned_doc_id"].lower() == doc_id.lower()]

    @staticmethod
    def search_query(query_text, doc_id=None):
        query_text = query_text.lower()
        results = []
        if "fee" in query_text or "doctor" in query_text or "doc" in query_text:
            for doc in db["doctors"]:
                if doc['id'] in query_text or doc['name'].lower() in query_text or doc['specialty'].lower() in query_text:
                    results.append(f"{doc['id']}: {doc['name']} ({doc['specialty']}) Fee: {doc['fee']}")
        if "patient" in query_text or "pat" in query_text:
            target_patients = HospitalMCPServer.get_patients_for_doctor(doc_id) if doc_id else db["patients"]
            for pat in target_patients:
                if pat['id'] in query_text or pat['name'].lower() in query_text or "my patients" in query_text:
                    results.append(f"Patient {pat['name']} (ID: {pat['id']}) - Condition: {pat['condition']}")
        if not results:
            results.append(HospitalMCPServer.get_hospital_info())
        return "\n".join(results)