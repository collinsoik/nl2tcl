#!/usr/bin/env python3
"""Natural Language to Yosys TCL Pipeline - Interactive CLI."""

import sys
from pathlib import Path

from config import Config
from ollama_client import OllamaClient, ModelTimeoutError
from tcl_generator import TCLGenerator
from tcl_validator import TCLValidator
from yosys_executor import YosysExecutor

# Folder where user puts their Verilog designs
DESIGNS_FOLDER = Path("designs")

# Setup marker file
SETUP_MARKER = Path(__file__).parent / ".setup_complete"


def check_first_run():
    """Check if this is first run and setup is needed."""
    if not SETUP_MARKER.exists():
        print()
        print("=" * 60)
        print("  First-time setup required!")
        print("=" * 60)
        print()

        response = input("Run setup wizard now? [Y/n]: ").strip().lower()
        if response in ('', 'y', 'yes'):
            try:
                from setup import run_setup
                success = run_setup()
                if not success:
                    print("\nSetup failed. Please fix issues and try again.")
                    sys.exit(1)
                print("\nSetup complete! Starting NL2TCL...\n")
            except ImportError:
                print("\nERROR: setup.py not found!")
                print("Please run: python3 setup.py")
                sys.exit(1)
        else:
            print("\nSkipping setup. Some features may not work.")
            print("Run 'python3 setup.py' to complete setup later.\n")


def prompt_model_selection():
    """Prompt user to continue with current model or switch."""
    print(f"\nCurrent model: {Config.DEFAULT_MODEL}")
    response = input("Press Enter to continue, or 'm' to switch models: ").strip().lower()

    if response != 'm':
        return  # Continue with current model

    # Import setup functions (lazy import to avoid circular deps)
    try:
        from setup import (
            get_installed_models,
            pull_ollama_model,
            update_config_model,
            get_hardware_tier,
            MODEL_RECOMMENDATIONS,
            check_ollama_running
        )
    except ImportError:
        print("\nERROR: setup.py not found. Cannot switch models.")
        return

    # Check Ollama is running
    if not check_ollama_running():
        print("\nOllama is not running. Start it with: ollama serve")
        return

    # Show installed models
    installed = get_installed_models()
    tier, _, _ = get_hardware_tier()
    recommendations = MODEL_RECOMMENDATIONS.get(tier, MODEL_RECOMMENDATIONS["medium"])

    print("\n" + "-" * 40)
    print("Model Selection")
    print("-" * 40)

    options = []

    if installed:
        print("\n  Installed models:")
        for i, model in enumerate(installed, 1):
            current = " (current)" if model == Config.DEFAULT_MODEL else ""
            print(f"    {i}) {model}{current}")
            options.append(("installed", model))

    # Add recommended models not already installed
    not_installed = [(name, desc) for name, desc in recommendations if name not in installed]
    if not_installed:
        print(f"\n  Recommended for {tier.upper()} tier (will download):")
        for name, desc in not_installed:
            idx = len(options) + 1
            print(f"    {idx}) {name} - {desc}")
            options.append(("pull", name))

    # Custom option
    custom_idx = len(options) + 1
    print(f"\n    {custom_idx}) Enter custom model name")

    # Get selection
    print()
    choice = input("  Select [1]: ").strip()
    if not choice:
        choice = "1"

    try:
        idx = int(choice) - 1
        if idx == len(options):
            # Custom model
            custom = input("  Enter model name (e.g., llama2:7b): ").strip()
            if custom:
                if custom not in installed:
                    print(f"\n  Pulling {custom}...")
                    if not pull_ollama_model(custom):
                        print("  Failed to pull model.")
                        return
                update_config_model(custom)
                # Reload config
                from importlib import reload
                import config
                reload(config)
                print(f"\nUsing model: {custom}")
        elif 0 <= idx < len(options):
            action, model = options[idx]
            if action == "pull":
                print(f"\n  Pulling {model}...")
                if not pull_ollama_model(model):
                    print("  Failed to pull model.")
                    return
            update_config_model(model)
            # Reload config
            from importlib import reload
            import config
            reload(config)
            print(f"\nUsing model: {model}")
        else:
            print("  Invalid selection, keeping current model.")
    except ValueError:
        print("  Invalid selection, keeping current model.")


