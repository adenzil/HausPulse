export PYTHONPATH=apps/api:.
PY=uv run --frozen python
WEB=npm --prefix apps/web
COMPOSE=docker compose -f infra/compose.yaml
.PHONY: bootstrap db-up seed dev test lint build demo stop reset-demo types
bootstrap:
	uv sync --frozen
	$(PY) scripts/bootstrap.py
	$(WEB) ci
db-up:
	$(COMPOSE) up -d
	$(PY) scripts/primary.py
seed:
	$(PY) scripts/seed.py
dev:
	$(PY) scripts/dev.py
types:
	mkdir -p .local
	$(PY) -c 'from app.main import app; import json; json.dump(app.openapi(),open(".local/api.json","w"))'
	$(WEB) run types
test:
	uv run --frozen pytest -q
lint:
	uv run --frozen ruff check apps/api scripts
	$(WEB) run lint
build: types
	$(WEB) run build
demo:
	$(PY) scripts/demo.py
reset-demo:
	$(PY) scripts/reset.py
stop:
	$(PY) scripts/dev.py --stop
	$(COMPOSE) stop
.PHONY: browser audience-browser audience-dev latency links
browser: build
	$(PY) scripts/browser.py
audience-browser: build
	$(PY) scripts/audience_browser.py
audience-dev: build
	$(PY) scripts/audience_dev.py
latency: build
	$(PY) scripts/latency.py
links:
	@$(PY) scripts/seed.py --links
.PHONY: evaluate evaluate-atlas evaluate-atlas-local vector-smoke
evaluate:
	$(PY) scripts/evaluate.py
evaluate-atlas:
	$(PY) scripts/evaluate.py --atlas
evaluate-atlas-local:
	$(PY) scripts/evaluate.py --atlas-local
vector-smoke:
	$(PY) scripts/vector_smoke.py
.PHONY: vector-browser
vector-browser: build vector-smoke
	$(PY) scripts/browser.py --vector
