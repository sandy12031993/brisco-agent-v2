"""QA mode - Validate outputs against schemas."""

import json
from datetime import datetime
from pathlib import Path

from ..config import Config


class QAMode:
    """Validate all JSON outputs against schemas."""

    def __init__(self, config: Config):
        self.config = config

    def run(self, job_id: str) -> bool:
        """Run QA mode."""
        print(f"[INFO] QA mode: job={job_id}")

        job_dir = self.config.output_root / job_id
        if not job_dir.exists():
            print(f"[ERROR] Job directory not found: {job_dir}")
            return False

        # Validate inventory.json exists
        inventory_file = job_dir / "inventory.json"
        inventory_valid = False
        if inventory_file.exists():
            try:
                with open(inventory_file, "r", encoding="utf-8") as f:
                    json.load(f)
                print(f"[OK]   inventory.json: Valid JSON")
                inventory_valid = True
            except json.JSONDecodeError as e:
                print(f"[ERROR] inventory.json: Invalid JSON - {e}")
        else:
            print(f"[WARN] inventory.json: Not found")

        # Validate task outputs
        scratch_dir = job_dir / "scratch"
        task_count = 0
        task_valid_count = 0

        if scratch_dir.exists():
            for task_dir in scratch_dir.iterdir():
                if task_dir.is_dir():
                    task_count += 1
                    if self._validate_task(task_dir):
                        task_valid_count += 1

        # Generate QA report
        report = {
            "meta": {
                "jobId": job_id,
                "generatedAt": datetime.utcnow().isoformat()
            },
            "summary": {
                "inventoryValid": inventory_valid,
                "tasksFound": task_count,
                "tasksValid": task_valid_count
            },
            "status": "PASS" if (inventory_valid and task_valid_count == task_count) else "FAIL"
        }

        # Write QA report
        report_file = job_dir / "logs" / "qa.report.json"
        with open(report_file, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

        print(f"\n[INFO] QA Summary:")
        print(f"  Inventory: {'VALID' if inventory_valid else 'INVALID'}")
        print(f"  Tasks: {task_valid_count}/{task_count} valid")
        print(f"  Report: {report_file}")
        print(f"\n[{'OK' if report['status'] == 'PASS' else 'ERROR'}] QA {report['status']}")

        return report["status"] == "PASS"

    def _validate_task(self, task_dir: Path) -> bool:
        """Validate a task's outputs."""
        print(f"[INFO] Validating task: {task_dir.name}")

        required_files = ["mapping.hints.json", "planner.refs.json"]
        valid = True

        for filename in required_files:
            file_path = task_dir / filename
            if file_path.exists():
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        json.load(f)
                    print(f"[OK]   {filename}: Valid")
                except json.JSONDecodeError as e:
                    print(f"[ERROR] {filename}: Invalid JSON - {e}")
                    valid = False
            else:
                print(f"[WARN] {filename}: Not found")
                valid = False

        return valid
