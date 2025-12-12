#!/bin/bash
# Run this script after installing git to initialize the repository

set -e

cd "$(dirname "$0")"

echo "Initializing git repository..."
git init

echo "Adding all files..."
git add .

echo "Creating initial commit..."
git commit -m "$(cat <<'EOF'
Initial commit: NL2TCL - Natural Language to FPGA Pipeline

Features:
- Natural language → Yosys TCL conversion using Ollama LLM
- Interactive menu-driven CLI
- Simulation support with iverilog/vvp
- Synthesis for iCE40, ECP5, and generic FPGA targets
- Automated report generation (simulation + synthesis)
- TCL validation and security checks

Components:
- ollama_client.py: Ollama API wrapper
- tcl_generator.py: LLM prompt → TCL generation
- tcl_validator.py: Safety/syntax validation
- yosys_executor.py: Yosys execution wrapper
- simulation.py: iverilog/vvp runner
- pipeline.py: Multi-step orchestrator
- report_generator.py: Report generation

Example design:
- designs/blinky.v: Simple LED blinker
- designs/blinky_tb.v: Testbench

🤖 Generated with [Claude Code](https://claude.com/claude-code)

Co-Authored-By: Claude Opus 4.5 <noreply@anthropic.com>
EOF
)"

echo ""
echo "Done! Repository initialized with initial commit."
echo ""
echo "To push to GitHub:"
echo "  1. Create a new repository on GitHub (don't initialize with README)"
echo "  2. Run: git remote add origin git@github.com:YOUR_USERNAME/nl2tcl.git"
echo "  3. Run: git branch -M main"
echo "  4. Run: git push -u origin main"
