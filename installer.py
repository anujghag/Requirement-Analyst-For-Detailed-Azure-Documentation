#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║          RSA — Requirement Specification Agent · Smart Installer            ║
║          Powered by the Agents-to-Act-Like-Opus Thinking Framework          ║
╚══════════════════════════════════════════════════════════════════════════════╝

Installer that:
  • Profiles your hardware (CPU / GPU / RAM / Disk)
  • Recommends and downloads the optimal Ollama model
  • Installs all Python dependencies
  • Sets up RSA with thinking, memory, and clarification behaviours
"""

import os
import sys
import json
import time
import shutil
import platform
import subprocess
import urllib.request
import urllib.error
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# ── Bootstrap: install rich before anything else ────────────────────────────
def _bootstrap_rich() -> None:
    try:
        import rich  # noqa: F401
    except ImportError:
        print("Installing display library (rich)…")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "rich", "--quiet"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

_bootstrap_rich()

from rich import print as rprint  # noqa: E402
from rich.console import Console  # noqa: E402
from rich.panel import Panel  # noqa: E402
from rich.table import Table  # noqa: E402
from rich.progress import (  # noqa: E402
    Progress, SpinnerColumn, BarColumn, TextColumn,
    DownloadColumn, TransferSpeedColumn, TimeRemainingColumn,
)
from rich.prompt import Prompt, Confirm  # noqa: E402
from rich.rule import Rule  # noqa: E402
from rich.text import Text  # noqa: E402
from rich.align import Align  # noqa: E402
from rich import box  # noqa: E402
from rich.markup import escape  # noqa: E402
from rich.live import Live  # noqa: E402

console = Console()

# ── Constants ──────────────────────────────────────────────────────────────────
INSTALL_DIR = Path.home() / ".rsa_agent"
MEMORY_FILE = INSTALL_DIR / "memory.json"
CONFIG_FILE = INSTALL_DIR / "config.json"
KB_FILE     = INSTALL_DIR / "knowledge_bank.json"  # v3.0 — Knowledge Bank
LOG_FILE    = INSTALL_DIR / "rsa_agent.log"        # v3.0 — created by agent at runtime
AGENT_FILE  = Path(__file__).parent / "rsa_agent.py"
VENV_DIR    = Path(__file__).parent / "rsa_venv"   # venv lives next to installer
OLLAMA_API  = "http://localhost:11434"

PYTHON_DEPS = [
    "streamlit>=1.35.0",
    "requests>=2.31.0",
    "psutil>=5.9.0",
]


# ── Venv helpers ───────────────────────────────────────────────────────────────
def get_venv_python() -> Path:
    """Return the path to the Python executable inside the venv."""
    if platform.system() == "Windows":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def get_venv_streamlit() -> Path:
    """Return the path to the streamlit executable inside the venv."""
    if platform.system() == "Windows":
        return VENV_DIR / "Scripts" / "streamlit.exe"
    return VENV_DIR / "bin" / "streamlit"


def get_venv_activate() -> str:
    """Return the shell command to activate the venv (for display only)."""
    if platform.system() == "Windows":
        return str(VENV_DIR / "Scripts" / "activate.bat")
    return f"source {VENV_DIR / 'bin' / 'activate'}"


def create_venv(console: Console) -> bool:
    """
    Create a virtual environment at VENV_DIR.
    Re-uses an existing venv without recreating it.
    Returns True on success, False on failure.
    """
    if VENV_DIR.exists() and get_venv_python().exists():
        console.print(f"  [green]✔ Virtual environment already exists[/green] ({VENV_DIR.name}/)")
        return True

    console.print(f"  Creating virtual environment at [cyan]{VENV_DIR}[/cyan] …")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "venv", str(VENV_DIR)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Upgrade pip inside the venv silently
        subprocess.check_call(
            [str(get_venv_python()), "-m", "pip", "install", "--upgrade", "pip", "--quiet"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        console.print(f"  [green]✔ Virtual environment created[/green] ({VENV_DIR.name}/)")
        return True
    except subprocess.CalledProcessError as e:
        console.print(f"  [red]✘ Failed to create virtual environment: {e}[/red]")
        return False
    except FileNotFoundError:
        console.print("  [red]✘ Python venv module not found. Install python3-venv and retry.[/red]")
        return False

# ── Model catalogue ────────────────────────────────────────────────────────────
@dataclass
class ModelSpec:
    name: str                         # ollama pull name
    display: str                      # friendly name
    size_gb: float                    # download size GB
    ram_required_gb: int              # minimum free RAM to run
    vram_required_gb: int             # min VRAM (0 = CPU-only is fine)
    reasoning: str                    # reasoning quality: basic / good / strong / best
    speed: str                        # fast / medium / slow
    has_native_thinking: bool         # native <think> token support
    best_for: str                     # one-liner description
    tags: list[str] = field(default_factory=list)

MODEL_CATALOGUE: list[ModelSpec] = [
    ModelSpec(
        name="phi3.5:3.8b",
        display="Phi 3.5 Mini (3.8B)",
        size_gb=2.2,
        ram_required_gb=4,
        vram_required_gb=0,
        reasoning="basic",
        speed="fast",
        has_native_thinking=False,
        best_for="Ultra-low RAM systems, fast iteration",
        tags=["lightweight", "cpu"],
    ),
    ModelSpec(
        name="mistral:7b",
        display="Mistral 7B",
        size_gb=4.1,
        ram_required_gb=8,
        vram_required_gb=0,
        reasoning="good",
        speed="medium",
        has_native_thinking=False,
        best_for="Structured outputs, documents, specs",
        tags=["balanced", "cpu", "structured"],
    ),
    ModelSpec(
        name="llama3.1:8b",
        display="Llama 3.1 8B",
        size_gb=4.7,
        ram_required_gb=10,
        vram_required_gb=0,
        reasoning="good",
        speed="medium",
        has_native_thinking=False,
        best_for="General analysis, well-rounded performance",
        tags=["balanced", "cpu"],
    ),
    ModelSpec(
        name="deepseek-r1:8b",
        display="DeepSeek R1 8B ⭐ (Recommended for RSA)",
        size_gb=4.9,
        ram_required_gb=10,
        vram_required_gb=0,
        reasoning="strong",
        speed="medium",
        has_native_thinking=True,
        best_for="Structured reasoning with native <think> blocks — ideal for RSA",
        tags=["thinking", "structured", "cpu", "recommended"],
    ),
    ModelSpec(
        name="deepseek-r1:14b",
        display="DeepSeek R1 14B",
        size_gb=9.0,
        ram_required_gb=18,
        vram_required_gb=0,
        reasoning="strong",
        speed="medium",
        has_native_thinking=True,
        best_for="Better reasoning depth, still CPU-viable on 32GB RAM",
        tags=["thinking", "structured", "cpu"],
    ),
    ModelSpec(
        name="qwen2.5:14b",
        display="Qwen 2.5 14B",
        size_gb=9.0,
        ram_required_gb=18,
        vram_required_gb=0,
        reasoning="strong",
        speed="medium",
        has_native_thinking=False,
        best_for="Excellent at following structured prompts and output formats",
        tags=["structured", "cpu"],
    ),
    ModelSpec(
        name="deepseek-r1:32b",
        display="DeepSeek R1 32B",
        size_gb=20.0,
        ram_required_gb=36,
        vram_required_gb=16,
        reasoning="best",
        speed="slow",
        has_native_thinking=True,
        best_for="Maximum reasoning quality when you have the hardware",
        tags=["thinking", "structured", "gpu"],
    ),
    ModelSpec(
        name="llama3.1:70b",
        display="Llama 3.1 70B",
        size_gb=42.0,
        ram_required_gb=64,
        vram_required_gb=40,
        reasoning="best",
        speed="slow",
        has_native_thinking=False,
        best_for="Enterprise-grade quality — needs heavy hardware",
        tags=["high-end", "gpu"],
    ),
]

# ── Hardware profile ───────────────────────────────────────────────────────────
@dataclass
class HardwareProfile:
    cpu_name: str
    cpu_cores: int
    cpu_freq_ghz: float
    total_ram_gb: float
    available_ram_gb: float
    disk_free_gb: float
    gpu_name: Optional[str]
    gpu_vram_gb: float
    os_name: str
    python_version: str
    has_cuda: bool
    has_rocm: bool


def _run(cmd: list[str], timeout: int = 10) -> str:
    """Run a shell command and return stdout, empty string on failure."""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
        return result.stdout.strip()
    except Exception:
        return ""


def detect_gpu_nvidia() -> tuple[Optional[str], float]:
    """Return (gpu_name, vram_gb) for NVIDIA GPU via nvidia-smi."""
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    if not out:
        return None, 0.0
    try:
        parts = out.split(",")
        name = parts[0].strip()
        vram_mb = float(parts[1].strip())
        return name, round(vram_mb / 1024, 1)
    except Exception:
        return None, 0.0


def detect_gpu_amd() -> tuple[Optional[str], float]:
    """Return (gpu_name, vram_gb) for AMD GPU via rocm-smi."""
    out = _run(["rocm-smi", "--showproductname"])
    if out:
        name = out.split("\n")[0].strip()
        return name, 0.0  # VRAM detection is complex on ROCm; conservative estimate
    return None, 0.0


def detect_gpu_windows_wmi() -> tuple[Optional[str], float]:
    """Return (gpu_name, vram_gb) via Windows wmic (works without CUDA)."""
    out = _run(["wmic", "path", "win32_VideoController", "get", "name,AdapterRAM", "/format:csv"])
    if not out:
        return None, 0.0
    for line in out.split("\n"):
        parts = [p.strip() for p in line.split(",") if p.strip()]
        if len(parts) >= 3:
            try:
                name = parts[1]
                vram_bytes = int(parts[2])
                return name, round(vram_bytes / (1024 ** 3), 1)
            except Exception:
                continue
    return None, 0.0


def profile_hardware() -> HardwareProfile:
    """Collect CPU, RAM, disk, GPU stats from the current machine."""
    import psutil

    cpu_freq = psutil.cpu_freq()
    freq_ghz = round((cpu_freq.max if cpu_freq else 0) / 1000, 2)

    vm = psutil.virtual_memory()
    total_ram = round(vm.total / (1024 ** 3), 1)
    avail_ram = round(vm.available / (1024 ** 3), 1)

    disk = psutil.disk_usage(str(Path.home()))
    disk_free = round(disk.free / (1024 ** 3), 1)

    # CPU name
    cpu_name = platform.processor() or "Unknown CPU"
    if platform.system() == "Windows":
        wmic_cpu = _run(["wmic", "cpu", "get", "name", "/format:list"])
        for line in wmic_cpu.split("\n"):
            if line.startswith("Name="):
                cpu_name = line.split("=", 1)[1].strip()
                break
    elif platform.system() == "Linux":
        for line in _run(["cat", "/proc/cpuinfo"]).split("\n"):
            if "model name" in line:
                cpu_name = line.split(":", 1)[1].strip()
                break

    # GPU detection — try multiple methods
    gpu_name, gpu_vram = detect_gpu_nvidia()
    has_cuda = gpu_name is not None
    has_rocm = False

    if not gpu_name:
        gpu_name, gpu_vram = detect_gpu_amd()
        has_rocm = gpu_name is not None

    if not gpu_name and platform.system() == "Windows":
        gpu_name, gpu_vram = detect_gpu_windows_wmi()

    return HardwareProfile(
        cpu_name=cpu_name,
        cpu_cores=psutil.cpu_count(logical=False) or 1,
        cpu_freq_ghz=freq_ghz,
        total_ram_gb=total_ram,
        available_ram_gb=avail_ram,
        disk_free_gb=disk_free,
        gpu_name=gpu_name,
        gpu_vram_gb=gpu_vram,
        os_name=f"{platform.system()} {platform.release()}",
        python_version=platform.python_version(),
        has_cuda=has_cuda,
        has_rocm=has_rocm,
    )


# ── Model recommendation engine ───────────────────────────────────────────────
def recommend_models(hw: HardwareProfile) -> list[tuple[ModelSpec, str]]:
    """
    Return an ordered list of (ModelSpec, reason) tuples suitable for this hardware.
    First entry is the primary recommendation.
    """
    results: list[tuple[ModelSpec, str]] = []
    disk = hw.disk_free_gb
    ram  = hw.available_ram_gb
    vram = hw.gpu_vram_gb

    for m in MODEL_CATALOGUE:
        if m.size_gb > disk - 1:            # need 1 GB headroom
            continue
        if m.ram_required_gb > ram + 4:     # allow slight overcommit
            continue
        if m.vram_required_gb > 0 and vram < m.vram_required_gb and ram < m.ram_required_gb:
            continue

        # Build a reason string
        reasons = []
        if m.has_native_thinking:
            reasons.append("native <think> reasoning")
        if "recommended" in m.tags:
            reasons.append("RSA framework optimised")
        if vram >= m.vram_required_gb > 0:
            reasons.append(f"GPU-accelerated ({hw.gpu_name})")
        elif m.vram_required_gb == 0:
            reasons.append("runs on CPU only")
        reasons.append(f"{m.size_gb} GB download")

        results.append((m, " · ".join(reasons)))

    # Sort: native thinking first, then reasoning quality, then speed
    order = {"best": 0, "strong": 1, "good": 2, "basic": 3}
    results.sort(key=lambda x: (
        0 if x[0].has_native_thinking else 1,
        order.get(x[0].reasoning, 9),
        x[0].size_gb,
    ))
    return results


# ── Ollama management ─────────────────────────────────────────────────────────
def is_ollama_installed() -> bool:
    return shutil.which("ollama") is not None


def is_ollama_running() -> bool:
    import urllib.request
    try:
        urllib.request.urlopen(f"{OLLAMA_API}/api/tags", timeout=3)
        return True
    except Exception:
        return False


def start_ollama() -> None:
    """Start Ollama server in background."""
    if platform.system() == "Windows":
        subprocess.Popen(
            ["ollama", "serve"],
            creationflags=subprocess.CREATE_NO_WINDOW,  # type: ignore[attr-defined]
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    time.sleep(3)


def get_ollama_install_url() -> str:
    system = platform.system()
    machine = platform.machine().lower()
    if system == "Windows":
        return "https://ollama.com/download/OllamaSetup.exe"
    elif system == "Darwin":
        return "https://ollama.com/download/Ollama-darwin.zip"
    else:
        return "https://ollama.com/install.sh"


def install_ollama_windows(console: Console) -> bool:
    """Download and run the Ollama Windows installer."""
    url = get_ollama_install_url()
    dest = Path.home() / "Downloads" / "OllamaSetup.exe"
    console.print(f"  [dim]Downloading from {url}[/dim]")

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            DownloadColumn(),
            TransferSpeedColumn(),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Downloading Ollama installer…", total=None)

            def _reporthook(count, block_size, total_size):
                if total_size > 0:
                    progress.update(task, total=total_size, completed=count * block_size)

            urllib.request.urlretrieve(url, dest, reporthook=_reporthook)

        console.print("  [dim]Launching installer — please follow the on-screen wizard…[/dim]")
        subprocess.run([str(dest)], check=True)
        return True
    except Exception as e:
        console.print(f"  [red]Download/install failed: {e}[/red]")
        return False


def install_ollama_unix(console: Console) -> bool:
    """Install Ollama via the official shell script on Linux/macOS."""
    try:
        console.print("  [dim]Running: curl -fsSL https://ollama.com/install.sh | sh[/dim]")
        subprocess.run(
            "curl -fsSL https://ollama.com/install.sh | sh",
            shell=True, check=True,
        )
        return True
    except Exception as e:
        console.print(f"  [red]Install script failed: {e}[/red]")
        return False


def pull_model(model_name: str, console: Console) -> bool:
    """Pull an Ollama model, streaming progress."""
    try:
        import requests
        console.print(f"\n  [cyan]Starting download of [bold]{model_name}[/bold]…[/cyan]")
        console.print("  [dim]This may take a while depending on your connection speed.[/dim]\n")

        with requests.post(
            f"{OLLAMA_API}/api/pull",
            json={"name": model_name},
            stream=True,
            timeout=3600,
        ) as resp:
            resp.raise_for_status()
            last_status = ""
            total = 0
            completed = 0

            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
                console=console,
                transient=True,
            ) as progress:
                task = progress.add_task(f"Pulling {model_name}", total=None)

                for line in resp.iter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    status = data.get("status", "")
                    if status != last_status:
                        progress.update(task, description=f"[cyan]{status}[/cyan]")
                        last_status = status

                    if "total" in data:
                        total = data["total"]
                        completed = data.get("completed", completed)
                        progress.update(task, total=total, completed=completed)

                    if status == "success":
                        progress.update(task, completed=total or 1, total=total or 1)
                        break

        return True
    except Exception as e:
        console.print(f"  [red]Model pull failed: {e}[/red]")
        return False


def list_installed_models() -> list[str]:
    """Return list of locally installed Ollama model names."""
    try:
        import requests
        r = requests.get(f"{OLLAMA_API}/api/tags", timeout=5)
        r.raise_for_status()
        return [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return []


# ── Python dependency installer ───────────────────────────────────────────────
def install_python_deps(console: Console) -> bool:
    """Install all required Python packages into the venv."""
    venv_pip = get_venv_python()
    console.print(f"  [dim]Target: {venv_pip}[/dim]\n")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        for dep in PYTHON_DEPS:
            task = progress.add_task(f"Installing {dep}…", total=None)
            try:
                subprocess.check_call(
                    [str(venv_pip), "-m", "pip", "install", dep, "--quiet"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                progress.stop_task(task)
                console.print(f"  [green]✔[/green] {dep}")
            except subprocess.CalledProcessError as e:
                console.print(f"  [red]✘[/red] {dep} — {e}")
                return False
    return True


# ── Config & directory setup ───────────────────────────────────────────────────
def setup_install_dir(model_name: str) -> None:
    """Create ~/.rsa_agent/ with config, empty memory store, and empty knowledge bank."""
    INSTALL_DIR.mkdir(parents=True, exist_ok=True)

    config = {
        "version": "3.0",
        "model": model_name,
        "ollama_url": OLLAMA_API,
        "backend": "ollama",
        "framework": "agents-to-act-like-opus",
        "venv_path": str(VENV_DIR),
        "venv_python": str(get_venv_python()),
        "venv_streamlit": str(get_venv_streamlit()),
        "features": {
            "thinking": True,
            "memory": True,
            "clarification": True,
            "knowledge_bank": True,   # v3.0
            "streaming": True,        # v3.0
            "activity_log": True,     # v3.0
        },
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    CONFIG_FILE.write_text(json.dumps(config, indent=2))

    if not MEMORY_FILE.exists():
        MEMORY_FILE.write_text(json.dumps({"sessions": [], "entities": {}}, indent=2))

    # Knowledge Bank — initialise empty if not present (entries added via UI)
    if not KB_FILE.exists():
        KB_FILE.write_text(json.dumps({"entries": []}, indent=2))

    # Log file is created automatically by Python's logging module at first run;
    # we just ensure the parent directory exists (already done above).


# ── Run-file creator ──────────────────────────────────────────────────────────
def create_run_file(console: Console) -> Optional[Path]:
    """
    Create an OS-appropriate launcher script next to installer.py.

    Windows  → run_rsa.bat   (double-click or cmd)
    macOS    → run_rsa.command (double-click in Finder, auto chmod +x)
    Linux    → run_rsa.sh    (terminal or file manager, auto chmod +x)

    Each script:
      1. Changes directory to the script's own location (portable)
      2. Starts Ollama in the background if not already running
      3. Waits briefly for Ollama to be ready
      4. Launches Streamlit via the venv's executable (no activation needed)
      5. Opens http://localhost:8501 automatically (where supported)
    """
    system    = platform.system()
    base_dir  = Path(__file__).parent
    agent     = AGENT_FILE.name  # rsa_agent.py

    # ── Windows .bat ──────────────────────────────────────────────────────────
    if system == "Windows":
        run_path = base_dir / "run_rsa.bat"
        content = f"""\
