# Analysis Agent

## Overview
The Analysis Agent is a **reusable, local, read-only code analysis system** for the Brisco multi-stack project. It extracts facts from legacy PHP, Laravel, and Vue codebases, normalizes them into canonical JSON schemas, and generates migration hints for the Task Planner.

### Key Characteristics
- **Read-Only**: Never modifies application code outside `.agent/analysis/`
- **Deterministic**: Uses CLI tools over freeform reasoning for consistent results
- **Idempotent**: Re-running produces consistent outputs
- **Platform-Aware**: Works on Windows 11, PowerShell, WSL2
- **Schema-Driven**: All outputs conform to JSON schemas for downstream consumption

---

## Quick Start

### Prerequisites
- PHP 8.0+ (for legacy analysis)
- Node.js 18+ (for Vue analysis)
- Recommended: PHPStan, Psalm, ripgrep, TypeScript

### Basic Usage

#### With Claude Code or Cursor

**1. Point the agent at a seed file and specify a job ID:**
```
Analyze core/ManageFields/index.php with jobId "field-mgmt-001"
```

**2. The agent will:**
- Initialize job folder: `.agent/analysis/runs/field-mgmt-001/`
- Build dependency slice from seed file
- Extract functions, classes, queries, sessions, security issues
- Normalize into canonical JSONs
- Generate mapping hints for Laravel/Vue migration
- Validate outputs against schemas

**3. Find outputs in:**
```
.agent/analysis/runs/field-mgmt-001/output/
  scope.json              # Dependency boundaries
  page.dossier.json       # Complete feature dossier
  endpoints.json          # API endpoints
  db.json                 # Database operations
  auth.json               # Authentication/session
  mapping.hints.json      # Legacy → target mappings
  planner.refs.json       # Task Planner references
```

---

## Directory Structure

```
.agent/analysis/
  README.md                     # This file
  agent.config.json             # User-editable configuration
  commands.yaml                 # Declarative tool commands

  schemas/                      # JSON schemas for outputs
    inventory.schema.json       # Stack-wide inventory format
    slice.schema.json           # Per-task slice format
    mapping.hints.schema.json   # Legacy → target mappings
    planner.refs.schema.json    # Planner-specific references

  runners/
    RUNBOOK.md                  # Execution protocol and phases

  adapters/
    tool_readme.md              # Adapter development guide
    (custom adapters go here)

  runs/                         # Job outputs organized by jobId
    <jobId>/
      init.log
      slice.log
      merge.log
      hints.log
      qa.log
      tools.json                # Detected tool versions
      scratch/                  # Raw tool outputs
        dependencies.txt
        functions.json
        classes.json
        includes.json
        queries.json
        sessions.json
        security.json
      output/                   # Canonical normalized outputs
        scope.json
        page.dossier.json
        endpoints.json
        db.json
        auth.json
        mapping.hints.json
        planner.refs.json
      qa.report.json            # Validation results
```

---

## Configuration

### Editing `agent.config.json`

Before first run, update paths for your environment:

```json
{
  "paths": {
    "legacy_root": "C:\\MAMP\\htdocs\\br\\core",
    "laravel_root": "C:\\MAMP\\htdocs\\br\\laravel",
    "vue_root": "C:\\MAMP\\htdocs\\br\\vue"
  },

  "hosts": {
    "core": "http://core.brisco.test",
    "laravel": "http://new.brisco.test"
  },

  "execution": {
    "use_wsl": false,        # Set true to run tools via WSL2
    "shell": "powershell"    # or "cmd", "bash"
  },

  "tools": {
    "php": { "path": "auto" },           # auto-detect or explicit path
    "phpstan": { "path": "auto" },
    "psalm": { "path": "auto" },
    "ripgrep": { "path": "auto" }
    // ... see full config for all tools
  }
}
```

**Tool Detection**:
- `"path": "auto"` → Agent detects from system PATH
- `"path": "C:\\path\\to\\tool.exe"` → Explicit path
- Tools are detected during INIT mode and cached in `runs/<jobId>/tools.json`

---

## Execution Modes

The agent operates in 5 distinct modes (see [runners/RUNBOOK.md](runners/RUNBOOK.md) for details):

