# Analysis Agent Execution Runbook

## Purpose
This runbook defines the **canonical execution protocol** for the Analysis Agent. It describes the operational modes, their inputs/outputs, expected logs, and failure behavior in a **task-agnostic** manner.

## Core Principles
- **Idempotent**: Re-running the same mode with the same inputs should produce consistent results
- **Deterministic**: Prefer tool outputs over freeform reasoning
- **Read-Only**: Never modify app source outside `.agent/analysis/`
- **Fail-Safe**: Log errors and continue when possible; exit cleanly on fatal errors
- **Schema-Driven**: All outputs must conform to JSON schemas for downstream reliability

---

## Canonical Execution Protocol

This protocol defines how **any request** will be executed, regardless of the specific task. The agent follows a strict 5-phase pipeline.

### Protocol Overview

```
┌─────────┐    ┌───────┐    ┌───────┐    ┌───────┐    ┌────┐
│  INIT   │───▶│ SLICE │───▶│ MERGE │───▶│ HINTS │───▶│ QA │
└─────────┘    └───────┘    └───────┘    └───────┘    └────┘
    │              │             │            │           │
    ▼              ▼             ▼            ▼           ▼
 Setup         Extract      Normalize    Generate    Validate
  Job           Facts         Schema      Mapping      Output
```

### Phase 1: INIT

**Purpose**: Initialize job environment and detect available tools

**Inputs** (REQUIRED):
- `jobId` (string, required) - Unique job identifier
- `agent.config.json` - Configuration file

**Inputs** (OPTIONAL):
- Path overrides (legacy_root, laravel_root, vue_root)
- Host overrides (core, laravel, vue)

**Actions**:
1. Validate `agent.config.json` exists and is valid JSON
2. Validate required paths exist and are accessible
3. Create job directory structure: `runs/<jobId>/{logs,scratch}/`
4. Detect tools using 3-tier resolution (explicit → PATH → WSL)
5. Test tool versions and record in `tools.resolved.json`
6. Write initialization log to `logs/analysis.log`

**Outputs**:
- `runs/<jobId>/logs/analysis.log` - Primary execution log
- `runs/<jobId>/logs/tools.resolved.json` - Resolved tool paths and versions

**Guardrails**:
- Never create job folder outside `.agent/analysis/runs/`
- If paths invalid, exit with fatal error (no fallback)
- Missing tools recorded as "missing" with install hint

---

### Phase 2: SLICE

**Purpose**: Build dependency graph and extract facts from seed file

**Inputs** (REQUIRED):
- `jobId` (string) - Existing job from INIT
- `seed_path` (string) - File or folder to analyze

**Inputs** (OPTIONAL):
- `taskId` (string, default: "main") - Sub-task identifier within job
- `max_depth` (integer, default: 5) - Dependency traversal depth
- `boundaries` (array) - Files/folders to exclude

**Actions**:
1. Validate seed path exists and is within configured roots
2. Build include/require dependency graph up to max_depth
3. Extract facts in parallel using `commands.yaml` adapters:
   - **UI Display**: HTML structure, forms, navigation elements
   - **Actions**: User interactions (form submits, AJAX calls, redirects)
   - **Endpoints**: HTTP entry points and parameters
   - **Database**: Queries, tables, CRUD operations
   - **Authentication**: Session vars, permission checks, auth patterns
4. Write raw facts to `scratch/<taskId>/` folder
5. Log one line per step: `[OK] step | [SKIP] step (install: <command>)`

**Outputs**:
- `runs/<jobId>/scratch/<taskId>/scope.json` - Dependency graph with files and edges
- `runs/<jobId>/scratch/<taskId>/page.dossier.json` - UI display and actions
- `runs/<jobId>/scratch/<taskId>/endpoints.json` - HTTP endpoints
- `runs/<jobId>/scratch/<taskId>/db.json` - Database operations by file
- `runs/<jobId>/scratch/<taskId>/auth.json` - Auth checks and patterns

