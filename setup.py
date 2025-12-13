#!/usr/bin/env python3
"""NL2TCL First-Run Setup Wizard.

This script guides new users through setting up the NL2TCL pipeline:
1. Detects system platform and hardware (GPU/RAM)
2. Checks and guides installation of dependencies (Ollama, Yosys, iverilog)
3. Recommends and pulls an appropriate LLM model
4. Updates configuration with selected model
"""

import os
import sys
import subprocess
import platform
import shutil
import re
import time
import argparse
from pathlib import Path
from typing import Optional, Tuple, Dict, List

# Constants
PROJECT_ROOT = Path(__file__).parent
SETUP_MARKER = PROJECT_ROOT / ".setup_complete"
CONFIG_FILE = PROJECT_ROOT / "config.py"

# Model recommendations by hardware tier
MODEL_RECOMMENDATIONS = {
    "high": [
        ("qwen2.5-coder:32b", "Best quality, requires ~20GB VRAM"),
        ("deepseek-coder:33b", "Excellent for code, requires ~20GB VRAM"),
        ("gpt-oss:20b", "Current default, good balance"),
    ],
    "medium": [
        ("qwen2.5-coder:14b", "Recommended - good balance of quality and speed"),
        ("gpt-oss:20b", "Current default, works well for TCL"),
        ("codellama:13b", "Solid code generation"),
    ],
    "low": [
        ("qwen2.5-coder:7b", "Recommended for limited VRAM/RAM"),
        ("codellama:7b", "Lightweight code model"),
        ("deepseek-coder:1.3b", "Minimal resource usage"),
    ]
}


# =============================================================================
# Python Dependency Check
# =============================================================================

def check_python_dependencies() -> bool:
    """
    Check if required Python packages are installed.
    Returns True if all dependencies are available, False otherwise.
    """
    missing = []

    try:
        import requests
    except ImportError:
        missing.append("requests")

    if missing:
        print()
        print("=" * 70)
        print("  Missing Python Dependencies")
        print("=" * 70)
        print()
        print(f"  Missing packages: {', '.join(missing)}")
        print()
        print("  Please set up a virtual environment and install dependencies:")
        print()
        print("  " + "-" * 60)
        print("  # Create virtual environment")
        print("  python3 -m venv venv")
        print()
        print("  # Activate it")
        print("  source venv/bin/activate  # macOS/Linux")
        print()
        print("  # Install dependencies")
        print("  pip install -r requirements.txt")
        print()
        print("  # Then run setup again")
        print("  python3 setup.py")
        print("  " + "-" * 60)
        print()
        return False

    return True


# =============================================================================
# Utility Functions
# =============================================================================

def print_banner():
    """Print the setup wizard banner."""
    print()
    print("=" * 70)
    print("     NL2TCL Setup Wizard")
    print("=" * 70)
    print("  This wizard will help you set up the NL2TCL pipeline.")
    print()
    print("  It will:")
    print("    1. Detect your system and hardware")
    print("    2. Guide installation of Ollama, Yosys, and iverilog")
    print("    3. Help you select and download an LLM model")
    print("=" * 70)
    print()


def print_step(step_num: int, total: int, description: str):
    """Print formatted step progress."""
    print(f"\n[{step_num}/{total}] {description}")
    print("-" * 50)


def print_success(message: str):
    """Print success message."""
    print(f"  [OK] {message}")


def print_error(message: str):
    """Print error message."""
    print(f"  [ERROR] {message}")


def print_warning(message: str):
    """Print warning message."""
    print(f"  [WARNING] {message}")


def print_info(message: str):
    """Print info message."""
    print(f"  {message}")


def prompt_yes_no(question: str, default: bool = True) -> bool:
    """Prompt user for yes/no response with default."""
    default_str = "Y/n" if default else "y/N"
    response = input(f"{question} [{default_str}]: ").strip().lower()
    if response == "":
        return default
    return response in ('y', 'yes')


