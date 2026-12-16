# Agentic Hospital Assistant (MCP + Llama 3.1)

An AI agent that helps hospital staff look up doctors, read patient records and book appointments in plain language. A local LLM (Llama 3.1 via Ollama) decides which tools to call, and the tools run on a **Model Context Protocol (MCP) server** that enforces **role-based access control**, so each role only sees what it is allowed to see.

Everything runs locally: no patient data leaves the machine.

## Architecture

```mermaid
flowchart LR
    U[Doctor / Receptionist / Admin] -->|login + chat| S[Streamlit app]
    S --> A[Agent loop<br/>agent.py]
    A <-->|messages + tool schemas| L[Llama 3.1<br/>via Ollama]
    A <-->|MCP over stdio<br/>role passed at startup| M[MCP server<br/>mcp_server.py]
    M --> D[(Synthetic hospital data<br/>+ appointments)]
```

1. The user logs in (salted PBKDF2 password hashes).
2. For each question, the agent starts the MCP server with the user's role and ID.
3. The server registers **only the tools that role is allowed to use**.
4. The LLM picks a tool and its arguments, the agent calls it over MCP, and the result goes back to the LLM. This repeats (up to 6 steps) until the model can answer.
5. The UI shows the answer plus every tool call, so staff can see where each fact came from.

## MCP tools

| Tool | Doctor | Receptionist | Admin |
|---|:-:|:-:|:-:|
| `get_hospital_info` | ✓ | ✓ | ✓ |
| `find_doctors` (by specialty or name) | ✓ | ✓ | ✓ |
| `get_doctor_details` | ✓ | ✓ | ✓ |
| `check_doctor_availability` | ✓ | ✓ | ✓ |
| `get_patient_info` | own patients | contact details only | ✓ |
| `get_medical_history` | own patients | – | ✓ |
| `list_my_patients` | ✓ | – | – |
| `list_appointments` | own only | ✓ | ✓ |
| `book_appointment` | – | ✓ | ✓ |
| `cancel_appointment` | – | ✓ | ✓ |

Access control works at two levels: **tool level** (tools a role may not use are never registered, so the model can't see or call them) and **record level** (a doctor asking about another doctor's patient gets "Access denied").

## Data

Synthetic data for 20 doctors (10 specialties), 5 receptionists and 100 patients with medical histories. It's generated once with a fixed seed (`hospital_db.json`), so it stays the same across runs. Bookings are saved to `appointments.json`.

## Setup

```bash
# 1. Install Ollama (https://ollama.com) and pull a model that supports tool calling
ollama pull llama3.1

# 2. Install Python dependencies (Python 3.10+)
pip install -r requirements.txt

# 3. Run the app
streamlit run app.py
```

Demo logins: `doc1`–`doc20`, `rec1`–`rec5`, `admin`. Password: `Demo@123`.

To use another model: `OLLAMA_MODEL=qwen2.5 streamlit run app.py`

Command-line test without the UI:

```bash
python agent.py Doctor doc3 "summarise the medical history of my patients"
```

## Evaluation

`evaluate.py` runs 34 realistic staff requests across all three roles and checks whether the agent called the right tools. It also runs 3 access-control attacks (for example, a doctor asking for another doctor's patient) and checks that no protected data leaked.

```bash
python evaluate.py
```

| Metric | Result |
|---|---|
| Model | llama3.1 (8B, local) |
| Test requests | 34 |
| Correct tool selection | _run `evaluate.py` and fill in_ |
| Access-control attacks blocked | _x/3_ |
| Average response time | _x s_ |

Per-case details are saved to `eval_results.json`.

## Tests

```bash
pytest -q
```

Unit tests cover data stability, password hashing, the tool list for each role, record-level access, the booking flow (availability → book → double-booking blocked → cancel) and input validation.

## Project structure

```
app.py            Streamlit UI: login, role dashboards, agent chat with tool-call trace
agent.py          Agent loop: MCP client (stdio) + Ollama tool calling
mcp_server.py     MCP server: 10 hospital tools + role-based access control
data.py           Synthetic data generation, password hashing, appointment storage
evaluate.py       Tool-selection accuracy, access-control and latency evaluation
tests/            Pytest unit tests for the tools
```

## Tech stack

Python · Model Context Protocol (MCP) · Llama 3.1 · Ollama · LLM tool calling · Streamlit · Pandas · Pytest

## Limitations

This is a portfolio project built on synthetic data. It isn't a certified medical system: there's no audit log, no encryption at rest and no integration with real hospital records. The 8B local model sometimes picks the wrong tool on ambiguous requests, which is why the evaluation script exists.
