PYTHON ?= $(shell command -v python3.12 || command -v python3)
VENV := .venv

.PHONY: eval gate

$(VENV)/.installed: evals/requirements.txt
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install -q -r evals/requirements.txt
	@touch $@

eval: $(VENV)/.installed
	$(VENV)/bin/python -m evals.run

gate: $(VENV)/.installed
	$(VENV)/bin/python -m evals.gate
