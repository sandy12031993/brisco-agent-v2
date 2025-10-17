# Task Planner Agent Runbook

## Overview

The Task Planner Agent generates migration plans from Analysis Agent outputs. It operates in three modes: INIT, PLAN, and QA.

## Modes

### INIT Mode
Initialize workspace for a new planning task.

**Usage**:
```bash
python3 /agent/planner/src/main.py init --job <jobId> --task <taskId>
```

**What it does**:
- Creates `/agent/planner/runs/<jobId>/tasks/<taskId>/` directory structure
- Initializes log files
- Returns success message with paths

### PLAN Mode
Generate migration plan from analysis outputs.

**Usage**:
```bash
python3 /agent/planner/src/main.py plan --job <jobId> --task <taskId> --feature <route>
```

**Inputs** (from Analysis Agent):
- `/agent/analysis/runs/<jobId>/inventory.json`
- `/agent/analysis/runs/<jobId>/tasks/<taskId>/mapping.hints.json`
- `/agent/analysis/runs/<jobId>/tasks/<taskId>/planner.refs.json`

**Outputs**:
- `/agent/planner/runs/<jobId>/tasks/<taskId>/plan.json`
- `/agent/planner/runs/<jobId>/tasks/<taskId>/plan.md`

**What it does**:
- Loads analysis inputs
- Generates implementation steps based on hints and refs
- Prioritizes tasks
- Identifies dependencies
- Generates JSON plan + Markdown documentation

### QA Mode
Validate generated plan against schema and business rules.

**Usage**:
```bash
python3 /agent/planner/src/main.py qa --job <jobId> --task <taskId>
```

**What it does**:
- Validates plan.json against plan.schema.json
- Checks for circular dependencies
- Verifies required fields
- Generates QA report

## Workflow Example

```bash
# 1. Initialize workspace
python3 /agent/planner/src/main.py init --job 300 --task shopify-stores

# 2. Generate plan (requires prior Analysis Agent run)
python3 /agent/planner/src/main.py plan --job 300 --task shopify-stores --feature "/shopify/stores"

# 3. Validate plan
python3 /agent/planner/src/main.py qa --job 300 --task shopify-stores
```

## Configuration

Edit `/agent/planner/agent.config.json` to customize:
- Input/output paths
- Plan generation parameters
- QA validation rules
- Logging settings

## Troubleshooting

**Error: Analysis inputs not found**
- Ensure Analysis Agent has completed for the specified jobId
- Check that inventory.json, mapping.hints.json, planner.refs.json exist

**Error: Schema validation failed**
- Review QA report for specific validation errors
- Check plan.json structure matches plan.schema.json

**Error: Circular dependency detected**
- Review step dependencies in plan.json
- Reorganize step sequence to resolve cycles

## Integration with Orchestrator

The Orchestrator can invoke Task Planner using command templates from `commands.yaml`:

```yaml
# Example orchestrator call
docker exec agent-container python3 /agent/planner/src/main.py plan \
  --job 300 \
  --task shopify-stores \
  --feature "/shopify/stores"
```

## File Structure

```
/agent/planner/
├── agent.config.json       # Configuration
├── commands.yaml           # CLI templates for orchestrator
├── schemas/
│   └── plan.schema.json    # Plan validation schema
├── templates/
│   └── plan.md.j2          # Markdown template
├── runners/
│   └── RUNBOOK.md          # This file
├── src/
│   ├── main.py             # CLI entry point
│   └── planner/            # Core logic modules
└── runs/                   # Output directory
    └── <jobId>/
        └── tasks/
            └── <taskId>/
                ├── plan.json
                ├── plan.md
                └── qa.report.json
```

## How to run (Docker, venv already present)

**INIT**:
```bash
docker compose -f C:\MAMP\htdocs\br\.agent\agent-docker\docker-compose.yml exec agent bash -lc \
  ". /agent/planner/.venv/bin/activate && python /agent/planner/src/main.py init --job dev --task plan-001"
```