**Logging Format**:
```
[RUN]  <tool_name>: <description>
[OK]   Found <count> <entities> | [SKIP] Tool missing (install: <command>)
```

**Guardrails**:
- If command fails, record "missing" and continue (downgrade coverage)
- Never modify files during extraction
- All outputs must be valid JSON (use `[]` for empty arrays)

---

### Phase 3: MERGE

**Purpose**: Normalize scratch facts into canonical schema-compliant inventory

**Inputs** (REQUIRED):
- `jobId` (string) - Job with completed SLICE phase
- `runs/<jobId>/scratch/` - Raw slice outputs (one or more tasks)

**Inputs** (OPTIONAL):
- `laravel.conventions.json` - Laravel coding standards (if present)

**Actions**:
1. Load all scratch files from all tasks
2. Merge facts into unified `inventory.json` (append-only for multiple tasks)
3. Normalize to schema structure:
   - **meta**: jobId, generatedAt, hosts
   - **core**: entrypoints[], forms[], ajax[], db{}, auth{}
   - **laravel**: routes[], formRequests[], models[], services[], middleware[], policies[]
   - **vue**: routes[], apiCalls[], forms[]
   - **crosslinks**: legacyToLaravel[], vueToLaravel[]
   - **errors**: step, file, message, suggestedInstall
4. Validate against `inventory.schema.json`
5. Write to `runs/<jobId>/inventory.json`

**Outputs**:
- `runs/<jobId>/inventory.json` - Canonical stack-wide inventory

**Guardrails**:
- Append-only: never overwrite existing inventory sections
- If scratch file invalid, log error and use empty structure
- All required schema fields must be present (use `[]` for empty)
- Validation errors logged but do not halt merge

---

### Phase 4: HINTS

**Purpose**: Generate migration hints and planner references

**Inputs** (REQUIRED):
- `jobId` (string) - Job with completed MERGE phase
- `taskId` (string) - Specific task to generate hints for
- `runs/<jobId>/scratch/<taskId>/` - Task-specific slice outputs

**Inputs** (OPTIONAL):
- `runs/<jobId>/laravel.conventions.json` - Laravel standards

**Actions**:
1. Load slice outputs for specific task
2. Generate `mapping.hints.json`:
   - **module**: Task/feature name
   - **api[]**: Legacy endpoints → Laravel routes with method/params
   - **forms[]**: Legacy forms → FormRequest classes with validation
   - **auth{}**: Session vars → auth()/session()/cache() mappings
   - **db{}**: Tables → Models, queries → Eloquent patterns
   - **notes**: Migration guidance and warnings
3. Generate `planner.refs.json`:
   - **seed**: Original seed file path
   - **slice{}**: files[], entrypoints[], templates[], handlers[], helpers[]
   - **actions[]**: User-facing actions with handlers
   - **targetConventionsFile**: Path to conventions doc
   - **mappingHintsFile**: Path to mapping hints
4. Validate against schemas

**Outputs**:
- `runs/<jobId>/scratch/<taskId>/mapping.hints.json` - Migration suggestions
- `runs/<jobId>/scratch/<taskId>/planner.refs.json` - Planner references

**Guardrails**:
- All hints include confidence scores (0.0-1.0)
- Circular dependencies flagged as warnings
- Missing conventions file → use defaults, log warning
- All required schema fields must be present

---

### Phase 5: QA

**Purpose**: Validate all outputs and compute coverage metrics

**Inputs** (REQUIRED):
- `jobId` (string) - Job with completed HINTS phase
- `runs/<jobId>/inventory.json` - Merged inventory
- `runs/<jobId>/scratch/*/` - All task outputs

**Actions**:
1. Load all JSON schemas from `.agent/analysis/schemas/`
2. Validate each output file against its schema
3. Compute coverage metrics:
   - **Files analyzed** vs total in scope
   - **Functions extracted** vs expected
   - **Queries found** vs database activity
   - **Tools used** vs available
