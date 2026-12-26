# One-command local workflow. Requires Python 3.12+ and Node 20+.
#   make dev    -> installs everything on first run, then starts API + web app

PYTHON ?= python3
VENV   := backend/.venv
PY     := $(VENV)/bin/python
NPM    := npm --prefix frontend

.PHONY: dev setup backend-setup frontend-setup api web test test-backend test-frontend \
        lint e2e screenshots clean

dev: setup ## Start Django (:8000) and Vite (:5173) together; Ctrl-C stops both
	@./scripts/dev.sh

setup: backend-setup frontend-setup

backend-setup: $(VENV)/.installed
$(VENV)/.installed: backend/requirements.txt backend/requirements-dev.txt
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --quiet --upgrade pip
	$(PY) -m pip install --quiet -r backend/requirements-dev.txt
	cd backend && .venv/bin/python manage.py migrate --verbosity 0 && .venv/bin/python manage.py createcachetable
	@touch $@

frontend-setup: frontend/node_modules/.installed
frontend/node_modules/.installed: frontend/package-lock.json
	$(NPM) ci --silent
	@touch $@

api: backend-setup
	cd backend && .venv/bin/python manage.py runserver 127.0.0.1:8000

web: frontend-setup
	$(NPM) run dev

test: test-backend test-frontend ## Unit + integration tests (no network)

test-backend: backend-setup
	cd backend && .venv/bin/pytest --cov --cov-report=term-missing:skip-covered

test-frontend: frontend-setup
	$(NPM) run test

lint: setup
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check .
	$(NPM) run lint && $(NPM) run typecheck && $(NPM) run format:check

e2e: ## Full-stack browser tests against the real APIs (run `make dev` first)
	cd backend && .venv/bin/pytest -m live -q
	$(NPM) run e2e

screenshots: ## Regenerate docs/screenshots (run `make dev` first)
	$(NPM) run screenshots

clean:
	rm -rf $(VENV) frontend/node_modules frontend/dist backend/db.sqlite3
