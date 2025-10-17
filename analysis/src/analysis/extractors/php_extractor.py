"""PHP code extractor using installed tools (PHPStan, Psalm, ripgrep)."""

import json
import subprocess
from pathlib import Path
from typing import Dict, Any, List


class PHPExtractor:
    """Extract facts from PHP files using installed analysis tools."""

    def __init__(self, tools_info: Dict[str, Any]):
        """Initialize with detected tools."""
        self.tools = tools_info.get("tools", {})
        self.phpstan_available = self.tools.get("phpstan", {}).get("available", False)
        self.psalm_available = self.tools.get("psalm", {}).get("available", False)
        self.rg_available = self.tools.get("rg", {}).get("available", False)

    def extract_functions(self, file_path: Path) -> List[Dict[str, Any]]:
        """Extract functions using ripgrep pattern matching."""
        if not self.rg_available:
            return []

        try:
            # Pattern to match PHP function definitions
            result = subprocess.run(
                ["rg", "--json", r"function\s+(\w+)\s*\(", str(file_path)],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0:
                functions = []
                for line in result.stdout.strip().split("\n"):
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        if data.get("type") == "match":
                            match_data = data.get("data", {})
                            line_text = match_data.get("lines", {}).get("text", "")
                            functions.append({
                                "name": self._extract_function_name(line_text),
                                "line": match_data.get("line_number"),
                                "file": str(file_path)
                            })
                    except json.JSONDecodeError:
                        continue
                return functions
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return []

        return []

    def extract_queries(self, file_path: Path) -> List[Dict[str, Any]]:
        """Extract database queries using ripgrep."""
        if not self.rg_available:
            return []

        try:
            # Pattern to match SQL queries
            result = subprocess.run(
                ["rg", "--json", "-i", r"(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP).*FROM", str(file_path)],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0:
                queries = []
                for line in result.stdout.strip().split("\n"):
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        if data.get("type") == "match":
                            match_data = data.get("data", {})
                            queries.append({
                                "query": match_data.get("lines", {}).get("text", "").strip(),
                                "line": match_data.get("line_number"),
                                "file": str(file_path)
                            })
                    except json.JSONDecodeError:
                        continue
                return queries
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return []

        return []

    def extract_session_vars(self, file_path: Path) -> List[Dict[str, Any]]:
        """Extract session variable usage using ripgrep."""
        if not self.rg_available:
            return []

        try:
            # Pattern to match $_SESSION usage
            result = subprocess.run(
                ["rg", "--json", r"\$_SESSION\[", str(file_path)],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0:
                session_vars = []
                for line in result.stdout.strip().split("\n"):
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        if data.get("type") == "match":
                            match_data = data.get("data", {})
                            session_vars.append({
                                "usage": match_data.get("lines", {}).get("text", "").strip(),
                                "line": match_data.get("line_number"),
                                "file": str(file_path)
                            })
                    except json.JSONDecodeError:
                        continue
                return session_vars
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return []

        return []

    def run_phpstan(self, file_path: Path) -> Dict[str, Any]:
        """Run PHPStan static analysis on file."""
        if not self.phpstan_available:
            return {"errors": [], "analyzed": False}

        try:
            result = subprocess.run(
                ["php", "/root/.config/composer/vendor/bin/phpstan", "analyse", "--error-format=json", "--no-progress", str(file_path)],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.stdout:
                try:
                    data = json.loads(result.stdout)
                    return {
                        "errors": data.get("files", {}).get(str(file_path), {}).get("messages", []),
                        "analyzed": True
                    }
                except json.JSONDecodeError:
                    return {"errors": [], "analyzed": False}
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return {"errors": [], "analyzed": False}

        return {"errors": [], "analyzed": False}

    def extract_includes(self, file_path: Path) -> List[str]:
        """Extract include/require statements using ripgrep."""
        if not self.rg_available:
            return []

        try:
            result = subprocess.run(
                ["rg", "--json", r"(include|require)(_once)?\s*\(?\s*['\"]", str(file_path)],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0:
                includes = []
                for line in result.stdout.strip().split("\n"):
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        if data.get("type") == "match":
                            match_data = data.get("data", {})
                            line_text = match_data.get("lines", {}).get("text", "")
                            includes.append(self._extract_include_path(line_text))
                    except json.JSONDecodeError:
                        continue
                return [i for i in includes if i]  # Filter out empty strings
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return []

        return []

    def _extract_function_name(self, line: str) -> str:
        """Extract function name from function declaration line."""
        import re
        match = re.search(r'function\s+(\w+)\s*\(', line)
        return match.group(1) if match else "unknown"

    def _extract_include_path(self, line: str) -> str:
        """Extract path from include/require statement."""
        import re
        match = re.search(r'["\']([^"\']+)["\']', line)
        return match.group(1) if match else ""
