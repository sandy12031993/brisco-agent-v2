"""INIT mode - Initialize job and detect tools."""

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

from ..config import Config


class InitMode:
    """Initialize job folder and detect available tools."""

    def __init__(self, config: Config):
        self.config = config

    def run(self, job_id: str) -> bool:
        """Run INIT mode."""
        print(f"[INFO] Initializing job: {job_id}")

        # Create job directory structure
        job_dir = self.config.output_root / job_id
        if job_dir.exists():
            print(f"[WARN] Job directory already exists: {job_dir}")

        # Always ensure subdirectories exist
        job_dir.mkdir(parents=True, exist_ok=True)
        (job_dir / "logs").mkdir(exist_ok=True)
        (job_dir / "scratch").mkdir(exist_ok=True)
        if not job_dir.exists():
            print(f"[OK]   Created job directory: {job_dir}")

        # Validate paths
        print("[INFO] Validating paths...")
        critical_paths_valid = True
        for name, path, required in [
            ("legacy_root", self.config.legacy_root, True),
            ("laravel_root", self.config.laravel_root, True),
            ("vue_root", self.config.vue_root, False),  # Optional
        ]:
            if path.exists():
                print(f"[OK]   {name}: {path} (exists)")
            else:
                if required:
                    print(f"[ERROR] {name}: {path} (NOT FOUND)")
                    critical_paths_valid = False
                else:
                    print(f"[WARN] {name}: {path} (NOT FOUND - optional)")

        if not critical_paths_valid:
            print("[FATAL] Some required paths do not exist")
            return False

        # Detect tools
        print("[INFO] Detecting tools...")
        tools_info = self._detect_tools()

        # Write tools.json
        tools_file = job_dir / "logs" / "tools.json"
        with open(tools_file, "w", encoding="utf-8") as f:
            json.dump(tools_info, f, indent=2)
        print(f"[OK]   Tools detection saved to: {tools_file}")

        # Write init log
        log_file = job_dir / "logs" / "analysis.log"
        with open(log_file, "w", encoding="utf-8") as f:
            f.write(f"[{datetime.utcnow().isoformat()}] INIT completed for job {job_id}\n")
        print(f"[OK]   Log file: {log_file}")

        print(f"[OK]   Job {job_id} initialized successfully")
        return True

    def _detect_tools(self) -> Dict[str, Any]:
        """Detect available tools and their versions."""
        tools_info = {
            "detected_at": datetime.utcnow().isoformat(),
            "tools": {}
        }

        tool_checks = [
            ("php", ["php", "--version"]),
            ("phpstan", ["php", "/root/.config/composer/vendor/bin/phpstan", "--version"]),
            ("psalm", ["php", "/root/.config/composer/vendor/bin/psalm", "--version"]),
            ("rg", ["rg", "--version"]),
            ("node", ["node", "--version"]),
            ("npm", ["npm", "--version"]),
            ("composer", ["composer", "--version"]),
        ]

        for tool_name, command in tool_checks:
            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if result.returncode == 0:
                    version = result.stdout.strip().split("\n")[0]
                    tools_info["tools"][tool_name] = {
                        "available": True,
                        "version": version,
                        "path": command[0]
                    }
                    print(f"[OK]   {tool_name}: {version}")
                else:
                    tools_info["tools"][tool_name] = {
                        "available": False,
                        "error": "Command failed"
                    }
                    print(f"[WARN] {tool_name}: Not available")
            except (subprocess.TimeoutExpired, FileNotFoundError) as e:
                tools_info["tools"][tool_name] = {
                    "available": False,
                    "error": str(e)
                }
                print(f"[WARN] {tool_name}: Not found")

        return tools_info
