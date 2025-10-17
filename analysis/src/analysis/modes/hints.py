"""HINTS mode - Generate mapping hints and planner references."""

import json
from datetime import datetime
from pathlib import Path

from ..config import Config


class HintsMode:
    """Generate mapping.hints.json and planner.refs.json for Task Planner."""

    def __init__(self, config: Config):
        self.config = config

    def run(self, job_id: str, task_id: str, feature: str = None) -> bool:
        """Run HINTS mode."""
        print(f"[INFO] HINTS mode: job={job_id}, task={task_id}, feature={feature}")

        job_dir = self.config.output_root / job_id
        task_dir = job_dir / "scratch" / task_id

        if not task_dir.exists():
            print(f"[ERROR] Task directory not found: {task_dir}")
            return False

        # Load scope data
        scope_file = task_dir / "scope.json"
        if not scope_file.exists():
            print(f"[ERROR] scope.json not found: {scope_file}")
            return False

        with open(scope_file, "r", encoding="utf-8") as f:
            scope_data = json.load(f)

        seed_path = scope_data.get("meta", {}).get("seed", "")
        files = scope_data.get("files", [])

        # Generate mapping.hints.json with task_dir for loading page.dossier.json
        mapping_hints = self._generate_mapping_hints(seed_path, files, feature, task_dir)
        hints_file = task_dir / "mapping.hints.json"
        with open(hints_file, "w", encoding="utf-8") as f:
            json.dump(mapping_hints, f, indent=2)
        print(f"[OK]   mapping.hints.json: {hints_file}")

        # Generate planner.refs.json
        planner_refs = self._generate_planner_refs(seed_path, files, feature, task_id)
        refs_file = task_dir / "planner.refs.json"
        with open(refs_file, "w", encoding="utf-8") as f:
            json.dump(planner_refs, f, indent=2)
        print(f"[OK]   planner.refs.json: {refs_file}")

        print("[OK]   HINTS complete")
        return True

    def _generate_mapping_hints(self, seed_path: str, files: list, feature: str, task_dir: Path) -> dict:
        """Generate mapping hints for migration with detailed recommendations."""
        # Load extracted data from page.dossier.json
        page_dossier = self._load_page_dossier(task_dir)

        # Extract functions and queries
        functions = page_dossier.get("functions", [])
        queries = page_dossier.get("queries", [])

        # Generate detailed API recommendations
        api_hints = self._generate_api_hints(functions, seed_path)

        # Generate database recommendations
        db_hints = self._generate_db_hints(queries)

        # Generate validation recommendations
        validation_hints = self._generate_validation_hints(functions)

        return {
            "meta": {
                "generatedAt": datetime.utcnow().isoformat(),
                "seed": seed_path,
                "feature": feature or "unknown"
            },
            "module": feature or Path(seed_path).parent.name if seed_path else "unknown",
            "api": api_hints,
            "forms": [],
            "auth": {},
            "db": db_hints,
            "validation": validation_hints,
            "notes": [
                f"Generated detailed mapping hints from {len(functions)} functions and {len(queries)} queries.",
                "Use these hints to create specific implementation steps in Planner Agent."
            ]
        }

    def _load_page_dossier(self, task_dir):
        """Load page.dossier.json from task scratch directory."""
        if not task_dir:
            return {}

        # Try to find page.dossier.json in scratch directory
        scratch_dir = Path(task_dir)
        if not scratch_dir.exists():
            return {}

        dossier_file = scratch_dir / "page.dossier.json"
        if not dossier_file.exists():
            return {}

        try:
            with open(dossier_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARN] Could not load page.dossier.json: {e}")
            return {}

    def _generate_api_hints(self, functions: list, seed_path: str) -> list:
        """Generate API/controller recommendations from functions."""
        if not functions:
            return []

        # Extract suggested controller name from seed path
        if seed_path:
            path_parts = Path(seed_path).parts
            controller_name = path_parts[-2].title() + "Controller" if len(path_parts) > 1 else "Controller"
        else:
            controller_name = "Controller"

        # CRUD pattern mapping
        crud_patterns = {
            ("read", "get", "fetch", "list", "index", "all"): ("index", "GET"),
            ("show", "view", "detail", "find"): ("show", "GET"),
            ("add", "create", "insert", "new", "store"): ("store", "POST"),
            ("update", "edit", "modify", "change", "put"): ("update", "PUT/PATCH"),
            ("delete", "remove", "destroy", "drop"): ("destroy", "DELETE"),
        }

        # Map functions to controller methods
        function_mappings = []
        suggested_routes = []

        for func in functions:
            func_name = func.get("name", "")
            func_line = func.get("line", 0)
            func_name_lower = func_name.lower()

            # Find matching CRUD pattern
            for keywords, (method, http_method) in crud_patterns.items():
                if any(kw in func_name_lower for kw in keywords):
                    function_mappings.append(f"{func_name} (line {func_line})")
                    suggested_routes.append(f"{http_method} /api/... → {method}()")
                    break

        if not function_mappings:
            return []

        return [{
            "type": "crud_controller",
            "source_functions": function_mappings,
            "suggested_controller": controller_name,
            "suggested_routes": suggested_routes,
            "recommendation": f"Create {controller_name} with {len(function_mappings)} RESTful methods"
        }]

    def _generate_db_hints(self, queries: list) -> dict:
        """Generate database/model recommendations from queries."""
        if not queries:
            return {}

        query_details = []
        for query in queries:
            query_text = query.get("query", "")
            line = query.get("line", 0)

            # Detect SQL injection risk
            risk = "medium"
            if any(char in query_text for char in ["$", "."]):
                risk = "high"

            query_details.append({
                "line": line,
                "type": self._detect_query_type(query_text),
                "risk": risk,
                "recommendation": "Replace with Eloquent ORM for security and maintainability"
            })

        return {
            "queries": query_details,
            "total_queries": len(queries),
            "recommendation": f"Replace {len(queries)} raw SQL queries with Eloquent models"
        }

    def _generate_validation_hints(self, functions: list) -> dict:
        """Generate validation recommendations from functions."""
        # Look for validation-related functions
        validation_functions = [
            f for f in functions
            if any(kw in f.get("name", "").lower() for kw in ["valid", "validate", "check", "verify"])
        ]

        if not validation_functions:
            return {}

        return {
            "source_functions": [
                f"{f.get('name')} (line {f.get('line')})" for f in validation_functions
            ],
            "suggested_class": "FormRequest",
            "recommendation": f"Create Laravel FormRequest class for {len(validation_functions)} validation functions"
        }

    def _detect_query_type(self, query_text: str) -> str:
        """Detect type of SQL query."""
        query_upper = query_text.upper()
        if "SELECT" in query_upper:
            return "SELECT"
        elif "INSERT" in query_upper:
            return "INSERT"
        elif "UPDATE" in query_upper:
            return "UPDATE"
        elif "DELETE" in query_upper:
            return "DELETE"
        else:
            return "UNKNOWN"

    def _generate_planner_refs(self, seed_path: str, files: list, feature: str, task_id: str) -> dict:
        """Generate planner references."""
        return {
            "meta": {
                "generatedAt": datetime.utcnow().isoformat(),
                "taskId": task_id
            },
            "seed": seed_path,
            "slice": {
                "files": files,
                "entrypoints": [seed_path] if seed_path else [],
                "templates": [],
                "handlers": [],
                "helpers": []
            },
            "actions": [],
            "targetConventionsFile": "/agent/planner/laravel.conventions.json",
            "mappingHintsFile": f"/agent/analysis/runs/{{jobId}}/scratch/{task_id}/mapping.hints.json"
        }