def prompt_choice(options: List[Tuple[str, str]], prompt: str, default: int = 1) -> int:
    """Prompt user to select from numbered options. Returns 0-based index."""
    print()
    for i, (name, desc) in enumerate(options, 1):
        print(f"    {i}) {name:<25} - {desc}")
    print(f"    {len(options) + 1}) Enter custom model name")
    print()

    while True:
        response = input(f"  {prompt} [{default}]: ").strip()
        if response == "":
            return default - 1
        try:
            choice = int(response)
            if 1 <= choice <= len(options) + 1:
                return choice - 1
            print(f"  Please enter a number between 1 and {len(options) + 1}")
        except ValueError:
            print("  Please enter a valid number")


def run_command(cmd: List[str], capture: bool = True, timeout: int = 30) -> Tuple[bool, str]:
    """Run a command and return (success, output)."""
    try:
        if capture:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.returncode == 0, result.stdout + result.stderr
        else:
            result = subprocess.run(cmd, timeout=timeout)
            return result.returncode == 0, ""
    except subprocess.TimeoutExpired:
        return False, "Command timed out"
    except FileNotFoundError:
        return False, "Command not found"
    except Exception as e:
        return False, str(e)


# =============================================================================
# Platform Detection
# =============================================================================

def detect_platform() -> Tuple[str, str]:
    """
    Detect the operating system and architecture.

    Returns:
        Tuple of (os_name, arch) where:
        - os_name: "linux" or "darwin" (macOS)
        - arch: "x86_64", "arm64", etc.
    """
    system = platform.system().lower()
    machine = platform.machine().lower()

    # Normalize OS name
    if system == "darwin":
        os_name = "darwin"
    elif system == "linux":
        os_name = "linux"
    else:
        os_name = system

    # Normalize architecture
    if machine in ("x86_64", "amd64"):
        arch = "x86_64"
    elif machine in ("arm64", "aarch64"):
        arch = "arm64"
    else:
        arch = machine

    return os_name, arch


def is_apple_silicon() -> bool:
    """Check if running on Apple Silicon (M1/M2/M3/M4)."""
    os_name, arch = detect_platform()
    return os_name == "darwin" and arch == "arm64"


def check_homebrew() -> bool:
    """Check if Homebrew is installed on macOS."""
    return shutil.which("brew") is not None


def check_apt() -> bool:
    """Check if apt is available on Linux."""
    return shutil.which("apt-get") is not None


# =============================================================================
# Hardware Detection
# =============================================================================

def detect_nvidia_gpu() -> Optional[Dict]:
    """
    Detect NVIDIA GPU and VRAM.

    Returns:
        Dict with keys: "name", "vram_mb" or None if no NVIDIA GPU
    """
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return None

    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0 and result.stdout.strip():
            lines = result.stdout.strip().split('\n')
            # Take first GPU
            parts = lines[0].split(',')
            if len(parts) >= 2:
                name = parts[0].strip()
                vram_mb = int(parts[1].strip())
                return {"name": name, "vram_mb": vram_mb}
    except Exception:
        pass

    return None


