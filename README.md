# NL2TCL - Natural Language to FPGA Pipeline

Convert natural language commands into Yosys TCL scripts for FPGA design using a locally-run Ollama LLM.

## Features

- **Natural Language → TCL**: Describe what you want in plain English, get executable Yosys TCL
- **Simulation**: Run testbenches with iverilog/vvp
- **Synthesis**: Target iCE40, ECP5, or generic FPGA
- **Reports**: Generate combined simulation + synthesis reports
- **Interactive CLI**: Menu-driven interface with file selection
- **First-Run Setup Wizard**: Automatically detects your hardware and recommends appropriate models

## Quick Start

```bash
# Clone the repository
git clone https://github.com/collinsoik/nl2tcl.git
cd nl2tcl

# Run the application
python3 main.py
```

On first run, the **setup wizard** will guide you through:
1. Checking Python dependencies
2. Detecting your hardware (NVIDIA GPU / Apple Silicon / CPU)
3. Recommending and installing an appropriate LLM model
4. Verifying Yosys and iverilog are installed

## Requirements

### System Dependencies

| Tool | Purpose | Installation |
|------|---------|--------------|
| [Ollama](https://ollama.ai/) | Local LLM server | See [ollama.ai](https://ollama.ai/) |
| [Yosys](https://github.com/YosysHQ/yosys) | FPGA synthesis | `sudo apt install yosys` (Linux) / `brew install yosys` (macOS) |
| [iverilog](http://iverilog.icarus.com/) | Verilog simulation | `sudo apt install iverilog` (Linux) / `brew install icarus-verilog` (macOS) |

### Python Dependencies

```bash
# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate  # Linux/macOS

# Install dependencies
pip install -r requirements.txt
```

## Setup Wizard

The setup wizard runs automatically on first launch and helps configure the tool for your system.

### Hardware Detection

The wizard detects your hardware and recommends models based on available resources:

| Hardware Tier | GPU/Memory | Recommended Models |
|---------------|------------|-------------------|
| **High** | NVIDIA 12GB+ VRAM or Apple Silicon 48GB+ | `qwen2.5-coder:32b`, `deepseek-coder-v2:16b` |
| **Medium** | NVIDIA 8GB+ VRAM or Apple Silicon 32GB+ | `qwen2.5-coder:14b`, `deepseek-coder:6.7b` |
| **Low** | Less than above | `qwen2.5-coder:7b`, `deepseek-coder:1.3b`, `codegemma:2b` |

### Switching Models

If the selected model doesn't work well on your system, you can switch models:
- Press `m` at startup when prompted
- Select a different model from the recommendations
- Or enter a custom Ollama model name

## Usage

```bash
python3 main.py
```

### Menu Options

1. **Natural Language → TCL**: Type requests like "synthesize my blinky design for ice40"
2. **Full Pipeline**: Run simulation + synthesis + report generation
3. **Simulation Only**: Run testbench with iverilog
4. **Synthesis Only**: Synthesize for target FPGA
5. **Generate Report**: Create a combined report

### Adding Your Designs

Place your Verilog files in the `designs/` folder:
- Design files: `designs/mydesign.v`
- Testbenches: `designs/mydesign_tb.v` (auto-detected)

## Project Structure

```
├── main.py                 # Interactive CLI entry point
├── setup.py                # First-run setup wizard
├── ollama_client.py        # Ollama API wrapper
├── tcl_generator.py        # LLM prompt → TCL generation
├── tcl_validator.py        # TCL safety/syntax validation
├── yosys_executor.py       # Yosys execution wrapper
├── simulation.py           # iverilog/vvp simulation runner
├── pipeline.py             # Multi-step orchestrator
├── report_generator.py     # Report generation
├── config.py               # Configuration constants
├── prompts/
│   ├── system_prompt.txt   # LLM system prompt
│   └── few_shot_examples.txt # Few-shot examples
├── parsers/
│   ├── yosys_parser.py     # Parse Yosys output
│   └── sim_parser.py       # Parse simulation results
├── designs/                # Your Verilog designs go here
│   ├── blinky.v            # Example: LED blinker
│   └── blinky_tb.v         # Example: Testbench
└── output/                 # Generated outputs
    ├── generated_tcl/      # TCL scripts
    ├── sim/                # VCD waveforms
    └── reports/            # Generated reports
```

## Example Session

```
$ python3 main.py

============================================================
     NL2TCL - Natural Language to FPGA Pipeline
============================================================
  Ollama + Yosys + iverilog
============================================================

What would you like to do?
----------------------------------------
  1) Natural language → TCL command
  2) Full pipeline (test + synth + report)
  3) Run simulation only
  4) Run synthesis only
  5) Generate report
  q) Quit
----------------------------------------
Enter choice: 1

Enter request (or 'back' for menu): synthesize my blinky design for ice40

--- Generated TCL ---
yosys -import
read_verilog designs/blinky.v
synth_ice40
write_json output/blinky.json
---------------------

Execute this TCL in Yosys? [y/N]: y

--- Yosys Output ---
...
Number of cells:         71
  SB_CARRY              22
  SB_DFF                25
  SB_LUT4               24
```

## Timeout Handling

If a model takes too long to respond (default: 120 seconds), you'll see options to:
1. Switch to a smaller/faster model
2. Retry with a longer timeout (5, 10, or 15 minutes)
3. Cancel and return to menu

This is especially helpful when trying larger models that may be too slow for your hardware.

## Supported Model Types

The TCL generator automatically handles models with "thinking" capabilities (like `deepseek-r1` or `qwen-qwq`) by stripping `<think>...</think>` blocks from responses before processing.

## Configuration

Edit `config.py` to change:
- `OLLAMA_HOST`: Ollama server address (default: `http://localhost:11434`)
- `DEFAULT_MODEL`: Default LLM model (set by setup wizard)
- Timeout settings

Note: `config.py` is updated by the setup wizard with your selected model.

## Troubleshooting

### Model too slow or timing out
- Press `m` at startup to switch to a smaller model
- Try `qwen2.5-coder:7b` or `codegemma:2b` for faster responses

### Missing dependencies
- Re-run setup: delete `.setup_complete` and restart `python3 main.py`
- The wizard will re-check all dependencies

### Ollama not running
- Start Ollama with `ollama serve` in a separate terminal
- Verify it's running: `curl http://localhost:11434/api/tags`

## Platforms

- **Linux**: Fully tested (Ubuntu/Debian)
- **macOS**: Supported (Apple Silicon and Intel)
- **Windows**: Not currently supported

## License

MIT
