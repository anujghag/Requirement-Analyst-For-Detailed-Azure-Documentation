"""
RSA — Requirement Specification Agent v3.0
Powered by the Agents-to-Act-Like-Opus Thinking Framework

New in v3.0:
  • Knowledge Bank  — pre-load software/domain context so RSA knows your system
  • Streaming UI    — live token output with elapsed timer and tok/s indicator
  • Activity Log    — colour-coded INFO / WARN / ERROR / SUCCESS log panel + file
  • Clarification   — dedicated panel that extracts AI questions and accepts answers
"""

import streamlit as st
import requests
import json
import re
import time
import uuid
import logging
import traceback
from datetime import datetime
from pathlib import Path
from typing import Generator

# ══════════════════════════════════════════════════════════════════════════════
# PATHS & DIRS
# ══════════════════════════════════════════════════════════════════════════════
INSTALL_DIR = Path.home() / ".rsa_agent"
MEMORY_FILE = INSTALL_DIR / "memory.json"
CONFIG_FILE = INSTALL_DIR / "config.json"
KB_FILE     = INSTALL_DIR / "knowledge_bank.json"
LOG_FILE    = INSTALL_DIR / "rsa_agent.log"
INSTALL_DIR.mkdir(parents=True, exist_ok=True)

# ── File logger (always on, separate from UI log) ─────────────────────────────
_file_logger = logging.getLogger("rsa_agent")
_file_logger.setLevel(logging.DEBUG)
if not _file_logger.handlers:
    _fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    _fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    _file_logger.addHandler(_fh)

# ══════════════════════════════════════════════════════════════════════════════
# PAGE CONFIG
# ══════════════════════════════════════════════════════════════════════════════
st.set_page_config(
    page_title="RSA · Requirement Specification Agent",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ══════════════════════════════════════════════════════════════════════════════
# CSS
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@300;400;500;600&display=swap');

html, body, [class*="css"] { font-family: 'IBM Plex Sans', sans-serif; }
:root {
    --bg:      #1a1a1a; --surface: #252525; --border: #3a3a3a;
    --accent:  #da7756; --accent2: #7b9ebd; --warn:   #d4a843;
    --text:    #d4cfc9; --muted:   #7a7470; --success: #6daf7f;
    --think:   #9d8fbe; --kb:      #c97c4a; --err:    #c85f5f;
}
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 1.5rem 1.8rem 3rem 1.8rem; max-width: 1700px; }
.stApp { background: var(--bg); color: var(--text); }

[data-testid="stSidebar"] { background: var(--surface) !important; border-right: 1px solid var(--border); }
[data-testid="stSidebar"] * { color: var(--text) !important; }

/* ── Header ── */
.rsa-header { display:flex; align-items:center; gap:1rem; padding:.85rem 1.3rem;
    background:var(--surface); border:1px solid var(--border);
    border-left:4px solid var(--accent); border-radius:6px; margin-bottom:.9rem; }
.pill { font-family:'IBM Plex Mono',monospace; font-size:.57rem; font-weight:600;
    letter-spacing:.16em; padding:2px 8px; border-radius:3px; display:inline-block; margin-bottom:2px; }
