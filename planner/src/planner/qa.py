"""Quality assurance validation for Task Planner Agent."""

import json
import os
from pathlib import Path
from typing import Dict, Any, List, Tuple, Set
from jsonschema import validate, ValidationError, SchemaError

from .config import Config
from .models import Plan


class QAValidator:
    """Validate plans against schema and business rules."""

    def __init__(self, config: Config):
        self.config = config

    def validate_plan(self, job_id: str, task_id: str) -> Tuple[bool, Dict[str, Any]]:
        """Validate plan.json and return report."""
        report = {
            "jobId": job_id,
            "taskId": task_id,
            "validations": [],
            "errors": [],
            "warnings": [],
            "notes": [],
            "summary": {
                "total_checks": 0,
                "passed": 0,
                "failed": 0,
                "warnings": 0,
            },
            "status": "UNKNOWN",
        }

        # Load plan.json
        plan_path = (
            self.config.planner_root
            / job_id
            / "tasks"
            / task_id
            / self.config.get_output_file("plan_json")
        )

        if not plan_path.exists():
            report["validations"].append(
                {
                    "check": "file_exists",
                    "status": "FAIL",
                    "message": f"plan.json not found at {plan_path}",
                }
            )
            report["errors"].append(f"plan.json not found at {plan_path}")
            report["status"] = "FAIL"
            return False, report

        try:
            with open(plan_path, "r", encoding="utf-8") as f:
                plan_data = json.load(f)
        except json.JSONDecodeError as e:
            report["validations"].append(
                {
                    "check": "json_valid",
                    "status": "FAIL",
                    "message": f"Invalid JSON: {str(e)}",
                }
            )
            report["errors"].append(f"Invalid JSON: {str(e)}")
            report["status"] = "FAIL"
            return False, report

        # Check 1: Schema validation
        schema_valid, schema_msg = self._validate_schema(plan_data)
        self._add_validation(report, "schema_validation", schema_valid, schema_msg)

        # Check 2: Required fields in meta
        meta_valid, meta_msg = self._validate_meta_fields(plan_data)
        self._add_validation(report, "required_meta_fields", meta_valid, meta_msg)

        # Check 3: Step count bounds
        count_valid, count_msg = self._validate_step_count(plan_data)
        self._add_validation(report, "step_count_bounds", count_valid, count_msg)

        # Check 4: Circular dependency detection
        circular_valid, circular_msg, circular_cycles = self._check_circular_dependencies(plan_data)
        self._add_validation(report, "circular_dependencies", circular_valid, circular_msg, is_fatal=True)
        if circular_cycles:
            report["errors"].extend([f"Circular dependency: {' -> '.join(cycle)}" for cycle in circular_cycles])

        # Check 5: Dependency references exist
        dep_valid, dep_msg, invalid_deps = self._validate_dependency_references(plan_data)
        self._add_validation(report, "dependency_references", dep_valid, dep_msg, is_fatal=True)
        if invalid_deps:
            report["errors"].extend([f"Invalid reference: {ref}" for ref in invalid_deps])

        # Check 6: Coverage sanity
        coverage_valid, coverage_msg = self._validate_coverage(plan_data)
        self._add_validation(report, "coverage_sanity", coverage_valid, coverage_msg, is_fatal=False)

        # Check 7: File existence hints (non-fatal)
        file_hints = self._check_file_existence(plan_data)
        if file_hints["missing"]:
            report["warnings"].extend([f"File not found: {f}" for f in file_hints["missing"][:5]])
            report["notes"].append(f"Total missing files: {len(file_hints['missing'])}")
        if file_hints["existing"]:
            report["notes"].append(f"Verified existing files: {len(file_hints['existing'])}")

        # Overall status
        if report["summary"]["failed"] > 0:
            report["status"] = "FAIL"
            return False, report
        elif report["summary"]["warnings"] > 0:
            report["status"] = "PASS_WITH_WARNINGS"
            return True, report
        else:
            report["status"] = "PASS"
            return True, report

    def _add_validation(
        self,
        report: Dict[str, Any],
        check_name: str,
        is_valid: bool,
        message: str,
        is_fatal: bool = True
    ):
        """Add validation result to report."""
        if is_valid:
            status = "PASS"
        elif is_fatal:
            status = "FAIL"
        else:
            status = "WARN"

        report["validations"].append({
            "check": check_name,
            "status": status,
            "message": message,
        })

        report["summary"]["total_checks"] += 1
        if is_valid:
            report["summary"]["passed"] += 1
        elif is_fatal:
            report["summary"]["failed"] += 1
            if message:
                report["errors"].append(f"{check_name}: {message}")
        else:
            report["summary"]["warnings"] += 1
            if message:
                report["warnings"].append(f"{check_name}: {message}")

    def _validate_schema(self, plan_data: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate against JSON schema."""
        schema_path = self.config.schemas_root / "plan.schema.json"

        if not schema_path.exists():
            return True, "Schema file not found, skipping schema validation"

        try:
            with open(schema_path, "r", encoding="utf-8") as f:
                schema = json.load(f)

            validate(instance=plan_data, schema=schema)
            return True, "Plan conforms to schema"
        except ValidationError as e:
            return False, f"Schema validation failed: {e.message}"
        except SchemaError as e:
            return False, f"Invalid schema: {e.message}"
        except Exception as e:
            return False, f"Schema validation error: {str(e)}"

    def _validate_meta_fields(self, plan_data: Dict[str, Any]) -> Tuple[bool, str]:
        """Check required fields present in meta (jobId, taskId, feature, generated_at, inputs)."""
        meta = plan_data.get("meta", {})

        required_fields = ["jobId", "taskId", "generatedAt"]
        missing = [field for field in required_fields if field not in meta]

        if missing:
            return False, f"Missing required meta fields: {', '.join(missing)}"

        # Check feature exists at top level
        if "feature" not in plan_data:
            return False, "Missing required field: feature"

        feature = plan_data["feature"]
        if not feature.get("name") or not feature.get("route"):
            return False, "Feature must have 'name' and 'route' fields"

        return True, "All required meta fields present"

    def _validate_step_count(self, plan_data: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate step count within bounds from agent.config.json."""
        steps = plan_data.get("steps", [])
        step_count = len(steps)

        # Get bounds from config with defaults
        min_steps = self.config.get("qa.min_steps", 1)
        max_steps = self.config.get("qa.max_steps", 100)

        if step_count < min_steps:
            return False, f"Step count {step_count} below minimum {min_steps}"

        if step_count > max_steps:
            return False, f"Step count {step_count} exceeds maximum {max_steps}"

        return True, f"Step count {step_count} within bounds [{min_steps}, {max_steps}]"

    def _check_circular_dependencies(self, plan_data: Dict[str, Any]) -> Tuple[bool, str, List[List[str]]]:
        """Check for circular dependencies using DFS on steps[].id and steps[].depends_on."""
        steps = plan_data.get("steps", [])
        if not steps:
            return True, "No steps to check", []

        step_ids = {step["id"] for step in steps}

        # Build dependency graph (note: using both "dependencies" and "depends_on" for compatibility)
        graph = {}
        for step in steps:
            step_id = step["id"]
            deps = step.get("dependencies", step.get("depends_on", []))
            # Ensure deps is a list
            if isinstance(deps, str):
                deps = [deps]
            graph[step_id] = [d for d in deps if d in step_ids]

        # Detect cycles using DFS
        visited = set()
        rec_stack = set()
        cycles_found = []

        def dfs_detect_cycle(node: str, path: List[str]) -> bool:
            visited.add(node)
            rec_stack.add(node)
            path.append(node)

            for neighbor in graph.get(node, []):
                if neighbor not in visited:
                    if dfs_detect_cycle(neighbor, path[:]):
                        return True
                elif neighbor in rec_stack:
                    # Found a cycle
                    cycle_start = path.index(neighbor)
                    cycle = path[cycle_start:] + [neighbor]
                    cycles_found.append(cycle)
                    return True

            rec_stack.remove(node)
            return False

        for step_id in step_ids:
            if step_id not in visited:
                dfs_detect_cycle(step_id, [])

        if cycles_found:
            cycle_strs = [" → ".join(c) for c in cycles_found[:3]]
            return False, f"Circular dependencies detected: {'; '.join(cycle_strs)}", cycles_found

        return True, "No circular dependencies detected", []

    def _validate_dependency_references(self, plan_data: Dict[str, Any]) -> Tuple[bool, str, List[str]]:
        """Check that every depends_on references an existing step id."""
        steps = plan_data.get("steps", [])
        if not steps:
            return True, "No steps to check", []

        step_ids = {step["id"] for step in steps}
        invalid_refs = []

        for step in steps:
            step_id = step["id"]
            deps = step.get("dependencies", step.get("depends_on", []))

            # Ensure deps is a list
            if isinstance(deps, str):
                deps = [deps]

            for dep in deps:
                if dep not in step_ids:
                    invalid_refs.append(f"{step_id} → {dep}")

        if invalid_refs:
            return False, f"Invalid dependency references: {', '.join(invalid_refs[:5])}", invalid_refs

        return True, "All dependency references exist", []

    def _validate_coverage(self, plan_data: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate coverage sanity: 0 ≤ mapped ≤ total, percent matches formula."""
        meta = plan_data.get("meta", {})
        coverage = meta.get("coverage", {})

        if not coverage:
            # Coverage not computed, skip check
            return True, "Coverage data not present (optional)"

        total = coverage.get("total", 0)
        mapped = coverage.get("mapped", 0)
        percent = coverage.get("percent", 0)

        # Check bounds
        if mapped < 0 or total < 0:
            return False, f"Coverage values must be non-negative: total={total}, mapped={mapped}"

        if mapped > total:
            return False, f"Mapped files ({mapped}) cannot exceed total files ({total})"

        # Check formula: percent = round(mapped / max(1, total) * 100)
        expected_percent = round(mapped / max(1, total) * 100)
        if percent != expected_percent:
            return False, f"Coverage percent mismatch: expected {expected_percent}, got {percent}"

        return True, f"Coverage valid: {mapped}/{total} files ({percent}%)"

    def _check_file_existence(self, plan_data: Dict[str, Any]) -> Dict[str, List[str]]:
        """Check file existence hints for paths in /core, /laravel, /vue (non-fatal)."""
        steps = plan_data.get("steps", [])

        files_to_check = []
        for step in steps:
            # Check files array
            if "files" in step:
                for file_obj in step["files"]:
                    if isinstance(file_obj, dict):
                        path = file_obj.get("path", "")
                    else:
                        path = str(file_obj)

                    if path and any(p in path for p in ["/core", "/laravel", "/vue"]):
                        files_to_check.append(path)

            # Check target_file field
            if "target_file" in step:
                target = step["target_file"]
                if target and any(p in target for p in ["/core", "/laravel", "/vue"]):
                    files_to_check.append(target)

        existing = []
        missing = []

        for file_path in set(files_to_check):
            # Try to resolve path (container may have mounts)
            if os.path.exists(file_path):
                existing.append(file_path)
            else:
                # Try without leading slash
                alt_path = file_path.lstrip("/")
                if os.path.exists(alt_path):
                    existing.append(file_path)
                else:
                    missing.append(file_path)

        return {
            "existing": existing,
            "missing": missing
        }
