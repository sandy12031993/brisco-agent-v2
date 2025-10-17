"""Input/Output operations for Task Planner Agent."""

import json
from pathlib import Path
from typing import Dict, Any, Optional
from jinja2 import Environment, FileSystemLoader, TemplateNotFound

from .config import Config
from .models import Plan


class InputReader:
    """Read analysis inputs for plan generation."""

    def __init__(self, config: Config):
        self.config = config

    def read_inventory(self, job_id: str) -> Dict[str, Any]:
        """Read inventory.json from analysis run."""
        path = self.config.analysis_root / job_id / self.config.get_input_file("inventory")
        return self._read_json(path)

    def read_hints(self, job_id: str, task_id: str) -> Dict[str, Any]:
        """Read mapping.hints.json from analysis run."""
        # Try scratch directory first (new structure)
        scratch_path = (
            self.config.analysis_root
            / job_id
            / "scratch"
            / task_id
            / self.config.get_input_file("hints")
        )
        if scratch_path.exists():
            return self._read_json(scratch_path)

        # Fallback to tasks directory (old structure)
        path = (
            self.config.analysis_root
            / job_id
            / "tasks"
            / task_id
            / self.config.get_input_file("hints")
        )
        return self._read_json(path)

    def read_refs(self, job_id: str, task_id: str) -> Dict[str, Any]:
        """Read planner.refs.json from analysis run."""
        # Try scratch directory first (new structure)
        scratch_path = (
            self.config.analysis_root
            / job_id
            / "scratch"
            / task_id
            / self.config.get_input_file("refs")
        )
        if scratch_path.exists():
            return self._read_json(scratch_path)

        # Fallback to tasks directory (old structure)
        path = (
            self.config.analysis_root
            / job_id
            / "tasks"
            / task_id
            / self.config.get_input_file("refs")
        )
        return self._read_json(path)

    def read_task_scratch(self, job_id: str, task_id: str) -> Dict[str, Any]:
        """Read all scratch files for a task (functions, queries, etc)."""
        scratch_dir = self.config.analysis_root / job_id / "scratch" / task_id
        task_data = {}

        # Read page.dossier.json (functions)
        dossier_path = scratch_dir / "page.dossier.json"
        if dossier_path.exists():
            task_data["page.dossier.json"] = self._read_json(dossier_path)

        # Read db.json (queries)
        db_path = scratch_dir / "db.json"
        if db_path.exists():
            task_data["db.json"] = self._read_json(db_path)

        # Read auth.json (session vars)
        auth_path = scratch_dir / "auth.json"
        if auth_path.exists():
            task_data["auth.json"] = self._read_json(auth_path)

        return task_data

    def _read_json(self, path: Path) -> Dict[str, Any]:
        """Read JSON file with fallback to empty dict."""
        if not path.exists():
            return {}

        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}


class OutputWriter:
    """Write plan outputs."""

    def __init__(self, config: Config):
        self.config = config

    def write_plan_json(self, plan: Plan, job_id: str, task_id: str) -> Path:
        """Write plan.json to planner runs directory."""
        output_dir = self.config.planner_root / job_id / "tasks" / task_id
        output_dir.mkdir(parents=True, exist_ok=True)

        output_path = output_dir / self.config.get_output_file("plan_json")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(plan.to_dict(), f, indent=2, ensure_ascii=False)

        return output_path

    def write_plan_markdown(
        self, plan: Plan, job_id: str, task_id: str, template_name: str = "plan.md.j2"
    ) -> Path:
        """Write plan.md using Jinja2 template."""
        output_dir = self.config.planner_root / job_id / "tasks" / task_id
        output_dir.mkdir(parents=True, exist_ok=True)

        # Load Jinja2 template
        env = Environment(
            loader=FileSystemLoader(str(self.config.templates_root)),
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )

        try:
            template = env.get_template(template_name)
        except TemplateNotFound:
            # Fallback to basic markdown if template not found
            output_path = output_dir / self.config.get_output_file("plan_markdown")
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(f"# Migration Plan: {plan.feature.name}\n\n")
                f.write(f"**Job ID**: {plan.meta.jobId}\n")
                f.write(f"**Task ID**: {plan.meta.taskId}\n")
                f.write(f"**Generated**: {plan.meta.generatedAt}\n\n")
                f.write(f"## Steps\n\n")
                for i, step in enumerate(plan.steps, 1):
                    f.write(f"### {i}. {step.title}\n\n")
                    f.write(f"**Priority**: {step.priority}\n\n")
                    f.write(f"{step.description}\n\n")
            return output_path

        # Render template
        markdown_content = template.render(
            meta=plan.meta.model_dump(),
            feature=plan.feature.model_dump(),
            steps=[s.model_dump() for s in plan.steps],
            dependencies=plan.dependencies.model_dump(),
            risks=[r.model_dump() for r in plan.risks],
            testing=plan.testing.model_dump(),
        )

        output_path = output_dir / self.config.get_output_file("plan_markdown")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)

        return output_path

    def write_qa_report(self, report: Dict[str, Any], job_id: str, task_id: str) -> Path:
        """Write QA report to planner runs directory."""
        output_dir = self.config.planner_root / job_id / "tasks" / task_id
        output_dir.mkdir(parents=True, exist_ok=True)

        output_path = output_dir / "qa.report.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        return output_path
