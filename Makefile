.PHONY: install dev-install lint format test eval run-cli run-web run-server tf-validate clean

install:
	uv sync

dev-install:
	uv sync --extra dev --extra eval

lint:
	uv run ruff check eco_arch_agent tests

format:
	uv run ruff format eco_arch_agent tests

test:
	uv run pytest -m "not eval" -v

eval:
	uv run pytest tests/evals -m eval -v

adk-eval:
	uv run adk eval eco_arch_agent tests/evals/eco_arch.evalset.json \
		--config_file_path=tests/evals/test_config.json \
		--print_detailed_results

run-cli:
	uv run python -m eco_arch_agent.cli

run-web:
	uv run adk web .

run-server:
	uv run uvicorn eco_arch_agent.server:fastapi_app --host 0.0.0.0 --port 8080 --reload

tf-validate:
	cd deployment/terraform && terraform init -backend=false && terraform validate

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache data exports
