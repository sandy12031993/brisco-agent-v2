# Task Planner Agent

Generates migration plans from Analysis Agent outputs for legacy-to-modern code migration.

## Overview

The Task Planner Agent is a Python-based CLI tool that reads analysis outputs (`inventory.json`, `mapping.hints.json`, `planner.refs.json`) and generates structured migration plans with implementation steps, dependencies, and testing strategies.

## Features

- **INIT Mode**: Initialize workspace for planning tasks
- **PLAN Mode**: Generate JSON + Markdown migration plans from analysis
- **QA Mode**: Validate plans against schema and business rules
- Minimal working logic with path-based heuristics for sparse inputs
- Jinja2 template rendering for human-readable documentation
- Schema validation with circular dependency detection

## Installation

### Inside Agent Container

```bash
cd /agent/planner
pip install -r requirements.txt
```

### On Host (for development)

```bash
cd .agent/planner
python3 -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

## Usage

### INIT - Initialize Workspace

```bash
python3 /agent/planner/src/main.py init --job dev --task plan-001
```

Creates directory structure:
```
/agent/planner/runs/dev/tasks/plan-001/
```

### PLAN - Generate Migration Plan

```bash
python3 /agent/planner/src/main.py plan \
  --job dev \
  --task plan-001 \
  --feature "/shopify/stores"
```

**Inputs** (from Analysis Agent):
- `/agent/analysis/runs/dev/inventory.json`
- `/agent/analysis/runs/dev/tasks/plan-001/mapping.hints.json`
- `/agent/analysis/runs/dev/tasks/plan-001/planner.refs.json`

**Outputs**:
- `/agent/planner/runs/dev/tasks/plan-001/plan.json`
- `/agent/planner/runs/dev/tasks/plan-001/plan.md`

### QA - Validate Plan

```bash
python3 /agent/planner/src/main.py qa --job dev --task plan-001
```

**Checks**:
- JSON schema validation
- Required fields verification
- Steps validation (min/max counts)
- Circular dependency detection
- Dependency reference validation

**Output**:
- `/agent/planner/runs/dev/tasks/plan-001/qa.report.json`

### List Plans

```bash
python3 /agent/planner/src/main.py list --job dev
```

### Show Plan Details

```bash
python3 /agent/planner/src/main.py show --job dev --task plan-001
```

## Directory Structure

```
.agent/planner/
├── agent.config.json          # Configuration paths & defaults
├── commands.yaml              # CLI templates for Orchestrator
├── schemas/
│   └── plan.schema.json       # JSON Schema for plan validation
├── templates/
│   └── plan.md.j2             # Jinja2 template for Markdown output
├── runners/
│   └── RUNBOOK.md             # Operational documentation
├── src/
│   ├── __init__.py
│   ├── main.py                # CLI entry point (Typer)
│   └── planner/
│       ├── __init__.py
│       ├── config.py          # Configuration management
│       ├── io.py              # Input/Output operations
│       ├── models.py          # Pydantic data models
│       ├── plan_generator.py  # Core plan generation logic
│       └── qa.py              # Quality assurance validation
├── runs/                      # Output directory
│   └── .gitkeep
├── requirements.txt           # Python dependencies
├── Makefile                   # Build and test commands
├── .gitignore                 # Git ignore patterns
└── README.md                  # This file
```

## Dependencies

- **typer** >= 0.9.0 - CLI framework
- **rich** >= 13.7.0 - Terminal formatting
- **pydantic** >= 2.5.0 - Data validation
- **jsonschema** >= 4.20.0 - JSON Schema validation
- **jinja2** >= 3.1.2 - Template rendering
- **python-dateutil** >= 2.8.2 - Date/time utilities
- **pathspec** >= 0.11.2 - File pattern matching

## Example Workflow

```bash
# 1. Initialize workspace
python3 /agent/planner/src/main.py init --job 300 --task shopify-stores

# 2. Generate plan (requires Analysis Agent outputs)
python3 /agent/planner/src/main.py plan \
  --job 300 \
  --task shopify-stores \
  --feature "/shopify/stores"

# 3. Validate plan
python3 /agent/planner/src/main.py qa --job 300 --task shopify-stores

# 4. Review markdown documentation
cat /agent/planner/runs/300/tasks/shopify-stores/plan.md
```

## Plan Generation Logic

The planner uses path-based heuristics to generate implementation steps:

1. **Load Analysis Inputs**: Read inventory, hints, and refs from Analysis Agent
2. **Extract Feature**: Determine feature name, complexity, and effort
3. **Generate Steps**: Convert recommendations to implementation steps
   - Model creation → Laravel Model file
   - API migration → Controller + Route updates
   - Validation → FormRequest classes
   - Vue component → Component file creation
4. **Identify Dependencies**: Extract Composer/NPM packages
5. **Detect Risks**: Analyze security concerns and validation gaps
6. **Generate Testing**: Create test strategy based on step types

### Minimal Fallback

If analysis inputs are sparse, the planner generates minimal steps:
1. Review analysis outputs
2. Implement core functionality
3. Write and run tests

This ensures plans are always generated with actionable steps.

## Configuration

Edit `/agent/planner/agent.config.json` to customize:

```json
{
  "paths": {
    "analysis_root": "/agent/analysis/runs",
    "planner_root": "/agent/planner/runs"
  },
  "plan_generation": {
    "max_steps": 50,
    "complexity_threshold": 0.7
  },
  "qa_validation": {
    "min_steps": 1,
    "max_steps": 100,
    "check_circular_deps": true
  }
}
```

## Integration with Analysis Agent

The Task Planner consumes outputs from the Analysis Agent:

**Analysis Agent** (analyzes legacy code):
```
runs/<jobId>/
  ├── inventory.json           → Complete codebase inventory
  └── tasks/<taskId>/
      ├── mapping.hints.json   → Migration recommendations
      └── planner.refs.json    → Task dependencies and sequencing
```

**Task Planner** (generates migration plan):
```
runs/<jobId>/
  └── tasks/<taskId>/
      ├── plan.json            → Structured implementation plan
      ├── plan.md              → Human-readable documentation
      └── qa.report.json       → Validation results
```

## Orchestrator Integration

The Orchestrator can invoke Task Planner using command templates from `commands.yaml`:

```yaml
plan:
  command: 'python3 /agent/planner/src/main.py plan --job "{job}" --task "{task}" --feature "{feature}"'
  timeout: 60
  output_format: "json"
```

## Development

### Run Tests
```bash
make test
```

### Format Code
```bash
pip install black
make format
```

### Lint Code
```bash
pip install pylint
make lint
```

### Clean Cache
```bash
make clean
```

## Troubleshooting

**Error: Analysis inputs not found**
- Ensure Analysis Agent has run for the specified jobId
- Verify inventory.json exists in `/agent/analysis/runs/<jobId>/`

**Error: Schema validation failed**
- Review QA report for specific validation errors
- Check plan.json structure matches plan.schema.json

**Error: Circular dependency detected**
- Review step dependencies in plan.json
- Use QA mode to identify circular references
- Reorganize step sequence to resolve cycles

## Version

Task Planner Agent v1.0.0

## License

Internal tool for Brisco legacy migration project.
