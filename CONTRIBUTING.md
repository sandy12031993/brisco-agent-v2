# 🤝 Contributing Guide — Brisco Multi-Agent Framework

Welcome to the **Brisco AI Multi-Agent Framework**!  
This document outlines how to contribute new agents, improve existing ones, and maintain consistent development practices across the project.

---

## 🧱 Project Architecture Overview

Each agent is a **self-contained module** under the `.agent/` directory, with its own configuration, schema validation, and execution modes.  
All agents run inside the **shared Docker container** defined in `.agent/agent-docker`.

.agent/
├── agent-docker/ # Unified runtime environment (PHP, Node, Python)
├── analysis/ # Analysis Agent (completed)
├── planner/ # Task Planner Agent (in progress)
├── migration/ # Migration Agent (upcoming)
├── testing/ # Testing Agent (upcoming)
└── orchestrator/ # Orchestrator Agent (upcoming)

css
Copy code

Each agent folder should contain:

<agent>/
├── agent.config.json
├── commands.yaml
├── schemas/
├── runners/
├── runs/
└── README.md

markdown
Copy code

---

## ⚙️ Local Environment Setup

1. **Requirements**
   - Windows 11 + Docker Desktop (Compose v2)
   - `.agent/agent-docker` container built and running
   - Access to `/core`, `/laravel`, `/vue` mounts

2. **Start the container**
   ```bash
   cd C:\MAMP\htdocs\br\.agent\agent-docker
   docker compose up -d --build
Enter the container

bash
Copy code
docker compose exec agent bash
Verify runtimes

bash
Copy code
php -v
node -v
python3 -V
composer -V
tsc -v
🧩 Adding a New Agent
Follow this pattern when creating a new agent:

Step	Description
1. Scaffold	Create .agent/<name>/ with standard folder structure
2. Configure	Add agent.config.json (tools, profiles, and active mode)
3. Define Schemas	Add JSON Schema definitions under schemas/ for outputs
4. Implement Runners	Add a RUNBOOK.md describing each phase (INIT, EXEC, QA)
5. Test	Run a small task using existing analysis data
6. Document	Write a README specific to the new agent

Example folder:

pgsql
Copy code
.agent/migration/
├── agent.config.json
├── schemas/migration.plan.schema.json
├── runners/RUNBOOK.md
└── runs/.gitkeep
🧠 Agent Design Principles
Self-contained: Each agent can run standalone using data from prior agents.

Schema-driven: All outputs must validate against JSON schemas.

Offline-first: Agents should operate locally (no cloud dependencies).

Deterministic: Re-running the same job should produce identical results.

Human-readable: Always produce Markdown summaries alongside JSON outputs.

Extensible: Agents should expose hooks for the Orchestrator Agent to call.

🧰 Recommended Tools (preinstalled in container)
Category	Tools
PHP	PHPStan, Psalm, Rector, Composer
Node	TypeScript, ESLint
Python	LangChain, OpenAI, Pandas, Requests
Utility	Ripgrep, Git, Curl, Make, Nano

🧪 Testing Your Agent
Use a new jobId for each test:

bash
Copy code
python /agent/<agent-name>/run.py --mode init --job 400
Validate output schemas:

bash
Copy code
python /agent/<agent-name>/run.py --mode qa --job 400
Check run logs:

bash
Copy code
.agent/<agent-name>/runs/<jobId>/logs/analysis.log
.agent/<agent-name>/runs/<jobId>/logs/qa.report.json
📝 Commit & Branching Rules
Type	Branch	Description
main	Stable	Production-ready versions only
dev/<agent>	Development	Ongoing agent work
feature/<task>	Feature	Small improvements or experiments

Commit Message Convention
Use clear, descriptive messages:

pgsql
Copy code
feat(analysis): add artisan route scan for Laravel
fix(planner): correct plan.json schema validation
docs: update contributing guide and index README
🧭 Release Workflow
Finalize agent output schemas.

Validate with multiple test runs.

Update top-level README.md with the new agent link.

Create a pull request → dev/<agent> → main.

After merge, tag version:

bash
Copy code
git tag -a v0.2.0 -m "Add Task Planner Agent"
git push origin v0.2.0
💡 Best Practices
Use relative paths (/agent/...) inside containers.

Keep runs/ folders untracked (.gitignore handles this).

When introducing new analyzers, declare them in agent.config.json and commands.yaml.

Document all input/output schemas — each agent must be introspectable.

Prefer YAML for commands and JSON for outputs.

🔐 Security & Access
Avoid storing any credentials in agent.config.json or .env files.

Use environment variables inside the container for API keys (e.g., OPENAI_API_KEY).

Do not expose /core or /laravel paths to the network.

🧑‍💻 Example Contribution Flow
bash
Copy code
# 1. Create branch
git checkout -b feature/task-planner-agent

# 2. Add new agent folder
mkdir .agent/planner && cd .agent/planner

# 3. Add schema + runner + config
# (see README_TaskPlannerSetup.md for prompts)

# 4. Commit changes
git add .
git commit -m "feat(planner): initial Task Planner Agent scaffold"

# 5. Push branch
git push origin feature/task-planner-agent
📜 License
This repository is proprietary and internal to Brisco AI Systems.
Contributors must have explicit permission before merging or releasing new agents.

Maintainer:
🧑‍💻 Sandeep D.
Framework: Brisco AI Multi-Agent System
Primary Focus: Autonomous code analysis, planning, and migration.