.PHONY: dev-infra dev-infra-down api-install web-install migrate api web worker test lint

dev-infra:
	docker compose --env-file .env -f infra/docker-compose.dev.yml up -d --wait

dev-infra-down:
	docker compose --env-file .env -f infra/docker-compose.dev.yml down

api-install:
	cd apps/api && uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev]"

web-install:
	cd apps/web && npm install

migrate:
	cd apps/api && .venv/bin/alembic upgrade head

api:
	cd apps/api && .venv/bin/uvicorn smartresume.main:app --reload --host 0.0.0.0 --port 8000

web:
	cd apps/web && npm run dev

worker:
	cd apps/workers && PYTHONPATH=../api/src ../api/.venv/bin/arq worker.WorkerSettings

test:
	cd apps/api && .venv/bin/pytest -q

lint:
	cd apps/api && .venv/bin/ruff check src tests
