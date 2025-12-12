"""Execute TCL commands in Yosys."""

import subprocess
import tempfile
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

from config import Config


@dataclass
class YosysResult:
    success: bool
    stdout: str
    stderr: str
    return_code: int
    tcl_file: Optional[str] = None


class YosysExecutor:
    """Execute TCL commands in Yosys."""

    def __init__(self, yosys_path: str = None):
        self.yosys_path = yosys_path or Config.YOSYS_PATH
        self.output_dir = Path(Config.LOG_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def check_installation(self) -> bool:
        """Verify Yosys is installed and accessible."""
        try:
            result = subprocess.run(
                [self.yosys_path, "-V"],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.returncode == 0
        except FileNotFoundError:
            return False
        except subprocess.TimeoutExpired:
            return False

    def get_version(self) -> str:
        """Get Yosys version string."""
        try:
            result = subprocess.run(
                [self.yosys_path, "-V"],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.stdout.strip()
        except Exception:
            return "unknown"

    def execute_tcl_string(self, tcl_commands: str,
                           working_dir: Optional[str] = None) -> YosysResult:
        """Execute TCL commands by writing to temp file."""
        # Create temporary TCL file
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.tcl', delete=False
        ) as f:
            f.write(tcl_commands)
            tcl_file = f.name

        result = self.execute_tcl_file(tcl_file, working_dir)
        result.tcl_file = tcl_file
        return result

    def execute_tcl_file(self, tcl_path: str,
                         working_dir: Optional[str] = None) -> YosysResult:
        """Execute a TCL script file in Yosys."""
        cmd = [self.yosys_path, "-c", tcl_path]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=working_dir,
                timeout=Config.YOSYS_TIMEOUT
            )

            return YosysResult(
                success=(result.returncode == 0),
                stdout=result.stdout,
                stderr=result.stderr,
                return_code=result.returncode
            )
        except subprocess.TimeoutExpired:
            return YosysResult(
                success=False,
                stdout="",
                stderr=f"Execution timed out after {Config.YOSYS_TIMEOUT} seconds",
                return_code=-1
            )
        except Exception as e:
            return YosysResult(
                success=False,
                stdout="",
                stderr=str(e),
                return_code=-1
            )


if __name__ == "__main__":
    # Quick test
    executor = YosysExecutor()
    print(f"Yosys installed: {executor.check_installation()}")
    print(f"Yosys version: {executor.get_version()}")

    # Test simple execution
    test_tcl = "help"
    print(f"\nExecuting: {test_tcl}")
    result = executor.execute_tcl_string(test_tcl)
    print(f"Success: {result.success}")
    print(f"Output preview: {result.stdout[:200]}...")
