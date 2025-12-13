"""Configuration constants for NL-to-TCL pipeline."""

class Config:
    # Ollama settings
    OLLAMA_HOST = "http://localhost:11434"
    DEFAULT_MODEL = "qwen2.5-coder:14b"

    # Yosys settings
    YOSYS_PATH = "yosys"
    YOSYS_TIMEOUT = 300  # 5 minutes

    # Directory paths
    OUTPUT_DIR = "output"
    TCL_OUTPUT_DIR = "output/generated_tcl"
    LOG_DIR = "output/yosys_logs"
    PROMPTS_DIR = "prompts"

    # Validation settings
    REQUIRE_CONFIRMATION = True
    MAX_TCL_LINES = 100
