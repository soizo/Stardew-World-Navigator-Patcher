.PHONY: check test help

help:
	@echo "make check  - validate tracked JSON/JSONC assets and bridge package"
	@echo "make test   - run the Python test suite"

check:
	python3 -m unittest discover -s tests -v

test: check