@echo off
title RSA — Requirement Specification Agent
cd /d "%~dp0"

echo.
echo  ╔══════════════════════════════════════════╗
echo  ║   RSA · Requirement Specification Agent  ║
echo  ╚══════════════════════════════════════════╝
echo.

:: Start Ollama server if not already running
tasklist /FI "IMAGENAME eq ollama.exe" 2>NUL | find /I /N "ollama.exe" >NUL
if errorlevel 1 (
    echo  [*] Starting Ollama server...
    start /B "" ollama serve >NUL 2>&1
    timeout /t 4 /nobreak >NUL
    echo  [OK] Ollama started
) else (
    echo  [OK] Ollama already running
)

echo.
echo  [*] Launching RSA Agent...
echo  [*] Opening http://localhost:8501
echo.

"{VENV_DIR}\\Scripts\\streamlit.exe" run "{agent}" --server.headless false

echo.
echo  RSA has stopped.
pause
"""
        run_path.write_text(content, encoding="utf-8")
        console.print(f"  [green]✔[/green] Created [bold]run_rsa.bat[/bold]  (double-click or run from cmd)")

    # ── macOS .command ────────────────────────────────────────────────────────
    elif system == "Darwin":
        run_path = base_dir / "run_rsa.command"
        content = f"""\