def main():
    """Main entry point - interactive menu."""
    # Check for first-run setup
    check_first_run()

    # Offer to switch models
    prompt_model_selection()

    print_banner()

    # Ensure designs folder exists
    DESIGNS_FOLDER.mkdir(exist_ok=True)

    # Check dependencies upfront
    print("Checking dependencies...")
    deps = check_dependencies()
    print()

    while True:
        choice = show_menu()

        if choice == '1':
            natural_language_mode(deps)
        elif choice == '2':
            pipeline_mode(deps)
        elif choice == '3':
            simulation_mode(deps)
        elif choice == '4':
            synthesis_mode(deps)
        elif choice == '5':
            report_mode(deps)
        elif choice in ('q', 'quit', 'exit'):
            print("\nGoodbye!")
            break
        else:
            print("Invalid choice. Please try again.")


def print_banner():
    """Print welcome banner."""
    print()
    print("=" * 60)
    print("     NL2TCL - Natural Language to FPGA Pipeline")
    print("=" * 60)
    print("  Ollama + Yosys + iverilog")
    print("=" * 60)
    print(f"  Put your Verilog files in: {DESIGNS_FOLDER}/")
    print("=" * 60)
    print()


def select_design_file():
    """List Verilog files in designs folder and let user select one."""
    # Find all .v files (excluding testbenches)
    all_files = list(DESIGNS_FOLDER.glob("*.v"))
    design_files = [f for f in all_files if not f.stem.endswith('_tb')]

    if not design_files:
        print()
        print(f"No Verilog files found in '{DESIGNS_FOLDER}/' folder!")
        print(f"Please add your .v files to the '{DESIGNS_FOLDER}/' directory.")
        return None

    print()
    print("-" * 40)
    print("Available designs:")
    print("-" * 40)

    for i, f in enumerate(design_files, 1):
        # Check if testbench exists
        tb_path = DESIGNS_FOLDER / f"{f.stem}_tb.v"
        tb_indicator = " [has testbench]" if tb_path.exists() else ""
        print(f"  {i}) {f.name}{tb_indicator}")

    print("-" * 40)

    while True:
        choice = input("Select design (number): ").strip()

        if choice.lower() in ('back', 'q', ''):
            return None

        try:
            idx = int(choice) - 1
            if 0 <= idx < len(design_files):
                return design_files[idx]
            else:
                print("Invalid selection. Try again.")
        except ValueError:
            print("Please enter a number.")


def find_testbench_for(design_file: Path):
    """Find testbench for a design file."""
    tb_name = f"{design_file.stem}_tb.v"
    tb_path = design_file.parent / tb_name
    if tb_path.exists():
        return tb_path
    return None


def check_dependencies():
    """Check all dependencies and return status."""
    deps = {
        'ollama': False,
        'yosys': False,
        'iverilog': False,
        'model': Config.DEFAULT_MODEL
    }

    # Check Ollama
    try:
        client = OllamaClient()
        deps['ollama'] = client.check_connection()
        status = "OK" if deps['ollama'] else "NOT RUNNING"
    except:
        status = "ERROR"
    print(f"  Ollama ({Config.OLLAMA_HOST}): {status}")

    # Check Yosys
    try:
        executor = YosysExecutor()
        deps['yosys'] = executor.check_installation()
        status = "OK" if deps['yosys'] else "NOT FOUND"
    except:
        status = "ERROR"
    print(f"  Yosys: {status}")

    # Check iverilog
    try:
        from simulation import SimulationRunner
        runner = SimulationRunner()
        deps['iverilog'] = runner.check_installation()
        status = "OK" if deps['iverilog'] else "NOT FOUND"
    except:
        status = "ERROR"
    print(f"  iverilog: {status}")

    return deps


