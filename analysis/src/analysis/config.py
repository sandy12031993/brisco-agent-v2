"""Configuration management for Analysis Agent."""

import json
from pathlib import Path
from typing import Dict, Any


class Config:
    """Load and manage agent configuration."""

    def __init__(self, config_path: str = "/agent/analysis/agent.config.json"):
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
        """Get configuration value by key with dot notation support."""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, default)
            else:
                return default
        return value

    @property
    def legacy_root(self) -> Path:
        """Get legacy PHP root path."""
        return Path(self.get("paths.legacy_root", "/core"))

    @property
    def laravel_root(self) -> Path:
        """Get Laravel root path."""
        return Path(self.get("paths.laravel_root", "/laravel"))

    @property
    def vue_root(self) -> Path:
        """Get Vue root path."""
        return Path(self.get("paths.vue_root", "/vue"))

    @property
    def output_root(self) -> Path:
        """Get output root path."""
        return Path(self.get("paths.output_root", "/agent/analysis/runs"))

    @property
    def schemas_root(self) -> Path:
        """Get schemas root path."""
        return Path("/agent/analysis/schemas")

    def get_tool_path(self, tool_name: str) -> str:
        """Get tool path from config."""
        return self.get(f"tools.{tool_name}.path", "auto")

    def get_max_depth(self) -> int:
        """Get max dependency traversal depth."""
        return self.get("analysis.max_depth", 5)
