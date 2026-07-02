.PHONY: install install-dev test run clean lint format

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

install-dev:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt
	.venv/bin/pip install -e ".[dev]"

test:
	.venv/bin/python test_proxy.py

run:
	.venv/bin/python proxy.py

clean:
	rm -rf __pycache__ .pytest_cache .ruff_cache .mypy_cache logs/*.log
	rm -rf *.egg-info

lint:
	.venv/bin/python -m py_compile proxy.py test_proxy.py
	@if [ -x .venv/bin/ruff ]; then .venv/bin/ruff check proxy.py test_proxy.py; else echo "ruff not installed; install dev dependencies to run full lint"; fi

format:
	@if [ -x .venv/bin/ruff ]; then .venv/bin/ruff format proxy.py test_proxy.py; else echo "ruff not installed; run 'make install-dev' first"; exit 1; fi