def show_menu():
    """Show main menu and get user choice."""
    print()
    print("-" * 40)
    print("What would you like to do?")
    print("-" * 40)
    print("  1) Natural language → TCL command")
    print("  2) Full pipeline (test + synth + report)")
    print("  3) Run simulation only")
    print("  4) Run synthesis only")
    print("  5) Generate report")
    print("  q) Quit")
    print("-" * 40)

    return input("Enter choice: ").strip().lower()


def natural_language_mode(deps):
    """Interactive natural language to TCL mode."""
    print()
    print("=" * 60)
    print("NATURAL LANGUAGE MODE")
    print("=" * 60)

    if not deps['ollama']:
        print("ERROR: Ollama is not running!")
        print(f"Start it with: ollama serve")
        return

    if not deps['yosys']:
        print("ERROR: Yosys is not installed!")
        print("Install with: sudo apt install yosys")
        return

    # Initialize components
    client = OllamaClient()
    generator = TCLGenerator(client)
    validator = TCLValidator()
    executor = YosysExecutor()

    # Get available design files to inform the LLM
    design_files = list(DESIGNS_FOLDER.glob("*.v"))
    design_files = [f for f in design_files if not f.stem.endswith('_tb')]

    print()
    if design_files:
        print("Available designs in 'designs/' folder:")
        for f in design_files:
            print(f"  - {f}")
    else:
        print(f"No designs found. Add .v files to '{DESIGNS_FOLDER}/'")

    print()
    print("Enter your request in natural language.")
    print("Examples:")
    print("  - 'read my blinky design and show statistics'")
    print("  - 'synthesize blinky for iCE40'")
    print("  - 'check if my design has errors'")
    print("-" * 60)

    current_timeout = 120  # Default 2 minutes

    while True:
        print()
        print("-" * 40)
        request = input("Enter request (or 'back' for menu): ").strip()

        if not request:
            continue

        if request.lower() in ('back', 'menu', 'exit'):
            break

        # Enhance request with context about available files
        available_files_str = ", ".join([str(f) for f in design_files])
        enhanced_request = f"{request}\n\n[Context: Available design files are: {available_files_str}. Use the full path when reading files.]"

        # Generate TCL with timeout handling
        print("\nGenerating TCL...")
        try:
            tcl = generator.generate_tcl(enhanced_request, timeout=current_timeout)
        except ModelTimeoutError as e:
            print()
            print("=" * 60)
            print("  Model Timeout")
            print("=" * 60)
            print()
            print(f"  The model '{e.model}' took longer than {e.timeout_seconds} seconds.")
            print("  This usually means the model is too large for your system,")
            print("  or the request is complex and needs more time.")
            print()
            print("  Options:")
            print("    1) Switch to a smaller/different model")
            print("    2) Retry with 5 minute timeout")
            print("    3) Retry with 10 minute timeout")
            print("    4) Return to main menu")
            print()

            choice = input("  Select [1]: ").strip() or "1"

            if choice == "1":
                # Switch model
                prompt_model_selection()
                # Reinitialize with new model
                from importlib import reload
                import config
                reload(config)
                client = OllamaClient()
                generator = TCLGenerator(client)
                print("\nModel switched. Please try your request again.")
            elif choice == "2":
                current_timeout = 300  # 5 minutes
                print(f"\nTimeout set to 5 minutes. Retrying...")
                try:
                    tcl = generator.generate_tcl(enhanced_request, timeout=current_timeout)
                except ModelTimeoutError:
                    print("\nStill timed out. Consider switching to a smaller model.")
                    continue
            elif choice == "3":
                current_timeout = 600  # 10 minutes
                print(f"\nTimeout set to 10 minutes. Retrying...")
                try:
                    tcl = generator.generate_tcl(enhanced_request, timeout=current_timeout)
                except ModelTimeoutError:
                    print("\nStill timed out. Consider switching to a smaller model.")
                    continue
            else:
                # Return to menu
                break

            if choice in ("2", "3"):
                pass  # tcl was set in the retry block
            else:
                continue  # Model was switched, ask for new request

        print("\n--- Generated TCL ---")
        print(tcl)
        print("---------------------")

        # Validate
        result = validator.validate(tcl)

        for warning in result.warnings:
            print(f"WARNING: {warning}")

        if not result.is_valid:
            print("\nValidation FAILED:")
            for error in result.errors:
                print(f"  ERROR: {error}")
            continue

        # Ask to execute
        print()
        execute = input("Execute this TCL in Yosys? [y/N]: ").strip().lower()

        if execute != 'y':
            print("Skipped.")
            continue

        # Execute
        print("\nExecuting...")
        exec_result = executor.execute_tcl_string(result.sanitized_tcl)

        if exec_result.success:
            print("\n--- Yosys Output ---")
            # Show last 2000 chars if output is long
            output = exec_result.stdout
            if len(output) > 2000:
                print("... (truncated) ...")
                print(output[-2000:])
            else:
                print(output)
        else:
            print("\n--- Yosys Error ---")
            # Show both stderr and stdout for debugging
            if exec_result.stderr:
                print("STDERR:")
                print(exec_result.stderr)
            if exec_result.stdout:
                print("STDOUT:")
                # Look for ERROR lines in output
                for line in exec_result.stdout.split('\n'):
                    if 'ERROR' in line or 'error' in line.lower():
                        print(f"  {line}")
                # Also show last few lines
                lines = exec_result.stdout.strip().split('\n')
                if len(lines) > 10:
                    print("\n... (last 10 lines):")
                    for line in lines[-10:]:
                        print(f"  {line}")