**PLAN**:
```bash
docker compose -f C:\MAMP\htdocs\br\.agent\agent-docker\docker-compose.yml exec agent bash -lc \
  ". /agent/planner/.venv/bin/activate && python /agent/planner/src/main.py plan --job dev --task plan-001 --feature /shopify/stores"
```

**QA**:
```bash
docker compose -f C:\MAMP\htdocs\br\.agent\agent-docker\docker-compose.yml exec agent bash -lc \
  ". /agent/planner/.venv/bin/activate && python /agent/planner/src/main.py qa --job dev --task plan-001"
```

## Development

### Setup Virtual Environment

Create and activate a virtual environment (assumes you're in the container):
```bash
cd /agent/planner
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### Minimal Usage

Assumes the virtual environment already exists and is activated.

**Initialize workspace**:
```bash
python src/main.py init --job dev --task plan-001
```

**Generate plan**:
```bash
python src/main.py plan --job dev --task plan-001 --feature "/shopify/stores"
```

**Validate plan**:
```bash
python src/main.py qa --job dev --task plan-001
```

### Using Make Targets

```bash
# Create venv
make venv

# Install dependencies (assumes venv active)
make install

# Run modes (examples)
make init
make plan
make qa

# Other commands
make test
make format
make lint
make clean
```

### If venv is missing in the image

Create it manually:
```bash
docker compose -f C:\MAMP\htdocs\br\.agent\agent-docker\docker-compose.yml exec agent bash -lc \
  "cd /agent/planner && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt"
```

## QA Criteria

The QA validator performs the following checks on `plan.json`:

### 1. Schema Validation (FATAL)
- Validates plan.json against `schemas/plan.schema.json`
- Ensures structural correctness of JSON document

### 2. Required Meta Fields (FATAL)
- Verifies presence of: `jobId`, `taskId`, `generatedAt` in `meta`
- Verifies `feature` object exists with `name` and `route` fields
- Validates input tracking data is present

### 3. Step Count Bounds (FATAL)
- Checks step count is within configurable bounds
- Defaults: `min_steps: 1`, `max_steps: 100`
- Configurable via `agent.config.json` → `qa.min_steps` / `qa.max_steps`

### 4. Circular Dependency Detection (FATAL)
- Uses DFS algorithm on dependency graph
- Reports any cycles found: `step-A → step-B → step-C → step-A`
- Checks both `dependencies` and `depends_on` fields

### 5. Dependency References Exist (FATAL)
- Verifies every `depends_on` reference points to an existing step ID
- Reports invalid references: `step-X → nonexistent-step`

### 6. Coverage Sanity (WARNING)
- Validates: `0 ≤ mapped ≤ total`
- Checks formula: `percent = round(mapped / max(1, total) * 100)`
- Optional field, skipped if not present

### 7. File Existence Hints (NOTE)
- Non-fatal check for file paths in `/core`, `/laravel`, `/vue`
- Marks files as `exists=true/false` using `os.path.exists()`
- Reports up to 5 missing files as warnings
- Container must have proper mounts for accurate results

### Status Codes
- **PASS**: All checks passed
- **PASS_WITH_WARNINGS**: Non-fatal issues found (coverage, file hints)
- **FAIL**: Fatal errors detected (schema, dependencies, bounds)

### Exit Codes
- `0` - PASS or PASS_WITH_WARNINGS
- `1` - FAIL or validation error

### Report Output
QA validation writes: `/agent/planner/runs/<jobId>/tasks/<taskId>/qa.report.json`

Report structure:
```json
{
  "jobId": "...",
  "taskId": "...",
  "status": "PASS|PASS_WITH_WARNINGS|FAIL",
  "validations": [
    {"check": "...", "status": "PASS|WARN|FAIL", "message": "..."}
  ],
  "errors": ["..."],
  "warnings": ["..."],
  "notes": ["..."],
  "summary": {
    "total_checks": 7,
    "passed": 6,
    "failed": 0,
    "warnings": 1
  }
}
```

## Version

Task Planner Agent v1.0.0