4. List gaps:
   - Missing required fields
   - Empty arrays that should have data
   - Tools not found (with install hints)
5. Generate `qa.report.json` with pass/fail status
6. Append summary to `logs/analysis.log`

**Outputs**:
- `runs/<jobId>/logs/qa.report.json` - Validation results with coverage %
- Updated `logs/analysis.log` with summary

**Guardrails**:
- Schema validation failures = exit code 1
- Low coverage (< 50%) = warning only, exit code 0
- Missing files = error, exit code 1
- All errors include file/line references when possible

---

## Execution Guardrails

### File System Safety
1. **Never modify app code** - All writes restricted to `.agent/analysis/`
2. **Validate paths** - All paths must be within configured roots
3. **Atomic writes** - Use temp files + rename for JSON outputs
4. **Permissions** - Check write access before INIT

### Error Handling
1. **Command failure** - Log error, record "missing", continue
2. **JSON corruption** - Log error, use empty structure, continue
3. **Schema validation** - Log errors, do not halt pipeline
4. **Fatal errors** - Exit immediately with code 1, log to stderr

### Data Quality
1. **Schema compliance** - All JSON must validate before downstream use
2. **Empty arrays** - Use `[]` not `null` for optional collections
3. **Required fields** - Never omit required schema fields
4. **One-line logging** - Each step logs exactly one result line

### Resource Management
1. **Timeouts** - Respect `detection.probe_timeout_ms` from config
2. **Memory** - Use streaming for large files
3. **Parallelization** - Extract facts concurrently when possible
4. **Caching** - Reuse tool resolution across tasks in same job

---

## Task-Agnostic Execution

This protocol works for **any** analysis request:

- **Single file**: `seed_path = core/products/index.php`
- **Module**: `seed_path = core/products/` (folder)
- **Feature**: `seed_path = core/orders/create.php` with `taskId = order-creation`
- **Full stack**: Multiple SLICE calls with different seeds

The protocol remains identical—only inputs change.

---

## Modes

### 1. INIT Mode

**Purpose**: Validate configuration, detect tools, create job folder

**Inputs**:
- `agent.config.json` - Configuration file
- (Optional) `--job-id <id>` - Custom job identifier

**Outputs**:
- `runs/<jobId>/` - New job folder
- `runs/<jobId>/init.log` - Initialization log
- `runs/<jobId>/tools.json` - Detected tool paths and versions

**Process**:
1. Load `agent.config.json`
2. Validate required paths exist (`legacy_root`, `laravel_root`, `vue_root`)
3. Check hosts are accessible (optional HTTP ping)
4. Detect tool availability:
   - For each tool in `agent.config.json` with `path: "auto"`:
     - Run `version_check` command (e.g., `php --version`)
     - Detect path from system PATH or common locations
     - Log detected version and path
   - Log warnings for missing tools
5. Generate unique `jobId` if not provided (format: `job_YYYYMMDD_HHMMSS`)
6. Create `runs/<jobId>/` directory structure:
   ```
   runs/<jobId>/
     init.log
     tools.json
     scratch/      (raw tool outputs)
     output/       (normalized JSONs)
   ```
7. Write `tools.json` with detected paths and versions

**Success Criteria**:
- All required paths exist
- At least PHP and one analysis tool (phpstan OR psalm) detected
- Job folder created successfully

**Failure Behavior**:
- Missing required paths → Fatal error, log to stderr
- Missing tools → Warning only, continue (log install hints)
- Cannot create job folder → Fatal error

