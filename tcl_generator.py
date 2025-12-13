"""Generate Yosys TCL from natural language using Ollama."""

import re
from pathlib import Path
from ollama_client import OllamaClient
from config import Config


class TCLGenerator:
    """Generate Yosys TCL from natural language."""

    def __init__(self, ollama_client: OllamaClient = None):
        self.client = ollama_client or OllamaClient()
        self.system_prompt = self._load_prompt("system_prompt.txt")
        self.few_shot = self._load_prompt("few_shot_examples.txt")

    def _load_prompt(self, filename: str) -> str:
        """Load prompt from file."""
        path = Path(Config.PROMPTS_DIR) / filename
        try:
            return path.read_text()
        except FileNotFoundError:
            print(f"Warning: Prompt file not found: {path}")
            return ""

    def generate_tcl(self, user_request: str, timeout: int = 120) -> str:
        """
        Generate TCL from natural language request.

        Args:
            user_request: Natural language description of what to do
            timeout: Timeout in seconds for model generation (default 120)

        Returns:
            Generated TCL commands

        Raises:
            ModelTimeoutError: If the model takes longer than timeout seconds
        """
        # Construct full prompt with few-shot examples
        full_prompt = f"""{self.few_shot}

---

User: {user_request}
TCL:
"""
        response = self.client.generate(
            prompt=full_prompt,
            system=self.system_prompt,
            timeout=timeout
        )

        # Clean up response
        tcl_commands = self._clean_tcl_output(response)

        # Ensure yosys -import is at the start for TCL mode
        if tcl_commands and not tcl_commands.startswith('yosys -import'):
            tcl_commands = 'yosys -import\n' + tcl_commands

        return tcl_commands

    def _clean_tcl_output(self, raw_output: str) -> str:
        """Clean and normalize TCL output from LLM."""
        # Remove thinking blocks from models like deepseek-r1, qwen-qwq
        # Handles <think>...</think>, <thinking>...</thinking>, etc.
        cleaned = re.sub(r'<think(?:ing)?[^>]*>.*?</think(?:ing)?>', '', raw_output, flags=re.DOTALL | re.IGNORECASE)

        lines = cleaned.strip().split('\n')
        clean_lines = []

        for line in lines:
            line = line.strip()
            # Skip empty lines
            if not line:
                continue
            # Skip markdown code block markers
            if line.startswith('```'):
                continue
            # Skip common LLM explanatory text
            skip_phrases = ['here is', 'this will', 'note:', 'explanation',
                           'the following', 'these commands', 'above commands']
            if any(phrase in line.lower() for phrase in skip_phrases):
                continue
            clean_lines.append(line)

        return '\n'.join(clean_lines)


if __name__ == "__main__":
    # Quick test
    gen = TCLGenerator()
    print("Testing TCL generation...")
    tcl = gen.generate_tcl("read examples/blinky.v and show statistics")
    print(f"Generated TCL:\n{tcl}")