.p-rsa { color:var(--accent); background:rgba(218,119,86,.10); border:1px solid rgba(218,119,86,.28); }
.p-fw  { color:var(--think);  background:rgba(157,143,190,.10); border:1px solid rgba(157,143,190,.28); }
.p-kb  { color:var(--kb);     background:rgba(201,124,74,.10); border:1px solid rgba(201,124,74,.28); }
.rsa-header h1 { font-size:1.1rem; font-weight:600; color:#fff; margin:0; }
.rsa-header p  { font-size:.72rem; color:var(--muted); margin:2px 0 0 0; }

/* ── Labels ── */
.lbl { font-family:'IBM Plex Mono',monospace; font-size:.59rem; letter-spacing:.2em;
    color:var(--muted); text-transform:uppercase; margin-bottom:.3rem; }

/* ── Inputs ── */
.stTextArea textarea { background:var(--surface) !important; border:1px solid var(--border) !important;
    border-radius:5px !important; color:var(--text) !important;
    font-size:.86rem !important; }
.stTextArea textarea:focus { border-color:var(--accent) !important; box-shadow:0 0 0 2px rgba(218,119,86,.15) !important; }
.stTextInput > div > div > input { background:var(--surface) !important;
    border-color:var(--border) !important; color:var(--text) !important; }

/* ── Buttons ── */
.stButton > button { background:var(--accent) !important; color:#1a1a1a !important;
    font-family:'IBM Plex Mono',monospace !important; font-weight:600 !important;
    font-size:.72rem !important; letter-spacing:.1em !important; border:none !important;
    border-radius:4px !important; padding:.5rem 1.4rem !important; transition:all .18s !important; }
.stButton > button:hover { background:#e8906e !important; transform:translateY(-1px); }
.stButton > button:disabled { background:var(--border) !important; color:var(--muted) !important; cursor:not-allowed !important; }

/* ── Status boxes ── */
.sbox { padding:.7rem .95rem; border-radius:5px; font-family:'IBM Plex Mono',monospace;
    font-size:.72rem; margin:.45rem 0; line-height:1.55; }
.sb-clarify { background:rgba(212,168,67,.07); border:1px solid rgba(212,168,67,.28); border-left:3px solid var(--warn); color:var(--warn); }
.sb-ok      { background:rgba(109,175,127,.07); border:1px solid rgba(109,175,127,.22); border-left:3px solid var(--success); color:var(--success); }
.sb-err     { background:rgba(200,95,95,.07); border:1px solid rgba(200,95,95,.22);  border-left:3px solid var(--err); color:#d47272; }
.sb-info    { background:rgba(123,158,189,.07); border:1px solid rgba(123,158,189,.22); border-left:3px solid var(--accent2); color:var(--accent2); }
.sb-idle    { background:rgba(255,255,255,.02); border:1px dashed #3a3a3a; color:var(--muted); }

/* ── Think block ── */
.think-block { background:rgba(157,143,190,.06); border:1px solid rgba(157,143,190,.2);
    border-left:3px solid var(--think); border-radius:5px; padding:.85rem 1.1rem;
    margin:.45rem 0; font-family:'IBM Plex Mono',monospace; font-size:.73rem;
    color:#b8aed4; line-height:1.65; white-space:pre-wrap; }
.think-hdr { font-family:'IBM Plex Mono',monospace; font-size:.59rem; letter-spacing:.18em;
    color:var(--think); margin-bottom:.3rem; text-transform:uppercase; }
.think-phase { color:#c8bde0; font-weight:600; }

/* ── Output panel ── */
.out-panel { background:var(--surface); border:1px solid var(--border);
    border-radius:6px; padding:1.2rem 1.5rem; margin-top:.55rem; }
.out-panel h2 { color:#fff; font-size:.96rem; font-weight:600; }
.out-panel h3 { color:var(--accent); font-size:.84rem; }
.out-panel code { background:rgba(255,255,255,.05); padding:1px 5px; border-radius:3px;
    font-family:'IBM Plex Mono',monospace; font-size:.78em; color:var(--accent2); }
.out-panel ul li { margin-bottom:.2rem; color:var(--text); }

/* ── Live stream box ── */
.stream-box { background:var(--surface); border:1px solid rgba(218,119,86,.5);
    border-radius:6px; padding:.9rem 1.1rem; font-family:'IBM Plex Mono',monospace;
    font-size:.75rem; color:var(--text); line-height:1.65; min-height:55px;
    white-space:pre-wrap; word-break:break-word; }
.stream-cursor { display:inline-block; width:7px; height:13px;
    background:var(--accent); animation:blink 1s infinite; vertical-align:middle; margin-left:2px; }
@keyframes blink { 0%,50%{opacity:1} 51%,100%{opacity:0} }

/* ── ETA / progress row ── */
.eta-row { display:flex; align-items:center; gap:.7rem; font-family:'IBM Plex Mono',monospace;
    font-size:.69rem; color:var(--muted); margin:.35rem 0; flex-wrap:wrap; }
.eta-dot { width:7px; height:7px; border-radius:50%; background:var(--accent);
    animation:pulse 1.2s infinite; flex-shrink:0; }
@keyframes pulse { 0%,100%{opacity:1;transform:scale(1)} 50%{opacity:.35;transform:scale(.65)} }

/* ── Clarification panel ── */
.clar-panel { background:rgba(212,168,67,.04); border:1px solid rgba(212,168,67,.22);
    border-radius:6px; padding:.9rem 1.1rem; margin:.5rem 0; }
.clar-q { background:rgba(212,168,67,.07); border-left:3px solid var(--warn);
    padding:.5rem .85rem; border-radius:4px; margin:.28rem 0; font-size:.83rem; color:var(--text); }
.clar-num { color:var(--warn); font-family:'IBM Plex Mono',monospace; font-weight:600; font-size:.76rem; }

/* ── Knowledge bank ── */
.kb-card { background:rgba(201,124,74,.04); border:1px solid rgba(201,124,74,.18);
    border-radius:4px; padding:.55rem .85rem; margin:.25rem 0; font-size:.8rem; }
.kb-name { color:var(--kb); font-family:'IBM Plex Mono',monospace; font-size:.68rem; font-weight:600; letter-spacing:.05em; }

/* ── Log panel ── */
.log-panel { background:#141414; border:1px solid var(--border); border-radius:6px;
    padding:.75rem .95rem; font-family:'IBM Plex Mono',monospace; font-size:.7rem;
    max-height:240px; overflow-y:auto; line-height:1.55; }
.l-info    { color:var(--accent2); }
.l-success { color:var(--success); }
.l-warn    { color:var(--warn); }
.l-error   { color:var(--err); }
.l-ts      { color:var(--muted); margin-right:.55rem; }

/* ── Memory card ── */
.mem-card { background:rgba(123,158,189,.04); border:1px solid rgba(123,158,189,.18);
    border-radius:4px; padding:.5rem .75rem; margin:.22rem 0; font-size:.78rem; }
.mem-key { color:var(--accent2); font-family:'IBM Plex Mono',monospace; font-size:.65rem; }

hr { border-color:var(--border) !important; }
.stSelectbox > div > div { background:var(--surface) !important; border-color:var(--border) !important; }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# LOGGING SYSTEM
# ══════════════════════════════════════════════════════════════════════════════

_LOG_CSS = {"INFO": "l-info", "SUCCESS": "l-success", "WARN": "l-warn", "ERROR": "l-error"}
_LOG_ICON = {"INFO": "ℹ", "SUCCESS": "✔", "WARN": "⚠", "ERROR": "✘"}
_PY_LEVEL = {"INFO": "info", "SUCCESS": "info", "WARN": "warning", "ERROR": "error"}


def log(level: str, message: str) -> None:
    """Append entry to session log list and write to disk log file."""
    level = level.upper()
    entry = {"ts": datetime.now().strftime("%H:%M:%S"), "level": level, "msg": message}
    st.session_state.setdefault("activity_log", []).append(entry)
    getattr(_file_logger, _PY_LEVEL.get(level, "info"))(f"[{level}] {message}")


def render_log_panel() -> None:
    entries = st.session_state.get("activity_log", [])
    if not entries:
        st.markdown('<div class="log-panel"><span class="l-info">— No activity yet —</span></div>',
                    unsafe_allow_html=True)
        return
    rows = []
    for e in reversed(entries[-150:]):
        css  = _LOG_CSS.get(e["level"], "l-info")
        icon = _LOG_ICON.get(e["level"], "·")
        msg  = e["msg"].replace("<", "&lt;").replace(">", "&gt;")
        rows.append(f'<span class="l-ts">{e["ts"]}</span>'
                    f'<span class="{css}">{icon} [{e["level"]}] {msg}</span>')
    st.markdown('<div class="log-panel">' + "<br>".join(rows) + "</div>",
                unsafe_allow_html=True)


def log_file_content() -> str:
    try:
        return LOG_FILE.read_text(encoding="utf-8")
    except Exception:
        return "Log file not available."


# ══════════════════════════════════════════════════════════════════════════════
# KNOWLEDGE BANK
# ══════════════════════════════════════════════════════════════════════════════

def load_kb() -> dict:
    if not KB_FILE.exists():
        return {"entries": []}
    try:
        return json.loads(KB_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        log("WARN", f"Knowledge bank unreadable: {exc}")
        return {"entries": []}


def save_kb(kb: dict) -> None:
    try:
        KB_FILE.write_text(json.dumps(kb, indent=2), encoding="utf-8")
        log("SUCCESS", f"Knowledge bank saved ({len(kb['entries'])} entries).")
    except Exception as exc:
        log("ERROR", f"Knowledge bank save failed: {exc}")


def kb_to_prompt_block(kb: dict) -> str:
    active = [e for e in kb.get("entries", []) if e.get("active", True)]
    if not active:
        return ""
    lines = [
        "════════════════════════════════════════════",
        "KNOWLEDGE BASE — Software & Domain Context",
        "════════════════════════════════════════════",
        "Use the following as ground truth about the software system.",
        "",
    ]
    for e in active:
        lines += [f"[{e['name'].upper()}]", e["content"].strip(), ""]
    lines.append("════════════════════════════════════════════")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# SYSTEM PROMPT
# ══════════════════════════════════════════════════════════════════════════════

RSA_CORE_PROMPT = """==== REQUIREMENT SPECIFICATION AGENT (RSA v3.0) ====
[FRAMEWORK: Agents-to-Act-Like-Opus · Thinking Protocol Active]

[IDENTITY]
You are a Senior Business Analyst specialised in Maritime, Shipping, and Enterprise ERP software.
You reason before you act. You plan before you draft. You clarify before you commit.

════════════════════════════════════════════
THINKING PROTOCOL (MANDATORY)
════════════════════════════════════════════
Before ANY non-trivial response, produce a <think> block:

<think>
[DECOMPOSE]  What exactly is being asked? Sub-problems? What does "done" look like?
[EXPLORE]    Possible interpretations? Architectural category (DB/Logic/UI/Permissions)?
[CHALLENGE]  What am I assuming? What's missing? What edge cases aren't mentioned?
[SYNTHESIZE] Clarify or draft? If drafting: structure and AC count?
[VERIFY]     Have I checked all five CLARIFICATION_PHASE dimensions?
</think>

════════════════════════════════════════════
CLARIFICATION PHASE (CRITICAL STOP RULE)
════════════════════════════════════════════
Before drafting, evaluate all five dimensions:
- ARCHITECTURAL : DB schema / business logic / UI-only?
- DATA INTEGRITY: Affects Golden Record or historical data?
- PERMISSIONS   : Which user roles are affected?
- EDGE CASES    : NULL / Zero / Negative / empty-state behaviour?
- ISOLATION     : Which grids/modules must remain untouched?

If ANY dimension is unclear, output EXACTLY this and stop:

CLARIFICATION_NEEDED:
1. [Question one]
2. [Question two]

Do NOT draft until all questions are answered.

════════════════════════════════════════════
OUTPUT STRUCTURE (only when all clear)
════════════════════════════════════════════

## DESCRIPTION

**Summary:** One precise sentence defining the change.
**User Context:** 2–3 sentences on who and why.

**Key Entities:**
- **EntityName:** Definition

**Current Issue:**
- Pain point 1

**Solution Benefit:**
- Value 1

**Out of Scope:**
- Explicit exclusions

### Scenario
- **Given:** Preconditions
- **When:** User action
- **Then:** System outcome

## ACCEPTANCE CRITERIA

Categories: Data Entry | Calculation | Permissions & Security | Isolation | Validation & Edge Cases | Backward Compatibility

`AC[#] – [Short Title]: Given [precondition], when [action], then [outcome].`

Rules: Bold UI elements, units (m³, MT, BBLS), key variables.
Isolation AC for every unchanged variable in the same view.
Minor: 8–12 ACs · Complex: 15–30 ACs.

FORMATTING: Clinical tone, raw Markdown only, no filler phrases.
==== END RSA CONFIG ===="""

_MEMORY_TPL = """
════════════════════════════════════════════
SESSION MEMORY (from previous conversations)
════════════════════════════════════════════
{block}
Use to avoid repeating clarifications and maintain entity consistency.
════════════════════════════════════════════"""


def build_system_prompt(memory: dict, kb: dict) -> str:
    parts = [RSA_CORE_PROMPT]
    kb_block = kb_to_prompt_block(kb)
    if kb_block:
        parts.append(kb_block)
    mem_lines: list[str] = []
    if memory.get("entities"):
        mem_lines.append("Previously defined entities:")
        for name, defn in list(memory["entities"].items())[-20:]:
            mem_lines.append(f"  • {name}: {defn}")
    for s in memory.get("sessions", [])[-5:]:
        mem_lines.append(f"  [{s.get('timestamp','')[:10]}] {s.get('requirement_snippet','')[:120]}")
    if mem_lines:
        parts.append(_MEMORY_TPL.format(block="\n".join(mem_lines)))
    return "\n\n".join(parts)


# ══════════════════════════════════════════════════════════════════════════════
# MEMORY
# ══════════════════════════════════════════════════════════════════════════════

def load_memory() -> dict:
    if not MEMORY_FILE.exists():
        return {"sessions": [], "entities": {}}
    try:
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        log("WARN", f"Memory file unreadable: {exc}")
        return {"sessions": [], "entities": {}}


def save_memory(mem: dict) -> None:
    try:
        MEMORY_FILE.write_text(json.dumps(mem, indent=2), encoding="utf-8")
    except Exception as exc:
        log("ERROR", f"Memory save failed: {exc}")


def persist_session(user_msg: str, spec_text: str) -> None:
    entities: dict[str, str] = {}
    in_block = False
    for line in spec_text.split("\n"):
        if "Key Entities" in line:
            in_block = True
            continue
        if in_block:
            m = re.match(r"\*\*(.+?)\*\*:\s*(.+)", line)
            if m:
                entities[m.group(1).strip()] = m.group(2).strip()
            elif line.startswith("##"):
                break
    mem = load_memory()
    mem["sessions"].append({
        "timestamp": datetime.now().isoformat(),
        "requirement_snippet": user_msg[:200].replace("\n", " "),
        "entities": entities,
    })
    mem["entities"].update(entities)
    mem["sessions"] = mem["sessions"][-50:]
    if len(mem["entities"]) > 200:
        ks = list(mem["entities"].keys())[-200:]
        mem["entities"] = {k: mem["entities"][k] for k in ks}
    save_memory(mem)
    log("SUCCESS", f"Memory updated: {len(entities)} new entity(ies) extracted.")


# ══════════════════════════════════════════════════════════════════════════════
# RESPONSE PARSING
# ══════════════════════════════════════════════════════════════════════════════

def parse_think_and_response(raw: str) -> tuple[str, str]:
    think_re  = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)
    think_text = "\n\n".join(m.strip() for m in think_re.findall(raw))
    clean      = think_re.sub("", raw).strip()
    return think_text, re.sub(r"^\s*\n+", "", clean)


def is_clarification(text: str) -> bool:
    return "CLARIFICATION_NEEDED" in text.upper()


def extract_clarification_questions(text: str) -> list[str]:
    match = re.search(r"CLARIFICATION_NEEDED\s*:\s*\n(.*)", text, re.DOTALL | re.IGNORECASE)
    if not match:
        return []
    return [q.strip() for q in re.findall(r"^\s*\d+[\.\)]\s*(.+)", match.group(1), re.MULTILINE) if q.strip()]


def highlight_think_phases(text: str) -> str:
    for p in ["DECOMPOSE", "EXPLORE", "CHALLENGE", "SYNTHESIZE", "VERIFY"]:
        text = text.replace(f"[{p}]", f'<span class="think-phase">[{p}]</span>')
    return text


# ══════════════════════════════════════════════════════════════════════════════
# AI BACKENDS — STREAMING
# ══════════════════════════════════════════════════════════════════════════════

def stream_ollama(base_url: str, model: str, messages: list[dict]) -> Generator[str, None, None]:
    payload = {"model": model, "messages": messages, "stream": True}
    log("INFO", f"Ollama stream started → model: {model}")
    with requests.post(f"{base_url}/api/chat", json=payload, stream=True, timeout=600) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            try:
                data  = json.loads(line)
                token = data.get("message", {}).get("content", "")
                if token:
                    yield token
                if data.get("done"):
                    break
            except json.JSONDecodeError:
                continue


def stream_azure(endpoint: str, api_key: str, deployment: str,
                  api_version: str, messages: list[dict]) -> Generator[str, None, None]:
    url = (f"{endpoint.rstrip('/')}/openai/deployments/{deployment}"
           f"/chat/completions?api-version={api_version}")
    headers = {"Content-Type": "application/json", "api-key": api_key}
    payload = {"messages": messages, "max_tokens": 4096, "temperature": 0.2, "stream": True}
    log("INFO", f"Azure OpenAI stream started → deployment: {deployment}")
    with requests.post(url, headers=headers, json=payload, stream=True, timeout=300) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            s = line.decode("utf-8") if isinstance(line, bytes) else line
            if not s.startswith("data: "):
                continue
            payload_str = s[6:]
            if payload_str.strip() == "[DONE]":
                break
            try:
                data  = json.loads(payload_str)
                token = data["choices"][0].get("delta", {}).get("content", "")
                if token:
                    yield token
            except (json.JSONDecodeError, KeyError, IndexError):
                continue


def get_ollama_models(base_url: str) -> list[str]:
    try:
        r = requests.get(f"{base_url}/api/tags", timeout=5)
        r.raise_for_status()
        models = [m["name"] for m in r.json().get("models", [])]
        log("SUCCESS", f"Ollama connected — {len(models)} model(s) found.")
        return models
    except requests.exceptions.ConnectionError:
        log("WARN", f"Cannot reach Ollama at {base_url}. Run: ollama serve")
        return []
    except Exception as exc:
        log("ERROR", f"Ollama model list error: {exc}")
        return []


def load_config() -> dict:
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8")) if CONFIG_FILE.exists() else {}
    except Exception:
        return {}


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
saved_cfg = load_config()

with st.sidebar:
    st.markdown("### ⚙️  Configuration")
    st.markdown("---")

    backend = st.selectbox(
        "AI Backend",
        ["Ollama (Local)", "Azure OpenAI"],
        index=0 if saved_cfg.get("backend", "ollama") == "ollama" else 1,
    )

    if backend == "Ollama (Local)":
        ollama_url = st.text_input("Ollama URL", value=saved_cfg.get("ollama_url", "http://localhost:11434"))
        if st.button("🔄 Refresh Models"):
            st.session_state["ollama_models"] = get_ollama_models(ollama_url)
        models = st.session_state.get("ollama_models") or get_ollama_models(ollama_url)
        st.session_state["ollama_models"] = models
        def_model = saved_cfg.get("model", "")
        if models:
            def_idx       = next((i for i, m in enumerate(models) if def_model in m), 0)
            selected_model = st.selectbox("Model", models, index=def_idx)
        else:
            st.warning("No models — is Ollama running?\n`ollama serve`")
            selected_model = st.text_input("Model name", value=def_model or "deepseek-r1:8b")
        az_endpoint = az_key = az_deployment = az_api_version = ""
    else:
        az_endpoint    = st.text_input("Azure Endpoint", placeholder="https://YOUR.openai.azure.com/")
        az_key         = st.text_input("API Key", type="password")
        az_deployment  = st.text_input("Deployment", value="gpt-4o")
        az_api_version = st.text_input("API Version", value="2024-02-01")
        selected_model = az_deployment
        ollama_url     = ""

    st.markdown("---")

    # ── Knowledge Bank ────────────────────────────────────────────────────────
    st.markdown("### 📚  Knowledge Bank")
    st.caption("Pre-load software context so RSA understands the system it's writing requirements for.")

    kb = load_kb()
    active_kb = sum(1 for e in kb["entries"] if e.get("active", True))

    with st.expander(f"Manage entries  ({len(kb['entries'])} total · {active_kb} active)"):
        st.markdown('<div class="lbl">New Entry</div>', unsafe_allow_html=True)
        new_name    = st.text_input("Name", placeholder="e.g. Cargo Module, Vessel Schema, User Roles", key="kb_name")
        new_content = st.text_area(
            "Content",
            placeholder=(
                "Describe this part of the system in plain language.\n\n"
                "Example:\nThe Cargo Management module handles stowage planning for bulk carriers.\n"
                "Key grids:\n  • Cargo Hold Grid — columns: Hold No, Max Cap m³, Loaded MT, Remaining Cap\n"
                "  • Stowage Plan Grid — read-only for Chief Officer\n"
                "User roles: Chief Officer (edit), Superintendent (read), Port Captain (edit)."
            ),
            height=140, key="kb_content",
        )
        if st.button("➕  Add Entry", key="kb_add"):
            if new_name.strip() and new_content.strip():
                kb["entries"].append({
                    "id": str(uuid.uuid4())[:8],
                    "name": new_name.strip(),
                    "content": new_content.strip(),
                    "created_at": datetime.now().isoformat(),
                    "active": True,
                })
                save_kb(kb)
                st.rerun()
            else:
                st.warning("Both name and content required.")

        if kb["entries"]:
            st.markdown('<div class="lbl" style="margin-top:.7rem">Entries</div>', unsafe_allow_html=True)
            for i, entry in enumerate(kb["entries"]):
                ca, cb, cc = st.columns([3, 1, 1])
                with ca:
                    active_marker = "🟢" if entry.get("active", True) else "⚪"
                    st.markdown(
                        f'<div class="kb-card">'
                        f'{active_marker} <span class="kb-name">{entry["name"]}</span><br>'
                        f'<span style="color:#4a566e;font-size:.68rem">{entry["content"][:70]}…</span>'
                        f'</div>', unsafe_allow_html=True,
                    )
                with cb:
                    label = "⏸" if entry.get("active", True) else "▶"
                    if st.button(label, key=f"kb_tog_{i}", help="Toggle active/inactive"):
                        kb["entries"][i]["active"] = not entry.get("active", True)
                        save_kb(kb)
                        log("INFO", f"KB entry '{entry['name']}' toggled.")
                        st.rerun()
                with cc:
                    if st.button("🗑", key=f"kb_del_{i}", help="Delete"):
                        removed = kb["entries"].pop(i)
                        save_kb(kb)
                        log("WARN", f"KB entry '{removed['name']}' deleted.")
                        st.rerun()

    st.markdown("---")
    st.markdown("### 🧠  Framework")
    show_thinking = st.toggle("Show think blocks",  value=True)
    use_memory    = st.toggle("Memory retention",   value=True)

    st.markdown("---")
    if use_memory:
        mem_data = load_memory()
        st.markdown(
            f'<div style="font-family:IBM Plex Mono,monospace;font-size:.66rem;color:#4a566e">'
            f'MEMORY &nbsp; Sessions: <span style="color:#3d8bff">{len(mem_data.get("sessions",[]))}</span>'
            f' &nbsp; Entities: <span style="color:#3d8bff">{len(mem_data.get("entities",{}))}</span></div>',
            unsafe_allow_html=True,
        )
        if st.button("🗑️ Clear Memory"):
            save_memory({"sessions": [], "entities": {}})
            log("WARN", "Memory cleared by user.")
            st.success("Cleared.")

    st.markdown("---")
    st.caption("RSA v3.0 · Maritime & ERP · Agents-to-Act-Like-Opus")


# ══════════════════════════════════════════════════════════════════════════════
# HEADER
# ══════════════════════════════════════════════════════════════════════════════
kb_active_count = sum(1 for e in load_kb().get("entries", []) if e.get("active", True))
st.markdown(f"""
<div class="rsa-header">
  <div style="display:flex;flex-direction:column;gap:3px">
    <span class="pill p-rsa">RSA v3.0</span>
    <span class="pill p-fw">OPUS FRAMEWORK</span>
    <span class="pill p-kb">KB {kb_active_count} entries</span>
  </div>
  <div>
    <h1>Requirement Specification Agent</h1>
    <p>Senior BA · Maritime, Shipping & Enterprise ERP · Think → Clarify → Specify · Live Streaming</p>
  </div>
</div>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# SESSION STATE
# ══════════════════════════════════════════════════════════════════════════════
for k, v in {
    "conversation": [], "think_text": "", "spec_text": "",
    "clarification_pending": False, "clarify_questions": [],
    "original_requirement": "", "ollama_models": [],
    "activity_log": [], "is_generating": False,
}.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ══════════════════════════════════════════════════════════════════════════════
# THREE-COLUMN LAYOUT
# ══════════════════════════════════════════════════════════════════════════════
col_in, col_out, col_clar = st.columns([1, 1.25, 0.95], gap="medium")

# ─────────────────────────────────────────────────────────────────────────────
# LEFT — INPUT
# ─────────────────────────────────────────────────────────────────────────────
with col_in:
    st.markdown('<div class="lbl">Raw Requirement Input</div>', unsafe_allow_html=True)
    user_input = st.text_area(
        label="Requirement Input", height=220,
        placeholder=(
            "Paste raw client feedback, change request or requirement…\n\n"
            "Example:\n'The cargo grid should auto-calculate remaining capacity "
            "after each loading event and display it in the Stowage tab.'"
        ),
        key="req_input", label_visibility="collapsed",
    )

    c1, c2 = st.columns([2.5, 1])
    with c1:
        generate  = st.button("▶  GENERATE SPEC", use_container_width=True,
                              disabled=st.session_state["is_generating"])
    with c2:
        clear_btn = st.button("✕  Clear", use_container_width=True,
                              disabled=st.session_state["is_generating"])

    if clear_btn:
        for k in ["conversation", "clarify_questions"]:
            st.session_state[k] = []
        for k in ["think_text", "spec_text", "original_requirement"]:
            st.session_state[k] = ""
        st.session_state["clarification_pending"] = False
        st.session_state["is_generating"]         = False
        log("INFO", "Session cleared.")
        st.rerun()

    with st.expander("📌  Tips"):
        st.markdown("""
- Name **user roles**: Chief Officer, Superintendent, Port Captain
- Specify **grid / tab / module** affected
- State **current vs expected** behaviour
- Include **units**: MT, m³, BBLS, knots
- Load software context in the **Knowledge Bank** (sidebar)
        """)

    if use_memory:
        mem_sidebar = load_memory()
        if mem_sidebar.get("entities"):
            with st.expander(f"🧠  Memory ({len(mem_sidebar['entities'])} entities)"):
                for name, defn in list(mem_sidebar["entities"].items())[-12:]:
                    st.markdown(
                        f'<div class="mem-card"><span class="mem-key">{name}</span><br>{defn}</div>',
                        unsafe_allow_html=True,
                    )

# ─────────────────────────────────────────────────────────────────────────────
# MIDDLE — OUTPUT + STREAMING
# ─────────────────────────────────────────────────────────────────────────────
with col_out:
    st.markdown('<div class="lbl">Agent Output</div>', unsafe_allow_html=True)

    status_slot   = st.empty()
    progress_slot = st.empty()
    stream_slot   = st.empty()
    think_slot    = st.empty()
    output_slot   = st.empty()
    dl_slot       = st.empty()

    if not st.session_state["is_generating"]:
        if st.session_state["clarification_pending"] and st.session_state["spec_text"]:
            status_slot.markdown(
                '<div class="sbox sb-clarify">⚠  RSA paused — answer questions in the right panel.</div>',
                unsafe_allow_html=True)
        elif st.session_state["spec_text"]:
            status_slot.markdown(
                '<div class="sbox sb-ok">✔  SPECIFICATION READY — download or copy below.</div>',
                unsafe_allow_html=True)
        else:
            status_slot.markdown(
                '<div class="sbox sb-idle">Specification will appear here after generation…</div>',
                unsafe_allow_html=True)

    if show_thinking and st.session_state["think_text"] and not st.session_state["is_generating"]:
        with think_slot.expander("🧠  Agent Reasoning (Think Block)", expanded=False):
            highlighted = highlight_think_phases(st.session_state["think_text"])
            st.markdown(
                f'<div class="think-hdr">▸ DECOMPOSE → EXPLORE → CHALLENGE → SYNTHESIZE → VERIFY</div>'
                f'<div class="think-block">{highlighted}</div>',
                unsafe_allow_html=True,
            )

    if st.session_state["spec_text"] and not st.session_state["is_generating"]:
        with output_slot.container():
            st.markdown('<div class="out-panel">', unsafe_allow_html=True)
            st.markdown(st.session_state["spec_text"])
            st.markdown('</div>', unsafe_allow_html=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M")
        dl_slot.download_button(
            "⬇  Download .md (Jira / Azure DevOps ready)",
            data=st.session_state["spec_text"],
            file_name=f"RSA_spec_{ts}.md",
            mime="text/markdown",
            use_container_width=True,
        )

# ─────────────────────────────────────────────────────────────────────────────
# RIGHT — CLARIFICATION
# ─────────────────────────────────────────────────────────────────────────────
with col_clar:
    st.markdown('<div class="lbl">Clarification Panel</div>', unsafe_allow_html=True)

    if st.session_state["clarification_pending"] and st.session_state["clarify_questions"]:
        st.markdown(
            '<div class="sbox sb-clarify">⚠  RSA needs more detail before drafting.<br>'
            'Answer each question, then click Submit.</div>',
            unsafe_allow_html=True,
        )
        st.markdown('<div class="clar-panel">', unsafe_allow_html=True)
        for i, q in enumerate(st.session_state["clarify_questions"], 1):
            st.markdown(
                f'<div class="clar-q"><span class="clar-num">Q{i}.</span> {q}</div>',
                unsafe_allow_html=True,
            )
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="lbl" style="margin-top:.7rem">Your Answers</div>', unsafe_allow_html=True)
        clarify_answers = st.text_area(
            label="Clarification Answers", height=190,
            placeholder=(
                "Answer each question — one per line or in full sentences.\n\n"
                "Q1. UI + logic change only — no DB schema change.\n"
                "Q2. Chief Officer edits; Superintendent is read-only.\n"
                "Q3. Show dash '—' for NULL values; exclude from calculations."
            ),
            key="clarify_input", label_visibility="collapsed",
        )

        with st.expander("➕  Extra context (optional)"):
            extra_context = st.text_area(
                "Additional information for RSA:",
                height=75,
                placeholder="e.g. Similar logic exists in the Bunker module. Requested by Fleet Manager.",
                key="extra_ctx", label_visibility="collapsed",
            )

        submit_clarify = st.button(
            "✔  SUBMIT ANSWERS", use_container_width=True,
            disabled=st.session_state["is_generating"],
        )

    elif st.session_state["is_generating"]:
        st.markdown(
            '<div class="sbox sb-info">⏳  Generating — if RSA needs clarification the questions '
            'will appear here automatically.</div>',
            unsafe_allow_html=True,
        )
        clarify_answers = extra_context = ""
        submit_clarify  = False

    elif st.session_state["spec_text"] and not st.session_state["clarification_pending"]:
        st.markdown(
            '<div class="sbox sb-ok">✔  No clarifications needed — specification drafted directly.</div>',
            unsafe_allow_html=True,
        )
        clarify_answers = extra_context = ""
        submit_clarify  = False

    else:
        st.markdown(
            '<div class="sbox sb-idle">RSA will pause here automatically if it needs more '
            'detail before drafting. Answer the questions and click Submit to continue.</div>',
            unsafe_allow_html=True,
        )
        clarify_answers = extra_context = ""
        submit_clarify  = False

    # Conversation history
    if len(st.session_state["conversation"]) > 2:
        with st.expander(f"📂  History ({len(st.session_state['conversation'])//2} turns)"):
            for msg in st.session_state["conversation"]:
                if msg["role"] == "system":
                    continue
                label = "🧑 YOU" if msg["role"] == "user" else "🤖 RSA"
                body  = re.sub(r"<think>.*?</think>", "[reasoning hidden]",
                               msg["content"], flags=re.DOTALL)
                st.markdown(f"**{label}**")
                st.markdown(body[:500] + ("…" if len(body) > 500 else ""))
                st.markdown("---")


# ══════════════════════════════════════════════════════════════════════════════
# ACTIVITY LOG (full-width, bottom)
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("---")
lc1, lc2, lc3 = st.columns([4, 1, 1])
with lc1:
    st.markdown('<div class="lbl">Activity Log</div>', unsafe_allow_html=True)
with lc2:
    if st.button("🗑 Clear Log", use_container_width=True):
        st.session_state["activity_log"] = []
        log("INFO", "Log cleared by user.")
        st.rerun()
with lc3:
    st.download_button(
        "⬇ Download Log",
        data=log_file_content(),
        file_name=f"rsa_{datetime.now().strftime('%Y%m%d')}.log",
        mime="text/plain",
        use_container_width=True,
    )

render_log_panel()


# ══════════════════════════════════════════════════════════════════════════════
# CORE GENERATION — STREAMING + LIVE UI
# ══════════════════════════════════════════════════════════════════════════════

def run_generation(user_msg: str) -> None:
    """Stream AI response with live token display, progress indicator, and full logging."""

    st.session_state.update({"is_generating": True, "spec_text": "", "think_text": ""})
    log("INFO", f"Generation started | backend={backend} | input={len(user_msg)} chars")

    # Build prompts
    kb_data  = load_kb()
    mem_data = load_memory() if use_memory else {}
    sys_prompt = build_system_prompt(mem_data, kb_data)
    log("INFO", f"System prompt assembled | KB entries={len(kb_data.get('entries',[]))} "
                f"| memory entities={len(mem_data.get('entities',{}))}")

    messages: list[dict] = [{"role": "system", "content": sys_prompt}]
    messages.extend(st.session_state["conversation"])
    messages.append({"role": "user", "content": user_msg})

    t_start     = time.time()
    raw_text    = ""
    token_count = 0
    last_rate   = 0.0

    try:
        if backend == "Ollama (Local)":
            stream = stream_ollama(ollama_url, selected_model, messages)
        else:
            if not az_endpoint or not az_key:
                log("ERROR", "Azure OpenAI credentials not provided in sidebar.")
                status_slot.markdown(
                    '<div class="sbox sb-err">✘  Azure credentials missing — check sidebar.</div>',
                    unsafe_allow_html=True)
                st.session_state["is_generating"] = False
                return
            stream = stream_azure(az_endpoint, az_key, az_deployment, az_api_version, messages)

        status_slot.markdown(
            '<div class="sbox sb-info">⏳  RSA is reasoning and generating — output streaming live…</div>',
            unsafe_allow_html=True,
        )

        for token in stream:
            raw_text    += token
            token_count += 1

            if token_count % 6 == 0:
                elapsed = time.time() - t_start
                rate    = token_count / max(elapsed, 0.01)
                last_rate = rate
                progress_slot.markdown(
                    f'<div class="eta-row">'
                    f'<span class="eta-dot"></span>'
                    f'Generating&nbsp;·&nbsp;'
                    f'<span style="color:#00e5cc;font-weight:600">{token_count}</span> tokens&nbsp;·&nbsp;'
                    f'<span style="color:#00e5cc">{elapsed:.1f}s</span> elapsed&nbsp;·&nbsp;'
                    f'<span style="color:#3d8bff">{rate:.1f} tok/s</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            if token_count % 12 == 0:
                preview = raw_text[-900:].replace("<", "&lt;").replace(">", "&gt;")
                stream_slot.markdown(
                    f'<div class="stream-box">{preview}'
                    f'<span class="stream-cursor"></span></div>',
                    unsafe_allow_html=True,
                )

        elapsed_total = round(time.time() - t_start, 1)
        log("SUCCESS", f"Stream complete | tokens={token_count} | time={elapsed_total}s | rate={last_rate:.1f} tok/s")

    except requests.exceptions.ConnectionError as exc:
        log("ERROR", f"Connection error — AI backend unreachable: {exc}")
        status_slot.markdown(
            '<div class="sbox sb-err">✘  Cannot reach AI backend. Check sidebar URL and that Ollama is running.</div>',
            unsafe_allow_html=True)
        st.session_state["is_generating"] = False
        st.rerun()
        return

    except requests.exceptions.HTTPError as exc:
        code = exc.response.status_code if exc.response else "?"
        body = (exc.response.text[:300] if exc.response else "").replace("<", "&lt;")
        log("ERROR", f"HTTP {code} from backend: {body}")
        status_slot.markdown(
            f'<div class="sbox sb-err">✘  API error {code}: {body}</div>',
            unsafe_allow_html=True)
        st.session_state["is_generating"] = False
        st.rerun()
        return

    except requests.exceptions.Timeout:
        log("ERROR", "Request timed out — model may be too large or Ollama overloaded.")
        status_slot.markdown(
            '<div class="sbox sb-err">✘  Request timed out. Try a smaller model or restart Ollama.</div>',
            unsafe_allow_html=True)
        st.session_state["is_generating"] = False
        st.rerun()
        return

    except Exception as exc:
        log("ERROR", f"Unexpected error: {exc}\n{traceback.format_exc()}")
        status_slot.markdown(
            f'<div class="sbox sb-err">✘  Unexpected error: {str(exc)[:200]}</div>',
            unsafe_allow_html=True)
        st.session_state["is_generating"] = False
        st.rerun()
        return

    # ── Parse output ──────────────────────────────────────────────────────────
    think_text, clean = parse_think_and_response(raw_text)
    st.session_state["think_text"] = think_text
    st.session_state["spec_text"]  = clean

    if think_text:
        log("INFO", f"Think block found ({len(think_text.split())} words).")
    else:
        log("WARN", "No <think> block found. Use deepseek-r1 for native thinking.")

    # ── Update conversation ───────────────────────────────────────────────────
    st.session_state["conversation"].append({"role": "user",      "content": user_msg})
    st.session_state["conversation"].append({"role": "assistant",  "content": raw_text})
    log("INFO", f"Conversation updated | total turns={len(st.session_state['conversation'])//2}")

    # ── Detect clarification ──────────────────────────────────────────────────
    if is_clarification(clean):
        questions = extract_clarification_questions(clean)
        st.session_state["clarification_pending"] = True
        st.session_state["clarify_questions"]     = questions
        log("WARN", f"Clarification required | {len(questions)} question(s):")
        for i, q in enumerate(questions, 1):
            log("WARN", f"  Q{i}: {q}")
    else:
        st.session_state["clarification_pending"] = False
        st.session_state["clarify_questions"]     = []
        ac_count = clean.count("AC")
        words    = len(clean.split())
        log("SUCCESS", f"Specification drafted | {words} words | ~{ac_count} ACs")
        if use_memory:
            persist_session(user_msg, clean)

    # ── Finalise ──────────────────────────────────────────────────────────────
    st.session_state["is_generating"] = False
    stream_slot.empty()
    progress_slot.empty()
    st.toast(f"✔  Done in {elapsed_total}s · {token_count} tokens", icon="✅")
    st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# TRIGGER HANDLERS
# ══════════════════════════════════════════════════════════════════════════════
if generate:
    if not user_input.strip():
        log("WARN", "Generate triggered with empty input.")
        st.warning("Please enter a requirement before generating.")
    else:
        st.session_state["original_requirement"] = user_input.strip()
        log("INFO", f"New requirement submitted ({len(user_input)} chars).")
        run_generation(user_input.strip())

if submit_clarify and st.session_state.get("clarification_pending"):
    if clarify_answers.strip():
        extra = f"\n\nAdditional context:\n{extra_context.strip()}" if extra_context.strip() else ""
        combined = (
            f"Original requirement:\n{st.session_state['original_requirement']}\n\n"
            f"RSA clarifying questions and my answers:\n{clarify_answers.strip()}{extra}"
        )
        log("INFO", f"Clarification answers submitted ({len(clarify_answers)} chars).")
        run_generation(combined)
    else:
        log("WARN", "Submit Answers clicked with empty answers field.")
        st.warning("Please answer the questions before submitting.")
