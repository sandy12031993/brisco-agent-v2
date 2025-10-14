# Tool Adapters Documentation

## Purpose
Adapters are small, focused scripts that invoke local tools and normalize their outputs. They bridge the gap between tool-specific formats and the Analysis Agent's canonical schemas.

## Design Principles

### 1. Single Responsibility
Each adapter does ONE thing: invoke a tool, parse its output, emit JSON.

### 2. Fail-Safe
Adapters should never crash the agent. Return empty results or error objects on failure.

### 3. Deterministic
Given the same inputs, adapters produce the same outputs. No side effects.

### 4. Platform-Aware
Adapters respect the `execution.use_wsl` and `execution.shell` settings from `agent.config.json`.

---

## Adapter Types

### Static Analysis Adapters
Invoke PHPStan, Psalm, TSC, ESLint and normalize error outputs.

**Example**: `phpstan_adapter.php`
- Input: File path or directory
- Output: JSON array of errors with file/line/message/severity
- Error Handling: Return empty array if tool fails

### Pattern Detection Adapters
Use ripgrep or custom parsers to find code patterns.

**Example**: `security_patterns_adapter.php`
- Input: Directory path
- Output: JSON array of security findings
- Tools: ripgrep with predefined patterns

### Code Parsing Adapters
Extract structural information from source files.

**Example**: `parse_functions.php`
- Input: PHP file path
- Output: JSON array of function definitions with signatures, params, line numbers
- Method: Use `token_get_all()` or nikic/php-parser

### Database Introspection Adapters
Query database schema or analyze SQL.

**Example**: `db_schema_adapter.php`
- Input: Database connection info from config
- Output: JSON schema with tables/columns/indexes
- Tools: Direct MySQL queries or Laravel schema dumper

### Dependency Tracking Adapters
Build dependency graphs and call trees.

**Example**: `dependency_graph.php`
- Input: Seed file path, max depth
- Output: JSON tree of file dependencies
- Method: Recursive include/require resolution

---

## Standard Adapter Interface

All adapters follow this contract:

### Command Line
```bash
php adapter_name.php [options] <input>
```

### Output Format
```json
{
  "success": true,
  "adapter": "adapter_name",
  "version": "1.0.0",
  "timestamp": "2025-01-13T14:30:22Z",
  "input": "<input_path>",
  "data": [
    // ... adapter-specific results
  ],
  "errors": [],
  "warnings": []
}
```

### Error Format
```json
{
  "success": false,
  "adapter": "adapter_name",
  "error": "Error message",
  "input": "<input_path>",
  "data": [],
  "errors": ["Detailed error message"],
  "warnings": []
}
```

---

## Adapter Implementation Guide

### Skeleton Template (PHP)
```php
<?php
/**
 * Adapter Name: <name>
 * Purpose: <description>
 * Input: <expected input>
 * Output: <JSON schema reference>
 */

// Parse CLI arguments
$options = getopt('', ['input:', 'config:']);
$input = $options['input'] ?? null;
$configPath = $options['config'] ?? __DIR__ . '/../agent.config.json';

if (!$input) {
    echo json_encode([
        'success' => false,
        'adapter' => basename(__FILE__, '.php'),
        'error' => 'Missing required --input argument',
        'data' => [],
        'errors' => ['Usage: php ' . basename(__FILE__) . ' --input=<path>'],
        'warnings' => []
    ], JSON_PRETTY_PRINT);
    exit(1);
}

// Load config
$config = json_decode(file_get_contents($configPath), true);

// Perform extraction
try {
    $data = extractData($input, $config);

    echo json_encode([
        'success' => true,
        'adapter' => basename(__FILE__, '.php'),
        'version' => '1.0.0',
        'timestamp' => date('c'),
        'input' => $input,
        'data' => $data,
        'errors' => [],
        'warnings' => []
    ], JSON_PRETTY_PRINT);

} catch (Exception $e) {
    echo json_encode([
        'success' => false,
        'adapter' => basename(__FILE__, '.php'),
        'error' => $e->getMessage(),
        'input' => $input,
        'data' => [],
        'errors' => [$e->getMessage()],
        'warnings' => []
    ], JSON_PRETTY_PRINT);
    exit(1);
}

function extractData($input, $config) {
    // Adapter-specific logic here
    $results = [];

    // Example: Parse PHP file
    if (!file_exists($input)) {
        throw new Exception("File not found: $input");
    }

    $content = file_get_contents($input);

    // ... perform extraction ...

    return $results;
}
```