### 1. INIT - Initialize Job
**Purpose**: Validate config, detect tools, create job folder

**Prompt Example**:
```
Initialize a new analysis job with ID "auth-migration"
```

**Outputs**:
- `runs/auth-migration/init.log`
- `runs/auth-migration/tools.json`

---

### 2. SLICE - Extract Dependency Slice
**Purpose**: Build dependency graph from seed file, extract all facts

**Prompt Example**:
```
Analyze core/login/index.php with jobId "auth-migration", max depth 5
```

**What It Does**:
- Traces includes/requires recursively
- Extracts functions, classes, SQL queries, session variables
- Runs security pattern detection
- Runs static analysis (PHPStan/Psalm if available)

**Outputs**:
- `scratch/dependencies.txt` - Dependency tree
- `scratch/functions.json` - All functions with signatures
- `scratch/classes.json` - All classes with methods
- `scratch/includes.json` - Include graph
- `scratch/queries.json` - Database queries
- `scratch/sessions.json` - Session variable usage
- `scratch/security.json` - Security findings

---

### 3. MERGE - Normalize to Schemas
**Purpose**: Transform raw outputs into canonical JSON formats

**Prompt Example**:
```
Merge analysis outputs for job "auth-migration"
```

**What It Does**:
- Loads all `scratch/*.json` files
- Normalizes into schema-compliant formats
- Builds cross-references (call graphs, data flows)
- Validates against JSON schemas

**Outputs**:
- `output/scope.json` - Analysis boundaries
- `output/page.dossier.json` - Complete feature dossier
- `output/endpoints.json` - API endpoints
- `output/db.json` - Database operations
- `output/auth.json` - Authentication/session

---

### 4. HINTS - Generate Migration Hints
**Purpose**: Suggest legacy → target mappings, create planner references

**Prompt Example**:
```
Generate migration hints for job "auth-migration"
```

**What It Does**:
- Maps functions → Laravel controllers/services
- Maps classes → Laravel models/services
- Maps queries → Eloquent patterns
- Maps session vars → auth()->user() / session()
- Identifies critical functions requiring review
- Suggests migration order based on dependencies

**Outputs**:
- `output/mapping.hints.json` - Migration suggestions with confidence scores
- `output/planner.refs.json` - Essential references for Task Planner

---

### 5. QA - Validate Everything
**Purpose**: Schema validation, coverage analysis, quality checks

**Prompt Example**:
```
Run QA validation for job "auth-migration"
```

**What It Does**:
- Validates all JSONs against schemas
- Calculates coverage metrics
- Checks for orphaned references
- Flags high-severity security issues

**Outputs**:
- `qa.report.json` - Pass/fail status with metrics
- Exit code 0 (success) or 1 (validation failures)

---

## Typical Workflows

### Full Analysis (All Modes)
```
1. Initialize: "Initialize job 'feature-X'"
2. Slice: "Analyze core/path/to/page.php for job 'feature-X'"
3. Merge: "Merge outputs for job 'feature-X'"
4. Hints: "Generate hints for job 'feature-X'"
5. QA: "Validate job 'feature-X'"
```

### Quick Analysis (Skip INIT)
```
"Analyze core/path/to/page.php with jobId 'quick-test' and run full pipeline"
```
Agent will: INIT → SLICE → MERGE → HINTS → QA automatically.

### Re-Analysis (Same seed, different depth)
```
"Re-analyze core/path/to/page.php for job 'feature-X' with depth 10"
```
Agent will: SLICE (new depth) → MERGE → HINTS → QA, reusing existing job folder.

---

## Working with Outputs

### Consuming Outputs

**Planner Reads**:
- `planner.refs.json` - Critical functions, business logic, migration order
- `mapping.hints.json` - Suggested target structure

**Implementation Reads**:
- `page.dossier.json` - Complete feature understanding
- `endpoints.json` - API contracts to preserve
- `db.json` - Database schema requirements
- `auth.json` - Authentication requirements

**Human Review**:
All outputs are human-readable JSON with descriptive field names.

### Output Schemas

