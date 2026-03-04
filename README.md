# 📋 RSA — Requirement Specification Agent v3.0
### Powered by the Agents-to-Act-Like-Opus Thinking Framework

Senior BA · Maritime, Shipping & Enterprise ERP · Converts raw client feedback into development-ready specifications.

---

## ⚡ Quick Start

```bash
# Step 1 — one-time setup
python installer.py

# Step 2 — daily use (Windows)
run_rsa.bat

# Step 2 — daily use (macOS)
run_rsa.command        # double-click in Finder

# Step 2 — daily use (Linux)
bash run_rsa.sh
```

Opens at **http://localhost:8501**

---

## 🔧 What the Installer Does (8 Phases)

Run once. Re-run safe — each phase skips if already complete.

### Phase 1 · System Profiling
- CPU name, physical cores, clock speed
- Total RAM and available RAM
- Free disk space
- GPU model + VRAM (nvidia-smi / rocm-smi / wmic fallback)

### Phase 2 · Model Selection

| Hardware | Recommended Model | Size | Why |
|---|---|---|---|
| 4–7 GB RAM | `phi3.5:3.8b` | 2.2 GB | Only model that fits |
| 8–15 GB RAM | `mistral:7b` | 4.1 GB | Strong structured output |
| 16–31 GB RAM | `llama3.1:8b` | 4.7 GB | Well-rounded |
| **32+ GB RAM** ✅ | **`deepseek-r1:8b` ⭐** | **4.9 GB** | **Native `<think>` — ideal for RSA** |
| 32+ GB + 25 GB disk | `deepseek-r1:14b` | 9 GB | Deeper reasoning |
| GPU 16+ GB VRAM | `deepseek-r1:32b` | 20 GB | Maximum quality |

> **Dell i7 / 32 GB** → `deepseek-r1:8b` — CPU only, native thinking, fits in RAM.

### Phase 3 · Virtual Environment
Creates `rsa_venv/` next to `installer.py`. All packages install here — nothing touches system Python.

### Phase 4 · Python Dependencies
Installs `streamlit ≥ 1.35`, `requests ≥ 2.31`, `psutil ≥ 5.9` into the venv.

### Phase 5 · Ollama Setup
Installs Ollama if missing, starts the server, verifies it's reachable.

### Phase 6 · Model Download
Pulls the selected model with a real-time progress bar. Skips if already installed.

### Phase 7 · Configuration
Creates `~/.rsa_agent/config.json` (model, venv paths, features) and `memory.json`.

### Phase 8 · Launcher Script
Creates an OS-specific run file — no terminal needed after this point:

| OS | File | How to run |
|---|---|---|
| Windows | `run_rsa.bat` | Double-click or `run_rsa.bat` in cmd |
| macOS | `run_rsa.command` | Double-click in Finder |
| Linux | `run_rsa.sh` | `bash run_rsa.sh` or `./run_rsa.sh` |

Each script: detects and starts Ollama if not running, then launches Streamlit via the venv.

---

## 🤖 RSA Agent Features (v3.0)

### Layout — Three Columns

```
┌──────────────┬──────────────────┬──────────────────┐
│  Input       │  Agent Output    │  Clarification   │
│              │  + Streaming     │  Panel           │
├──────────────┴──────────────────┴──────────────────┤
│  Activity Log (full width)                         │
└────────────────────────────────────────────────────┘
```

---

### 📚 Knowledge Bank *(new in v3.0)*

Pre-load software and domain knowledge so RSA understands the system it is writing requirements for. Without this, RSA relies on its general Maritime/ERP training only.

**What to add:**
- Software overview (what the system does, what modules exist)
- Module descriptions (Cargo Management, Bunker, Stowage, Voyage, etc.)
- Key grids with exact column names and data types
- User role definitions (Chief Officer, Superintendent, Port Captain — what each can do)
- Business rules (calculation formulas, validation constraints)
- Integration points (which modules share data)

**How it works:**
- Managed from the sidebar → **Knowledge Bank** section
- Each entry has a **name** and **content** field
- Entries can be toggled active/inactive without deletion — inactive entries are excluded from the system prompt
- All active entries are injected into the system prompt as a structured `[KNOWLEDGE BASE]` block before every generation
- Stored in `~/.rsa_agent/knowledge_bank.json` — persists across sessions

**Example entry:**

> **Name:** Cargo Hold Grid
>
> **Content:** The Cargo Hold Grid is in the Stowage tab. Columns: Hold No (integer), Max Capacity (m³), Loaded (MT), Remaining Capacity (auto-calculated, read-only). Edited by Chief Officer only. Superintendent sees this grid in read-only mode.

---

### ⏳ Live Streaming + Progress Indicator *(new in v3.0)*

Generation is streamed token by token — no waiting for the full response before seeing output.

