# JSON Schema Strengthening Summary

## Completed

### ✅ inventory.schema.json
**Required top-level keys**: `meta`, `core`, `laravel`, `vue`, `errors`

**meta** (REQUIRED):
- `jobId` (string, minLength 1) - REQUIRED
- `generatedAt` (string, date-time) - REQUIRED
- `hosts` (object) - REQUIRED
  - `core` (uri) - REQUIRED
  - `laravel` (uri) - REQUIRED
  - `vue` (uri) - OPTIONAL
- `version`, `agentVersion`, `durationSeconds` - OPTIONAL

**core** (REQUIRED):
- `entrypoints[]` - REQUIRED (empty array if none)
  - `file` (string) - REQUIRED
  - `method` (enum: GET|POST|ANY) - REQUIRED
  - `params[]`, `urlPattern` - OPTIONAL
- `forms[]` - REQUIRED (empty array if none)
  - `file`, `action`, `method` - REQUIRED
  - `fields[]`, `line` - OPTIONAL
- `ajax[]` - REQUIRED (empty array if none)
  - `file`, `target`, `method` - REQUIRED
  - `line` - OPTIONAL
- `db` (object) - REQUIRED
  - `queries[]` - REQUIRED
    - `file`, `line`, `type` - REQUIRED
    - `query`, `tables[]`, `parameterized` - OPTIONAL
  - `tables[]` - REQUIRED
    - `name` - REQUIRED
    - `operations[]`, `accessedFrom[]` - OPTIONAL
- `auth` (object) - REQUIRED
  - `sessionVars[]` - REQUIRED
    - `name`, `file`, `line`, `operation` - REQUIRED
  - `checks[]` - REQUIRED
    - `file`, `line`, `condition` - REQUIRED
    - `roles[]` - OPTIONAL

**laravel** (REQUIRED):
- `routes[]` - REQUIRED (empty array if none)
  - `method`, `uri`, `action` - REQUIRED
  - `name`, `middleware[]`, `controller`, `methodName` - OPTIONAL
- `formRequests[]` - REQUIRED (empty array if none)
  - `name`, `file` - REQUIRED
  - `rules` - OPTIONAL
- `models[]` - REQUIRED (empty array if none)
  - `name`, `table` - REQUIRED
  - `file`, `fillable[]` - OPTIONAL
- `services[]` - REQUIRED (empty array if none)
  - `name`, `file` - REQUIRED
  - `methods[]` - OPTIONAL
- `middleware[]` - REQUIRED (empty array if none)
  - `name`, `file` - REQUIRED
  - `alias` - OPTIONAL
- `policies[]` - REQUIRED (empty array if none)
  - `name`, `file`, `model` - REQUIRED
  - `methods[]` - OPTIONAL

**vue** (REQUIRED):
- `routes[]` - REQUIRED (empty array if none)
  - `path`, `component` - REQUIRED
  - `name`, `meta` - OPTIONAL
- `apiCalls[]` - REQUIRED (empty array if none)
  - `method`, `endpoint`, `sourceFile` - REQUIRED
  - `line` - OPTIONAL
- `forms[]` - REQUIRED (empty array if none)
  - `file`, `action` - REQUIRED
  - `fields[]` - OPTIONAL

**crosslinks** (OPTIONAL):
- `legacyToLaravel[]` - OPTIONAL
  - `source`, `target`, `type` - REQUIRED
  - `confidence` - OPTIONAL
- `vueToLaravel[]` - OPTIONAL
  - `vueFile`, `laravelRoute` - REQUIRED
  - `method` - OPTIONAL

**errors[]** (REQUIRED - empty array if none):
- `step` (enum), `message` - REQUIRED
- `file`, `suggestedInstall`, `severity` - OPTIONAL

---

## To Be Completed

### slice.schema.json Structure

**Files to generate**:
1. `scope.json`
2. `page.dossier.json`
3. `endpoints.json`
4. `db.json`
5. `auth.json`

**scope.json** (REQUIRED keys):
- `files[]` - REQUIRED
  - `path`, `stack` (enum: core|laravel|vue) - REQUIRED
  - `depth`, `sizeBytes` - OPTIONAL
- `edges[]` - REQUIRED (dependency graph)
  - `from`, `to`, `reason` (enum: include|require|call|import) - REQUIRED

**page.dossier.json** (REQUIRED keys):
- `display` (object) - REQUIRED
  - `title`, `description` - OPTIONAL
- `actions[]` - REQUIRED (user actions available)
  - `name`, `type` (enum: form|ajax|navigation) - REQUIRED
  - `handler`, `params[]` - OPTIONAL
- `navigation[]` - REQUIRED (links/redirects)
  - `from`, `to` - REQUIRED
  - `condition` - OPTIONAL

**endpoints.json** (REQUIRED array):
- `method` (enum: GET|POST|PUT|PATCH|DELETE) - REQUIRED
- `url` - REQUIRED
- `handlerFile` - REQUIRED
- `params[]` - OPTIONAL
- `returns` (object) - OPTIONAL

