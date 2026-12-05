.PHONY: help
# target: help - Display callable targets
help:
	@egrep "^# target:" [Mm]akefile

.PHONY: test
# target: test - Run tests with the current interpreter (pip install pytest django flask)
test:
	DJANGO_SETTINGS_MODULE=jsonrpc.tests.test_backend_django.settings python -m pytest -q

.PHONY: docs
# target: docs - Build the documentation into docs/_build/html (pip install -r docs/requirements.txt)
docs:
	python -m sphinx -W --keep-going -b html docs/source docs/_build/html

.PHONY: clean
# target: clean - Display callable targets
clean:
	@rm -rf build dist docs/_build
	@find . -name \*.py[co] -delete
	@find . -name *\__pycache__ -delete

.PHONY: upload
# target: upload - Build sdist and wheel and upload them to PyPI (pip install build twine)
upload: clean
	python -m build
	python -m twine check --strict dist/*
	python -m twine upload dist/*

.PHONY: serve
# target: serve - server docs
serve:
	python3 -mhttp.server