**Example Log Output**:
```
[INFO] Loading config from agent.config.json
[INFO] Validating paths...
[OK]   legacy_root: C:\MAMP\htdocs\br\core (exists)
[OK]   laravel_root: C:\MAMP\htdocs\br\laravel (exists)
[OK]   vue_root: C:\MAMP\htdocs\br\vue (exists)
[INFO] Detecting tools...
[OK]   php: C:\MAMP\bin\php\php8.2.0\php.exe (8.2.0)
[OK]   phpstan: C:\MAMP\htdocs\br\vendor\bin\phpstan (1.10.0)
[WARN] psalm: Not found (install with: composer require --dev vimeo/psalm)
[OK]   ripgrep: C:\tools\rg.exe (14.1.0)
[INFO] Creating job folder: runs/job_20250113_143022
[OK]   Job initialized successfully
```

---

### 2. SLICE Mode

**Purpose**: Compute dependency slice graph from seed file, extract facts

**Inputs**:
- `--seed <path>` - Entry point file (required)
- `--job-id <id>` - Existing job ID (required)
- `--max-depth <n>` - Maximum traversal depth (default: 5)
- `--stack <core|laravel|vue>` - Target stack (auto-detect if omitted)

**Outputs**:
- `runs/<jobId>/scratch/dependencies.txt` - Raw dependency tree
- `runs/<jobId>/scratch/functions.json` - Extracted functions
- `runs/<jobId>/scratch/classes.json` - Extracted classes
- `runs/<jobId>/scratch/includes.json` - Include/require statements
- `runs/<jobId>/scratch/queries.json` - Database queries
- `runs/<jobId>/scratch/sessions.json` - Session variable usage
- `runs/<jobId>/scratch/security.json` - Security findings
- `runs/<jobId>/slice.log` - Execution log

**Process**:
1. Validate `--seed` file exists
2. Load job context from `runs/<jobId>/tools.json`
3. Detect stack from file path:
   - `legacy_root/*` → core
   - `laravel_root/*` → laravel
   - `vue_root/*` → vue
4. **Build dependency graph**:
   - Start from seed file
   - Extract includes/requires (use `ripgrep_php` or custom parser)
   - Resolve relative paths
   - Recursively follow dependencies up to `--max-depth`
   - Track visited files to avoid cycles
   - Log dependency tree to `scratch/dependencies.txt`
5. **Extract facts** (in parallel where possible):
   - **Functions**: Parse function signatures, params, calls
   - **Classes**: Parse class definitions, methods, properties
   - **Includes**: All include/require statements with resolved paths
   - **Database**: Search for queries using `ripgrep_sql`, parse tables/operations
   - **Sessions**: Search for `$_SESSION` usage with `ripgrep_sessions`
   - **Security**: Run security patterns (`ripgrep_security`) for dangerous functions
   - Run static analysis if tools available:
     - `phpstan_scan` for PHP files
     - `tsc_check` for TypeScript files
6. Write all extracted facts to `scratch/*.json`
7. Generate dependency graph visualization (optional, ASCII tree)

**Success Criteria**:
- Dependency graph built without hitting max depth
- At least one extraction succeeded (functions, classes, or queries)
- All outputs written to scratch folder

**Failure Behavior**:
- Seed file not found → Fatal error
- Unresolved dependencies → Warning, continue with partial graph
- Tool failures → Log error, skip that extraction, continue with others
- No facts extracted → Warning, empty output files created

**Example Log Output**:
```
[INFO] SLICE mode: seed=core/ManageFields/index.php, max-depth=5
[INFO] Detecting stack... core
[INFO] Building dependency graph...
[OK]   Depth 0: core/ManageFields/index.php
[OK]   Depth 1: core/inc/session.php, core/inc/db.php (2 files)
[OK]   Depth 2: core/config.php, core/lib/utils.php (2 files)
[INFO] Dependency graph complete: 12 files, max depth 3
[INFO] Extracting facts...
[RUN]  ripgrep_php: searching for includes...
[OK]   Found 18 include statements
[RUN]  parse_php_functions: extracting functions...
[OK]   Found 34 functions
[RUN]  ripgrep_sql: searching for queries...
[OK]   Found 7 database queries
[RUN]  ripgrep_sessions: searching for session usage...
[OK]   Found 12 session variables
[RUN]  ripgrep_security: scanning for risks...
[WARN] Found 2 potential security issues
[RUN]  phpstan_scan: running static analysis...
[OK]   PHPStan: 5 errors found
[INFO] SLICE complete: 12 files analyzed, 6 extractions successful
```