---

## Planned Adapters

### PHP Code Analysis
- [x] `parse_functions.php` - Extract function signatures
- [x] `parse_classes.php` - Extract class definitions
- [x] `parse_includes.php` - Extract include/require statements
- [ ] `dependency_graph.php` - Build file dependency tree
- [ ] `call_graph.php` - Build function call graph

### Security Analysis
- [ ] `security_patterns.php` - Detect dangerous patterns
- [ ] `sql_injection_scan.php` - Find SQL injection risks
- [ ] `xss_scan.php` - Find XSS vulnerabilities

### Database Analysis
- [ ] `db_schema.php` - Extract database schema
- [ ] `query_extractor.php` - Extract and parse SQL queries
- [ ] `table_usage.php` - Map which files access which tables

### Laravel Introspection
- [ ] `laravel_routes.php` - Parse route definitions
- [ ] `laravel_models.php` - Extract model metadata
- [ ] `laravel_middleware.php` - List middleware

### Vue/TypeScript Analysis
- [ ] `vue_components.php` - Extract component metadata
- [ ] `vue_api_calls.php` - Find axios/fetch calls
- [ ] `ts_types.php` - Extract TypeScript interfaces

---

## Tool Command Mapping

Adapters can invoke tools from `commands.yaml`:

### Direct Tool Invocation
```php
function runTool($toolName, $path, $config) {
    $commands = yaml_parse_file(__DIR__ . '/../commands.yaml');
    $command = $commands[$toolName]['command'];

    // Substitute variables
    $command = str_replace('{path}', escapeshellarg($path), $command);
    $command = str_replace('{root}', $config['paths']['legacy_root'], $command);

    // Execute
    exec($command, $output, $exitCode);

    return [
        'output' => implode("\n", $output),
        'exitCode' => $exitCode
    ];
}
```

### Ripgrep Pattern Search
```php
function searchPattern($pattern, $path) {
    $command = sprintf(
        'rg --json -n -e %s %s',
        escapeshellarg($pattern),
        escapeshellarg($path)
    );

    exec($command, $output);

    $results = [];
    foreach ($output as $line) {
        $json = json_decode($line, true);
        if ($json['type'] === 'match') {
            $results[] = [
                'file' => $json['data']['path']['text'],
                'line' => $json['data']['line_number'],
                'match' => $json['data']['lines']['text']
            ];
        }
    }

    return $results;
}
```

---

## Platform Considerations

### Windows vs WSL
Adapters should detect platform from config:
```php
function getPlatform($config) {
    if ($config['execution']['use_wsl']) {
        return 'wsl';
    }
    return strtolower(PHP_OS_FAMILY);
}

function convertPath($path, $platform) {
    if ($platform === 'wsl' && preg_match('/^[A-Z]:/i', $path)) {
        // Convert C:\path to /mnt/c/path
        $drive = strtolower($path[0]);
        $path = '/mnt/' . $drive . '/' . str_replace('\\', '/', substr($path, 3));
    }
    return $path;
}
```

---

## Tool Resolution Strategy

The agent resolves tool paths using a **3-tier fallback strategy**, attempting resolution in this order:

### Resolution Order

**1. Explicit Configuration**
- Check `agent.config.json` → `tools.<toolname>.path`
- If value is NOT `"auto"`, use the explicit path
- Example: `"phpstan": { "path": "C:\\tools\\phpstan.phar" }`

**2. System PATH Detection**
- If path is `"auto"`, probe system PATH
- Windows: Use `where <binary>` command
- Unix/Mac: Use `which <binary>` command
- WSL: Use `wsl.exe which <binary>` if native search fails

**3. WSL Fallback (if enabled)**
- If `detection.prefer_wsl_if_found = true` in config
- AND native detection fails
- Try: `wsl.exe <binary> --version` to check availability
- Probe common WSL paths: `/usr/bin/<binary>`, `/usr/local/bin/<binary>`
- Timeout after `detection.probe_timeout_ms` (default 8000ms)

