.PHONY: pyz test lint clean

# Build a self-contained, install-free executable: a single tdc.pyz that runs
# on a TrueNAS SCALE host with just its stock python3 (no pip, no apt needed).
# tdc is stdlib-only, so nothing else has to be present on the NAS.
pyz:
	find src -type d -name __pycache__ -prune -exec rm -rf {} +
	python3 -m zipapp src -m "tdc.cli:main" -p "/usr/bin/env python3" -o tdc.pyz
	@echo "Built tdc.pyz - copy it to the NAS and run: python3 tdc.pyz --version"

test:
	pytest -v

lint:
	ruff check src/ tests/

clean:
	rm -f tdc.pyz
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
