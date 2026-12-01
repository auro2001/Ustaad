# Unix/macOS/Git-Bash helpers. On Windows PowerShell use the commands in README.md.
PY ?= .venv/bin/python
ifeq ($(OS),Windows_NT)
PY = .venv/Scripts/python
endif

.PHONY: install test seed dev mock web build eval-offline eval-mock eval-live docker

install:
	python -m venv .venv
	$(PY) -m pip install -r backend/requirements-dev.txt
	cd frontend && npm ci

test:
	cd backend && ../$(PY) -m pytest
	cd frontend && npx tsc -b

seed:
	cd backend && ../$(PY) -m app.kg.ingest --no-llm --reset

dev:
	cd backend && ../$(PY) -m app --reload

mock:
	cd backend && ../$(PY) -m app --mock --reload

web:
	cd frontend && npm run dev

build:
	cd frontend && npm run build

eval-offline:
	$(PY) eval/run_eval.py --offline

eval-mock:
	$(PY) eval/run_eval.py --mock

eval-live:
	$(PY) eval/run_eval.py --live

docker:
	docker build -f backend/Dockerfile -t ustaad .
