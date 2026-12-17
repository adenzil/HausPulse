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
.PHONY: browser latency links
browser: build
	$(PY) scripts/browser.py
latency: build
	$(PY) scripts/latency.py
links:
	@$(PY) -c 'from scripts.seed import links,json,os; [print(k,os.environ["APP_ORIGIN"]+"/report#invite="+v) for k,v in json.loads(links.read_text()).items()]'
.PHONY: evaluate vector-smoke
evaluate:
	$(PY) scripts/evaluate.py
vector-smoke:
	$(PY) scripts/vector_smoke.py
.PHONY: vector-browser
vector-browser: build vector-smoke
	$(PY) scripts/browser.py --vector
