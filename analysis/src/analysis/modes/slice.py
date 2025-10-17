"""SLICE mode - Build dependency graph and extract facts."""

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import List, Set

from ..config import Config
from ..extractors.php_extractor import PHPExtractor


class SliceMode:
    """Build dependency slice and extract facts from seed file."""

    def __init__(self, config: Config):
        self.config = config

    def run(self, job_id: str, seed_path: str, task_id: str = "main", max_depth: int = 5) -> bool:
        """Run SLICE mode."""
        print(f"[INFO] SLICE mode: job={job_id}, seed={seed_path}, task={task_id}, max-depth={max_depth}")

        job_dir = self.config.output_root / job_id
        if not job_dir.exists():
            print(f"[ERROR] Job directory not found: {job_dir}")
            print("[HINT] Run 'init' mode first")
            return False

        # Create task scratch directory
        task_dir = job_dir / "scratch" / task_id
        task_dir.mkdir(parents=True, exist_ok=True)

        # Resolve seed path
        seed = Path(seed_path)
        if not seed.exists():
            # Try relative to roots
            for root in [self.config.legacy_root, self.config.laravel_root, self.config.vue_root]:
                candidate = root / seed_path.lstrip("/")
                if candidate.exists():
                    seed = candidate
                    break

        if not seed.exists():
            print(f"[ERROR] Seed path not found: {seed_path}")
            return False

        print(f"[OK]   Resolved seed: {seed}")

        # Load tools info
        tools_file = job_dir / "logs" / "tools.json"
        tools_info = {}
        if tools_file.exists():
            with open(tools_file, "r") as f:
                tools_info = json.load(f)

        # Initialize PHP extractor with detected tools
        extractor = PHPExtractor(tools_info)

        # Build dependency graph using tool-based extraction
        files_in_scope = self._build_dependency_graph(seed, max_depth, extractor)
        print(f"[OK]   Dependency graph: {len(files_in_scope)} files")

        # Write scope.json
        scope_data = {
            "meta": {
                "jobId": job_id,
                "taskId": task_id,
                "generatedAt": datetime.utcnow().isoformat(),
                "seed": str(seed)
            },
            "files": [str(f) for f in files_in_scope],
            "maxDepthReached": False
        }
        self._write_json(task_dir / "scope.json", scope_data)

        # Extract facts using TOOLS FIRST approach
        print("[INFO] Extracting facts using installed tools...")
        self._extract_page_dossier(seed, task_dir, extractor)
        self._extract_endpoints(seed, task_dir, extractor)
        self._extract_database(seed, task_dir, extractor)
        self._extract_auth(seed, task_dir, extractor)

        print(f"[OK]   SLICE complete: {task_dir}")
        return True

    def _build_dependency_graph(self, seed: Path, max_depth: int, extractor: PHPExtractor) -> List[Path]:
        """Build dependency graph using tool-based include extraction."""
        files_in_scope = [seed]
        visited = {str(seed)}
        current_depth = 0

        if not seed.is_file():
            # If seed is a directory, just return it
            return files_in_scope

        while current_depth < max_depth and len(files_in_scope) < 100:  # Safety limit
            new_files = []
            for file_path in files_in_scope[len(files_in_scope) - 10:]:  # Process last 10 files
                if file_path.suffix == ".php":
                    includes = extractor.extract_includes(file_path)
                    for inc_path in includes:
                        # Resolve relative paths
                        resolved = self._resolve_include_path(file_path, inc_path)
                        if resolved and str(resolved) not in visited and resolved.exists():
                            new_files.append(resolved)
                            visited.add(str(resolved))

            if not new_files:
                break

            files_in_scope.extend(new_files)
            current_depth += 1

        print(f"[INFO] Built dependency graph: depth={current_depth}, files={len(files_in_scope)}")
        return files_in_scope

    def _resolve_include_path(self, current_file: Path, include_path: str) -> Path:
        """Resolve include path relative to current file."""
        # Try relative to current file's directory
        candidate = current_file.parent / include_path
        if candidate.exists():
            return candidate

        # Try relative to legacy root
        candidate = self.config.legacy_root / include_path.lstrip("/")
        if candidate.exists():
            return candidate

        return None

    def _extract_page_dossier(self, seed: Path, task_dir: Path, extractor: PHPExtractor):
        """Extract page dossier facts using TOOLS."""
        if seed.is_file() and seed.suffix == ".php":
            # Use ripgrep to extract functions
            functions = extractor.extract_functions(seed)
            print(f"[RUN]  Extracted {len(functions)} functions using ripgrep")
        else:
            functions = []

        data = {
            "meta": {"generatedAt": datetime.utcnow().isoformat()},
            "ui": {
                "forms": [],
                "tables": [],
                "navigation": []
            },
            "actions": [],
            "functions": functions,
            "classes": []
        }
        self._write_json(task_dir / "page.dossier.json", data)
        print(f"[OK]   page.dossier.json created ({len(functions)} functions)")

    def _extract_endpoints(self, seed: Path, task_dir: Path, extractor: PHPExtractor):
        """Extract endpoint facts using TOOLS."""
        # For PHP files, the file itself is often an endpoint
        endpoints = []
        if seed.is_file() and seed.suffix == ".php":
            endpoints = [{
                "path": str(seed),
                "method": "GET/POST",
                "file": str(seed)
            }]

        data = {
            "meta": {"generatedAt": datetime.utcnow().isoformat()},
            "endpoints": endpoints
        }
        self._write_json(task_dir / "endpoints.json", data)
        print(f"[OK]   endpoints.json created ({len(endpoints)} endpoints)")

    def _extract_database(self, seed: Path, task_dir: Path, extractor: PHPExtractor):
        """Extract database facts using TOOLS."""
        if seed.is_file() and seed.suffix == ".php":
            # Use ripgrep to extract SQL queries
            queries = extractor.extract_queries(seed)
            print(f"[RUN]  Extracted {len(queries)} queries using ripgrep")
        else:
            queries = []

        data = {
            "meta": {"generatedAt": datetime.utcnow().isoformat()},
            "queries": queries,
            "tables": []
        }
        self._write_json(task_dir / "db.json", data)
        print(f"[OK]   db.json created ({len(queries)} queries)")

    def _extract_auth(self, seed: Path, task_dir: Path, extractor: PHPExtractor):
        """Extract authentication facts using TOOLS."""
        if seed.is_file() and seed.suffix == ".php":
            # Use ripgrep to extract session variables
            session_vars = extractor.extract_session_vars(seed)
            print(f"[RUN]  Extracted {len(session_vars)} session vars using ripgrep")
        else:
            session_vars = []

        data = {
            "meta": {"generatedAt": datetime.utcnow().isoformat()},
            "sessionVars": session_vars,
            "permissionChecks": []
        }
        self._write_json(task_dir / "auth.json", data)
        print(f"[OK]   auth.json created ({len(session_vars)} session vars)")

    def _write_json(self, path: Path, data: dict):
        """Write JSON file."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