### Implementation Example

```php
function resolveToolPath($toolName, $config, &$resolutionLog) {
    $tool = $config['tools'][$toolName] ?? null;
    $timeout = $config['detection']['probe_timeout_ms'] ?? 8000;
    $preferWSL = $config['detection']['prefer_wsl_if_found'] ?? false;

    // Tier 1: Explicit configuration
    if ($tool && $tool['path'] !== 'auto') {
        $resolutionLog[$toolName] = [
            'method' => 'explicit_config',
            'path' => $tool['path'],
            'status' => file_exists($tool['path']) ? 'found' : 'missing'
        ];
        return $tool['path'];
    }

    $binary = $tool['binary'] ?? $toolName;

    // Tier 2: System PATH detection
    $nativePath = detectFromPath($binary);
    if ($nativePath) {
        $resolutionLog[$toolName] = [
            'method' => 'system_path',
            'path' => $nativePath,
            'status' => 'found'
        ];
        return $nativePath;
    }

    // Tier 3: WSL fallback (if enabled)
    if ($preferWSL && isWSLAvailable()) {
        $wslPath = detectFromWSL($binary, $timeout);
        if ($wslPath) {
            $resolutionLog[$toolName] = [
                'method' => 'wsl_fallback',
                'path' => "wsl.exe $wslPath",
                'status' => 'found'
            ];
            return "wsl.exe $wslPath";
        }
    }

    // Not found
    $resolutionLog[$toolName] = [
        'method' => 'none',
        'path' => null,
        'status' => 'missing'
    ];
    return null;
}

function detectFromPath($binary) {
    $which = PHP_OS_FAMILY === 'Windows' ? 'where' : 'which';
    exec("$which $binary 2>NUL", $output, $exitCode);
    return ($exitCode === 0 && !empty($output)) ? $output[0] : null;
}

function detectFromWSL($binary, $timeoutMs) {
    // Test if WSL is available
    exec('wsl.exe echo test 2>NUL', $output, $exitCode);
    if ($exitCode !== 0) return null;

    // Try common paths
    $wslPaths = ["/usr/bin/$binary", "/usr/local/bin/$binary"];
    foreach ($wslPaths as $path) {
        exec("wsl.exe test -f $path 2>NUL", $output, $exitCode);
        if ($exitCode === 0) {
            return $path;
        }
    }

    return null;
}

function isWSLAvailable() {
    exec('wsl.exe --status 2>NUL', $output, $exitCode);
    return $exitCode === 0;
}
```

---

## Tool Resolution Logging

### Resolution Log Format

All tool resolution attempts are recorded in:
```
.agent/analysis/runs/<jobId>/logs/tools.resolved.json
```

**Log Schema**:
```json
{
  "timestamp": "2025-01-13T14:30:22Z",
  "config_loaded": "agent.config.json",
  "detection_settings": {
    "prefer_wsl_if_found": true,
    "probe_timeout_ms": 8000
  },
  "tools": {
    "php": {
      "method": "system_path",
      "path": "C:\\MAMP\\bin\\php\\php8.2.0\\php.exe",
      "version": "8.2.0",
      "status": "found"
    },
    "phpstan": {
      "method": "explicit_config",
      "path": "C:\\tools\\phpstan.phar",
      "version": "1.10.0",
      "status": "found"
    },
    "psalm": {
      "method": "wsl_fallback",
      "path": "wsl.exe /usr/local/bin/psalm",
      "version": "5.18.0",
      "status": "found"
    },
    "rector": {
      "method": "none",
      "path": null,
      "version": null,
      "status": "missing",
      "install_hint": "composer require --dev rector/rector"
    }
  },
  "summary": {
    "total_tools": 15,
    "found": 12,
    "missing": 3
  }
}
```

### Usage in Adapters

Adapters should use resolved paths from `tools.resolved.json`:

