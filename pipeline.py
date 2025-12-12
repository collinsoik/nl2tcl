"""Multi-step pipeline orchestrator for FPGA design flow."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, List
from enum import Enum

from config import Config
from simulation import SimulationRunner, SimulationConfig
from yosys_executor import YosysExecutor
from parsers.yosys_parser import YosysParser, SynthesisMetrics
from parsers.sim_parser import SimulationResult, SimStatus
from report_generator import ReportGenerator, DesignReport


class PipelineStep(Enum):
    SIMULATE = "simulate"
    SYNTHESIZE = "synthesize"
    REPORT = "report"


@dataclass
class PipelineConfig:
    """Configuration for pipeline execution."""
    design_file: str
    testbench: Optional[str] = None
    target_fpga: str = "ice40"
    top_module: Optional[str] = None
    output_dir: str = "output"
    # Steps to run
    run_simulation: bool = True
    run_synthesis: bool = True
    generate_report: bool = True
    # Options
    simulation_timeout: int = 60
    synthesis_timeout: int = 300


@dataclass
class PipelineResult:
    """Results from pipeline execution."""
    success: bool = True
    steps_completed: List[str] = field(default_factory=list)
    steps_failed: List[str] = field(default_factory=list)
    # Individual results
    simulation_result: Optional[SimulationResult] = None
    synthesis_result: Optional[SynthesisMetrics] = None
    report_path: Optional[str] = None
    # Messages
    messages: List[str] = field(default_factory=list)


class Pipeline:
    """Orchestrate multi-step FPGA design flow."""

    def __init__(self):
        self.sim_runner = SimulationRunner()
        self.yosys_executor = YosysExecutor()
        self.yosys_parser = YosysParser()
        self.report_generator = ReportGenerator()

    def check_prerequisites(self) -> dict:
        """Check if required tools are available."""
        return {
            "yosys": self.yosys_executor.check_installation(),
            "iverilog": self.sim_runner.check_installation(),
        }

    def run(self, config: PipelineConfig, verbose: bool = True) -> PipelineResult:
        """Execute the full pipeline."""
        result = PipelineResult()
        design_name = Path(config.design_file).stem

        def log(msg: str):
            result.messages.append(msg)
            if verbose:
                print(msg)

        log(f"Starting pipeline for: {config.design_file}")
        log("=" * 50)

        # Step 1: Simulation
        if config.run_simulation:
            log("\n[1/3] SIMULATION")
            log("-" * 30)

            if not self.sim_runner.check_installation():
                log("WARNING: iverilog not installed, skipping simulation")
                log("Install with: sudo apt install iverilog")
                result.steps_failed.append("simulation")
            else:
                # Find testbench if not provided
                testbench = config.testbench
                if testbench is None:
                    testbench = self.sim_runner.find_testbench(config.design_file)
                    if testbench:
                        log(f"Found testbench: {testbench}")
                    else:
                        log("WARNING: No testbench found, skipping simulation")
                        result.steps_failed.append("simulation")
                        testbench = None

                if testbench:
                    log(f"Running simulation (timeout: {config.simulation_timeout}s)...")
                    sim_result = self.sim_runner.run_quick(
                        config.design_file,
                        testbench,
                        timeout=config.simulation_timeout
                    )
                    result.simulation_result = sim_result

                    if sim_result.status == SimStatus.PASS:
                        log(f"Simulation PASSED")
                        result.steps_completed.append("simulation")
                    elif sim_result.status == SimStatus.TIMEOUT:
                        log(f"Simulation TIMEOUT")
                        result.steps_failed.append("simulation")
                    else:
                        log(f"Simulation FAILED: {sim_result.status.value}")
                        result.steps_failed.append("simulation")
                        result.success = False

        # Step 2: Synthesis
        if config.run_synthesis:
            log("\n[2/3] SYNTHESIS")
            log("-" * 30)

            if not self.yosys_executor.check_installation():
                log("ERROR: Yosys not installed")
                result.steps_failed.append("synthesis")
                result.success = False
            else:
                # Build synthesis TCL
                synth_cmd = self._build_synth_tcl(config)
                log(f"Target: {config.target_fpga.upper()}")
                log(f"Running synthesis...")

                yosys_result = self.yosys_executor.execute_tcl_string(synth_cmd)

                if yosys_result.success:
                    # Parse metrics from output
                    metrics = self.yosys_parser.parse_stat_output(yosys_result.stdout)
                    result.synthesis_result = metrics

                    log(f"Synthesis PASSED")
                    log(f"  LUTs: {metrics.luts}, FFs: {metrics.ffs}, Cells: {metrics.total_cells}")
                    result.steps_completed.append("synthesis")
                else:
                    log(f"Synthesis FAILED")
                    log(f"  Error: {yosys_result.stderr[:200]}")
                    result.steps_failed.append("synthesis")
                    result.success = False

        # Step 3: Report Generation
        if config.generate_report:
            log("\n[3/3] REPORT GENERATION")
            log("-" * 30)

            report = DesignReport(
                design_name=design_name,
                source_files=[config.design_file],
                simulation=result.simulation_result,
                synthesis=result.synthesis_result,
                target_fpga=config.target_fpga,
                output_files=[]
            )

            # Add output files
            netlist_path = Path(config.output_dir) / f"{design_name}.json"
            if netlist_path.exists():
                report.output_files.append(str(netlist_path))

            if result.simulation_result and result.simulation_result.vcd_file:
                report.output_files.append(result.simulation_result.vcd_file)

            # Save report
            report_path = self.report_generator.save_report(report, format="text")
            result.report_path = report_path
            result.steps_completed.append("report")

            log(f"Report saved to: {report_path}")

        # Summary
        log("\n" + "=" * 50)
        log("PIPELINE SUMMARY")
        log("=" * 50)
        log(f"Completed: {', '.join(result.steps_completed) or 'none'}")
        log(f"Failed: {', '.join(result.steps_failed) or 'none'}")
        log(f"Overall: {'SUCCESS' if result.success else 'FAILED'}")

        return result

    def _build_synth_tcl(self, config: PipelineConfig) -> str:
        """Build TCL script for synthesis."""
        design_name = Path(config.design_file).stem
        output_json = Path(config.output_dir) / f"{design_name}.json"

        # Ensure output directory exists
        output_json.parent.mkdir(parents=True, exist_ok=True)

        lines = [
            "yosys -import",
            f"read_verilog {config.design_file}",
        ]

        # Add synthesis command based on target
        target = config.target_fpga.lower()
        if target == "ice40":
            if config.top_module:
                lines.append(f"synth_ice40 -top {config.top_module}")
            else:
                lines.append("synth_ice40")
        elif target == "ecp5":
            if config.top_module:
                lines.append(f"synth_ecp5 -top {config.top_module}")
            else:
                lines.append("synth_ecp5")
        else:
            # Generic synthesis
            lines.append("synth")

        # Add stat and write
        lines.append("stat")
        lines.append(f"write_json {output_json}")

        return "\n".join(lines)

    def run_simulation_only(self, design_file: str, testbench: str = None,
                           timeout: int = 60) -> SimulationResult:
        """Run simulation only."""
        config = PipelineConfig(
            design_file=design_file,
            testbench=testbench,
            run_simulation=True,
            run_synthesis=False,
            generate_report=False,
            simulation_timeout=timeout
        )
        result = self.run(config, verbose=True)
        return result.simulation_result

    def run_synthesis_only(self, design_file: str, target: str = "ice40") -> SynthesisMetrics:
        """Run synthesis only."""
        config = PipelineConfig(
            design_file=design_file,
            target_fpga=target,
            run_simulation=False,
            run_synthesis=True,
            generate_report=False
        )
        result = self.run(config, verbose=True)
        return result.synthesis_result


if __name__ == "__main__":
    # Test the pipeline
    pipeline = Pipeline()

    print("Checking prerequisites...")
    prereqs = pipeline.check_prerequisites()
    for tool, installed in prereqs.items():
        status = "OK" if installed else "MISSING"
        print(f"  {tool}: {status}")

    print("\nRunning full pipeline on blinky...")
    config = PipelineConfig(
        design_file="examples/blinky.v",
        testbench="examples/blinky_tb.v",
        target_fpga="ice40",
        simulation_timeout=30
    )

    result = pipeline.run(config)

    if result.report_path:
        print(f"\nReport saved to: {result.report_path}")
