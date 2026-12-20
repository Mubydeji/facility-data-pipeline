# One command builds everything:  make all
# It makes a virtual environment, generates the made-up data, builds the tables, runs every
# data test and prints a report. RAW_DIR and DB can be changed (the tests use temporary ones).
SHELL := /bin/bash
VENV := .venv
PY := $(VENV)/bin/python
RAW_DIR ?= $(CURDIR)/data/raw
DB ?= $(CURDIR)/data/pipeline.duckdb
DBT := env RAW_DIR=$(RAW_DIR) PIPELINE_DB=$(DB) DBT_SEND_ANONYMOUS_USAGE_STATS=false \
	$(VENV)/bin/dbt

.PHONY: all venv generate build report lint test clean

all: generate build report

venv: $(VENV)/.installed

$(VENV)/.installed: requirements.lock
	python3 -m venv $(VENV)
	$(VENV)/bin/pip install --quiet -r requirements.lock
	touch $@

generate: venv
	$(PY) -m generator.generate --out $(RAW_DIR)

build: venv
	rm -f $(DB)
	$(DBT) build --project-dir dbt --profiles-dir dbt

report: venv
	$(PY) scripts/report.py --db $(DB) --raw $(RAW_DIR) --out outputs/report.md

lint: venv
	$(VENV)/bin/ruff check .

test: lint
	$(PY) -m pytest -q

clean:
	rm -rf data/raw data/pipeline.duckdb dbt/target dbt/logs
