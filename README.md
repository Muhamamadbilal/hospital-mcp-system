# 🏥 Agentic Hospital Management System (MCP Architecture)

A production-ready, multi-role Agentic Hospital Management System built using a Client-Server Model Context Protocol (MCP) architecture, powered by Streamlit and Llama 3 AI integration.

## ✨ Key Features
- **Strict Role-Based Access Control (RBAC):**
  - 👑 **Admin Portal:** Universal master control with full visibility over all system resources.
  - 🩺 **Doctor Portals (20 Active):** Dedicated dashboard for each doctor (`doc1` to `doc20`) featuring an AI Agent assistant and a secure list of their specific checked patients.
  - 🏥 **Receptionist Portals (5 Active):** Fast consultancy fee lookup, doctor schedules, and interactive ID search tools (`rec1` to `rec5`).
- **Scalable Data Layer:** Pre-configured and locked database managing **20 Doctors, 5 Receptionists, and 100 Patients**.
- **Agentic AI Integration:** Powered by local MCP server logic and Llama 3 reasoning for natural language hospital queries.

## 🚀 How to Run
1. Clone the repository:
   ```bash
   git clone [https://github.com/Muhamamadbilal/hospital_mcp_system.git](https://github.com/Muhamamadbilal/hospital_mcp_system.git)
   cd hospital_mcp_system