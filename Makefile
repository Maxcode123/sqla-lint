.PHONY: format lint type-check

format:
	uv run ruff format src/

lint:
	ruff check --fix src/

type-check:
	uv run ty check src/

check: lint format type-check