def pipeline_mode(deps):
    """Run full pipeline interactively."""
    from pipeline import Pipeline, PipelineConfig

    print()
    print("=" * 60)
    print("FULL PIPELINE MODE")
    print("=" * 60)

    if not deps['yosys']:
        print("ERROR: Yosys is not installed!")
        return

    # Select design file
    design_file = select_design_file()
    if not design_file:
        return

    # Auto-detect testbench
    testbench = find_testbench_for(design_file)
    if testbench:
        print(f"Found testbench: {testbench.name}")
    else:
        print("No testbench found - simulation will be skipped")

    # Get target FPGA
    print()
    print("Target FPGA options: ice40, ecp5, generic")
    target = input("Enter target FPGA [ice40]: ").strip().lower() or "ice40"

    # Get timeout
    print()
    timeout_str = input("Simulation timeout in seconds [30]: ").strip()
    timeout = int(timeout_str) if timeout_str else 30

    # Run pipeline
    print()
    print("-" * 60)

    pipeline = Pipeline()
    config = PipelineConfig(
        design_file=str(design_file),
        testbench=str(testbench) if testbench else None,
        target_fpga=target,
        simulation_timeout=timeout,
        run_simulation=deps['iverilog'] and testbench is not None,
        run_synthesis=True,
        generate_report=True
    )

    result = pipeline.run(config, verbose=True)

    if result.report_path:
        print()
        show_report = input("Display full report? [y/N]: ").strip().lower()
        if show_report == 'y':
            with open(result.report_path) as f:
                print(f.read())


