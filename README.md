# NL2TCL - Natural Language to FPGA Pipeline

Convert natural language commands into Yosys TCL scripts for FPGA design using a locally-run Ollama LLM.

## Features

- **Natural Language → TCL**: Describe what you want in plain English, get executable Yosys TCL
- **Simulation**: Run testbenches with iverilog/vvp
- **Synthesis**: Target iCE40, ECP5, or generic FPGA
- **Reports**: Generate combined simulation + synthesis reports
- **Interactive CLI**: Menu-driven interface with file selection

## Requirements

- Python 3.x with `requests` library
- [Ollama](https://ollama.ai/) running locally with a model (default: `qwen2.5-coder:14b`)
- [Yosys](https://github.com/YosysHQ/yosys) for synthesis
- [iverilog](http://iverilog.icarus.com/) for simulation (optional)

### Installation

```bash
# Install system dependencies (Ubuntu/Debian)
sudo apt install yosys iverilog

# Install Python dependencies
pip install requests

# Start Ollama (in another terminal)
ollama serve

# Pull a model (if not already done)
ollama pull qwen2.5-coder:14b
```

## Usage

```bash
# Run the interactive CLI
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

Your request: synthesize my blinky design for ice40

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

## Configuration

Edit `config.py` to change:
- Ollama host/port
- Default LLM model
- Timeout settings

## License

MIT
