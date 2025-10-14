# 🤖 Multi-Agent Automation Framework — Brisco AI

A modular, Docker-based framework designed to **analyze**, **plan**, **migrate**, and **validate** large multi-stack codebases  
(Core PHP 5.6, Laravel 8, Vue 3, Node 14+) using autonomous AI agents.

---

## 🧱 Overview

Each agent lives under `.agent/<agent-name>/` and operates **independently** inside the shared  
`.agent/agent-docker` container. Agents communicate by consuming each other’s JSON outputs, forming a full AI-assisted DevOps pipeline.

Core PHP (legacy)
│
▼
[Analysis Agent] → [Task Planner Agent] → [Migration Agent] → [Testing Agent]
│ │
└──────────────→ [Orchestrator Agent] ←──────────┘

markdown
Copy code

---

## 🧩 Current Agents

| Agent | Status | Purpose | Docs |
|--------|---------|----------|------|
| 🧠 **Analysis Agent** | ✅ Completed | Analyzes legacy & new codebases, generates inventories and mapping hints | [README_AnalysisAgentSetup.md](./README_AnalysisAgentSetup.md) |
| 🧮 **Task Planner Agent** | 🚧 Next | Converts analysis data into step-by-step implementation/migration plans | [README_TaskPlannerSetup.md](./README_TaskPlannerSetup.md) |
| 🧰 **Migration Agent** | ⏳ Planned | Executes migration steps, creates Laravel/Vue equivalents |
| 🧪 **Testing Agent** | ⏳ Planned | Validates code output and regression tests |
| 🧬 **Orchestrator Agent** | ⏳ Planned | Coordinates execution between all agents |

---

## ⚙️ Runtime Environment

**Container:** `.agent/agent-docker`  
**Service Name:** `agent`

Installed Runtimes & Tools:
- PHP **7.4**, **8.1**, Composer, PHPStan, Psalm, Rector  
- Node.js **14**, **18**, **20**, TypeScript, ESLint  
- Python **3.12**, pip, LangChain, OpenAI  
- Ripgrep (code search), Git, Curl, Make, Nano  
- Laravel Artisan (via `docker-brisco` php74 container)

**Mounted Paths**
C:\MAMP\htdocs\br\core → /core
C:\MAMP\htdocs\br\laravel → /laravel
C:\MAMP\htdocs\br\vue → /vue
C:\MAMP\htdocs\br.agent → /agent

yaml
Copy code

---

## 🧠 How It Works

| Phase | Description | Responsible Agent |
|--------|--------------|-------------------|
| **1. Analysis** | Scans codebases, routes, DB queries, and UI | Analysis Agent |
| **2. Planning** | Generates step-by-step migration or feature plans | Task Planner Agent |
| **3. Migration** | Applies transformations, generates new code | Migration Agent |
| **4. Testing** | Validates migrated functionality | Testing Agent |
| **5. Orchestration** | Coordinates and supervises all other agents | Orchestrator Agent |

---

## 🚀 Run Examples

**Initialize the Agent Container**
```bash
cd C:\MAMP\htdocs\br\.agent\agent-docker
docker compose up -d --build
Run the Analysis Agent

bash
Copy code
docker compose -f agent-docker/docker-compose.yml exec agent \
  bash -lc "python /agent/analysis/run.py --mode slice --job 300 --task shopify-stores --seed_route /shopify/stores"
Check Results

pgsql
Copy code
.agent/analysis/runs/<jobId>/tasks/<taskId>/
    ├── scope.json
    ├── endpoints.json
    ├── mapping.hints.json
    └── planner.refs.json
📚 Documentation Index
Document	Purpose
README_AnalysisAgentSetup.md	Full walkthrough of Analysis Agent + Docker setup
README_TaskPlannerSetup.md	Instructions to create Task Planner Agent
.gitignore	Clean repo tracking (ignores runs, logs, caches, and vendors)

🧩 Repository Structure
bash
Copy code
.agent/
├── agent-docker/                # Multi-runtime container
│   ├── Dockerfile
│   └── docker-compose.yml
│
├── analysis/                    # Completed Analysis Agent
│   ├── agent.config.json
│   ├── commands.yaml
│   ├── schemas/
│   ├── runners/
│   └── runs/
│
├── planner/                     # Next: Task Planner Agent (to be created)
│   └── runs/
│
├── README.md                    # (This file)
├── README_AnalysisAgentSetup.md # Full Analysis Agent docs
├── README_TaskPlannerSetup.md   # Next agent setup instructions
└── .gitignore  