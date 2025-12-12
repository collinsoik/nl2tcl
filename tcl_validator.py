"""Validate and sanitize generated TCL commands."""

import re
from typing import List
from dataclasses import dataclass


@dataclass
class ValidationResult:
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    sanitized_tcl: str


class TCLValidator:
    """Validate and sanitize generated TCL commands."""

    # Known safe Yosys commands
    SAFE_COMMANDS = {
        'yosys',  # For 'yosys -import' TCL command
        'read_verilog', 'read_vhdl', 'read_liberty', 'read_blif',
        'hierarchy', 'proc', 'opt', 'memory', 'techmap', 'abc',
        'synth', 'synth_ice40', 'synth_ecp5', 'synth_xilinx', 'synth_gowin',
        'write_verilog', 'write_json', 'write_blif', 'write_edif',
        'stat', 'show', 'help', 'select', 'delete', 'rename',
        'flatten', 'clean', 'check', 'equiv', 'sat',
        'fsm', 'dfflibmap', 'dfflegalize', 'async2sync',
        'alumacc', 'share', 'wreduce', 'peepopt', 'muxcover',
        'ls', 'dump', 'tee', 'log', 'echo', 'cd', 'design',
    }

    # Dangerous patterns to block
    DANGEROUS_PATTERNS = [
        (r'\bexec\b', 'TCL exec command'),
        (r'\bopen\b', 'File open operation'),
        (r'\bfile\s+delete', 'File deletion'),
        (r'\bsource\s', 'External script sourcing'),
        (r'\bpackage\b', 'Package loading'),
        (r'\|', 'Shell pipe'),
        (r'`', 'Command substitution'),
        (r'\$\(', 'Command substitution'),
        (r'\brm\s+', 'Remove command'),
        (r'>\s*/', 'Redirect to root path'),
        (r';\s*rm', 'Chained remove'),
        (r'&&', 'Shell command chaining'),
        (r'\|\|', 'Shell command chaining'),
    ]

    def validate(self, tcl_content: str) -> ValidationResult:
        """Validate TCL content for safety and correctness."""
        errors = []
        warnings = []
        sanitized_lines = []

        lines = tcl_content.strip().split('\n')

        for line_num, line in enumerate(lines, 1):
            line = line.strip()

            if not line or line.startswith('#'):
                sanitized_lines.append(line)
                continue

            # Check for dangerous patterns
            is_dangerous = False
            for pattern, description in self.DANGEROUS_PATTERNS:
                if re.search(pattern, line, re.IGNORECASE):
                    errors.append(
                        f"Line {line_num}: Blocked - {description} detected"
                    )
                    is_dangerous = True
                    break

            if is_dangerous:
                continue

            # Extract command (first word)
            command = self._extract_command(line)

            # Validate command is known
            if command and command not in self.SAFE_COMMANDS:
                if not command.startswith('$'):
                    warnings.append(
                        f"Line {line_num}: Unknown command '{command}'"
                    )

            sanitized_lines.append(line)

        return ValidationResult(
            is_valid=(len(errors) == 0),
            errors=errors,
            warnings=warnings,
            sanitized_tcl='\n'.join(sanitized_lines)
        )

    def _extract_command(self, line: str) -> str:
        """Extract the primary command from a line."""
        parts = line.split()
        if parts:
            return parts[0].lower()
        return ""

    def quick_syntax_check(self, tcl_content: str) -> tuple:
        """Quick syntax validation without full parsing."""
        # Check for balanced brackets/braces
        brackets = {'[': ']', '{': '}', '(': ')'}
        stack = []

        for char in tcl_content:
            if char in brackets:
                stack.append(brackets[char])
            elif char in brackets.values():
                if not stack or stack.pop() != char:
                    return False, f"Unbalanced bracket: {char}"

        if stack:
            return False, f"Unclosed brackets: {stack}"

        return True, "Syntax OK"


if __name__ == "__main__":
    # Quick test
    validator = TCLValidator()

    # Test valid TCL
    valid_tcl = """read_verilog test.v
synth_ice40
write_json output.json"""
    result = validator.validate(valid_tcl)
    print(f"Valid TCL test: is_valid={result.is_valid}, errors={result.errors}")

    # Test dangerous TCL
    dangerous_tcl = "exec rm -rf /"
    result = validator.validate(dangerous_tcl)
    print(f"Dangerous TCL test: is_valid={result.is_valid}, errors={result.errors}")