**db.json** (by file):
- REQUIRED: object with file paths as keys
- Each file entry:
  - `queries[]` - REQUIRED
    - `line`, `type`, `query` - REQUIRED
  - `tables[]` - REQUIRED
    - `name` - REQUIRED
  - `crud[]` - OPTIONAL (CREATE|READ|UPDATE|DELETE operations)

**auth.json** (REQUIRED keys):
- `checks[]` - REQUIRED
  - `file`, `line`, `condition` - REQUIRED
- `patterns[]` - REQUIRED (auth pattern types)
  - `type` (enum: session|jwt|basic|custom), `location` - REQUIRED

---

### mapping.hints.schema.json Structure

**Required top-level**:
- `module` (string) - REQUIRED (e.g., "products", "orders")
- `api[]` - REQUIRED (empty array if none)
  - `legacy` (string), `target` (string), `method` - REQUIRED
- `forms[]` - REQUIRED (empty array if none)
  - `legacy` (string), `target` (string), `validation` - REQUIRED
- `auth` (object) - REQUIRED
  - `sessionVars[]` - REQUIRED
    - `name`, `targetAuth` (enum: user|session|cache) - REQUIRED
  - `guards[]` - OPTIONAL
- `db` (object) - REQUIRED
  - `tables[]` - REQUIRED
    - `name`, `targetModel` - REQUIRED
    - `fillable[]` - OPTIONAL
  - `queries[]` - REQUIRED
    - `legacy`, `eloquent` - REQUIRED
- `notes` (string) - OPTIONAL

---

### planner.refs.schema.json Structure

**Required top-level**:
- `seed` (string) - REQUIRED (original seed file path)
- `slice` (object) - REQUIRED
  - `files[]` - REQUIRED
  - `entrypoints[]` - REQUIRED (primary entry files)
  - `templates[]` - REQUIRED (empty array if no templates)
  - `handlers[]` - REQUIRED (form/ajax handlers)
  - `helpers[]` - REQUIRED (utility functions)
- `actions[]` - REQUIRED (user-facing actions)
  - `name`, `type`, `handler` - REQUIRED
- `targetConventionsFile` (string) - REQUIRED (path to Laravel conventions doc)
- `mappingHintsFile` (string) - REQUIRED (path to mapping.hints.json)

---

## Schema Design Principles Applied

1. **Explicit Required vs Optional**
   - Every field marked with "REQUIRED" or "OPTIONAL" in descriptions
   - Top-level keys always have `"required": [...]` constraint
   - `"additionalProperties": false` on structured objects

2. **Empty Array Handling**
   - Arrays marked as "REQUIRED (empty array if none)"
   - Never omit required arrays—always provide `[]`

3. **Enum Constraints**
   - All finite value sets use `"enum": [...]`
   - Method types, operation types, stack names all enumerated

4. **String Validation**
   - Required strings have `"minLength": 1`
   - URIs use `"format": "uri"`
   - Timestamps use `"format": "date-time"`

5. **Fail-Fast Schema**
   - Downstream agents can trust structure
   - Missing required fields = validation error before processing
   - No nullable/undefined ambiguity

6. **Documentation in Schema**
   - Every field has description
   - Examples of valid values in descriptions
   - Purpose and usage documented inline

---

## Migration Impact

### For Analysis Agent (MERGE mode):
- Must emit all required fields (use empty arrays for optional collections)
- Must validate against schemas before writing output
- Must fail loudly if required data unavailable

### For Task Planner:
- Can trust schema structure—no defensive checks needed
- Can assume all required fields exist
- Optional fields need null/undefined checks

### For Implementation Agent:
- Can parse schemas reliably
- Can generate TypeScript types from schemas
- Can validate inputs before processing

---

## Next Steps

1. ✅ Complete inventory.schema.json
2. ⏳ Complete slice.schema.json (5 sub-schemas)
3. ⏳ Complete mapping.hints.schema.json
4. ⏳ Complete planner.refs.schema.json
5. ⏳ Update RUNBOOK.md with schema requirements
6. ⏳ Add schema validation to QA mode
7. ⏳ Create example valid JSONs for testing

---

## Testing Strategy

### Valid Examples Needed:
```
.agent/analysis/schemas/examples/
  inventory.valid.json
  scope.valid.json
  page.dossier.valid.json
  endpoints.valid.json
  db.valid.json
  auth.valid.json
  mapping.hints.valid.json
  planner.refs.valid.json
```

### Invalid Examples for Testing:
```
.agent/analysis/schemas/examples/
  inventory.invalid-missing-meta.json
  inventory.invalid-empty-core.json
  slice.invalid-missing-files.json
  mapping.hints.invalid-no-module.json
```

### Validation Command:
```bash
# Using ajv-cli or similar
ajv validate -s inventory.schema.json -d inventory.valid.json
```
