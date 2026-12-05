.PHONY: install run test bench lint typecheck docker-build docker-run words freeze ci
install:
	python -m pip install -r requirements-dev.txt
	python -m pip install --no-build-isolation --no-deps -e .
run:
	python scripts/run.py run
test:
	python -m pytest --cov=mmagent.strategy --cov=mmagent.sim.orderbook --cov-report=term-missing --cov-fail-under=90
bench:
	python scripts/run.py bench --full
lint:
	python -m ruff check src tests
	python -m ruff format --check src tests
typecheck:
	python -m mypy --strict src
docker-build:
	docker build -t yubi-mm .
docker-run:
	docker run --rm yubi-mm
words:
	python scripts/check_words.py
freeze:
	python scripts/freeze.py
ci: install lint typecheck test run
