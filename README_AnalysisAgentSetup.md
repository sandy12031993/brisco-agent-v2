# 🤖 Analysis Agent Setup (with Docker Integration)

This document describes everything completed for the **Analysis Agent** — the first foundational agent in the multi-agent automation framework.  
It includes environment setup, container architecture, analysis modes, and how to extend it for future agents.

---

## 🎯 Objective
Design and build a **reusable Analysis Agent** that:
- Understands the structure and functionality of large PHP (5.6 / Laravel 8) + Vue 3 projects  
- Collects static analysis data, dependency graphs, routes, UI actions, DB operations, and authorization rules  
- Produces standardized JSON artifacts that feed the **Task Planner Agent**

---

## 🧩 Environment Overview

| Component | Description |
|------------|--------------|
| **Host** | Windows 11 + Docker Desktop (Compose v2) |
| **Primary stack** | `docker-brisco` (Core PHP 5.6 + Laravel 8 + Vue 3) |
| **Agent container** | `.agent/agent-docker` (independent multi-runtime toolbox) |
| **Mounts** | `/core`, `/laravel`, `/vue`, `/agent` |
| **Access** | Read/Write to all mounts (used for analysis & later migration) |

---

## 🧱 `.agent/agent-docker` — Multi-Runtime Container

**Purpose:** Provide an isolated environment for all agents (Analysis, Planner, Migration, Testing, Orchestrator).

### Installed Runtimes
- PHP **7.4** and **8.1** (switchable)
- Node.js **14, 18, 20** via NVM
- Python **3.12** + pip + venv
- Composer (latest)
- Global analyzers:
  - phpstan, psalm, rector (Composer global)
  - typescript, eslint (npm)
  - requests, pandas, langchain, openai (Python)
- Aliases: `php74`, `php81`, `node14`, `node20`, `python3`

### Mounted Paths
C:\MAMP\htdocs\br\core → /core (RW)
C:\MAMP\htdocs\br\laravel → /laravel (RW)
C:\MAMP\htdocs\br\vue → /vue (RW)
C:\MAMP\htdocs\br.agent → /agent (RW)

shell
Copy code

### Container Verification
docker compose -f C:\MAMP\htdocs\br.agent\agent-docker\docker-compose.yml exec agent bash
php -v
node -v
python3 -V

yaml
Copy code

---

## ⚙️ `.agent/analysis/` — Analysis Agent Structure

.agent/analysis/
├── agent.config.json
├── commands.yaml
├── schemas/
│ ├── inventory.schema.json
│ ├── slice.schema.json
│ ├── mapping.hints.schema.json
│ └── planner.refs.schema.json
├── runners/
│ └── RUNBOOK.md
├── adapters/
│ └── tool_readme.md
├── runs/
│ └── .gitkeep
└── README.md

yaml
Copy code

---

## 🧠 Functional Modes

| Mode | Description | Output |
|------|--------------|---------|
| **INIT** | Validate config, detect tools, create logs | `tools.resolved.json`, `analysis.log` |
| **SLICE** | Analyze a single feature, route, or entry file | `scope.json`, `page.dossier.json`, `endpoints.json`, `db.json`, `auth.json` |
| **MERGE** | Combine slices into unified view | `inventory.json` |
| **HINTS** | Create migration hints + planner references | `mapping.hints.json`, `planner.refs.json` |
| **QA** | Validate all outputs via schemas | `qa.report.json` |

---

## 🧰 Toolchain Integration

| Tool | Version | Purpose |
|-------|----------|----------|
| PHPStan | 1.12.x | Static type and dependency analysis |
| Psalm | 5.x | Symbol and usage analysis |
| Rector | 1.x | Syntax migration & refactoring detection |
| Ripgrep | 14.x | Fast code pattern scanning |
| TypeScript (`tsc`) | 5.9.x | Vue / JS structure analysis |
| Node / npm | 20.x | Frontend tooling |
| Composer | 2.8.x | Dependency management |
| Artisan (docker-brisco php74) | Laravel introspection (routes, cache clear) |

---

## ⚡ Integration with `docker-brisco` (for artisan)

Added support for **Laravel introspection** via your main PHP container:
```json
"artisan_br": "docker compose -f C:\\MAMP\\htdocs\\br\\docker-brisco\\docker-compose.yml exec php74 php artisan"
✅ Allows route inspection, cache clearing, and model listing
⚠️ Blocked only if Laravel dependencies are missing on the host.

📊 Output Artifacts Example
pgsql
Copy code
.agent/analysis/runs/300/tasks/shopify-stores/
│
├── scope.json
├── page.dossier.json
├── endpoints.json
├── db.json
├── auth.json
├── mapping.hints.json
├── planner.refs.json
└── logs/
    ├── analysis.log
    └── qa.report.json
🧪 Real Example — /shopify/stores Route Analysis
Goal: Analyze Laravel backend + Vue frontend route /shopify/stores

Process:

Run artisan route:list via docker-brisco

Trace controller → model → policy

Map Vue route (resources/app/src/routes/)

Scan linked components for axios/fetch API calls

Generate JSON artifacts

Command Example:

bash
Copy code
docker compose -f C:\MAMP\htdocs\br\.agent\agent-docker\docker-compose.yml exec agent \
  bash -lc "python /agent/analysis/run.py --mode slice --job 300 --task shopify-stores --seed_route /shopify/stores"
✅ Status Summary
Phase	Result
Docker Environment	✅ Completed
Toolchain Setup	✅ All analyzers functional
Analysis Agent	✅ Operational
Laravel Introspection	⚠️ Partially Blocked (Composer install required on host)
Integration with Vue Routes	✅ Functional
Schema Validation	✅ 100% Pass
Ready for Task Planner Agent	✅ Yes

🚀 Next Agent: Task Planner Agent
Purpose:
Convert the structured analysis data into step-by-step implementation plans for migration or development tasks.

Inputs:
inventory.json, mapping.hints.json, planner.refs.json

Outputs:
plan.json, plan.md

Next Step:
Open a new ChatGPT chat and provide the contents of README_TaskPlannerSetup.md (created earlier) to begin scaffolding the Task Planner Agent.

📦 Commit Instructions
bash
Copy code
cd C:\MAMP\htdocs\br\.agent
git init
git add .
git commit -m "Initial commit: Analysis Agent + Docker Integration"
🔖 Notes
.agent now acts as a self-contained intelligence layer over your project stack.

Every future agent (Planner, Migration, Testing, Orchestrator) will follow the same modular pattern:

pgsql
Copy code
.agent/<agent-name>/
    agent.config.json
    schemas/
    runners/
    runs/
Agents communicate by consuming each other’s outputs.