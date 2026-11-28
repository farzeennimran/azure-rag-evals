PY   := .venv/bin/python
TAG  ?= $(shell git rev-parse --short HEAD 2>/dev/null || echo dev)
TF   := terraform -chdir=infra

.DEFAULT_GOAL := help
.PHONY: help install test lint fmt run ingest ingest-dry eval eval-fast \
        infra-init infra-plan infra-apply infra-destroy env image

help: ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

# ── Local development ───────────────────────────────────────────────────────

install: ## Create .venv and install with dev tools
	python3 -m venv .venv
	$(PY) -m pip install -q -e ".[dev]"

test: ## Run unit tests (offline)
	$(PY) -m pytest -q

lint: ## Lint and check formatting
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

fmt: ## Auto-format code and Terraform
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .
	-terraform fmt -recursive infra

run: ## Run the API locally on :8000 (needs .env)
	$(PY) -m uvicorn rag.api:app --reload --port 8000

# ── RAG workflow ────────────────────────────────────────────────────────────

ingest-dry: ## Chunk the sample corpus and print stats (no Azure)
	$(PY) -m rag.ingest data/sample --dry-run

ingest: ## Chunk, embed and index the sample corpus
	$(PY) -m rag.ingest data/sample --recreate

eval: ## Compare all retrieval configs with the LLM judge
	$(PY) -m rag.evaluation.runner --config eval/configs.yaml --gate

eval-fast: ## Retrieval and citation metrics only (no judge)
	$(PY) -m rag.evaluation.runner --config eval/configs.yaml --no-judge

# ── Infrastructure ──────────────────────────────────────────────────────────

infra-init: ## terraform init
	$(TF) init

infra-plan: infra-init ## terraform plan (IMAGE=... to include the Container App)
	$(TF) plan $(if $(IMAGE),-var container_image=$(IMAGE))

infra-apply: infra-init ## terraform apply (IMAGE=... to include the Container App)
	$(TF) apply $(if $(IMAGE),-var container_image=$(IMAGE))

infra-destroy: ## Tear everything down
	$(TF) destroy

env: ## Write .env from Terraform outputs
	@{ \
	  echo "AZURE_OPENAI_ENDPOINT=$$($(TF) output -raw openai_endpoint)"; \
	  echo "AZURE_SEARCH_ENDPOINT=$$($(TF) output -raw search_endpoint)"; \
	  echo "CHAT_DEPLOYMENT=$$($(TF) output -raw chat_deployment)"; \
	  echo "EMBEDDING_DEPLOYMENT=$$($(TF) output -raw embedding_deployment)"; \
	} > .env && echo "wrote .env"

image: ## Build the API image in ACR (no local Docker needed)
	az acr build --registry "$$($(TF) output -raw acr_name)" --image rag-api:$(TAG) .
	@echo "image: $$($(TF) output -raw acr_login_server)/rag-api:$(TAG)"
