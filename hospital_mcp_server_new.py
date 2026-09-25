from mcp.server.fastmcp import FastMCP
import json
import sys
import re

sys.stdout.reconfigure(line_buffering=True)

mcp = FastMCP("HospitalManagementServer")

DOCTORS = [
    {"id": f"D{i:02d}", "name": f"Dr. Specialist {i}", "specialty": "Cardiology" if i%2==0 else "Neurology", "fee": 2500 + (i*100), "slots": "10:00 AM - 02:00 PM"}
    for i in range(1, 21)
]

PATIENTS = [
    {
        "id": f"P{i}",
        "name": f"Patient Name {i}",
        "age": 20 + (i % 50),
        "condition": "Hypertension" if i % 3 == 0 else "Diabetes Type 2" if i % 2 == 0 else "General Checkup",
        "history": f"Routine checkup done for P{i}. Prescribed medication adjustment. Vitals stable."
    }
    for i in range(101, 201)
]

GUIDELINES = [
    {"topic": "Emergency", "content": "For critical emergencies, immediately route patient to ER Bay 3, notify Dr. Jamil (Head of ER), and trigger trauma protocol code blue."},
    {"topic": "Billing & Insurance", "content": "All standard consultations require advance payment at reception. Panel insurance cards are accepted at counter 4."}
]

@mcp.tool()
def get_doctor_info(specialty: str = None) -> str:
    """Fetch doctor details, fees, and consultation slots. Can filter by specialty."""
    if specialty:
        filtered = [d for d in DOCTORS if specialty.lower() in d["specialty"].lower()]
        return json.dumps(filtered, indent=2)
    return json.dumps(DOCTORS[:15], indent=2)

@mcp.tool()
def get_patient_record(patient_query: str) -> str:
    """Securely fetch confidential medical history for one or multiple patients. 
    Accepts a single ID (e.g. 'P105'), a comma-separated list (e.g. 'P105, P108'), or a range (e.g. 'P105 to P145')."""
    patient_query = patient_query.strip()
    
    # Check if it's a range like "P105 to P145" or "P105-P145"
    range_match = re.search(r'P(\d+)\s*(?:to|-)\s*P(\d+)', patient_query, re.IGNORECASE)
    if range_match:
        start_id = int(range_match.group(1))
        end_id = int(range_match.group(2))
        matched_patients = [p for p in PATIENTS if start_id <= int(p["id"][1:]) <= end_id]
        if matched_patients:
            return json.dumps(matched_patients, indent=2)
        return json.dumps({"error": f"No patients found in range {patient_query}"})
    
    # Check for multiple comma-separated IDs
    if ',' in patient_query or ' ' in patient_query:
        ids = [i.strip().upper() for i in re.split(r'[\s,]+', patient_query) if i.strip()]
        matched_patients = [p for p in PATIENTS if p["id"] in ids]
        if matched_patients:
            return json.dumps(matched_patients, indent=2)
        return json.dumps({"error": f"None of the requested patient IDs {ids} were found."})
    
    # Single ID lookup
    single_id = patient_query.upper()
    for p in PATIENTS:
        if p["id"] == single_id:
            return json.dumps(p, indent=2)
            
    return json.dumps({"error": f"Patient ID {single_id} not found."})

@mcp.tool()
def search_hospital_guidelines(query: str) -> str:
    """Search hospital policies, emergency protocols, and billing rules."""
    return json.dumps(GUIDELINES, indent=2)

if __name__ == "__main__":
    mcp.run()