```php
function loadResolvedTools($jobId) {
    $logPath = ".agent/analysis/runs/$jobId/logs/tools.resolved.json";

    if (!file_exists($logPath)) {
        throw new Exception("Tools not resolved. Run INIT mode first.");
    }

    $resolved = json_decode(file_get_contents($logPath), true);
    return $resolved['tools'];
}

function invokeResolvedTool($toolName, $args, $jobId) {
    $tools = loadResolvedTools($jobId);
    $tool = $tools[$toolName] ?? null;

    if (!$tool || $tool['status'] === 'missing') {
        throw new Exception("Tool '$toolName' not available. Check tools.resolved.json");
    }

    $command = $tool['path'] . ' ' . $args;
    exec($command, $output, $exitCode);

    return [
        'output' => implode("\n", $output),
        'exitCode' => $exitCode,
        'tool_path' => $tool['path']
    ];
}
```

---

## WSL Integration Details

### When to Use WSL Tools

Use WSL tools when:
- Native Windows tool not found
- `detection.prefer_wsl_if_found = true` in config
- WSL subsystem is available on the machine
- Tool has better Unix support (e.g., ripgrep, grep)

### WSL Command Invocation

All WSL commands are prefixed with `wsl.exe`:

**Windows Native**:
```bash
phpstan analyse --error-format=json core/index.php
```

**WSL Invocation**:
```bash
wsl.exe /usr/local/bin/phpstan analyse --error-format=json /mnt/c/MAMP/htdocs/br/core/index.php
```

### Path Translation for WSL

When invoking WSL tools, convert Windows paths:

```php
function translatePathForWSL($windowsPath) {
    // C:\MAMP\htdocs\br\core\index.php
    // → /mnt/c/MAMP/htdocs/br/core/index.php

    if (!preg_match('/^([A-Z]):/i', $windowsPath, $matches)) {
        return $windowsPath; // Already Unix path
    }

    $drive = strtolower($matches[1]);
    $path = str_replace('\\', '/', substr($windowsPath, 2));
    return "/mnt/$drive$path";
}

function invokeWSLTool($toolPath, $args, $inputPath) {
    // Translate Windows path to WSL path
    $wslInputPath = translatePathForWSL($inputPath);

    // Build command
    $command = "wsl.exe $toolPath $args " . escapeshellarg($wslInputPath);

    exec($command, $output, $exitCode);

    return [
        'output' => $output,
        'exitCode' => $exitCode
    ];
}
```

### WSL Detection Edge Cases

**Handle Timeouts**:
```php
function detectWSLWithTimeout($binary, $timeoutMs) {
    $start = microtime(true);

    exec("wsl.exe which $binary 2>NUL", $output, $exitCode);

    $elapsed = (microtime(true) - $start) * 1000;

    if ($elapsed > $timeoutMs) {
        error_log("WSL detection timeout for $binary after {$elapsed}ms");
        return null;
    }

    return ($exitCode === 0 && !empty($output)) ? $output[0] : null;
}
```

**Check WSL Status**:
```php
function checkWSLStatus() {
    exec('wsl.exe --list --verbose 2>NUL', $output, $exitCode);

    if ($exitCode !== 0) {
        return ['available' => false, 'reason' => 'wsl_not_installed'];
    }

    // Check if default distro is running
    foreach ($output as $line) {
        if (strpos($line, 'Running') !== false) {
            return ['available' => true, 'distro' => trim($line)];
        }
    }

    return ['available' => false, 'reason' => 'no_running_distro'];
}
```

---

## Tool Version Detection

After resolving tool paths, detect and record versions:

```php
function detectToolVersion($toolPath, $toolName) {
    // Common version check patterns
    $versionCommands = [
        'php' => '--version',
        'phpstan' => '--version',
        'psalm' => '--version',
        'composer' => '--version',
        'node' => '--version',
        'npm' => '--version',
        'rg' => '--version'
    ];

    $versionArg = $versionCommands[$toolName] ?? '--version';
    $command = "$toolPath $versionArg 2>&1";

    exec($command, $output, $exitCode);

    if ($exitCode !== 0) {
        return null;
    }

    // Parse version from output
    $firstLine = $output[0] ?? '';
    if (preg_match('/(\d+\.\d+\.\d+)/', $firstLine, $matches)) {
        return $matches[1];
    }

    return 'unknown';
}
```