#!/bin/bash
# RSA — Requirement Specification Agent launcher
# Double-click this file in Finder to start RSA.

# Move to the directory containing this script
cd "$(dirname "$0")"

echo ""
echo "  ╔══════════════════════════════════════════╗"
echo "  ║   RSA · Requirement Specification Agent  ║"
echo "  ╚══════════════════════════════════════════╝"
echo ""

# Start Ollama if not running
if ! pgrep -x "ollama" > /dev/null 2>&1; then
    echo "  [*] Starting Ollama server..."
    ollama serve > /dev/null 2>&1 &
    sleep 4
    echo "  [OK] Ollama started"
else
    echo "  [OK] Ollama already running"
fi

echo ""
echo "  [*] Launching RSA Agent..."
echo "  [*] Opening http://localhost:8501"
echo ""

# Open browser after a short delay
sleep 2 && open "http://localhost:8501" &

"{VENV_DIR}/bin/streamlit" run "{agent}" --server.headless true

echo ""
echo "  RSA has stopped. You may close this window."
"""
        run_path.write_text(content, encoding="utf-8")
        try:
            os.chmod(run_path, 0o755)
        except Exception:
            pass
        console.print(f"  [green]✔[/green] Created [bold]run_rsa.command[/bold]  (double-click in Finder)")

    # ── Linux .sh ─────────────────────────────────────────────────────────────
    else:
        run_path = base_dir / "run_rsa.sh"
        content = f"""\
