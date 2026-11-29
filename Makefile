# Interpreter used by the targets below; override with e.g. `make test PYTHON=.venv/bin/python`.
PYTHON ?= python3

.PHONY: help
# target: help - Display callable targets
help:
	@egrep "^# target:" [Mm]akefile

.PHONY: test
# target: test - Run tests with the current interpreter (pip install pytest django flask)
test:
	DJANGO_SETTINGS_MODULE=jsonrpc.tests.test_backend_django.settings $(PYTHON) -m pytest -q

.PHONY: clean
# target: clean - Display callable targets
clean:
	@rm -rf build dist docs/_build
	@find . -name \*.py[co] -delete
	@find . -name *\__pycache__ -delete

.PHONY: upload
# target: upload - Build sdist and wheel and upload them to PyPI (pip install build twine)
upload: clean
	@$(PYTHON) -c "import build, twine" 2>/dev/null || { \
		echo "build and twine are required: $(PYTHON) -m pip install build twine"; \
		exit 1; }
	$(PYTHON) -m build
	$(PYTHON) -m twine check --strict dist/*
	$(PYTHON) -m twine upload dist/*

.PHONY: serve
# target: serve - server docs
serve:
	python3 -mhttp.server