---

### 3. MERGE Mode

**Purpose**: Normalize scratch facts into canonical JSON schemas

**Inputs**:
- `--job-id <id>` - Job ID with scratch data (required)
- `runs/<jobId>/scratch/*.json` - Raw extracted facts

**Outputs**:
- `runs/<jobId>/output/scope.json` - Slice scope (conforms to `slice.schema.json`)
- `runs/<jobId>/output/page.dossier.json` - Page dossier (conforms to `slice.schema.json`)
- `runs/<jobId>/output/endpoints.json` - Endpoints (subset of slice schema)
- `runs/<jobId>/output/db.json` - Database operations (subset of slice schema)
- `runs/<jobId>/output/auth.json` - Auth/session (subset of slice schema)
- `runs/<jobId>/merge.log` - Merge log

**Process**:
1. Load all files from `scratch/` folder
2. Parse and validate each JSON file
3. **Build `scope.json`**:
   - Extract entry points from dependencies
   - List all included files with metadata (size, depth, stack)
   - Mark if max depth was reached
4. **Build `page.dossier.json`**:
   - Aggregate all functions with call graphs
   - Aggregate all classes with methods/properties
   - Infer data flow from function calls and queries
   - Extract business logic patterns (conditionals, validations)
5. **Build `endpoints.json`**:
   - For core: detect PHP pages that respond to HTTP (have GET/POST access)
   - For Laravel: parse `artisan_routes` output if available
   - For Vue: detect axios/fetch calls
6. **Build `db.json`**:
   - Normalize all queries into canonical format
   - Group by table name
   - Detect parameterized vs raw queries
   - Link to models (Laravel) if available
7. **Build `auth.json`**:
   - List all `$_SESSION` variables with read/write operations
   - Detect permission checks (common patterns: `if ($role == 'admin')`)
   - List Laravel middleware if applicable
8. Add `meta` sections to all outputs (job_id, generated_at, etc.)
9. Validate all outputs against JSON schemas

**Success Criteria**:
- All output JSONs created and valid against schemas
- No data loss from scratch files (all facts preserved)
- Cross-references resolved (e.g., function calls linked)

**Failure Behavior**:
- Missing scratch files → Warning, create empty sections
- Schema validation failures → Log error with details, continue
- Invalid JSON in scratch → Log error, skip that file, continue

**Example Log Output**:
```
[INFO] MERGE mode: job=job_20250113_143022
[INFO] Loading scratch files...
[OK]   functions.json: 34 functions
[OK]   classes.json: 8 classes
[OK]   queries.json: 7 queries
[OK]   sessions.json: 12 session variables
[INFO] Building scope.json...
[OK]   Entry points: 1, Included files: 12
[INFO] Building page.dossier.json...
[OK]   Functions: 34, Classes: 8, Data flows: 15
[INFO] Building endpoints.json...
[OK]   Legacy endpoints: 1
[INFO] Building db.json...
[OK]   Tables: 3, Queries: 7
[INFO] Building auth.json...
[OK]   Session variables: 12, Permission checks: 2
[INFO] Validating outputs against schemas...
[OK]   scope.json: valid
[OK]   page.dossier.json: valid
[OK]   endpoints.json: valid
[OK]   db.json: valid
[OK]   auth.json: valid
[INFO] MERGE complete: 5 outputs created
```

---

### 4. HINTS Mode

**Purpose**: Generate mapping hints and planner references

**Inputs**:
- `--job-id <id>` - Job ID with merged outputs (required)
- `runs/<jobId>/output/*.json` - Canonical slice JSONs