#!/bin/bash
# RSA — Requirement Specification Agent launcher
# Run with: bash run_rsa.sh
# Or make executable once: chmod +x run_rsa.sh && ./run_rsa.sh

# Move to the directory containing this script
cd "$(dirname "$(realpath "$0")")"

echo ""
echo "  ╔══════════════════════════════════════════╗"
echo "  ║   RSA · Requirement Specification Agent  ║"
echo "  ╚══════════════════════════════════════════╝"
echo ""

# Start Ollama if not running
if ! pgrep -x "ollama" > /dev/null 2>&1; then
    echo "  [*] Starting Ollama server..."
    ollama serve > /dev/null 2>&1 &
    sleep 4
    echo "  [OK] Ollama started"
else
    echo "  [OK] Ollama already running"
fi

echo ""
echo "  [*] Launching RSA Agent..."
echo "  [*] Opening http://localhost:8501"
echo ""

# Try to open browser (works on most Linux desktop environments)
( sleep 2 && xdg-open "http://localhost:8501" > /dev/null 2>&1 ) &

"{VENV_DIR}/bin/streamlit" run "{agent}" --server.headless true

echo ""
echo "  RSA has stopped."
"""
        run_path.write_text(content, encoding="utf-8")
        try:
            os.chmod(run_path, 0o755)
        except Exception:
            pass
        console.print(f"  [green]✔[/green] Created [bold]run_rsa.sh[/bold]  (bash run_rsa.sh  or  ./run_rsa.sh)")

    return run_path


# ── Display helpers ────────────────────────────────────────────────────────────
def print_banner(console: Console) -> None:
    banner = """