All outputs conform to schemas in [schemas/](schemas/):
- `scope.json` → `slice.schema.json`
- `page.dossier.json` → `slice.schema.json`
- `endpoints.json` → `slice.schema.json` (subset)
- `db.json` → `slice.schema.json` (subset)
- `auth.json` → `slice.schema.json` (subset)
- `mapping.hints.json` → `mapping.hints.schema.json`
- `planner.refs.json` → `planner.refs.schema.json`

**Do not edit schemas lightly** - downstream agents depend on them.

---

## Tool Requirements

### Required Tools
- **PHP 8.0+**: For legacy code analysis
- **Ripgrep**: Fast pattern searching (install: https://github.com/BurntSushi/ripgrep/releases)

### Recommended Tools
- **PHPStan**: Static analysis for PHP (install: `composer require --dev phpstan/phpstan`)
- **Psalm**: Additional PHP static analysis (install: `composer require --dev vimeo/psalm`)
- **TypeScript**: For Vue analysis (install: `npm install -g typescript`)

### Optional Tools
- **Rector**: Refactoring suggestions (install: `composer require --dev rector/rector`)
- **CLOC**: Line counting (install: https://github.com/AlDanial/cloc)

### Tool Detection
On first run (INIT mode), the agent will:
1. Detect available tools from PATH
2. Log warnings for missing tools
3. Cache detected paths in `runs/<jobId>/tools.json`
4. Continue with available tools (graceful degradation)

Install missing tools as needed:
```bash
# PHPStan
composer require --dev phpstan/phpstan

# Ripgrep (Windows)
choco install ripgrep
# or download from: https://github.com/BurntSushi/ripgrep/releases

# Psalm
composer require --dev vimeo/psalm
```

---

## Platform Support

### Windows 11 (Native)
- Default shell: PowerShell
- Paths: Windows format (`C:\path\to\file`)
- Tools: Windows binaries

### Windows 11 (WSL2)
- Set `execution.use_wsl = true` in config
- Paths: Converted to WSL format (`/mnt/c/path/to/file`)
- Tools: Linux binaries in WSL

**Path Conversion**:
Agent automatically converts paths when `use_wsl = true`:
- `C:\MAMP\htdocs\br\core` → `/mnt/c/MAMP/htdocs/br/core`

---

## Troubleshooting

### Agent Can't Find Tools
**Symptom**: `[WARN] tool: Not found`

**Solution**:
1. Install missing tool
2. Update `agent.config.json` with explicit path:
   ```json
   "phpstan": { "path": "C:\\path\\to\\phpstan.phar" }
   ```
3. Re-run INIT mode to re-detect

### Schema Validation Failures
**Symptom**: QA mode reports validation errors

**Solution**:
1. Check `qa.report.json` for specific errors
2. Review `output/*.json` for missing required fields
3. Re-run MERGE mode to regenerate outputs
4. Report schema issues if validation is incorrect

### Empty Outputs
**Symptom**: `scope.json` shows 0 files, 0 functions

**Solution**:
1. Check SLICE log for errors: `runs/<jobId>/slice.log`
2. Verify seed file path is correct
3. Check max depth isn't too restrictive
4. Verify tools ran successfully (check logs for tool errors)

### Permission Errors
**Symptom**: "Access denied" or "Cannot write to runs/"

**Solution**:
1. Check write permissions on `.agent/analysis/runs/`
2. Run editor/IDE as administrator (Windows)
3. Check file locks (close other processes accessing files)

---

## Best Practices

### Choosing Seed Files
✅ **Good Seeds**:
- Entry point pages (e.g., `core/products/index.php`)
- Feature controllers (e.g., `core/orders/create.php`)
- Self-contained modules

❌ **Bad Seeds**:
- Shared utility files (too many dependencies)
- Config files (no business logic)
- Vendor/library files (outside scope)

### Job ID Conventions
Use descriptive, kebab-case IDs:
- `feature-products-listing`
- `auth-login-flow`
- `orders-create-workflow`
- `reports-inventory-summary`

### Analysis Depth
- **Depth 3-5**: Most features (default 5)
- **Depth 1-2**: Quick exploration
- **Depth 7-10**: Complex, deeply nested features
- **Max depth warning**: If hit, consider increasing or breaking into smaller slices

### Iterative Analysis
1. Start with depth 3 for quick overview
2. Review outputs, identify gaps
3. Re-run with higher depth if needed
4. Compare `scope.json` to see what was added

---

## Integration with Other Agents

### Task Planner Agent
**Consumes**:
- `planner.refs.json` - Critical functions, migration order, business logic
- `mapping.hints.json` - Suggested implementation approach

**Produces**:
- Task breakdown with step-by-step implementation plan

### Implementation Agent
**Consumes**:
- `page.dossier.json` - Feature understanding
- `mapping.hints.json` - Code structure suggestions
- `endpoints.json` - API contracts to implement
- `db.json` - Database requirements

**Produces**:
- Laravel controllers, models, services
- Vue components, stores, composables

### Testing Agent
**Consumes**:
- `page.dossier.json` - Business logic to test
- `endpoints.json` - API endpoints to test
- `auth.json` - Authentication flows to test

**Produces**:
- PHPUnit tests
- Pest tests
- Vitest tests

---

## Advanced Usage

### Custom Adapters
Create custom adapters in `adapters/` for project-specific needs:
1. Copy skeleton from `adapters/tool_readme.md`
2. Implement extraction logic
3. Add to `commands.yaml`
4. Test with: `php adapters/my_adapter.php --input=file.php`

### Batch Analysis
Analyze multiple features in parallel:
```
Analyze these files with jobIds:
- core/products/index.php → "products-listing"
- core/orders/create.php → "orders-create"
- core/inventory/cycle.php → "inventory-cycle"
```

Agent will create separate job folders for each.

### Incremental Updates
Re-run analysis after code changes:
```
Re-analyze core/products/index.php for job "products-listing"
```
Agent will overwrite previous outputs, preserving job folder structure.

---

## Limitations

### Known Limitations
- **Dynamic Includes**: Cannot resolve includes with variable paths
- **Eval/Dynamic Code**: Cannot analyze `eval()` or dynamically generated code
- **External APIs**: Cannot introspect third-party APIs (logs usage only)
- **Runtime Behavior**: Static analysis only, no runtime profiling

### Scope Boundaries
- **Vendor Code**: Excluded by default (configure in `analysis.include_vendor`)
- **Node Modules**: Excluded by default
- **Binary Files**: Cannot analyze compiled code

### Performance Constraints
- Large files (>10K lines): May be slow, consider splitting
- Deep dependencies (>50 files): May hit timeout, adjust `analysis.timeout_seconds`
- Very deep nesting (>10 levels): Consider breaking into multiple slices

---

## FAQ

**Q: Do I need to install all tools?**
A: No, the agent works with whatever tools are available. More tools = richer analysis.

**Q: Can I edit the schemas?**
A: Only if you update all downstream consumers. Schemas are contracts.

**Q: What if my seed file has 100+ dependencies?**
A: Increase `analysis.max_depth` or break into smaller, focused slices.

**Q: Can I run this on Mac/Linux?**
A: Yes, adjust `execution.shell` to `bash` and tool paths as needed.

**Q: Where are logs stored?**
A: In `runs/<jobId>/*.log` - one log per mode.

**Q: Can I delete old job folders?**
A: Yes, job folders are independent. Delete as needed.

**Q: How do I handle circular dependencies?**
A: Agent detects and logs them, includes both files in slice.

**Q: What if validation fails?**
A: Check `qa.report.json`, fix issues, re-run MERGE → QA.

---

## Support & Feedback

For issues or questions:
1. Check logs in `runs/<jobId>/*.log`
2. Review `qa.report.json` for validation details
3. Consult [runners/RUNBOOK.md](runners/RUNBOOK.md) for detailed execution protocol
4. Check [adapters/tool_readme.md](adapters/tool_readme.md) for adapter development

---

## Version History

**v1.0.0** (2025-01-13)
- Initial release
- 5 execution modes (INIT, SLICE, MERGE, HINTS, QA)
- 4 canonical schemas
- Windows 11 + WSL2 support
- Tool auto-detection
- Security pattern detection
- Migration hint generation