def simulation_mode(deps):
    """Run simulation only."""
    from simulation import SimulationRunner
    from parsers.sim_parser import SimStatus

    print()
    print("=" * 60)
    print("SIMULATION MODE")
    print("=" * 60)

    if not deps['iverilog']:
        print("ERROR: iverilog is not installed!")
        print("Install with: sudo apt install iverilog")
        return

    # Select design file
    design_file = select_design_file()
    if not design_file:
        return

    # Find testbench
    testbench = find_testbench_for(design_file)
    if not testbench:
        print(f"ERROR: No testbench found for {design_file.name}")
        print(f"Expected: {design_file.stem}_tb.v")
        return

    print(f"Using testbench: {testbench.name}")

    # Get timeout
    print()
    timeout_str = input("Simulation timeout in seconds [30]: ").strip()
    timeout = int(timeout_str) if timeout_str else 30

    # Run simulation
    print()
    print(f"Running simulation (timeout: {timeout}s)...")
    print("-" * 60)

    runner = SimulationRunner()
    result = runner.run_quick(str(design_file), str(testbench), timeout=timeout)

    print()
    print("=" * 60)
    print(f"RESULT: {result.status.value}")
    print("=" * 60)

    if result.raw_output:
        print()
        print("Simulation Output:")
        print(result.raw_output[-3000:] if len(result.raw_output) > 3000 else result.raw_output)


def synthesis_mode(deps):
    """Run synthesis only."""
    from parsers.yosys_parser import YosysParser

    print()
    print("=" * 60)
    print("SYNTHESIS MODE")
    print("=" * 60)

    if not deps['yosys']:
        print("ERROR: Yosys is not installed!")
        print("Install with: sudo apt install yosys")
        return

    # Select design file
    design_file = select_design_file()
    if not design_file:
        return

    # Get target
    print()
    print("Target options: ice40, ecp5, generic")
    target = input("Enter target FPGA [ice40]: ").strip().lower() or "ice40"

    # Build and run
    output_json = f"output/{design_file.stem}.json"

    synth_cmd = {
        "ice40": "synth_ice40",
        "ecp5": "synth_ecp5",
        "generic": "synth"
    }.get(target, "synth")

    tcl = f"""yosys -import
read_verilog {design_file}
{synth_cmd}
stat
write_json {output_json}
"""

    print()
    print(f"Design: {design_file.name}")
    print(f"Target: {target.upper()}")
    print("Running synthesis...")
    print("-" * 60)

    executor = YosysExecutor()
    parser = YosysParser()
    result = executor.execute_tcl_string(tcl)

    if result.success:
        metrics = parser.parse_stat_output(result.stdout)
        print()
        print("=" * 60)
        print("SYNTHESIS COMPLETE")
        print("=" * 60)
        print(f"Module: {metrics.module_name}")
        print(f"LUTs: {metrics.luts}")
        print(f"FFs: {metrics.ffs}")
        print(f"Carries: {metrics.carries}")
        print(f"Total Cells: {metrics.total_cells}")
        print(f"Output: {output_json}")
    else:
        print()
        print("SYNTHESIS FAILED:")
        print(result.stderr or result.stdout)


def report_mode(deps):
    """Generate a report."""
    from pipeline import Pipeline, PipelineConfig

    print()
    print("=" * 60)
    print("REPORT MODE")
    print("=" * 60)

    if not deps['yosys']:
        print("ERROR: Yosys is not installed!")
        return

    # Select design file
    design_file = select_design_file()
    if not design_file:
        return

    # Auto-detect testbench
    testbench = find_testbench_for(design_file)
    if testbench:
        print(f"Found testbench: {testbench.name}")

    # Get target
    print()
    target = input("Enter target FPGA [ice40]: ").strip().lower() or "ice40"

    # Run pipeline with report
    pipeline = Pipeline()
    config = PipelineConfig(
        design_file=str(design_file),
        testbench=str(testbench) if testbench else None,
        target_fpga=target,
        run_simulation=deps['iverilog'] and testbench is not None,
        run_synthesis=True,
        generate_report=True
    )

    print()
    print("Generating report...")
    print("-" * 60)

    result = pipeline.run(config, verbose=True)

    if result.report_path:
        print()
        print(f"Report saved to: {result.report_path}")
        print()
        with open(result.report_path) as f:
            print(f.read())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted. Goodbye!")
        sys.exit(0)
