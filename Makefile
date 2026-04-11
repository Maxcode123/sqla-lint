.PHONY: format lint type-check check build publish

format:
	uv run ruff format src/

lint:
	ruff check --fix src/

type-check:
	uv run ty check src/

check: lint format type-check

build:
	uv build

publish:
	uv publish
