import streamlit as st
import pandas as pd
from hospital_mcp_server_new import HospitalMCPServer, db

# Page Configuration
st.set_page_config(
    page_title="Agentic Hospital Management System",
    page_icon="🏥",
    layout="wide"
)

# ---------------------------------------------------------
# AUTHENTICATION (Role-Based Access Control - Clean Login)
# ---------------------------------------------------------
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
    st.session_state.role = None
    st.session_state.username = None

if not st.session_state.authenticated:
    st.title("🔐 Hospital Management System - Portal Login")
    
    role = st.selectbox("Select Role", ["Select Role...", "Admin", "Receptionist", "Doctor"])
    
    if role == "Admin":
        u_id = st.text_input("Admin ID")
        pwd = st.text_input("Password", type="password")
        if st.button("Login as Admin"):
            if u_id == "admin" and pwd == "password123":
                st.session_state.authenticated = True
                st.session_state.role = "Admin"
                st.session_state.username = u_id
                st.rerun()
            else:
                st.error("Invalid Admin Credentials!")

    elif role == "Receptionist":
        u_id = st.text_input("Receptionist ID")
        pwd = st.text_input("Password", type="password")
        if st.button("Login as Receptionist"):
            valid_rec_ids = [r["id"] for r in db["receptionists"]]
            if u_id in valid_rec_ids and pwd == "password123":
                st.session_state.authenticated = True
                st.session_state.role = "Receptionist"
                st.session_state.username = u_id
                st.rerun()
            else:
                st.error("Invalid Receptionist ID or Password!")

    elif role == "Doctor":
        u_id = st.text_input("Doctor ID")
        pwd = st.text_input("Password", type="password")
        if st.button("Login as Doctor"):
            valid_doc_ids = [d["id"] for d in db["doctors"]]
            if u_id in valid_doc_ids and pwd == "password123":
                st.session_state.authenticated = True
                st.session_state.role = "Doctor"
                st.session_state.username = u_id
                st.rerun()
            else:
                st.error("Invalid Doctor ID or Password!")
                
    st.stop()

# ---------------------------------------------------------
# MAIN DASHBOARD INTERFACE
# ---------------------------------------------------------
st.sidebar.title(f"👤 Portal: {st.session_state.role.upper()}")
st.sidebar.write(f"Logged in as: **{st.session_state.username}**")
if st.sidebar.button("Logout"):
    st.session_state.authenticated = False
    st.session_state.role = None
    st.session_state.username = None
    st.rerun()

# ---------------------------------------------------------
# ADMIN VIEW (Universal Master Access)
# ---------------------------------------------------------
if st.session_state.role == "Admin":
    st.title("👑 System Administrator Portal - Universal Master Control")
    st.markdown("Full administrative access to all 20 Doctors, 100 Patients, and 5 Receptionists.")
    
    tab1, tab2, tab3 = st.tabs(["🩺 All Doctors (20)", "👥 All Patients (100)", "🏢 Receptionists (5) & System"])
    
    with tab1:
        st.subheader("Master Doctors Directory")
        st.dataframe(pd.DataFrame(db["doctors"]), use_container_width=True)
        
    with tab2:
        st.subheader("Master Patients Database")
        st.dataframe(pd.DataFrame(db["patients"]), use_container_width=True)
        
    with tab3:
        st.subheader("Receptionist Staff")
        st.dataframe(pd.DataFrame(db["receptionists"]), use_container_width=True)
        st.success(f"💡 **System Status:** {HospitalMCPServer.get_hospital_info()}")

# ---------------------------------------------------------
# RECEPTIONIST VIEW
# ---------------------------------------------------------
elif st.session_state.role == "Receptionist":
    st.title("🏥 Receptionist Dashboard - Hospital Info & Fee Portal")
    st.markdown("Restricted access to 20 doctor fees and quick ID lookups.")
    
    tab1, tab2 = st.tabs(["💰 Doctors Fees & Info", "🔍 Quick ID Lookups"])
    
    with tab1:
        st.subheader("Consultancy Fee Structure (All 20 Doctors)")
        df_docs = pd.DataFrame(db["doctors"])[["id", "name", "specialty", "fee", "room", "schedule"]]
        st.dataframe(df_docs, use_container_width=True)
        
    with tab2:
        st.subheader("Interactive Record Lookup Buttons")
        col1, col2 = st.columns(2)
        with col1:
            doc_input = st.text_input("Enter Doctor ID:")
            if st.button("Fetch Doctor Details"):
                if doc_input:
                    st.success(HospitalMCPServer.get_doctor_fee(doc_input))
                else:
                    st.warning("Enter Doctor ID.")
        with col2:
            pat_input = st.text_input("Enter Patient ID:")
            if st.button("Fetch Patient Details"):
                if pat_input:
                    st.info(HospitalMCPServer.get_patient_info(pat_input))
                else:
                    st.warning("Enter Patient ID.")

# ---------------------------------------------------------
# DOCTOR VIEW (AI Agent Enabled + My Patients Panel)
# ---------------------------------------------------------
elif st.session_state.role == "Doctor":
    current_doc = next((d for d in db["doctors"] if d["id"] == st.session_state.username), None)
    
    st.title(f"🩺 Doctor Portal - Welcome, {current_doc['name']}")
    st.markdown(f"**Specialty:** {current_doc['specialty']} | **Consultancy Fee:** {current_doc['fee']} | **Room:** {current_doc['room']}")
    
    st.divider()
    
    col_chat, col_mypats = st.columns([1.3, 1])
    
    with col_mypats:
        st.subheader(f"📋 My Checked Patients")
        my_patients = HospitalMCPServer.get_patients_for_doctor(current_doc['id'])
        if my_patients:
            df_my_pats = pd.DataFrame(my_patients)[["id", "name", "age", "condition"]]
            st.dataframe(df_my_pats, use_container_width=True)
            st.caption(f"Total Assigned Patients: {len(my_patients)}")
        else:
            st.info("No patients currently assigned.")
            
    with col_chat:
        st.subheader("🤖 Agentic Assistant (Llama 3 & MCP)")
        if "messages" not in st.session_state:
            st.session_state.messages = []

        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        if prompt := st.chat_input("Ask AI Agent..."):
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant"):
                with st.spinner("Agent querying MCP Server & reasoning..."):
                    mcp_context = HospitalMCPServer.search_query(prompt, doc_id=current_doc['id'])
                    response_text = f"**MCP Server Data Retrieved:**\n{mcp_context}\n\n*Securely processed for {current_doc['name']}.*"
                    st.markdown(response_text)
                    st.session_state.messages.append({"role": "assistant", "content": response_text})