"""Default artifact paths must not depend on where the process was started.

The readers took their defaults as ``Path("results") / "artifacts" / ...``,
which is correct only while the process runs from the repository root. The
documented build command is ``make -C paper``, which does not: run that way
every reader found nothing, ``revalidation()`` returned no arms, and
``make_tables.py`` wrote a ``macros.tex`` missing the entire GraphMask
revalidation family. The main PDF then built from a *stale* macros.tex and
looked fine; the flattened-archive compile, which runs after a fresh table
generation, is what finally reported the undefined control sequences.

Nothing raised. The failure mode of a relative default is silence, so it is
pinned from a different working directory here rather than trusted.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

PROBE = """
import json, sys
from molsanity.benchmark.crossed import (CROSSED_ROOT, REVALIDATION_ROOT,
                                         discover_crossed_roots, load_arms,
                                         revalidation, schema_provenance)
from molsanity.benchmark.direction import DIRECTION_ROOT
from molsanity.benchmark.selection import SEED_VARIANCE
from molsanity.benchmark.audit_report import RESULTS
print(json.dumps({
    "crossed_root": str(CROSSED_ROOT),
    "crossed_root_abs": CROSSED_ROOT.is_absolute(),
    "n_crossed_arms": len(list(discover_crossed_roots())),
    "n_cells": len(load_arms()),
    "reval_arms": sorted(revalidation()["arms"]),
    "n_schema_arms": len(schema_provenance()),
    "all_absolute": all(p.is_absolute() for p in
                        (CROSSED_ROOT, REVALIDATION_ROOT, DIRECTION_ROOT,
                         SEED_VARIANCE, RESULTS)),
}))
"""


def _probe(cwd: Path) -> dict:
    import json

    env = dict(os.environ, PYTHONPATH=str(ROOT))
    r = subprocess.run([sys.executable, "-c", PROBE], cwd=cwd, env=env,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_the_readers_find_the_same_artifacts_from_any_directory(tmp_path):
    """Three working directories, one answer."""
    if not (ROOT / "results" / "artifacts").is_dir():
        pytest.skip("no committed artifacts in this checkout")
    here = _probe(ROOT)
    assert here["all_absolute"], (
        "a default artifact path is relative, so it resolves against the "
        "working directory: " + here["crossed_root"])
    for other in (ROOT / "paper", tmp_path):
        got = _probe(other)
        assert got == here, (
            f"reading from {other} gives a different answer than reading "
            f"from the repository root; the defaults are cwd-relative again")


def test_the_revalidation_family_survives_a_build_from_the_paper_directory():
    """The specific consequence that shipped: an empty revalidation.

    Asserted separately from the equality above because this is the one that
    silently emptied a family of macros the prose quotes -- had the arms list
    simply been shorter, the equality test would still have caught it, but
    this names what to look at.
    """
    if not (ROOT / "results" / "artifacts" / "gm_revalidation").is_dir():
        pytest.skip("no revalidation artifacts in this checkout")
    got = _probe(ROOT / "paper")
    assert got["reval_arms"], (
        "revalidation() reports no arms when run from paper/, which is how "
        "`make -C paper` runs it")
    assert got["n_crossed_arms"] >= 1 and got["n_cells"] >= 1
