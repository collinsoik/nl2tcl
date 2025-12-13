"""Ollama API client wrapper."""

import json
import requests
from typing import Optional, Generator

from config import Config


class ModelTimeoutError(Exception):
    """Raised when model generation times out."""
    def __init__(self, timeout_seconds: int, model: str):
        self.timeout_seconds = timeout_seconds
        self.model = model
        super().__init__(
            f"Model '{model}' timed out after {timeout_seconds} seconds. "
            "The model may be too large for your system."
        )


class OllamaClient:
    """Wrapper for Ollama local API."""

    def __init__(self, host: str = None, model: str = None):
        self.host = host or Config.OLLAMA_HOST
        self.model = model or Config.DEFAULT_MODEL
        self.generate_endpoint = f"{self.host}/api/generate"

    def check_connection(self) -> bool:
        """Verify Ollama server is running."""
        try:
            response = requests.get(f"{self.host}/api/tags", timeout=5)
            return response.status_code == 200
        except requests.ConnectionError:
            return False
        except requests.Timeout:
            return False

    def list_models(self) -> list:
        """List available models."""
        try:
            response = requests.get(f"{self.host}/api/tags", timeout=10)
            if response.status_code == 200:
                data = response.json()
                return [m["name"] for m in data.get("models", [])]
            return []
        except Exception:
            return []

    def generate(self, prompt: str, system: Optional[str] = None,
                 stream: bool = False, timeout: int = 120) -> str:
        """
        Generate completion from prompt.

        Args:
            prompt: The prompt to send to the model
            system: Optional system prompt
            stream: Whether to stream the response
            timeout: Timeout in seconds (default 120)

        Raises:
            ModelTimeoutError: If the model takes longer than timeout seconds
        """
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": stream
        }
        if system:
            payload["system"] = system

        try:
            response = requests.post(
                self.generate_endpoint,
                json=payload,
                timeout=timeout
            )
        except requests.exceptions.ReadTimeout:
            raise ModelTimeoutError(timeout, self.model)
        except requests.exceptions.Timeout:
            raise ModelTimeoutError(timeout, self.model)

        if response.status_code != 200:
            raise Exception(f"Ollama error: {response.status_code} - {response.text}")

        if stream:
            return self._handle_stream(response)
        else:
            # Non-streaming: parse complete response
            full_response = ""
            for line in response.text.splitlines():
                if line:
                    data = json.loads(line)
                    full_response += data.get("response", "")
            return full_response

    def _handle_stream(self, response) -> Generator[str, None, None]:
        """Handle streaming response."""
        for line in response.iter_lines():
            if line:
                data = json.loads(line.decode('utf-8'))
                if data.get("response"):
                    yield data["response"]


if __name__ == "__main__":
    # Quick test
    client = OllamaClient()
    print(f"Host: {client.host}")
    print(f"Model: {client.model}")
    print(f"Connection OK: {client.check_connection()}")
    if client.check_connection():
        models = client.list_models()
        print(f"Available models: {models}")