---

## Testing Adapters

### Manual Testing
```bash
# Test adapter directly
php .agent/analysis/adapters/parse_functions.php --input=core/ManageFields/index.php

# Test with config override
php .agent/analysis/adapters/parse_functions.php --input=core/index.php --config=agent.config.json
```

### Expected Output Validation
```bash
# Pipe to jq for validation
php adapter.php --input=file.php | jq '.success'
# Should output: true

# Check data array exists
php adapter.php --input=file.php | jq '.data | length'
# Should output: > 0
```

### Error Case Testing
```bash
# Non-existent file
php adapter.php --input=nonexistent.php
# Should output: {"success": false, ...}

# Invalid input
php adapter.php --input=/dev/null
# Should handle gracefully
```

---

## Integration with Runners

Runners invoke adapters via commands.yaml or directly:

### Via commands.yaml
```yaml
parse_php_functions:
  command: 'php .agent/analysis/adapters/parse_functions.php --input="{path}"'
  output_format: "json"
```

### Direct Invocation
```php
// In runner script
$result = shell_exec('php adapters/parse_functions.php --input=' . escapeshellarg($path));
$data = json_decode($result, true);

if ($data['success']) {
    // Process $data['data']
    file_put_contents("scratch/functions.json", json_encode($data['data'], JSON_PRETTY_PRINT));
} else {
    // Log error
    error_log("Adapter failed: " . $data['error']);
}
```

---

## Performance Optimization

### Caching
Adapters should cache expensive operations:
```php
function getCachedResult($cacheKey, $callable, $ttl = 3600) {
    $cacheFile = sys_get_temp_dir() . '/agent_cache_' . md5($cacheKey) . '.json';

    if (file_exists($cacheFile) && time() - filemtime($cacheFile) < $ttl) {
        return json_decode(file_get_contents($cacheFile), true);
    }

    $result = $callable();
    file_put_contents($cacheFile, json_encode($result));

    return $result;
}
```

### Batch Processing
Process multiple files in one invocation:
```php
// Support multiple inputs
$inputs = $options['input']; // Could be comma-separated
$files = explode(',', $inputs);

$allData = [];
foreach ($files as $file) {
    $allData[$file] = extractData(trim($file), $config);
}

echo json_encode(['success' => true, 'data' => $allData]);
```

---

## Troubleshooting

### Common Issues

**Issue**: Tool not found
- Check `agent.config.json` tool paths
- Verify tool is installed: `where <tool>` (Windows) or `which <tool>` (Unix)
- Update config with explicit path

**Issue**: Permission denied
- Check file permissions on adapters: `chmod +x adapter.php`
- Verify read access to input files
- Check write access to output directory

**Issue**: Invalid JSON output
- Wrap all output in try/catch
- Use `JSON_PRETTY_PRINT` for debugging
- Validate with: `php adapter.php | jq .`

**Issue**: Timeout on large files
- Implement streaming/chunking for large files
- Add timeout parameter to adapter
- Consider splitting into smaller batches

---

## Best Practices

1. **Always output valid JSON** - Even on errors
2. **Include metadata** - Adapter name, version, timestamp
3. **Normalize paths** - Use relative paths in output
4. **Handle missing dependencies** - Fail gracefully if tools unavailable
5. **Log warnings** - Include warnings array for non-fatal issues
6. **Document assumptions** - Comment any magic numbers or patterns
7. **Version outputs** - Include schema version in output
8. **Test edge cases** - Empty files, binary files, huge files

---

## Future Enhancements

- **Parallel Execution**: Run multiple adapters concurrently
- **Progress Reporting**: Stream progress for long-running adapters
- **Incremental Analysis**: Only analyze changed files
- **Cache Management**: Shared cache across adapter runs
- **Plugin System**: Allow custom adapters via config
- **Docker Support**: Run adapters in containers for consistency

---

## Contributing New Adapters

To add a new adapter:

1. Copy the skeleton template
2. Implement `extractData()` function
3. Add corresponding entry to `commands.yaml`
4. Document input/output format
5. Test on Windows and WSL (if applicable)
6. Update this README with adapter purpose and usage