**Outputs**:
- `runs/<jobId>/output/mapping.hints.json` - Legacy→target mappings (conforms to `mapping.hints.schema.json`)
- `runs/<jobId>/output/planner.refs.json` - Planner references (conforms to `planner.refs.schema.json`)
- `runs/<jobId>/hints.log` - Hints generation log

**Process**:
1. Load all canonical outputs from `output/` folder
2. **Generate `mapping.hints.json`**:
   - For each function:
     - Suggest Laravel controller/service/helper based on complexity
     - Confidence: High if simple CRUD, Medium if business logic, Low if complex
   - For each class:
     - Suggest Laravel model if database-related
     - Suggest service class if business logic
   - For each database query:
     - Suggest Eloquent model + method
     - Detect common patterns (CRUD operations)
   - For each session variable:
     - Suggest `auth()->user()` for user data
     - Suggest `session()` for temporary data
     - Suggest `cache()` for persistent non-auth data
   - Detect patterns (e.g., all `get*()` functions → similar Laravel pattern)
   - Assess migration complexity (trivial/simple/moderate/complex)
   - Identify dependencies (must migrate function X before Y)
3. **Generate `planner.refs.json`**:
   - **Critical functions**: Flag functions with:
     - Security risks (uses `eval`, `exec`, raw SQL)
     - High usage count (called by many files)
     - Business-critical logic (complex conditionals, validations)
   - **Business logic**: Extract key rules from conditionals and validations
   - **Data structures**: Infer array/object structures from function signatures
   - **Database operations**: List all queries with context
   - **Authentication flow**: Map out session variables and permission checks
   - **API surface**: List all endpoints exposed (legacy PHP pages, Laravel routes)
   - **External dependencies**: Detect third-party API calls, file operations
   - **Security concerns**: List all findings with severity
   - **Migration order**: Suggest phases based on dependencies
   - **Rollback strategy**: Recommend feature flags or parallel run
4. Add confidence scores and rationales to all suggestions
5. Validate outputs against schemas

**Success Criteria**:
- At least one mapping hint generated per function/class
- Critical functions identified correctly
- Security concerns captured
- Migration order is logical (no circular dependencies)

**Failure Behavior**:
- No mappings possible → Warning, create minimal hints
- Schema validation failures → Log error, continue
- Circular dependencies detected → Warning, suggest breaking points

**Example Log Output**:
```
[INFO] HINTS mode: job=job_20250113_143022
[INFO] Loading canonical outputs...
[OK]   Functions: 34, Classes: 8, Queries: 7
[INFO] Generating mapping hints...
[OK]   Function mappings: 34 suggestions
[OK]   Class mappings: 8 suggestions
[OK]   Query mappings: 7 suggestions
[OK]   Session mappings: 12 suggestions
[INFO] Detecting patterns...
[OK]   Pattern: get*() functions → Laravel helper pattern (12 occurrences)
[INFO] Generating planner references...
[OK]   Critical functions: 5
[OK]   Business logic: 8 rules
[OK]   Security concerns: 2 (1 high, 1 medium)
[OK]   Migration order: 3 phases
[INFO] Validating outputs...
[OK]   mapping.hints.json: valid
[OK]   planner.refs.json: valid
[INFO] HINTS complete
```

---

### 5. QA Mode

**Purpose**: Validate all JSONs against schemas, emit coverage summary

**Inputs**:
- `--job-id <id>` - Job ID with outputs (required)
- `runs/<jobId>/output/*.json` - All canonical outputs

**Outputs**:
- `runs/<jobId>/qa.report.json` - Validation results and coverage
- `runs/<jobId>/qa.log` - QA log

**Process**:
1. Load all schemas from `schemas/` folder
2. Load all outputs from `runs/<jobId>/output/`
3. **Schema Validation**:
   - Validate each JSON against its schema
   - Report validation errors with line numbers
   - Check required fields are present
   - Verify data types and formats
