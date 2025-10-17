"""MERGE mode - Normalize scratch files to inventory.json."""

import json
from datetime import datetime
from pathlib import Path

from ..config import Config


class MergeMode:
    """Merge scratch files into canonical inventory.json."""

    def __init__(self, config: Config):
        self.config = config

    def run(self, job_id: str) -> bool:
        """Run MERGE mode."""
        print(f"[INFO] MERGE mode: job={job_id}")

        job_dir = self.config.output_root / job_id
        if not job_dir.exists():
            print(f"[ERROR] Job directory not found: {job_dir}")
            return False

        scratch_dir = job_dir / "scratch"
        if not scratch_dir.exists():
            print(f"[ERROR] Scratch directory not found: {scratch_dir}")
            return False

        # Collect all task scratch files
        print("[INFO] Loading scratch files...")
        tasks = [d for d in scratch_dir.iterdir() if d.is_dir()]
        print(f"[OK]   Found {len(tasks)} tasks")

        # Build inventory
        inventory = {
            "meta": {
                "jobId": job_id,
                "generatedAt": datetime.utcnow().isoformat(),
                "generator": "analysis-agent",
                "version": "1.0.0"
            },
            "core": {
                "entrypoints": [],
                "forms": [],
                "ajax": [],
                "db": {},
                "auth": {}
            },
            "laravel": {
                "routes": [],
                "formRequests": [],
                "models": [],
                "services": [],
                "middleware": [],
                "policies": []
            },
            "vue": {
                "routes": [],
                "apiCalls": [],
                "forms": []
            },
            "crosslinks": {
                "legacyToLaravel": [],
                "vueToLaravel": []
            },
            "errors": []
        }

        # Merge data from all tasks
        for task_dir in tasks:
            self._merge_task(task_dir, inventory)

        # Write inventory.json
        inventory_file = job_dir / "inventory.json"
        with open(inventory_file, "w", encoding="utf-8") as f:
            json.dump(inventory, f, indent=2)

        print(f"[OK]   inventory.json created: {inventory_file}")
        return True

    def _merge_task(self, task_dir: Path, inventory: dict):
        """Merge a single task's scratch files into inventory."""
        print(f"[INFO] Merging task: {task_dir.name}")

        # Load task scratch files if they exist
        for filename in ["scope.json", "page.dossier.json", "endpoints.json", "db.json", "auth.json"]:
            file_path = task_dir / filename
            if file_path.exists():
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    # Merge logic here (simplified for now)
                    print(f"[OK]   Loaded {filename}")
                except Exception as e:
                    print(f"[WARN] Failed to load {filename}: {e}")
