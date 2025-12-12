"""Generate reports from simulation and synthesis results."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict

from parsers.yosys_parser import SynthesisMetrics
from parsers.sim_parser import SimulationResult, SimStatus


@dataclass
class DesignReport:
    """Complete report for a design."""
    design_name: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    # Results
    simulation: Optional[SimulationResult] = None
    synthesis: Optional[SynthesisMetrics] = None
    # Files
    source_files: List[str] = field(default_factory=list)
    output_files: List[str] = field(default_factory=list)
    # Target
    target_fpga: str = ""


class ReportGenerator:
    """Generate formatted reports from design results."""

    def __init__(self, output_dir: str = "output/reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_text_report(self, report: DesignReport) -> str:
        """Generate a plain text report."""
        lines = []
        width = 60

        # Header
        lines.append("=" * width)
        lines.append(f"DESIGN REPORT: {report.design_name}".center(width))
        lines.append("=" * width)
        lines.append(f"Generated: {report.timestamp}")
        lines.append("")

        # Source files
        if report.source_files:
            lines.append("SOURCE FILES:")
            for f in report.source_files:
                lines.append(f"  - {f}")
            lines.append("")

        # Simulation Results
        if report.simulation:
            lines.append("-" * width)
            lines.append("SIMULATION RESULTS")
            lines.append("-" * width)
            sim = report.simulation

            status_icon = {
                SimStatus.PASS: "[PASS]",
                SimStatus.FAIL: "[FAIL]",
                SimStatus.TIMEOUT: "[TIMEOUT]",
                SimStatus.ERROR: "[ERROR]",
                SimStatus.UNKNOWN: "[?]",
            }

            lines.append(f"Status: {status_icon.get(sim.status, '[?]')} {sim.status.value}")

            if sim.testbench_name:
                lines.append(f"Testbench: {sim.testbench_name}")

            if sim.vcd_file:
                lines.append(f"Waveform: {sim.vcd_file}")

            if sim.messages:
                lines.append("")
                lines.append("Key Events:")
                for msg in sim.messages[-5:]:  # Last 5 messages
                    lines.append(f"  {msg}")

            if sim.errors:
                lines.append("")
                lines.append("Errors:")
                for err in sim.errors:
                    lines.append(f"  {err}")

            lines.append("")

        # Synthesis Results
        if report.synthesis:
            lines.append("-" * width)
            lines.append(f"SYNTHESIS RESULTS" + (f" ({report.target_fpga})" if report.target_fpga else ""))
            lines.append("-" * width)
            synth = report.synthesis

            if synth.module_name:
                lines.append(f"Top Module: {synth.module_name}")
            lines.append("")

            # Resource utilization table
            lines.append("Resource Utilization:")
            lines.append(f"  {'Resource':<15} {'Used':>8}")
            lines.append(f"  {'-'*15} {'-'*8}")

            if synth.luts > 0:
                lines.append(f"  {'LUTs':<15} {synth.luts:>8}")
            if synth.ffs > 0:
                lines.append(f"  {'Flip-Flops':<15} {synth.ffs:>8}")
            if synth.carries > 0:
                lines.append(f"  {'Carry Chains':<15} {synth.carries:>8}")
            if synth.brams > 0:
                lines.append(f"  {'Block RAMs':<15} {synth.brams:>8}")
            if synth.total_cells > 0:
                lines.append(f"  {'Total Cells':<15} {synth.total_cells:>8}")

            lines.append("")

            # Detailed cell breakdown
            if synth.cells:
                lines.append("Cell Breakdown:")
                for cell, count in sorted(synth.cells.items()):
                    lines.append(f"  {cell:<20} {count:>5}")
                lines.append("")

        # Output files
        if report.output_files:
            lines.append("-" * width)
            lines.append("OUTPUT FILES")
            lines.append("-" * width)
            for f in report.output_files:
                lines.append(f"  - {f}")
            lines.append("")

        # Footer
        lines.append("=" * width)

        return "\n".join(lines)

    def generate_markdown_report(self, report: DesignReport) -> str:
        """Generate a Markdown report."""
        lines = []

        # Header
        lines.append(f"# Design Report: {report.design_name}")
        lines.append("")
        lines.append(f"**Generated:** {report.timestamp}")
        lines.append("")

        # Source files
        if report.source_files:
            lines.append("## Source Files")
            for f in report.source_files:
                lines.append(f"- `{f}`")
            lines.append("")

        # Simulation
        if report.simulation:
            sim = report.simulation
            status_emoji = {
                SimStatus.PASS: "![passed](https://img.shields.io/badge/test-passed-brightgreen)",
                SimStatus.FAIL: "![failed](https://img.shields.io/badge/test-failed-red)",
                SimStatus.TIMEOUT: "![timeout](https://img.shields.io/badge/test-timeout-yellow)",
                SimStatus.ERROR: "![error](https://img.shields.io/badge/test-error-red)",
                SimStatus.UNKNOWN: "![unknown](https://img.shields.io/badge/test-unknown-lightgrey)",
            }

            lines.append("## Simulation Results")
            lines.append("")
            lines.append(f"**Status:** {sim.status.value}")
            lines.append("")

            if sim.testbench_name:
                lines.append(f"**Testbench:** `{sim.testbench_name}`")

            if sim.vcd_file:
                lines.append(f"**Waveform:** `{sim.vcd_file}`")

            lines.append("")

        # Synthesis
        if report.synthesis:
            synth = report.synthesis
            target = f" ({report.target_fpga})" if report.target_fpga else ""

            lines.append(f"## Synthesis Results{target}")
            lines.append("")

            if synth.module_name:
                lines.append(f"**Top Module:** `{synth.module_name}`")
                lines.append("")

            lines.append("### Resource Utilization")
            lines.append("")
            lines.append("| Resource | Count |")
            lines.append("|----------|-------|")

            if synth.luts > 0:
                lines.append(f"| LUTs | {synth.luts} |")
            if synth.ffs > 0:
                lines.append(f"| Flip-Flops | {synth.ffs} |")
            if synth.carries > 0:
                lines.append(f"| Carry Chains | {synth.carries} |")
            if synth.total_cells > 0:
                lines.append(f"| **Total Cells** | **{synth.total_cells}** |")

            lines.append("")

        # Output files
        if report.output_files:
            lines.append("## Output Files")
            for f in report.output_files:
                lines.append(f"- `{f}`")
            lines.append("")

        return "\n".join(lines)

    def save_report(self, report: DesignReport, filename: str = None,
                    format: str = "text") -> str:
        """Save report to file."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            ext = "md" if format == "markdown" else "txt"
            filename = f"{report.design_name}_{timestamp}.{ext}"

        filepath = self.output_dir / filename

        if format == "markdown":
            content = self.generate_markdown_report(report)
        else:
            content = self.generate_text_report(report)

        filepath.write_text(content)
        return str(filepath)


if __name__ == "__main__":
    # Test report generation
    from parsers.sim_parser import SimulationResult, SimStatus
    from parsers.yosys_parser import SynthesisMetrics

    # Create mock results
    sim_result = SimulationResult(
        status=SimStatus.PASS,
        testbench_name="blinky_tb",
        vcd_file="output/sim/blinky.vcd",
        messages=["TOGGLE 1: LED changed at cycle 8388608",
                  "TOGGLE 2: LED changed at cycle 16777216"]
    )

    synth_result = SynthesisMetrics(
        module_name="blinky",
        luts=24,
        ffs=25,
        carries=23,
        total_cells=72,
        cells={"SB_LUT4": 24, "SB_DFF": 25, "SB_CARRY": 23}
    )

    # Create report
    report = DesignReport(
        design_name="blinky",
        source_files=["examples/blinky.v"],
        simulation=sim_result,
        synthesis=synth_result,
        target_fpga="iCE40",
        output_files=["output/blinky.json", "output/sim/blinky.vcd"]
    )

    # Generate and print
    generator = ReportGenerator()
    print(generator.generate_text_report(report))
