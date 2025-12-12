"""Parse Yosys output to extract synthesis metrics."""

import re
from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class SynthesisMetrics:
    """Structured synthesis results."""
    module_name: str = ""
    # Wire counts
    wires: int = 0
    wire_bits: int = 0
    public_wires: int = 0
    public_wire_bits: int = 0
    # Memory
    memories: int = 0
    memory_bits: int = 0
    # Processes
    processes: int = 0
    # Cells (generic)
    total_cells: int = 0
    cells: Dict[str, int] = field(default_factory=dict)
    # FPGA-specific (iCE40)
    luts: int = 0
    ffs: int = 0
    carries: int = 0
    brams: int = 0
    # Timing
    estimated_delay: Optional[float] = None
    # Raw output
    raw_output: str = ""


class YosysParser:
    """Parse Yosys stat output to extract metrics."""

    def parse_stat_output(self, output: str) -> SynthesisMetrics:
        """Parse Yosys stat command output."""
        metrics = SynthesisMetrics(raw_output=output)

        # Extract module name
        module_match = re.search(r'=== (\w+) ===', output)
        if module_match:
            metrics.module_name = module_match.group(1)

        # Parse wire counts
        patterns = {
            'wires': r'Number of wires:\s+(\d+)',
            'wire_bits': r'Number of wire bits:\s+(\d+)',
            'public_wires': r'Number of public wires:\s+(\d+)',
            'public_wire_bits': r'Number of public wire bits:\s+(\d+)',
            'memories': r'Number of memories:\s+(\d+)',
            'memory_bits': r'Number of memory bits:\s+(\d+)',
            'processes': r'Number of processes:\s+(\d+)',
            'total_cells': r'Number of cells:\s+(\d+)',
        }

        for attr, pattern in patterns.items():
            match = re.search(pattern, output)
            if match:
                setattr(metrics, attr, int(match.group(1)))

        # Parse individual cell types
        cell_pattern = re.compile(r'^\s+(\$?\w+)\s+(\d+)\s*$', re.MULTILINE)
        for match in cell_pattern.finditer(output):
            cell_name = match.group(1)
            cell_count = int(match.group(2))
            metrics.cells[cell_name] = cell_count

        # Extract iCE40-specific cells
        ice40_mapping = {
            'SB_LUT4': 'luts',
            'SB_DFF': 'ffs',
            'SB_DFFE': 'ffs',
            'SB_DFFR': 'ffs',
            'SB_DFFS': 'ffs',
            'SB_CARRY': 'carries',
            'SB_RAM40_4K': 'brams',
        }

        for cell, attr in ice40_mapping.items():
            if cell in metrics.cells:
                current = getattr(metrics, attr)
                setattr(metrics, attr, current + metrics.cells[cell])

        return metrics

    def parse_json_stat(self, json_output: dict) -> SynthesisMetrics:
        """Parse Yosys JSON stat output (from stat -json)."""
        metrics = SynthesisMetrics()

        if 'design' in json_output:
            design = json_output['design']
            metrics.module_name = design.get('top', '')
            metrics.total_cells = design.get('num_cells', 0)

        return metrics


if __name__ == "__main__":
    # Test with sample output
    sample_output = """
=== blinky ===

   Number of wires:                  6
   Number of wire bits:             83
   Number of public wires:           3
   Number of public wire bits:      26
   Number of memories:               0
   Number of memory bits:            0
   Number of processes:              0
   Number of cells:                 49
     SB_CARRY                       23
     SB_DFF                         25
     SB_LUT4                        24
"""

    parser = YosysParser()
    metrics = parser.parse_stat_output(sample_output)
    print(f"Module: {metrics.module_name}")
    print(f"Total cells: {metrics.total_cells}")
    print(f"LUTs: {metrics.luts}")
    print(f"FFs: {metrics.ffs}")
    print(f"Carries: {metrics.carries}")
    print(f"All cells: {metrics.cells}")