4. **Coverage Analysis**:
   - Count entities in each category:
     - Files analyzed
     - Functions extracted
     - Classes extracted
     - Queries found
     - Security issues found
   - Calculate coverage percentages:
     - % of functions with signatures
     - % of queries parameterized
     - % of files with static analysis results
5. **Quality Checks**:
   - Detect empty sections (warning if expected data missing)
   - Check for orphaned references (e.g., function call to non-existent function)
   - Verify cross-references are valid
   - Flag high-severity security issues
6. Generate summary report with pass/fail status
7. Exit with code 0 if all validations pass, 1 if failures

**Success Criteria**:
- All JSONs are schema-valid
- No critical errors in cross-references
- Minimum coverage thresholds met (configurable)

**Failure Behavior**:
- Schema validation failures → Report details, exit code 1
- Low coverage → Warning only, exit code 0
- Missing files → Error, exit code 1

**Example Log Output**:
```
[INFO] QA mode: job=job_20250113_143022
[INFO] Loading schemas...
[OK]   inventory.schema.json, slice.schema.json, mapping.hints.schema.json, planner.refs.schema.json
[INFO] Validating outputs...
[OK]   scope.json: PASS (0 errors)
[OK]   page.dossier.json: PASS (0 errors)
[OK]   endpoints.json: PASS (0 errors)
[OK]   db.json: PASS (0 errors)
[OK]   auth.json: PASS (0 errors)
[OK]   mapping.hints.json: PASS (0 errors)
[OK]   planner.refs.json: PASS (0 errors)
[INFO] Coverage analysis...
[OK]   Files: 12/12 (100%)
[OK]   Functions: 34/34 with signatures (100%)
[OK]   Queries: 7/7 found (5/7 parameterized, 71%)
[WARN] Security: 2 issues (1 high, 1 medium) - review required
[INFO] Quality checks...
[OK]   No orphaned references
[OK]   All cross-references valid
[INFO] QA PASS: All validations successful
```

---

## Mode Chaining

Typical full-stack execution:
```bash
# 1. Initialize job
agent --mode init --job-id myJob

# 2. Analyze seed file
agent --mode slice --job-id myJob --seed core/ManageFields/index.php

# 3. Normalize outputs
agent --mode merge --job-id myJob

# 4. Generate hints
agent --mode hints --job-id myJob

# 5. Validate everything
agent --mode qa --job-id myJob
```

---

## Error Handling Strategy

### Fatal Errors (Exit immediately)
- Config file not found
- Required paths don't exist
- Cannot create job folder
- Seed file not found
- JSON corruption in critical files

### Non-Fatal Errors (Log and continue)
- Tool not available (skip that extraction)
- Individual file parse failures
- Schema validation warnings
- Low coverage
- Orphaned references

### Warnings (Log only)
- Missing optional tools
- Max depth reached in SLICE
- Empty sections in outputs
- Low confidence scores

---

## Logging Standards

All logs follow this format:
```
[LEVEL] Message
```

Levels:
- `[INFO]` - Informational progress updates
- `[OK]` - Success indicators with counts/metrics
- `[WARN]` - Non-fatal issues requiring attention
- `[ERROR]` - Errors that prevent specific operations
- `[FATAL]` - Critical errors that halt execution
- `[RUN]` - Tool execution started

---

## Performance Targets

| Mode | Files | Target Time | Notes |
|------|-------|-------------|-------|
| INIT | N/A | < 5s | Tool detection cached |
| SLICE | < 50 | < 30s | Depends on depth |
| SLICE | 50-200 | < 2min | Parallel extraction |
| MERGE | Any | < 10s | Pure JSON processing |
| HINTS | Any | < 15s | Heuristic analysis |
| QA | Any | < 5s | Schema validation |

---

## Next Steps

After successful QA, outputs are ready for:
1. Task Planner Agent (uses `planner.refs.json`)
2. Implementation Agent (uses `mapping.hints.json`)
3. Human review (all outputs are human-readable JSON)
4. Documentation generation
5. Test planning
