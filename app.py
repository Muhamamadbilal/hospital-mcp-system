"""Streamlit front end: login, role-based dashboards and the AI agent chat."""
import pandas as pd
import streamlit as st

from agent import MODEL, ask
from data import authenticate, load_appointments, load_db, public

st.set_page_config(page_title="Agentic Hospital Assistant", page_icon="🏥", layout="wide")

for key, default in {"user": None, "role": None, "messages": []}.items():
    st.session_state.setdefault(key, default)

# ------------------------------------------------------------------ login
if not st.session_state.user:
    st.title("🏥 City Care Hospital — Staff Login")
    role = st.selectbox("Role", ["Doctor", "Receptionist", "Admin"])
    user_id = st.text_input("User ID", placeholder={"Doctor": "doc1", "Receptionist": "rec1", "Admin": "admin"}[role])
    password = st.text_input("Password", type="password")
    if st.button("Log in", type="primary"):
        if authenticate(role, user_id, password):
            st.session_state.update(user=user_id.strip().lower(), role=role, messages=[])
            st.rerun()
        st.error("Invalid ID or password.")
    st.caption("Demo accounts: doc1–doc20, rec1–rec5, admin · password: Demo@123")
    st.stop()

role, user = st.session_state.role, st.session_state.user
db = load_db()

with st.sidebar:
    st.subheader(f"👤 {role}: {user}")
    st.caption(f"Model: {MODEL} (Ollama) · Tools via MCP")
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()
    if st.button("Log out"):
        st.session_state.update(user=None, role=None, messages=[])
        st.rerun()

# ------------------------------------------------------------------ role panels
chat_col, panel_col = st.columns([1.3, 1])

with panel_col:
    if role == "Doctor":
        me = next(d for d in db["doctors"] if d["id"] == user)
        st.subheader(f"🩺 {me['name']}")
        st.caption(f"{me['specialty']} · PKR {me['fee_pkr']:,} · {me['room']}")
        mine = pd.DataFrame([p for p in db["patients"] if p["assigned_doc_id"] == user])
        st.markdown(f"**My patients ({len(mine)})**")
        if not mine.empty:
            st.dataframe(mine[["id", "name", "age", "condition"]], hide_index=True)
        appts = [a for a in load_appointments() if a["doctor_id"] == user and a["status"] == "booked"]
        st.markdown(f"**My appointments ({len(appts)})**")
        if appts:
            st.dataframe(pd.DataFrame(appts)[["date", "time", "patient_name", "reason"]], hide_index=True)

    elif role == "Receptionist":
        st.subheader("🏢 Front desk")
        docs = pd.DataFrame([public(d) for d in db["doctors"]])
        st.dataframe(docs[["id", "name", "specialty", "fee_pkr", "room"]], hide_index=True)
        appts = [a for a in load_appointments() if a["status"] == "booked"]
        st.markdown(f"**Booked appointments ({len(appts)})**")
        if appts:
            st.dataframe(pd.DataFrame(appts)[["id", "date", "time", "patient_name", "doctor_name"]], hide_index=True)

    else:
        st.subheader("👑 Administration")
        t1, t2, t3, t4 = st.tabs(["Doctors", "Patients", "Receptionists", "Appointments"])
        t1.dataframe(pd.DataFrame([public(d) for d in db["doctors"]]), hide_index=True)
        t2.dataframe(pd.DataFrame(db["patients"]).drop(columns=["medical_history"]), hide_index=True)
        t3.dataframe(pd.DataFrame([public(r) for r in db["receptionists"]]), hide_index=True)
        t4.dataframe(pd.DataFrame(load_appointments()), hide_index=True)

# ------------------------------------------------------------------ agent chat
with chat_col:
    st.subheader("🤖 Hospital AI Agent")
    examples = {
        "Doctor": "e.g. “Summarise the medical history of my patient pat150”",
        "Receptionist": "e.g. “Book pat120 with a cardiologist tomorrow at 10:00”",
        "Admin": "e.g. “Which doctors are free on Friday afternoon?”",
    }
    st.caption(examples[role])

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            for call in m.get("tool_calls", []):
                with st.expander(f"🔧 {call['tool']}({', '.join(f'{k}={v}' for k, v in call['arguments'].items())})"):
                    st.code(call["result"], language="json")

    if prompt := st.chat_input("Ask the agent..."):
        history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.spinner("Agent is choosing tools..."):
            try:
                out = ask(prompt, role, user, history)
                reply = f"{out['answer']}\n\n<sub>{len(out['tool_calls'])} tool call(s) · {out['latency_s']} s</sub>"
                st.session_state.messages.append({"role": "assistant", "content": reply, "tool_calls": out["tool_calls"]})
            except Exception as exc:  # e.g. Ollama not running
                st.session_state.messages.append({"role": "assistant", "content": f"⚠️ Agent error: {exc}\n\n"
                                                  f"Is Ollama running with `{MODEL}` pulled?"})
        st.rerun()
