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

"/home/dragonsin/Documents/proj/rsa-Sonnet4.6/rsa_venv/bin/streamlit" run "rsa_agent.py" --server.headless true

echo ""
echo "  RSA has stopped."
