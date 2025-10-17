.PHONY: help venv install init plan qa test format lint clean

# Default target
help:
	@echo "Task Planner Agent - Available commands:"
	@echo "  make venv       - Create Python virtual environment"
	@echo "  make install    - Install Python dependencies (assumes venv active)"
	@echo "  make init       - Run INIT mode (example)"
	@echo "  make plan       - Run PLAN mode (example)"
	@echo "  make qa         - Run QA mode (example)"
	@echo "  make test       - Run tests (placeholder)"
	@echo "  make format     - Format code with black"
	@echo "  make lint       - Lint code with pylint"
	@echo "  make clean      - Remove Python cache files"
	@echo ""
	@echo "CLI Usage:"
	@echo "  python3 src/main.py init --job <jobId> --task <taskId>"
	@echo "  python3 src/main.py plan --job <jobId> --task <taskId> --feature <route>"
	@echo "  python3 src/main.py qa --job <jobId> --task <taskId>"

# Create virtual environment
venv:
	python3 -m venv .venv

# Install dependencies (assumes venv is active)
install:
	. .venv/bin/activate && pip install -r requirements.txt

# Run INIT mode (example)
init:
	python src/main.py init --job dev --task plan-001

# Run PLAN mode (example)
plan:
	python src/main.py plan --job dev --task plan-001 --feature "/shopify/stores"

# Run QA mode (example)
qa:
	python src/main.py qa --job dev --task plan-001

# Run tests (placeholder for future test suite)
test:
	@echo "Test suite not yet implemented"
	@echo "TODO: Add pytest tests for planner module"

# Format code with black
format:
	@command -v black >/dev/null 2>&1 || { echo "black not installed. Run: pip install black"; exit 1; }
	black src/

# Lint code with pylint
lint:
	@command -v pylint >/dev/null 2>&1 || { echo "pylint not installed. Run: pip install pylint"; exit 1; }
	pylint src/

# Clean Python cache files
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	@echo "Cleaned Python cache files"

# List tasks
list:
	python src/main.py list --job dev

# Show task details
show:
	python src/main.py show --job dev --task plan-001
