#!/usr/bin/env python3
"""Task Planner Agent - CLI for generating migration plans from analysis outputs."""

import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from planner import Config, PlanGenerator, QAValidator, OutputWriter

app = typer.Typer(help="Task Planner Agent - Generate migration plans from analysis outputs")
console = Console()


@app.command()
def init(
    job: str = typer.Option(..., "--job", "-j", help="Job ID"),
    task: str = typer.Option(..., "--task", "-t", help="Task ID"),
):
    """Initialize planner workspace for a task."""
    try:
        config = Config()

        # Create task directory
        task_dir = config.planner_root / job / "tasks" / task
        task_dir.mkdir(parents=True, exist_ok=True)

        console.print(Panel.fit(
            f"[green]✓[/green] Initialized planner workspace\n\n"
            f"[cyan]Job ID:[/cyan] {job}\n"
            f"[cyan]Task ID:[/cyan] {task}\n"
            f"[cyan]Path:[/cyan] {task_dir}",
            title="[bold]INIT Mode[/bold]",
            border_style="green",
        ))

    except Exception as e:
        console.print(f"[red]✗[/red] INIT failed: {e}", style="bold red")
        raise typer.Exit(code=1)


@app.command()
def plan(
    job: str = typer.Option(..., "--job", "-j", help="Job ID"),
    task: str = typer.Option(..., "--task", "-t", help="Task ID"),
    feature: str = typer.Option(..., "--feature", "-f", help="Feature route (e.g., /shopify/stores)"),
    analysis_job: Optional[str] = typer.Option(None, "--analysis-job", help="Analysis job ID (defaults to job)"),
    no_markdown: bool = typer.Option(False, "--no-markdown", help="Skip markdown generation"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
):
    """Generate migration plan from analysis outputs."""
    try:
        config = Config()
        generator = PlanGenerator(config)
        writer = OutputWriter(config)

        if verbose:
            console.print(f"[cyan]Loading analysis inputs...[/cyan]")

        # Generate plan
        analysis_job_id = analysis_job or job
        plan = generator.generate(job, task, feature, analysis_job_id)

        if verbose:
            console.print(f"[cyan]Generated plan with {len(plan.steps)} steps[/cyan]")

        # Write plan.json
        json_path = writer.write_plan_json(plan, job, task)

        # Write plan.md
        md_path = None
        if not no_markdown:
            md_path = writer.write_plan_markdown(plan, job, task)

        # Display summary
        table = Table(title="Plan Summary", show_header=True, header_style="bold magenta")
        table.add_column("Property", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("Job ID", job)
        table.add_row("Task ID", task)
        table.add_row("Feature", plan.feature.name)
        table.add_row("Route", plan.feature.route)
        table.add_row("Complexity", plan.feature.complexity.upper())
        table.add_row("Steps", str(len(plan.steps)))
        table.add_row("Estimated Effort", plan.feature.estimatedEffort)

        console.print(table)

        console.print(f"\n[green]✓[/green] Generated plan:")
        console.print(f"  [cyan]JSON:[/cyan] {json_path}")
        if md_path:
            console.print(f"  [cyan]Markdown:[/cyan] {md_path}")

    except Exception as e:
        console.print(f"[red]✗[/red] PLAN generation failed: {e}", style="bold red")
        if verbose:
            import traceback
            console.print(traceback.format_exc())
        raise typer.Exit(code=1)


@app.command()
def qa(
    job: str = typer.Option(..., "--job", "-j", help="Job ID"),
    task: str = typer.Option(..., "--task", "-t", help="Task ID"),
    strict: bool = typer.Option(False, "--strict", help="Fail on warnings"),
):
    """Validate plan.json against schema and business rules."""
    try:
        config = Config()
        validator = QAValidator(config)
        writer = OutputWriter(config)

        console.print(f"[cyan]Validating plan for {job}/{task}...[/cyan]")

        # Run validation
        is_valid, report = validator.validate_plan(job, task)

        # Write QA report
        report_path = writer.write_qa_report(report, job, task)

        # Display results
        table = Table(title="QA Validation Results", show_header=True, header_style="bold magenta")
        table.add_column("Check", style="cyan")
        table.add_column("Status", style="white")
        table.add_column("Message", style="white")

        for validation in report["validations"]:
            status_color = "green" if validation["status"] == "PASS" else "yellow" if validation["status"] == "WARN" else "red"
            table.add_row(
                validation["check"],
                f"[{status_color}]{validation['status']}[/{status_color}]",
                validation["message"]
            )

        console.print(table)

        # Summary
        summary = report["summary"]
        console.print(f"\n[bold]Summary:[/bold]")
        console.print(f"  Total Checks: {summary['total_checks']}")
        console.print(f"  [green]Passed:[/green] {summary['passed']}")
        console.print(f"  [red]Failed:[/red] {summary['failed']}")
        console.print(f"  [yellow]Warnings:[/yellow] {summary['warnings']}")

        console.print(f"\n[cyan]QA Report:[/cyan] {report_path}")

        # Exit status
        status = report["status"]
        if status == "PASS":
            console.print(f"\n[green bold]✓ QA PASS[/green bold]")
        elif status == "PASS_WITH_WARNINGS":
            console.print(f"\n[yellow bold]⚠ QA PASS WITH WARNINGS[/yellow bold]")
            if strict:
                raise typer.Exit(code=1)
        else:
            console.print(f"\n[red bold]✗ QA FAIL[/red bold]")
            raise typer.Exit(code=1)

    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[red]✗[/red] QA validation failed: {e}", style="bold red")
        raise typer.Exit(code=1)


@app.command()
def list(
    job: str = typer.Option(..., "--job", "-j", help="Analysis job ID"),
    analysis_task: Optional[str] = typer.Option(None, "--task", "-t", help="Analysis task ID (optional)"),
):
    """List discovered features/modules from analysis outputs."""
    try:
        config = Config()
        reader = InputReader(config)

        # Load inventory and refs
        inventory = reader.read_inventory(job)

        console.print(f"[cyan]Loading analysis outputs for job: {job}...[/cyan]\n")

        # Extract features from inventory
        features = {}

        # Scan inventory files for features
        if inventory.get("files"):
            for file_entry in inventory["files"]:
                file_path = file_entry.get("path", "")
                file_type = file_entry.get("type", "unknown")

                # Extract feature from path (e.g., /shopify/stores -> shopify/stores)
                path_parts = [p for p in file_path.split("/") if p and p not in ["index.php", "api", "core"]]
                if len(path_parts) >= 2:
                    feature_key = "/".join(path_parts[:2])

                    if feature_key not in features:
                        features[feature_key] = {"files": [], "backend": 0, "frontend": 0}

                    features[feature_key]["files"].append(file_path)

                    if file_type in ["php", "controller", "model"]:
                        features[feature_key]["backend"] += 1
                    elif file_type in ["vue", "js", "component"]:
                        features[feature_key]["frontend"] += 1

        # If task specified, also load refs for that task
        if analysis_task:
            try:
                refs = reader.read_refs(job, analysis_task)
                if refs.get("feature"):
                    feature_route = refs["feature"].get("route", "")
                    if feature_route and feature_route not in features:
                        features[feature_route] = {
                            "files": refs.get("relevantFiles", []),
                            "backend": len([f for f in refs.get("controllers", [])]) + len([f for f in refs.get("models", [])]),
                            "frontend": len([f for f in refs.get("vueComponents", [])])
                        }
            except:
                pass  # Task refs not found, continue

        # Display features table
        if not features:
            console.print("[yellow]No features found in analysis outputs[/yellow]")
            return

        table = Table(title="Discovered Features", show_header=True, header_style="bold magenta")
        table.add_column("Feature", style="cyan")
        table.add_column("Files", style="white", justify="right")
        table.add_column("Backend", style="green", justify="right")
        table.add_column("Frontend", style="blue", justify="right")

        for feature_key in sorted(features.keys()):
            feat_data = features[feature_key]
            table.add_row(
                feature_key,
                str(len(feat_data["files"])),
                str(feat_data["backend"]),
                str(feat_data["frontend"])
            )

        console.print(table)
        console.print(f"\n[cyan]Total features:[/cyan] {len(features)}")

    except Exception as e:
        console.print(f"[red]✗[/red] List failed: {e}", style="bold red")
        import traceback
        console.print(traceback.format_exc())
        raise typer.Exit(code=1)


@app.command()
def show(
    job: str = typer.Option(..., "--job", "-j", help="Analysis job ID"),
    task: str = typer.Option(..., "--task", "-t", help="Analysis task ID"),
    feature: Optional[str] = typer.Option(None, "--feature", "-f", help="Feature route (e.g., /shopify/stores)"),
):
    """Show a single feature summary from analysis outputs."""
    try:
        config = Config()
        reader = InputReader(config)

        # Load analysis inputs
        inventory = reader.read_inventory(job)
        hints = reader.read_hints(job, task)
        refs = reader.read_refs(job, task)

        # Determine feature route
        feature_route = feature or refs.get("feature", {}).get("route", "")
        if not feature_route:
            console.print("[red]Feature route not specified and not found in refs[/red]")
            raise typer.Exit(code=1)

        console.print(f"[cyan]Feature Summary: {feature_route}[/cyan]\n")

        # Count inputs touched
        inventory_files = []
        if inventory.get("files"):
            for file_entry in inventory["files"]:
                if feature_route.strip("/") in file_entry.get("path", ""):
                    inventory_files.append(file_entry.get("path"))

        hints_count = len(hints.get("recommendations", []))
        refs_controllers = refs.get("controllers", [])
        refs_models = refs.get("models", [])
        refs_vue = refs.get("vueComponents", [])

        # Display summary
        console.print(Panel.fit(
            f"[cyan]Feature:[/cyan] {refs.get('feature', {}).get('name', feature_route)}\n"
            f"[cyan]Route:[/cyan] {feature_route}\n"
            f"[cyan]Complexity:[/cyan] {refs.get('feature', {}).get('complexity', 'unknown').upper()}\n"
            f"[cyan]Description:[/cyan] {refs.get('feature', {}).get('description', 'N/A')}",
            title=f"[bold]Feature: {feature_route}[/bold]",
            border_style="cyan",
        ))

        # Inputs summary table
        table = Table(title="Analysis Inputs", show_header=True, header_style="bold magenta")
        table.add_column("Source", style="cyan")
        table.add_column("Count", style="green", justify="right")

        table.add_row("Inventory Files", str(len(inventory_files)))
        table.add_row("Mapping Hints", str(hints_count))
        table.add_row("Controllers", str(len(refs_controllers)))
        table.add_row("Models", str(len(refs_models)))
        table.add_row("Vue Components", str(len(refs_vue)))

        console.print(table)

        # Potential targets
        console.print("\n[bold]Potential Targets:[/bold]")
        if refs_controllers:
            console.print("[cyan]Controllers:[/cyan]")
            for ctrl in refs_controllers[:3]:
                console.print(f"  • {ctrl}")
            if len(refs_controllers) > 3:
                console.print(f"  ... and {len(refs_controllers) - 3} more")

        if refs_models:
            console.print("[cyan]Models:[/cyan]")
            for model in refs_models[:3]:
                console.print(f"  • {model}")
            if len(refs_models) > 3:
                console.print(f"  ... and {len(refs_models) - 3} more")

        if refs_vue:
            console.print("[cyan]Vue Components:[/cyan]")
            for vue in refs_vue[:3]:
                console.print(f"  • {vue}")
            if len(refs_vue) > 3:
                console.print(f"  ... and {len(refs_vue) - 3} more")

        # Legacy → New mappings
        if hints.get("recommendations"):
            console.print("\n[bold]Legacy → New Mappings:[/bold]")
            for rec in hints["recommendations"][:5]:
                if rec.get("type") == "model_creation":
                    console.print(f"  • Legacy data → [green]Model: {rec.get('modelName')}[/green]")
                elif rec.get("type") == "api_migration":
                    console.print(f"  • {rec.get('description', 'API')} → [green]Laravel endpoint[/green]")
                elif rec.get("type") == "vue_component":
                    console.print(f"  • Legacy UI → [green]Vue: {rec.get('suggestedComponent')}[/green]")
            if len(hints["recommendations"]) > 5:
                console.print(f"  ... and {len(hints['recommendations']) - 5} more mappings")

        # Example paths
        if inventory_files:
            console.print("\n[bold]Example Legacy Paths:[/bold]")
            for path in inventory_files[:5]:
                console.print(f"  • {path}")
            if len(inventory_files) > 5:
                console.print(f"  ... and {len(inventory_files) - 5} more")

    except Exception as e:
        console.print(f"[red]✗[/red] Show failed: {e}", style="bold red")
        import traceback
        console.print(traceback.format_exc())
        raise typer.Exit(code=1)


def main():
    """Main entry point."""
    app()


if __name__ == "__main__":
    main()
