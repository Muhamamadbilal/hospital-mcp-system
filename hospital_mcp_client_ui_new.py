import streamlit as st
import asyncio
import json
import sys
import os
from langchain_ollama import ChatOllama
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

st.set_page_config(page_title="Secure Hospital System (LAN + Buttons)", page_icon="🏥", layout="wide")

st.markdown("""
    <style>
    .stApp { background-color: #05080a; color: #8be0ff; }
    h1, h2, h3 { color: #8be0ff !important; }
    .stTextInput input, .stTextArea textarea { background-color: #101725; color: #8be0ff; border: 1px solid #8be0ff; }
    .stButton button { width: 100%; border-radius: 8px; font-weight: bold; background-color: #101725; color: #8be0ff; border: 1px solid #8be0ff; }
    .stButton button:hover { background-color: #1f2b45; color: #ffffff; }
    </style>
""", unsafe_allow_html=True)

# --- HARDCODED USERS & ROLES ---
USERS = {
    "dr_bilal": {"password": "doc123", "role": "doctor", "name": "Dr. Bilal"},
    "sara_rec": {"password": "rec123", "role": "receptionist", "name": "Sara (Reception)"}
}

# --- AUTHENTICATION STATE ---
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
    st.session_state.username = ""
    st.session_state.role = ""
    st.session_state.name = ""

if not st.session_state.authenticated:
    st.title("🔐 Hospital System Login")
    st.markdown("Apna username aur password darj karein:")
    
    with st.form("login_form"):
        username_input = st.text_input("Username")
        password_input = st.text_input("Password", type="password")
        submit_btn = st.form_submit_button("Login")
        
        if submit_btn:
            if username_input in USERS and USERS[username_input]["password"] == password_input:
                st.session_state.authenticated = True
                st.session_state.username = username_input
                st.session_state.role = USERS[username_input]["role"]
                st.session_state.name = USERS[username_input]["name"]
                st.rerun()
            else:
                st.error("Ghalat Username ya Password!")
    st.stop()

# --- BACKEND MCP EXECUTION FUNCTION ---
async def execute_query_backend(user_query: str, user_role: str):
    server_script = os.path.abspath("hospital_mcp_server_new.py")
    
    if not os.path.exists(server_script):
        return f"Engineering Error: Server script not found at {server_script}"

    # Role-based check
    query_lower = user_query.lower()
    if user_role == "receptionist" and any(k in query_lower for k in ["patient", "history", "p101", "p105", "p145", "medical record"]):
        return "❌ **Access Denied:** Aap receptionist hain, is liye confidential patient medical records dekhne ki ijazat nahi hai."

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[server_script],
        env={**os.environ, "PYTHONUNBUFFERED": "1"}
    )
    
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            
            tools_response = await session.list_tools()
            tools_info = "\n".join([f"- {t.name}: {t.description}" for t in tools_response.tools])
            
            prompt = f"""
            You are an advanced enterprise AI hospital analytics agent.
            Available Tools & Descriptions:
            {tools_info}
            
            User Query: "{user_query}"
            User Role: {user_role}
            
            Strict Instructions:
            1. Evaluate if the query requests doctor info, patient records, or guidelines.
            2. For doctor info, use 'get_doctor_info'.
            3. For patient records, use 'get_patient_record' and pass the query string or range into `patient_query`.
            4. For hospital protocols, use 'search_hospital_guidelines'.
            5. Respond STRICTLY in this JSON format and nothing else:
               {{"tool": "tool_name", "arguments": {{"parameter_name": "value"}}}}
            6. If unrelated, respond strictly:
               {{"tool": "none", "response": "Your polite refusal message here"}}
            """
            
            ai_msg = ChatOllama(model="llama3", temperature=0.1).invoke(prompt)
            content = ai_msg.content.strip()
            
            try:
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                
                start_idx = content.find('{')
                end_idx = content.rfind('}')
                
                if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                    json_str = content[start_idx:end_idx+1]
                    action = json.loads(json_str)
                else:
                    action = json.loads(content)
            except Exception as parse_err:
                return f"AI Parsing Error: {content}"
            
            if action.get("tool") == "none":
                return action.get("response")
            
            tool_name = action.get("tool")
            tool_args = action.get("arguments", {})
            
            result = await session.call_tool(tool_name, tool_args)
            if result.content and hasattr(result.content[0], 'text'):
                return result.content[0].text
            return str(result.content)

# --- UI MAIN LAYOUT ---
st.title(f"🏥 Hospital Dashboard — {st.session_state.name} ({st.session_state.role.upper()})")

if st.sidebar.button("🚪 Logout"):
    st.session_state.authenticated = False
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.markdown("### 🎛️ Quick Action Buttons (One-Click)")
st.sidebar.markdown("Receptionist ya staff ke liye asaan buttons:")

# Trigger variable for button clicks
selected_button_query = None

if st.sidebar.button("👨‍⚕️ Sab Doctors ki List Dekhein"):
    selected_button_query = "Show me all available doctors and their details"

if st.sidebar.button("💰 Doctors ki Fees Maloom Karein"):
    selected_button_query = "What are the doctor consultation fees and timings?"

if st.sidebar.button("📜 Hospital ke Rules / Guidelines"):
    selected_button_query = "What are the hospital guidelines and admission procedures?"

# Doctor specific extra buttons
if st.session_state.role == "doctor":
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 🩺 Doctor Special Controls")
    if st.sidebar.button("📁 Patient P105 ka Record Dekhein"):
        selected_button_query = "Get patient record for P105"
    if st.sidebar.button("📁 Patient P145 ka Record Dekhein"):
        selected_button_query = "Get patient record for P145"

# --- CHAT & BUTTON EXECUTION HANDLER ---
if "messages" not in st.session_state:
    st.session_state.messages = []

# If a button was clicked, treat it like a user message automatically
if selected_button_query:
    st.session_state.messages.append({"role": "user", "content": f"[Quick Button Clicked]: {selected_button_query}"})
    with st.spinner("Data nikaala ja raha hai..."):
        ans = asyncio.run(execute_query_backend(selected_button_query, st.session_state.role))
        st.session_state.messages.append({"role": "assistant", "content": ans})

# Render chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Standard text chat input for custom queries
if query := st.chat_input("Ya yahan par apna sawal likhein..."):
    st.session_state.messages.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    with st.chat_message("assistant"):
        with st.spinner("Processing..."):
            try:
                raw_response = asyncio.run(execute_query_backend(query, st.session_state.role))
            except Exception as e:
                raw_response = f"Error: {str(e)}"
            
            st.markdown(raw_response)
            st.session_state.messages.append({"role": "assistant", "content": raw_response})