.PHONY: install migrate seed dev-api dev-ui test lint build e2e

PYTHON ?= python

install:
	$(PYTHON) -m pip install -r requirements.txt
	cd frontend && npm install

migrate:
	alembic upgrade head

seed:
	$(PYTHON) scripts/seed_admin.py

dev-api:
	uvicorn fastapi_app:app --host 127.0.0.1 --port 8000 --reload

dev-ui:
	cd frontend && npm run dev

test:
	GOOGLE_API_KEY='' GROQ_API_KEY='' RAG_STORAGE_BACKEND=memory MCP_USE_MOCK=true LITELLM_LOCAL_MODEL_COST_MAP=true $(PYTHON) -m pytest tests -q

lint:
	$(PYTHON) -m ruff check app fastapi_app.py scripts tests

build:
	cd frontend && npm run build

e2e:
	cd frontend && npm run e2e
