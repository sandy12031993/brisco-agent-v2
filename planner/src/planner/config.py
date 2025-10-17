"""Configuration management for Task Planner Agent."""

import json
from pathlib import Path
from typing import Dict, Any


class Config:
    """Load and manage agent configuration."""

    def __init__(self, config_path: str = "/agent/planner/agent.config.json"):
        self.config_path = Path(config_path)
        self._config: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        """Load configuration from JSON file."""
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        with open(self.config_path, "r", encoding="utf-8") as f:
            self._config = json.load(f)

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by key."""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, default)
            else:
                return default
        return value

    @property
    def analysis_root(self) -> Path:
        """Get analysis root path."""
        return Path(self.get("paths.analysis_root", "/agent/analysis/runs"))

    @property
    def planner_root(self) -> Path:
        """Get planner root path."""
        return Path(self.get("paths.planner_root", "/agent/planner/runs"))

    @property
    def templates_root(self) -> Path:
        """Get templates root path."""
        return Path(self.get("paths.templates_root", "/agent/planner/templates"))

    @property
    def schemas_root(self) -> Path:
        """Get schemas root path."""
        return Path(self.get("paths.schemas_root", "/agent/planner/schemas"))

    def get_input_file(self, name: str) -> str:
        """Get input filename from config."""
        return self.get(f"input_files.{name}", f"{name}.json")

    def get_output_file(self, name: str) -> str:
        """Get output filename from config."""
        return self.get(f"output_files.{name}", f"{name}.json")
