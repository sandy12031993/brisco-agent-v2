# .agent Toolbox Container

A reusable, standalone container for running AI agents, analyzers, and scripts against your existing projects — **without modifying them**.

## What’s inside

* **Ubuntu 24.04**
* **PHP 7.4 & 8.1** (default `php` → 8.1)
* **Composer** (latest)
* **Node.js 14, 18, 20 via NVM** (default `node` → 20)
* **Python 3.12** with a dedicated **virtualenv** at `/opt/agent-venv`
* Global analyzers & libs:

  * PHP: `phpstan`, `psalm`, `rector`
  * Node: `typescript (tsc)`, `eslint`
  * Python (venv): `requests`, `beautifulsoup4`, `lxml`, `pandas`, `tiktoken`, `openai`, `langchain`
* Aliases:

  * `php74`, `php81`
  * `node14`, `node18`, `node20`
  * `ll` (pretty `ls -la`)

---

## Host folder layout

```
C:\MAMP\htdocs\br\
  ├─ core\
  ├─ laravel\
  ├─ vue\
  ├─ .agent\                # your agent code/scripts
  │   └─ agent-docker\      # container setup (this folder)
  │       ├─ Dockerfile
  │       ├─ docker-compose.yml
  │       ├─ .env.example
  │       └─ README.md
```

**Volume mappings (from `.agent/agent-docker`):**

* `../`           → `/agent`   (rw)  ← maps the `.agent` folder
* `../../core`    → `/core`    (ro)
* `../../laravel` → `/laravel` (ro)
* `../../vue`     → `/vue`     (ro)

> Read-only on your app folders ensures analyzers can read but **not write** to them.

---

## Setup

1. **Create `.env`**

```powershell
cd C:\MAMP\htdocs\br\.agent\agent-docker
copy .env.example .env
```

Fill in any keys you need (e.g., `OPENAI_API_KEY`, `GEMINI_API_KEY`, etc.).

2. **Build & start**

```powershell
docker compose up -d --build
```

3. **Open a shell**

```powershell
docker compose exec agent bash
```

You’ll land in `/agent`.

---

## Sanity checks (inside the container)

```bash
# PHP
php -v
php74 -v
php81 -v
composer --version

# Node
node -v && npm -v
node14 -v
node18 -v
node20 -v
tsc -v
eslint -v

# Python (venv is default)
python --version
pip list | grep -E 'requests|beautifulsoup4|lxml|pandas|tiktoken|openai|langchain'
```

---

## Switching runtimes

**PHP**

```bash
php      # -> 8.1 (default)
php74    # explicitly 7.4
php81    # explicitly 8.1

# Optional: flip default "php" for this container session
update-alternatives --set php /usr/bin/php7.4
# or
update-alternatives --set php /usr/bin/php8.1
```

**Node**

```bash
node14 -v
node18 -v
node20 -v

# Or temporarily switch for current shell:
. /etc/profile.d/nvm.sh && nvm use 18
node -v
```

**Python**

* A dedicated venv at `/opt/agent-venv` is active by default via `PATH`/`VIRTUAL_ENV`.
* Use `pip` normally (installs into that venv).

---

## Analyzer examples

```bash
# PHPStan on Laravel (read-only)
cd /laravel
phpstan analyse app --memory-limit=1G

# Psalm — if it needs to write config, run in /agent and point to code in /core or /laravel
cd /agent
psalm --init
# then configure paths to /core or /laravel in the generated psalm.xml

# Rector dry-run (safe)
cd /vue
rector process --dry-run

# TypeScript build
cd /vue
tsc -p tsconfig.json

# Quick Python check
python - << 'PY'
import requests, bs4, pandas as pd
print("OK: requests/bs4/pandas ready")
PY
```

> Need to generate config files (`psalm.xml`, `phpstan.neon`, etc.)? Create them in **/agent** (writeable) and reference your code at `/core`, `/laravel`, `/vue`.

---

## Add more tools

**Composer (PHP 8.1 runtime)**

```bash
composer global require phpunit/phpunit:^10
```

**Node (install under Node 20 by default)**

```bash
. /etc/profile.d/nvm.sh && nvm use 20 && npm i -g prettier @types/node
```

**Python**

```bash
pip install playwright pytest rich
```

---

## Optional: docker.sock (spawn sibling containers)

If you want agents to run Docker tasks, uncomment in `docker-compose.yml`:

```yaml
# - /var/run/docker.sock:/var/run/docker.sock
```

> **Security note:** gives the container control over the Docker host.

---

## Optional: talk to `docker-brisco` services

If your main stack uses an external network (e.g., `brisco_net`), attach:

```yaml
# docker-compose.yml (agent)
# networks:
#   - brisco_net

# networks:
#   brisco_net:
#     external: true
```

Then recreate the container.

---

## Verify read-only mounts

```bash
cd /core && touch should_fail.txt      # expect: Read-only file system
cd /laravel && touch should_fail.txt
cd /vue && touch should_fail.txt

cd /agent && touch ok.txt && ls -la    # should succeed
```

---

## Troubleshooting

**Docker Hub 401 / rate limit while pulling images**

```powershell
docker login
docker pull ubuntu:24.04
```

**Composer “Timezone database is corrupt” during build**
Already handled by:

* Installing `tzdata`, setting system TZ, writing `date.timezone` INI for PHP 7.4/8.1
* Using `php -d date.timezone=${TZ} /usr/local/bin/composer --version`

**Python PEP 668 (externally managed environment)**
Already handled by:

* Installing packages in `/opt/agent-venv` and exporting that venv via `PATH`.

---

## Clean up

```powershell
docker compose down -v
```

---

### TL;DR

```powershell
cd C:\MAMP\htdocs\br\.agent\agent-docker
copy .env.example .env
docker compose up -d --build
docker compose exec agent bash
```