While generating:
- A pulsing dot confirms the model is working
- A **live token counter** shows tokens received so far
- **Elapsed time** updates in real time
- **Tokens per second** rate shows model throughput
- A **live preview box** shows the last ~900 characters of the raw output as it streams in, with a blinking cursor
- All buttons are disabled while generating to prevent double-submits
- The Clarification panel shows a waiting message

When complete, the streaming boxes clear and the final parsed specification renders.

---

### 📋 Clarification Panel *(upgraded in v3.0)*

RSA applies a **CRITICAL STOP RULE**: before drafting any specification, it evaluates five dimensions:

| Dimension | What it checks |
|---|---|
| Architectural | DB schema / business logic / UI-only? |
| Data Integrity | Affects Golden Record or historical data? |
| Permissions | Which user roles are affected? |
| Edge Cases | NULL / Zero / Negative / empty-state behaviour? |
| Isolation | Which grids or modules must remain untouched? |

If any dimension is unclear, RSA outputs numbered questions and stops. The Clarification Panel (right column) automatically:

1. Shows each extracted question in a numbered card
2. Provides a text area for your answers
3. Has an optional **Extra Context** field for additional information RSA should know
4. Sends your answers back as a follow-up turn in the same conversation

RSA will not draft until it has enough information to produce a correct specification.

---

### 📊 Activity Log *(new in v3.0)*

A full-width log panel at the bottom of the page shows every event during the session:

| Level | Icon | Colour | When used |
|---|---|---|---|
| `INFO` | ℹ | Blue | Routine events: session start, prompt built, model connected |
| `SUCCESS` | ✔ | Green | Positive outcomes: spec drafted, memory saved, KB entry added |
| `WARN` | ⚠ | Amber | Soft issues: clarification requested, no think block found, memory unreadable |
| `ERROR` | ✘ | Red | Hard failures: connection error, API error, timeout, unexpected exception |

**Features:**
- Newest entries shown first
- Keeps last 150 entries in the UI panel
- **Download Log** button exports the full session + historical log file (`~/.rsa_agent/rsa_agent.log`)
- **Clear Log** button clears the UI panel (does not delete the file)
- All events also written to disk log file with full timestamps

---

### 🧠 Thinking Protocol

Every generation runs through `DECOMPOSE → EXPLORE → CHALLENGE → SYNTHESIZE → VERIFY` before outputting. The `<think>` block is parsed from the response and shown in a collapsible **Agent Reasoning** expander. Toggle in sidebar.

`deepseek-r1` produces native `<think>` blocks. Other models are prompted to reason structurally via the system prompt.

---

### 🗃 Memory Retention

Entity definitions and session summaries persist in `~/.rsa_agent/memory.json` and are injected into every system prompt. RSA will not re-ask about entities it already knows. Stores last 50 sessions and 200 entities. Clear from sidebar anytime.

---

## 🔗 AI Backend Options

### Ollama (Local, Free, Private)
Default. All inference on your machine — no data leaves your laptop. The installer handles setup.

### Azure OpenAI (Copilot 365 / M365)
1. Azure Portal → Azure OpenAI → Keys and Endpoint → copy URL + Key 1
2. Azure AI Studio → Deployments → note deployment name
3. RSA sidebar → Azure OpenAI → fill in Endpoint, API Key, Deployment Name, API Version (`2024-02-01`)

Both backends use **streaming** — output appears token by token regardless of which backend is selected.

---

## 📁 File Structure

```
your-project-folder/
├── installer.py          ← Run once for setup
├── rsa_agent.py          ← Streamlit app (launched by run scripts)
├── README.md             ← This file
├── run_rsa.bat           ← Windows launcher
│   OR run_rsa.command    ← macOS launcher
│   OR run_rsa.sh         ← Linux launcher
└── rsa_venv/             ← Virtual environment (auto-created)

~/.rsa_agent/
├── config.json           ← Model, venv paths, feature flags
├── memory.json           ← Persistent entity + session memory
├── knowledge_bank.json   ← Software knowledge bank entries
└── rsa_agent.log         ← Full activity log file
```

---

## 🛠 Manual Install (fallback)

```bash
python -m venv rsa_venv
# Windows: rsa_venv\Scripts\activate
# Linux/macOS: source rsa_venv/bin/activate

pip install "streamlit>=1.35.0" "requests>=2.31.0" "psutil>=5.9.0"

# Install Ollama: https://ollama.com/download
ollama pull deepseek-r1:8b
ollama serve

streamlit run rsa_agent.py
```

---

## 💻 System Requirements

| Component | Minimum | Dell i7 / 32 GB |
|---|---|---|
| Python | 3.10+ | ✔ |
| RAM (deepseek-r1:8b) | 10 GB free | ✔ 32 GB total |
| Disk (model + venv) | 8 GB free | ✔ 20 GB free |
| OS | Windows 10/11, macOS, Linux | ✔ |
| GPU | Not required — CPU works | Bonus if present |