╔══════════════════════════════════════════════════════════════╗
║        RSA  ·  Requirement Specification Agent              ║
║        Smart Installer  ·  v2.1                             ║
║        Powered by Agents-to-Act-Like-Opus Framework         ║
╚══════════════════════════════════════════════════════════════╝"""
    console.print(f"[bold cyan]{banner}[/bold cyan]")
    console.print()


def print_hardware_table(hw: HardwareProfile, console: Console) -> None:
    table = Table(
        title="[bold]System Profile[/bold]",
        box=box.ROUNDED,
        border_style="cyan",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Component", style="dim", width=22)
    table.add_column("Details", style="white")
    table.add_column("Status", justify="center", width=12)

    def status(ok: bool, warn: bool = False) -> str:
        if ok:
            return "[green]✔ Good[/green]"
        if warn:
            return "[yellow]⚠ Limited[/yellow]"
        return "[red]✘ Low[/red]"

    table.add_row("OS", hw.os_name, "[green]✔[/green]")
    table.add_row("Python", hw.python_version, "[green]✔[/green]")
    table.add_row("CPU", hw.cpu_name[:48], "[green]✔[/green]")
    table.add_row("CPU Cores", str(hw.cpu_cores), status(hw.cpu_cores >= 4, hw.cpu_cores >= 2))
    table.add_row("CPU Freq", f"{hw.cpu_freq_ghz} GHz", "[green]✔[/green]")
    table.add_row("Total RAM", f"{hw.total_ram_gb} GB", status(hw.total_ram_gb >= 16, hw.total_ram_gb >= 8))
    table.add_row("Available RAM", f"{hw.available_ram_gb} GB", status(hw.available_ram_gb >= 10, hw.available_ram_gb >= 6))
    table.add_row("Free Disk", f"{hw.disk_free_gb} GB", status(hw.disk_free_gb >= 15, hw.disk_free_gb >= 5))

    if hw.gpu_name:
        table.add_row("GPU", hw.gpu_name[:48], "[green]✔ Detected[/green]")
        table.add_row("GPU VRAM", f"{hw.gpu_vram_gb} GB", status(hw.gpu_vram_gb >= 8, hw.gpu_vram_gb >= 4))
        table.add_row("CUDA", "Available" if hw.has_cuda else "Not available",
                      "[green]✔[/green]" if hw.has_cuda else "[dim]–[/dim]")
    else:
        table.add_row("GPU", "None detected — CPU inference will be used", "[yellow]⚠[/yellow]")

    console.print()
    console.print(table)
    console.print()


def print_model_table(candidates: list[tuple[ModelSpec, str]], console: Console, hw: HardwareProfile) -> None:
    table = Table(
        title="[bold]Model Recommendations for Your System[/bold]",
        box=box.ROUNDED,
        border_style="cyan",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("#", width=3, justify="right")
    table.add_column("Model", width=32)
    table.add_column("Size", width=7, justify="right")
    table.add_column("Reasoning", width=10)
    table.add_column("Thinking", width=9, justify="center")
    table.add_column("Speed", width=8)
    table.add_column("Why it fits", style="dim")

    reasoning_colour = {"best": "green", "strong": "cyan", "good": "yellow", "basic": "dim"}

    for i, (m, reason) in enumerate(candidates[:6], start=1):
        is_top = i == 1
        model_label = f"[bold cyan]{m.display}[/bold cyan]" if is_top else m.display
        table.add_row(
            f"[bold]{i}[/bold]" if is_top else str(i),
            model_label,
            f"{m.size_gb} GB",
            f"[{reasoning_colour.get(m.reasoning, 'white')}]{m.reasoning}[/{reasoning_colour.get(m.reasoning, 'white')}]",
            "[bold green]✔ yes[/bold green]" if m.has_native_thinking else "[dim]–[/dim]",
            m.speed,
            reason[:60],
        )

    console.print()
    console.print(table)
    console.print(
        "  [dim]Tip: Models with native thinking (✔) pair best with the Opus framework's "
        "<think> reasoning protocol.[/dim]"
    )
    console.print()


# ── Checklist display ─────────────────────────────────────────────────────────
def print_step(label: str, status: str = "running", console: Console = console) -> None:
    icons = {"running": "[yellow]◌[/yellow]", "ok": "[green]✔[/green]", "fail": "[red]✘[/red]", "skip": "[dim]–[/dim]"}
    console.print(f"  {icons.get(status, '?')} {label}")


# ── Main installer flow ────────────────────────────────────────────────────────
def main() -> None:  # noqa: C901
    console.clear()
    print_banner(console)

    # ── Phase 1: System profiling ──────────────────────────────────────────
    console.print(Rule("[bold cyan]Phase 1 · System Profiling[/bold cyan]", style="cyan"))
    console.print()

    # Ensure psutil available in the system Python for hardware profiling
    # (venv doesn't exist yet at this point — it's created in Phase 3)
    try:
        import psutil  # noqa: F401
    except ImportError:
        console.print("  [yellow]Installing psutil for hardware detection…[/yellow]")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "psutil", "--quiet"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    with console.status("[cyan]Scanning hardware…[/cyan]", spinner="dots"):
        hw = profile_hardware()

    print_hardware_table(hw, console)

    # ── Phase 2: Model recommendation ─────────────────────────────────────
    console.print(Rule("[bold cyan]Phase 2 · Model Selection[/bold cyan]", style="cyan"))

    candidates = recommend_models(hw)
    if not candidates:
        console.print("[red]ERROR: No compatible models found for your disk/RAM configuration.[/red]")
        console.print(f"  Free disk: {hw.disk_free_gb} GB  |  Available RAM: {hw.available_ram_gb} GB")
        console.print("  Please free up at least 3 GB of disk space and retry.")
        sys.exit(1)

    print_model_table(candidates, console, hw)

    top_model = candidates[0][0]
    console.print(
        Panel(
            f"[bold green]Primary recommendation: {top_model.display}[/bold green]\n"
            f"[dim]{top_model.best_for}[/dim]\n\n"
            f"Download size: [cyan]{top_model.size_gb} GB[/cyan]  |  "
            f"Native thinking: {'[green]Yes[/green]' if top_model.has_native_thinking else '[yellow]No[/yellow]'}  |  "
            f"Speed: [cyan]{top_model.speed}[/cyan]",
            border_style="green",
            title="[bold]Recommended Model[/bold]",
        )
    )

    choice_str = Prompt.ask(
        "\n  Enter model number to use (or press Enter to accept recommendation)",
        default="1",
    )
    try:
        idx = int(choice_str.strip()) - 1
        selected_model = candidates[min(idx, len(candidates) - 1)][0]
    except ValueError:
        selected_model = top_model

    console.print(f"\n  [green]✔[/green] Selected: [bold]{selected_model.display}[/bold] ({selected_model.name})")

    # ── Phase 3: Virtual Environment ──────────────────────────────────────
    console.print()
    console.print(Rule("[bold cyan]Phase 3 · Virtual Environment[/bold cyan]", style="cyan"))
    console.print()

    if not create_venv(console):
        console.print("\n  [red]Cannot continue without a virtual environment.[/red]")
        sys.exit(1)

    # ── Phase 4: Python dependencies ───────────────────────────────────────
    console.print()
    console.print(Rule("[bold cyan]Phase 4 · Python Dependencies[/bold cyan]", style="cyan"))
    console.print()

    console.print("  Installing required packages into venv…\n")
    if not install_python_deps(console):
        console.print("\n  [red]Dependency installation failed. Check pip in venv.[/red]")
        sys.exit(1)
    console.print()
    console.print("  [green]✔ All Python packages installed into venv[/green]")

    # ── Phase 5: Ollama ────────────────────────────────────────────────────
    console.print()
    console.print(Rule("[bold cyan]Phase 5 · Ollama Setup[/bold cyan]", style="cyan"))
    console.print()

    if is_ollama_installed():
        console.print("  [green]✔ Ollama already installed[/green]")
    else:
        console.print("  [yellow]Ollama not found. Installing now…[/yellow]")
        if platform.system() == "Windows":
            ok = install_ollama_windows(console)
        else:
            ok = install_ollama_unix(console)

        if not ok:
            console.print()
            console.print("  [red]Automatic Ollama installation failed.[/red]")
            console.print("  Please install manually from: [link]https://ollama.com/download[/link]")
            console.print("  Then re-run this installer.")
            sys.exit(1)
        console.print("  [green]✔ Ollama installed[/green]")

    # Start Ollama if not running
    if not is_ollama_running():
        console.print("  [yellow]Starting Ollama server…[/yellow]")
        start_ollama()
        if not is_ollama_running():
            console.print("  [red]Could not start Ollama automatically.[/red]")
            console.print("  Please run [bold]ollama serve[/bold] in another terminal, then re-run this installer.")
            sys.exit(1)
    console.print("  [green]✔ Ollama server running[/green]")

    # ── Phase 6: Model download ────────────────────────────────────────────
    console.print()
    console.print(Rule("[bold cyan]Phase 6 · Model Download[/bold cyan]", style="cyan"))
    console.print()

    installed = list_installed_models()
    model_already_installed = any(
        selected_model.name in m or m in selected_model.name for m in installed
    )

    if model_already_installed:
        console.print(f"  [green]✔ {selected_model.name} already installed — skipping download[/green]")
    else:
        console.print(f"  [cyan]Downloading {selected_model.display} ({selected_model.size_gb} GB)…[/cyan]")

        if hw.disk_free_gb < selected_model.size_gb + 1.0:
            console.print(
                f"  [red]Insufficient disk space. Need {selected_model.size_gb + 1} GB, "
                f"have {hw.disk_free_gb} GB.[/red]"
            )
            sys.exit(1)

        if not pull_model(selected_model.name, console):
            console.print("\n  [red]Model download failed.[/red]")
            console.print(f"  You can retry manually with: [bold]ollama pull {selected_model.name}[/bold]")
            sys.exit(1)

        console.print(f"\n  [green]✔ {selected_model.name} downloaded and ready[/green]")

    # ── Phase 7: Directory & config setup ─────────────────────────────────
    console.print()
    console.print(Rule("[bold cyan]Phase 7 · Configuration[/bold cyan]", style="cyan"))
    console.print()

    setup_install_dir(selected_model.name)
    console.print(f"  [green]✔ Config written to[/green]        {CONFIG_FILE}")
    console.print(f"  [green]✔ Memory store created at[/green]  {MEMORY_FILE}")
    console.print(f"  [green]✔ Knowledge bank created at[/green] {KB_FILE}")
    console.print(f"  [dim]  Activity log will be created at  {LOG_FILE} (on first run)[/dim]")

    # ── Phase 8: Run-file creation ─────────────────────────────────────────
    console.print()
    console.print(Rule("[bold cyan]Phase 8 · Launcher Script[/bold cyan]", style="cyan"))
    console.print()

    run_file = create_run_file(console)

    # ── Summary ────────────────────────────────────────────────────────────
    console.print()
    console.print(Rule("[bold green]Installation Complete[/bold green]", style="green"))
    console.print()

    summary = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    summary.add_column("Key", style="dim", width=26)
    summary.add_column("Value", style="white")

    summary.add_row("Model", f"{selected_model.display} ({selected_model.name})")
    summary.add_row("Native Thinking", "✔ Yes" if selected_model.has_native_thinking else "No")
    summary.add_row("Memory Retention", "✔ Enabled (persists between sessions)")
    summary.add_row("Clarification Mode", "✔ Enabled (stops on ambiguity)")
    summary.add_row("Knowledge Bank", "✔ Enabled (add entries via sidebar)")
    summary.add_row("Live Streaming", "✔ Enabled (token-by-token output)")
    summary.add_row("Activity Log", "✔ Enabled (UI panel + file on disk)")
    summary.add_row("Thinking Framework", "✔ Agents-to-Act-Like-Opus integrated")
    summary.add_row("Virtual Env", str(VENV_DIR))
    summary.add_row("Launcher Script", str(run_file) if run_file else "not created")
    summary.add_row("Config", str(CONFIG_FILE))
    summary.add_row("Knowledge Bank file", str(KB_FILE))
    summary.add_row("Activity Log file", str(LOG_FILE))

    console.print(summary)
    console.print()

    # Build launch commands using venv executables
    streamlit_bin = get_venv_streamlit()
    run_file_name = run_file.name if run_file else "run_rsa.sh"

    if platform.system() == "Windows":
        launch_cmd    = f'rsa_venv\\Scripts\\streamlit run rsa_agent.py'
        activate_cmd  = f'rsa_venv\\Scripts\\activate'
        run_file_hint = f'Double-click  [bold cyan]{run_file_name}[/bold cyan]  or run it from cmd'
    elif platform.system() == "Darwin":
        launch_cmd    = f'rsa_venv/bin/streamlit run rsa_agent.py'
        activate_cmd  = f'source rsa_venv/bin/activate'
        run_file_hint = f'Double-click  [bold cyan]{run_file_name}[/bold cyan]  in Finder'
    else:
        launch_cmd    = f'rsa_venv/bin/streamlit run rsa_agent.py'
        activate_cmd  = f'source rsa_venv/bin/activate'
        run_file_hint = f'[bold cyan]bash {run_file_name}[/bold cyan]  or  [bold cyan]./{run_file_name}[/bold cyan]'

    console.print(
        Panel(
            f"[bold green]Easiest way to launch RSA — use the run script:[/bold green]\n\n"
            f"  {run_file_hint}\n\n"
            f"[dim]──────────────────────────────────────────[/dim]\n"
            f"[dim]Or manually (no activation needed):[/dim]\n"
            f"  [cyan]{launch_cmd}[/cyan]\n\n"
            f"[dim]Or activate venv first:[/dim]\n"
            f"  [cyan]{activate_cmd}[/cyan]\n"
            f"  [cyan]streamlit run rsa_agent.py[/cyan]\n\n"
            f"  Opens at: [link]http://localhost:8501[/link]",
            border_style="green",
            title="[bold]Ready to Launch[/bold]",
        )
    )
    console.print()

    # Offer to launch immediately
    if Confirm.ask("  Launch RSA now?", default=True):
        console.print("\n  [cyan]Starting RSA Agent inside venv…[/cyan]")
        try:
            subprocess.run([str(streamlit_bin), "run", str(AGENT_FILE)], check=True)
        except KeyboardInterrupt:
            console.print("\n  [dim]RSA stopped.[/dim]")
        except FileNotFoundError:
            console.print(f"\n  [yellow]Could not find streamlit in venv.[/yellow]")
            console.print(f"  Use the launcher script instead: [bold]{run_file_name}[/bold]")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n\n  [dim]Installer cancelled.[/dim]")
        sys.exit(0)
