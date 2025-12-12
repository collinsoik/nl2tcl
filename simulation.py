"""Simulation runner using iverilog and vvp."""

import subprocess
import tempfile
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional

from config import Config
from parsers.sim_parser import SimulationParser, SimulationResult, SimStatus


@dataclass
class SimulationConfig:
    """Configuration for a simulation run."""
    design_files: List[str]
    testbench: str
    top_module: Optional[str] = None
    output_dir: str = "output/sim"
    vcd_file: Optional[str] = None
    timeout: int = 60  # seconds


class SimulationRunner:
    """Run Verilog simulations using iverilog/vvp."""

    def __init__(self):
        self.parser = SimulationParser()
        self.output_dir = Path("output/sim")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def check_installation(self) -> bool:
        """Check if iverilog and vvp are installed."""
        try:
            result = subprocess.run(
                ["iverilog", "-V"],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def get_version(self) -> str:
        """Get iverilog version string."""
        try:
            result = subprocess.run(
                ["iverilog", "-V"],
                capture_output=True,
                text=True,
                timeout=10
            )
            # First line contains version
            return result.stdout.split('\n')[0].strip()
        except Exception:
            return "unknown"

    def find_testbench(self, design_file: str) -> Optional[str]:
        """Try to find a testbench for the given design file."""
        design_path = Path(design_file)
        base_name = design_path.stem

        # Common testbench naming conventions
        tb_patterns = [
            f"{base_name}_tb.v",
            f"{base_name}_test.v",
            f"tb_{base_name}.v",
            f"test_{base_name}.v",
        ]

        for pattern in tb_patterns:
            tb_path = design_path.parent / pattern
            if tb_path.exists():
                return str(tb_path)

        return None

    def compile(self, config: SimulationConfig) -> tuple:
        """Compile Verilog files with iverilog."""
        # Create output executable path
        output_vvp = self.output_dir / "sim.vvp"

        # Build command
        cmd = ["iverilog", "-o", str(output_vvp)]

        # Add all design files
        for f in config.design_files:
            cmd.append(f)

        # Add testbench
        cmd.append(config.testbench)

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0:
                return False, result.stderr or result.stdout, None

            return True, result.stdout, str(output_vvp)

        except subprocess.TimeoutExpired:
            return False, "Compilation timed out", None
        except Exception as e:
            return False, str(e), None

    def run(self, vvp_file: str, timeout: int = 60) -> SimulationResult:
        """Run compiled simulation with vvp."""
        try:
            result = subprocess.run(
                ["vvp", vvp_file],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=str(Path.cwd())  # Run from project root for relative paths
            )

            return self.parser.parse_output(
                result.stdout + result.stderr,
                return_code=result.returncode
            )

        except subprocess.TimeoutExpired:
            return SimulationResult(
                status=SimStatus.TIMEOUT,
                raw_output=f"Simulation timed out after {timeout} seconds",
                return_code=-1
            )
        except Exception as e:
            return SimulationResult(
                status=SimStatus.ERROR,
                raw_output=str(e),
                return_code=-1
            )

    def simulate(self, config: SimulationConfig) -> SimulationResult:
        """Full simulation flow: compile and run."""
        # Compile
        success, message, vvp_file = self.compile(config)

        if not success:
            return SimulationResult(
                status=SimStatus.ERROR,
                raw_output=f"Compilation failed:\n{message}",
                return_code=1
            )

        # Run
        result = self.run(vvp_file, timeout=config.timeout)
        return result

    def run_quick(self, design_file: str, testbench: str = None,
                  timeout: int = 60) -> SimulationResult:
        """Quick simulation with auto-discovery."""
        # Find testbench if not provided
        if testbench is None:
            testbench = self.find_testbench(design_file)
            if testbench is None:
                return SimulationResult(
                    status=SimStatus.ERROR,
                    raw_output=f"No testbench found for {design_file}",
                    return_code=1
                )

        config = SimulationConfig(
            design_files=[design_file],
            testbench=testbench,
            timeout=timeout
        )

        return self.simulate(config)


if __name__ == "__main__":
    runner = SimulationRunner()

    print(f"iverilog installed: {runner.check_installation()}")

    if runner.check_installation():
        print(f"Version: {runner.get_version()}")

        # Test simulation
        print("\nRunning test simulation...")
        result = runner.run_quick("examples/blinky.v", "examples/blinky_tb.v", timeout=30)
        print(f"Status: {result.status.value}")
        print(f"Output:\n{result.raw_output[:500]}...")
    else:
        print("iverilog not installed. Install with: sudo apt install iverilog")