def detect_apple_gpu() -> Optional[Dict]:
    """
    Detect Apple Silicon GPU/Unified Memory.

    Returns:
        Dict with keys: "chip", "unified_memory_gb" or None
    """
    if not is_apple_silicon():
        return None

    try:
        # Get chip name
        result = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            capture_output=True,
            text=True,
            timeout=5
        )
        chip = "Apple Silicon"
        if result.returncode == 0:
            chip = result.stdout.strip()

        # Get unified memory (total RAM)
        result = subprocess.run(
            ["sysctl", "-n", "hw.memsize"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            mem_bytes = int(result.stdout.strip())
            mem_gb = mem_bytes // (1024 ** 3)
            return {"chip": chip, "unified_memory_gb": mem_gb}
    except Exception:
        pass

    return None


def detect_system_ram() -> int:
    """
    Detect total system RAM in GB.

    Returns:
        RAM in GB
    """
    os_name, _ = detect_platform()

    try:
        if os_name == "linux":
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        # Value is in kB
                        kb = int(line.split()[1])
                        return kb // (1024 * 1024)
        elif os_name == "darwin":
            result = subprocess.run(
                ["sysctl", "-n", "hw.memsize"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                mem_bytes = int(result.stdout.strip())
                return mem_bytes // (1024 ** 3)
    except Exception:
        pass

    return 8  # Default fallback


def get_hardware_tier() -> Tuple[str, int, str]:
    """
    Classify hardware into tiers for model selection.

    Returns:
        Tuple of (tier, vram_or_ram_gb, description) where tier is:
        - "high": 16GB+ VRAM/Unified Memory
        - "medium": 8-16GB VRAM/Unified Memory
        - "low": <8GB or CPU-only
    """
    # Check for NVIDIA GPU first
    nvidia = detect_nvidia_gpu()
    if nvidia:
        vram_gb = nvidia["vram_mb"] // 1024
        if vram_gb >= 16:
            return "high", vram_gb, f"NVIDIA {nvidia['name']} ({vram_gb}GB VRAM)"
        elif vram_gb >= 8:
            return "medium", vram_gb, f"NVIDIA {nvidia['name']} ({vram_gb}GB VRAM)"
        else:
            return "low", vram_gb, f"NVIDIA {nvidia['name']} ({vram_gb}GB VRAM)"

    # Check for Apple Silicon
    # Note: Unified memory is shared with OS/apps, so use conservative thresholds
    # compared to dedicated GPU VRAM
    apple = detect_apple_gpu()
    if apple:
        mem_gb = apple["unified_memory_gb"]
        if mem_gb >= 48:
            # 48GB+ unified: M1/M2/M3 Max or Ultra - can run large models
            return "high", mem_gb, f"{apple['chip']} ({mem_gb}GB unified memory)"
        elif mem_gb >= 32:
            # 32GB unified: Can comfortably run 14B-20B models
            return "medium", mem_gb, f"{apple['chip']} ({mem_gb}GB unified memory)"
        else:
            # <32GB unified (8GB, 16GB, 24GB): Recommend smaller models
            # 16GB can run 7B well, 14B with swapping
            return "low", mem_gb, f"{apple['chip']} ({mem_gb}GB unified memory)"

    # Fallback to system RAM
    ram_gb = detect_system_ram()
    if ram_gb >= 16:
        return "medium", ram_gb, f"CPU only ({ram_gb}GB RAM)"
    else:
        return "low", ram_gb, f"CPU only ({ram_gb}GB RAM)"


# =============================================================================
# Dependency Checking
# =============================================================================

def check_ollama_installed() -> Tuple[bool, str]:
    """Check if Ollama is installed. Returns (installed, version)."""
    ollama_path = shutil.which("ollama")
    if not ollama_path:
        return False, ""

    try:
        result = subprocess.run(
            ["ollama", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            version = result.stdout.strip() or result.stderr.strip()
            # Extract version number if present
            match = re.search(r'(\d+\.\d+\.?\d*)', version)
            if match:
                return True, match.group(1)
            return True, "installed"
    except Exception:
        pass

    return True, "installed"


def check_ollama_running() -> bool:
    """Check if Ollama server is running."""
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        return response.status_code == 200
    except Exception:
        return False


def check_yosys_installed() -> Tuple[bool, str]:
    """Check if Yosys is installed. Returns (installed, version)."""
    yosys_path = shutil.which("yosys")
    if not yosys_path:
        return False, ""

    try:
        result = subprocess.run(
            ["yosys", "-V"],
            capture_output=True,
            text=True,
            timeout=10
        )
        output = result.stdout + result.stderr
        match = re.search(r'Yosys\s+(\d+\.\d+)', output)
        if match:
            return True, match.group(1)
        return True, "installed"
    except Exception:
        pass

    return True, "installed"


def check_iverilog_installed() -> Tuple[bool, str]:
    """Check if iverilog is installed. Returns (installed, version)."""
    iverilog_path = shutil.which("iverilog")
    if not iverilog_path:
        return False, ""

    try:
        result = subprocess.run(
            ["iverilog", "-V"],
            capture_output=True,
            text=True,
            timeout=10
        )
        output = result.stdout + result.stderr
        match = re.search(r'Icarus Verilog.*?(\d+\.\d+)', output)
        if match:
            return True, match.group(1)
        return True, "installed"
    except Exception:
        pass

    return True, "installed"


def get_install_commands(os_name: str, missing: List[str]) -> List[Tuple[str, str]]:
    """
    Get platform-specific install commands for missing dependencies.

    Returns:
        List of (description, command) tuples
    """
    commands = []

    if "ollama" in missing:
        commands.append((
            "Install Ollama",
            "curl -fsSL https://ollama.com/install.sh | sh"
        ))

    if os_name == "linux":
        fpga_tools = [t for t in missing if t in ("yosys", "iverilog")]
        if fpga_tools:
            tools_str = " ".join(fpga_tools)
            commands.append((
                f"Install FPGA tools ({', '.join(fpga_tools)})",
                f"sudo apt-get update && sudo apt-get install -y {tools_str}"
            ))

    elif os_name == "darwin":
        if "yosys" in missing:
            commands.append((
                "Install Yosys",
                "brew install yosys"
            ))
        if "iverilog" in missing:
            commands.append((
                "Install iverilog",
                "brew install icarus-verilog"
            ))

    return commands


# =============================================================================
# Dependency Installation Loop
# =============================================================================

def check_all_deps() -> Dict[str, Tuple[bool, str]]:
    """Check all dependencies. Returns dict of {name: (installed, version)}."""
    return {
        "ollama": check_ollama_installed(),
        "yosys": check_yosys_installed(),
        "iverilog": check_iverilog_installed(),
    }


def print_dep_status(deps: Dict[str, Tuple[bool, str]]):
    """Print dependency status."""
    for name, (installed, version) in deps.items():
        if installed:
            ver_str = f" (v{version})" if version and version != "installed" else ""
            print(f"  {name:<12} OK{ver_str}")
        else:
            print(f"  {name:<12} NOT FOUND")


def check_and_prompt_deps(os_name: str) -> bool:
    """
    Check dependencies and prompt user to install missing ones.
    Loops until all are installed or user skips.

    Returns:
        True if minimum deps (ollama) are available
    """
    while True:
        deps = check_all_deps()
        missing = [name for name, (installed, _) in deps.items() if not installed]

        print()
        print_dep_status(deps)

        if not missing:
            print()
            print_success("All dependencies installed!")
            return True

        # Get install commands
        commands = get_install_commands(os_name, missing)

        if commands:
            print()
            print("  Please run these commands in another terminal:")
            print()
            print("  " + "-" * 60)
            for desc, cmd in commands:
                print(f"  # {desc}")
                print(f"  {cmd}")
                print()
            print("  " + "-" * 60)

        print()
        response = input("  Press Enter to re-check, or 's' to skip: ").strip().lower()

        if response == 's':
            # Check if we have minimum deps
            ollama_ok, _ = deps["ollama"]
            if not ollama_ok:
                print_warning("Ollama is required for NL2TCL to function.")
                print_info("You can run 'python3 setup.py' again after installing.")
                return False
            return True

        print()
        print("  Re-checking...")


# =============================================================================
# Ollama Server Management
# =============================================================================

def ensure_ollama_running() -> bool:
    """
    Ensure Ollama server is running.
    Returns True if running, False if user skips.
    """
    while True:
        if check_ollama_running():
            print_success("Ollama server is running")
            return True

        print()
        print_warning("Ollama server is not running")
        print()
        print("  Please start Ollama in another terminal:")
        print()
        print("  " + "-" * 40)
        print("  ollama serve")
        print("  " + "-" * 40)
        print()
        print("  Note: On Linux, Ollama may auto-start after installation.")
        print("  If so, wait a few seconds and press Enter.")
        print()

        response = input("  Press Enter to re-check, or 's' to skip: ").strip().lower()

        if response == 's':
            print_warning("Skipping model pull. You can run setup again later.")
            return False

        print()
        print("  Checking Ollama server...")
        time.sleep(1)  # Brief pause before re-check


def get_installed_models() -> List[str]:
    """Get list of models already pulled in Ollama."""
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=10)
        if response.status_code == 200:
            data = response.json()
            return [m["name"] for m in data.get("models", [])]
    except Exception:
        pass
    return []


def pull_ollama_model(model: str) -> bool:
    """
    Pull a model using ollama pull.
    Shows progress during download.

    Returns:
        True if successful
    """
    print()
    print(f"  Pulling {model}...")
    print("  This may take several minutes depending on your connection.")
    print()

    try:
        # Run ollama pull and show output
        process = subprocess.Popen(
            ["ollama", "pull", model],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )

        # Stream output
        for line in process.stdout:
            # Print progress lines
            line = line.strip()
            if line:
                print(f"  {line}")

        process.wait()

        if process.returncode == 0:
            print()
            print_success(f"Model {model} is ready")
            return True
        else:
            print()
            print_error(f"Failed to pull {model}")
            return False

    except Exception as e:
        print_error(f"Error pulling model: {e}")
        return False


# =============================================================================
# Model Selection
# =============================================================================

def select_model_interactive(tier: str) -> Optional[str]:
    """
    Interactive model selection with recommendations.

    Returns:
        Selected model name, or None if skipped
    """
    recommendations = MODEL_RECOMMENDATIONS.get(tier, MODEL_RECOMMENDATIONS["medium"])

    # Check which models are already installed
    installed = get_installed_models()
    if installed:
        print()
        print(f"  Already installed models: {', '.join(installed)}")

    print()
    print(f"  Recommended models for your hardware ({tier.upper()} tier):")

    choice = prompt_choice(recommendations, "Select model")

    if choice < len(recommendations):
        return recommendations[choice][0]
    else:
        # Custom model
        print()
        custom = input("  Enter model name (e.g., llama2:7b): ").strip()
        if custom:
            return custom
        return None


# =============================================================================
# Configuration
# =============================================================================

def update_config_model(model: str) -> bool:
    """
    Update config.py with the selected model.

    Returns:
        True if successful
    """
    try:
        content = CONFIG_FILE.read_text()

        # Replace DEFAULT_MODEL line
        new_content = re.sub(
            r'DEFAULT_MODEL\s*=\s*["\'][^"\']*["\']',
            f'DEFAULT_MODEL = "{model}"',
            content
        )

        CONFIG_FILE.write_text(new_content)
        return True
    except Exception as e:
        print_error(f"Failed to update config: {e}")
        return False


def create_setup_marker(config: Dict) -> None:
    """
    Create .setup_complete marker file.

    Args:
        config: Dict with setup configuration (model, tier, etc.)
    """
    import json
    from datetime import datetime

    marker_data = {
        "completed_at": datetime.now().isoformat(),
        "model": config.get("model", "unknown"),
        "hardware_tier": config.get("tier", "unknown"),
        "platform": config.get("platform", "unknown"),
    }

    SETUP_MARKER.write_text(json.dumps(marker_data, indent=2))


def check_setup_complete() -> bool:
    """Check if setup has already been completed."""
    return SETUP_MARKER.exists()


# =============================================================================
# Main Setup Flow
# =============================================================================

def run_setup(force: bool = False, non_interactive: bool = False,
              skip_model: bool = False) -> bool:
    """
    Main setup flow orchestrator.

    Args:
        force: Run setup even if .setup_complete exists
        non_interactive: Use defaults without prompting
        skip_model: Skip model download

    Returns:
        True if setup completed successfully
    """
    # Check Python dependencies first
    if not check_python_dependencies():
        return False

    # Check if already completed
    if check_setup_complete() and not force:
        print()
        print("Setup has already been completed.")
        print("Use --force to run setup again.")
        return True

    print_banner()

    total_steps = 5

    # Step 1: Detect platform
    print_step(1, total_steps, "Detecting system...")
    os_name, arch = detect_platform()
    print_info(f"Platform: {os_name} ({arch})")

    if os_name == "darwin" and not check_homebrew():
        print()
        print_warning("Homebrew is not installed")
        print_info("Homebrew is recommended for installing dependencies on macOS.")
        print()
        print("  Install Homebrew with:")
        print('  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"')
        print()
        if not non_interactive:
            input("  Press Enter after installing Homebrew, or to continue anyway: ")

    # Step 2: Detect hardware
    print_step(2, total_steps, "Detecting hardware...")
    tier, memory_gb, hw_desc = get_hardware_tier()
    print_info(hw_desc)
    print_info(f"Hardware Tier: {tier.upper()}")

    # Step 3: Check dependencies
    print_step(3, total_steps, "Checking dependencies...")
    if not check_and_prompt_deps(os_name):
        return False

    # Step 4: Model selection
    print_step(4, total_steps, "Selecting LLM model...")

    selected_model = None

    if skip_model:
        print_info("Skipping model selection (--skip-model)")
        # Keep existing model from config
        try:
            content = CONFIG_FILE.read_text()
            match = re.search(r'DEFAULT_MODEL\s*=\s*["\']([^"\']*)["\']', content)
            if match:
                selected_model = match.group(1)
        except Exception:
            pass
    else:
        # Ensure Ollama is running before model operations
        if not ensure_ollama_running():
            print_warning("Cannot select model without Ollama running")
            skip_model = True
        else:
            if non_interactive:
                # Use first recommendation for tier
                recommendations = MODEL_RECOMMENDATIONS.get(tier, MODEL_RECOMMENDATIONS["medium"])
                selected_model = recommendations[0][0]
                print_info(f"Auto-selected model: {selected_model}")
            else:
                selected_model = select_model_interactive(tier)

            if selected_model:
                # Check if model is already installed
                installed = get_installed_models()
                if selected_model not in installed:
                    if not pull_ollama_model(selected_model):
                        print()
                        if not non_interactive:
                            retry = prompt_yes_no("Try a different model?", True)
                            if retry:
                                # Try with smaller model
                                smaller = MODEL_RECOMMENDATIONS["low"][0][0]
                                print_info(f"Trying smaller model: {smaller}")
                                if pull_ollama_model(smaller):
                                    selected_model = smaller
                                else:
                                    print_error("Model pull failed")
                                    selected_model = None
                else:
                    print_success(f"Model {selected_model} is already installed")

    # Step 5: Finalize
    print_step(5, total_steps, "Finalizing setup...")

    # Update config if model was selected
    if selected_model:
        if update_config_model(selected_model):
            print_success(f"Updated config.py with model: {selected_model}")
        else:
            print_warning("Could not update config.py - using existing model")

    # Create marker file
    setup_config = {
        "model": selected_model or "default",
        "tier": tier,
        "platform": f"{os_name}-{arch}",
    }
    create_setup_marker(setup_config)
    print_success("Created .setup_complete marker")

    # Print completion message
    print()
    print("=" * 70)
    print("  SETUP COMPLETE!")
    print("=" * 70)
    print()
    print("  To start NL2TCL, run:")
    print("    python3 main.py")
    print()
    if selected_model:
        print(f"  Selected model: {selected_model}")
    print()
    print("  Note: Ollama server must be running when using NL2TCL.")
    print("  If it's not auto-starting, run 'ollama serve' in another terminal.")
    print()
    print("=" * 70)
    print()

    return True


def main():
    """Entry point for setup.py."""
    parser = argparse.ArgumentParser(
        description="NL2TCL Setup Wizard - First-time setup and configuration"
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="Force re-run setup even if already completed"
    )
    parser.add_argument(
        "--non-interactive", "-y",
        action="store_true",
        help="Use defaults without prompting (for automation)"
    )
    parser.add_argument(
        "--skip-model",
        action="store_true",
        help="Skip model download (use existing config)"
    )

    args = parser.parse_args()

    try:
        success = run_setup(
            force=args.force,
            non_interactive=args.non_interactive,
            skip_model=args.skip_model
        )
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nSetup cancelled.")
        sys.exit(1)
    except Exception as e:
        print(f"\nSetup error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
