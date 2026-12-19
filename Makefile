.PHONY: install install-graph test smoke all clean lint paper consensus-gate \
	consensus-census selection-rerun

PY ?= python

install:
	pip install -e ".[dev]"

install-graph:
	pip install torch --index-url https://download.pytorch.org/whl/cpu
	pip install -e ".[dev]"
	pip install torch-geometric captum rdkit

test:
	pytest -q

smoke:
	$(PY) -m molsanity.run_all --config configs/smoke.yaml

all:
	$(PY) -m molsanity.run_all --config configs/full.yaml

paper:
	$(MAKE) -C paper

# Are the attributor arms of each block comparable -- same molecules, same
# model? `make all` runs this itself and logs the answer; this target is for
# checking a records root that was produced elsewhere, before trusting any
# within-block number computed from it. ROOT overrides the default.
ROOT ?= artifacts/audit
consensus-gate:
	$(PY) -m molsanity.audit.consensus_gate $(ROOT) --strict

# The same check over every committed records root, written to the report the
# manuscript's macros are generated from. Not --strict: two arms are known to
# fail and are disclosed, so this target regenerates the record of that rather
# than refusing to.
consensus-census:
	$(PY) -m molsanity.audit.consensus_gate results/artifacts --census \
		--out results/CONSENSUS_GATE.md

# The selection test asked once per checkpoint rather than once per cell, over
# the three-seed re-run root. Reports to its own file: this root is deliberately
# NOT the one msdata reads, so nothing here can move a manuscript number.
selection-rerun:
	PYTHONPATH=paper/figs:. $(PY) scripts/selection_rerun.py \
		--out results/SELECTION_RERUN.md

lint:
	ruff check molsanity tests || true

clean:
	rm -rf artifacts/* logs/* .pytest_cache
