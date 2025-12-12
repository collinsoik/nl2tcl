"""Parse simulation output to extract results."""

import re
from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum


class SimStatus(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"
    UNKNOWN = "UNKNOWN"


@dataclass
class SimulationResult:
    """Structured simulation results."""
    status: SimStatus = SimStatus.UNKNOWN
    testbench_name: str = ""
    # Test metrics
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    # Messages
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    # Timing
    simulation_time: Optional[str] = None
    # Files generated
    vcd_file: Optional[str] = None
    # Raw output
    raw_output: str = ""
    return_code: int = 0


class SimulationParser:
    """Parse simulation output to extract results."""

    def parse_output(self, output: str, return_code: int = 0) -> SimulationResult:
        """Parse iverilog/vvp simulation output."""
        result = SimulationResult(
            raw_output=output,
            return_code=return_code
        )

        # Check for our standard status markers
        if "STATUS: PASS" in output:
            result.status = SimStatus.PASS
        elif "STATUS: FAIL" in output:
            result.status = SimStatus.FAIL
        elif "STATUS: TIMEOUT" in output:
            result.status = SimStatus.TIMEOUT
        elif return_code != 0:
            result.status = SimStatus.ERROR
        else:
            # Try to infer from common patterns
            if re.search(r'TEST\s+PASSED', output, re.IGNORECASE):
                result.status = SimStatus.PASS
            elif re.search(r'TEST\s+FAILED', output, re.IGNORECASE):
                result.status = SimStatus.FAIL
            elif re.search(r'error', output, re.IGNORECASE):
                result.status = SimStatus.ERROR

        # Extract testbench name
        tb_match = re.search(r'TESTBENCH:\s*(\w+)', output)
        if tb_match:
            result.testbench_name = tb_match.group(1)

        # Extract VCD file
        vcd_match = re.search(r'\$dumpfile\("([^"]+)"\)', output)
        if vcd_match:
            result.vcd_file = vcd_match.group(1)
        # Also check for actual VCD creation message
        vcd_msg_match = re.search(r'VCD info: dumpfile (\S+) opened', output)
        if vcd_msg_match:
            result.vcd_file = vcd_msg_match.group(1)

        # Extract display messages (lines starting with text, not warnings)
        for line in output.split('\n'):
            line = line.strip()
            if not line:
                continue
            # Categorize messages
            if line.startswith('ERROR') or 'error:' in line.lower():
                result.errors.append(line)
            elif line.startswith('WARNING') or 'warning:' in line.lower():
                result.warnings.append(line)
            elif line.startswith('TOGGLE') or line.startswith('Progress:'):
                result.messages.append(line)

        # Count test assertions if present
        pass_count = len(re.findall(r'PASS|passed|success', output, re.IGNORECASE))
        fail_count = len(re.findall(r'FAIL|failed|error', output, re.IGNORECASE))
        result.passed_tests = pass_count
        result.failed_tests = fail_count
        result.total_tests = pass_count + fail_count

        return result

    def format_summary(self, result: SimulationResult) -> str:
        """Format simulation result as a summary string."""
        lines = []
        lines.append(f"Status: {result.status.value}")

        if result.testbench_name:
            lines.append(f"Testbench: {result.testbench_name}")

        if result.total_tests > 0:
            lines.append(f"Tests: {result.passed_tests}/{result.total_tests} passed")

        if result.vcd_file:
            lines.append(f"Waveform: {result.vcd_file}")

        if result.errors:
            lines.append(f"Errors: {len(result.errors)}")
            for err in result.errors[:3]:  # Show first 3
                lines.append(f"  - {err}")

        return '\n'.join(lines)


if __name__ == "__main__":
    # Test with sample output
    sample_output = """
VCD info: dumpfile output/sim/blinky.vcd opened for output.
========================================
TESTBENCH: blinky_tb
========================================
Starting simulation...
Watching for LED toggle (counter bit 23)

  Progress: 1 M cycles, LED=0
  Progress: 2 M cycles, LED=0
TOGGLE 1: LED changed from 0 to 1 at cycle 8388608
  Progress: 9 M cycles, LED=1
TOGGLE 2: LED changed from 1 to 0 at cycle 16777216

========================================
TEST PASSED: LED toggled 2 times
STATUS: PASS
========================================
"""

    parser = SimulationParser()
    result = parser.parse_output(sample_output, return_code=0)
    print(parser.format_summary(result))
