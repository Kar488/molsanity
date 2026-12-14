"""Adding a statistic must invalidate the cells that never computed it.

A cell's ``.done`` marker hashes its *config*. Adding a metric does not change
the config, so a resumed sweep takes a cache hit on every existing cell, never
runs the new statistic, leaves its column blank, and logs "done, 0 failed".
The table then looks complete and is not, and nothing anywhere fails.

Confirmed by running: a second invocation into the same output directory
reported "cache hit — skipping" for every cell. ``AUDIT_SCHEMA_VERSION`` is
part of the hashed config so that it cannot.
"""
from __future__ import annotations

import pytest

from molsanity.run_all import (AUDIT_SCHEMA_VERSION, SCAFFOLD_SPLIT_VERSION,
                               stage_config)

CELL = {"dataset": "MUTAG", "backbone": "GINE", "attributor": "Saliency"}
CFG = {"model": {"hidden_channels": 8}, "train": {"lr": 1e-3},
       "budget": {"epochs": 5}}


def test_the_audit_schema_version_is_part_of_the_cache_key():
    cfg = stage_config(CELL, "scaffold", CFG, seed=0)
    assert cfg.get("audit_schema") == AUDIT_SCHEMA_VERSION, (
        "the schema version is absent from the hashed config, so adding a "
        "statistic will not invalidate cells computed without it")


def test_bumping_the_schema_changes_the_hash():
    """The property that matters, checked rather than assumed."""
    from molsanity.utils import hash_config

    base = stage_config(CELL, "scaffold", CFG, seed=0)
    bumped = {**base, "audit_schema": base["audit_schema"] + 1}
    assert hash_config(base) != hash_config(bumped), (
        "a schema bump leaves the hash unchanged, so cached cells survive it")


def test_it_applies_to_random_splits_too():
    """The split version is scoped to scaffold cells; this must not be.

    A new statistic is computed on every cell regardless of how it was split,
    so scoping this the same way would leave the random arm stale.
    """
    rnd = stage_config(CELL, "random", CFG, seed=0)
    assert "audit_schema" in rnd
    assert "split_version" not in rnd, (
        "split_version is deliberately scaffold-only; if that changed, "
        "re-read why before copying the pattern")


def test_the_split_version_still_scopes_to_scaffold():
    """Guards the existing behaviour the new field sits beside."""
    sc = stage_config(CELL, "scaffold", CFG, seed=0)
    assert sc["split_version"] == SCAFFOLD_SPLIT_VERSION


def test_changing_the_train_fraction_invalidates_the_cells():
    """The split-sensitivity run would otherwise answer itself with old cells.

    ``split`` in the key is the kind of partition, "scaffold" or "random",
    not its proportions. Reviewer 1 asks for the shift contrast repeated at
    further train fractions; without the fractions in the key, a run at 0.8
    reuses every cell computed at 0.6 and reports them as a new result.
    """
    from molsanity.utils import hash_config

    def cfg(frac):
        return {**CFG, "split": {"kind": "scaffold", "frac_train": frac,
                                 "frac_val": 0.1}}

    hashes = {hash_config(stage_config(CELL, "scaffold", cfg(f), seed=0))
              for f in (0.5, 0.6, 0.8)}
    assert len(hashes) == 3, f"train fractions collide in the cache key: {hashes}"


def test_a_config_without_split_fractions_still_hashes():
    """Older configs omit them; they must not raise or silently differ."""
    from molsanity.utils import hash_config

    assert hash_config(stage_config(CELL, "scaffold", CFG, seed=0))


def test_seed_is_in_the_cache_key():
    """Two seeds of one cell must not share a marker."""
    from molsanity.utils import hash_config

    a = stage_config(CELL, "scaffold", CFG, seed=0)
    b = stage_config(CELL, "scaffold", CFG, seed=1)
    assert hash_config(a) != hash_config(b)
