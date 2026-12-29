# Rebuild the preprint from the committed results.
#
#   make            # figures + tables + PDF
#   make figures    # vector PDF figures only
#   make tables     # LaTeX tables + inline-number macros only
#   make clean      # remove build products (not the sources)
#
# Every number, table and figure is derived from RESULTS.md, BENCHMARK.md,
# BENCHMARK_GT.json and configs/full.yaml by the scripts in figs/. Re-running
# this after more grid cells land refreshes the whole manuscript.

PY ?= python3
XELATEX ?= xelatex

# figs/ scripts import both `msdata` (a sibling in figs/) and `molsanity` (the
# installed-in-place package at the repo root). Neither is importable from
# this directory, so `make tables` failed with ModuleNotFoundError from the
# moment make_tables.py grew its first `from molsanity...` import -- the
# targets only ever worked when run by hand with PYTHONPATH set. Exported
# rather than inlined per-recipe so every figs/ target gets it.
export PYTHONPATH := $(CURDIR)/figs:$(CURDIR)/..:$(PYTHONPATH)

.PHONY: all figures toc tables supplementary submission submission-files zip pdf si fontcheck macrocheck clean

all: pdf

figures: rqfigures
	$(PY) figs/make_figures.py

# The research-question figures and the protocol illustration. These were not
# build targets at all, so `make pdf` embedded whatever copy was on disk --
# the same fault the TOC graphic had. It matters more here: the protocol
# illustration's four verdicts are computed when it is drawn, so a stale copy
# shows verdicts the caption no longer describes.
#
# The RQ figures read committed artifacts and always rebuild. The protocol
# illustration loads a benchmark through GraphXAI, which a plain checkout does
# not have, so it is best-effort and says loudly when it is skipped rather
# than failing a build a reviewer is running. The committed copy is held to
# the current criteria by
# tests/test_paper_checks.py::test_the_protocol_illustration_uses_the_audit_criteria,
# which checks the payload rather than the dataset, so staleness is caught
# without needing the data.
rqfigures:
	$(PY) figs/make_rq_figures.py
	@$(PY) figs/make_protocol_figure.py; s=$$?; \
	if [ $$s -eq 0 ]; then :; \
	elif [ $$s -eq 77 ]; then \
		echo "  NOTE: protocol illustration not rebuilt (its benchmark and checkpoint are not in this checkout); using the committed copy"; \
	else \
		echo "  ERROR: protocol illustration failed to build (exit $$s)"; \
		exit $$s; \
	fi

# The ACS Table of Contents graphic is the authors' own, drawn by K.I. and
# committed as TIFF; ACS prohibits AI-generated TOC artwork, so this target no
# longer generates it. It verifies the committed artwork instead: present, the
# 3.25 x 1.75 in maximum display area, and 300 dpi or better.
toc:
	$(PY) figs/check_toc_graphic.py

tables:
	$(PY) figs/make_tables.py

supplementary:
	$(PY) make_supplementary.py

# The plain-text abstract pasted into preprint servers and submission
# forms. Generated from abstract.tex so it cannot drift from the PDF.
submission: tables
	$(PY) make_submission_abstract.py

# The upload artefact. `zip` APPENDS to an existing archive, so a rebuilt
# bundle zipped over an old file ships both copies -- which it did: a
# submission zip went out carrying the current reports at the root and a
# stale supplementary/ folder from a previous run beside them. Remove first.
# The journal package: an editable LaTeX source archive for the manuscript
# upload (the form does not accept a PDF), plus numbered BMC additional
# files -- narrative to PDF, data to CSV, as BMC asks.
preprint-updates:
	$(PY) make_preprint_update.py

submission-files: preprint-updates
	$(PY) make_additional_files.py

zip: supplementary
	rm -f molsanity_supplementary.zip
	cd supplementary && zip -q -X -r ../molsanity_supplementary.zip . -x '.*'
	@$(PY) -c "import zipfile;n=zipfile.ZipFile('molsanity_supplementary.zip').namelist();\
assert not any('/' in x for x in n), 'nested paths in the bundle: %s' % n;\
print('  molsanity_supplementary.zip: %d files, flat' % len(n))"

# Three passes, not two. Pass 1 writes the labels, pass 2 resolves them and in
# doing so reflows the floats, which moves the pages some labels point at;
# without pass 3 LaTeX ends on "Label(s) may have changed" and the PDF ships
# stale cross-references. Two passes were enough until the document grew past
# a page boundary, which is exactly the kind of silent drift this build is
# supposed to prevent.
# The Supporting Information, built before the manuscript because main.tex
# reads si.aux through xr-hyper to print S numbers for its SI pointers. Two
# passes: the first writes si.aux, the second resolves the SI's own internal
# references.
si: tables
	$(XELATEX) -interaction=nonstopmode si.tex
	$(XELATEX) -interaction=nonstopmode si.tex

pdf: figures toc tables supplementary submission si
	$(XELATEX) -interaction=nonstopmode main.tex
	$(XELATEX) -interaction=nonstopmode main.tex
	$(XELATEX) -interaction=nonstopmode main.tex
	$(PY) figs/check_macros.py main.log
	$(PY) figs/check_fonts.py main.pdf

# Which macros the prose quotes that the current results do not support.
# Runs against main.log, so build first.
macrocheck:
	$(PY) figs/check_macros.py main.log

# arXiv rejects Type 3 and non-embedded fonts; run this before uploading.
fontcheck:
	$(PY) figs/check_fonts.py main.pdf

clean:
	rm -f main.aux main.log main.out main.toc main.pdf
	rm -f si.aux si.log si.out si.pdf
