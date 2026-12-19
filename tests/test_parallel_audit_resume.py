"""A cell interrupted mid-audit must resume to the same records, byte for byte.

Running under a two-hour wall-clock limit, a SubgraphX cell that takes about
45 minutes loses everything if it is killed at minute 44: records were only
persisted once every molecule was in. One measured chunk spent 37 of its 120
minutes on a cell that was killed seconds from finishing and wrote nothing.

Resumption is only safe because of the property the parallel path already
rests on, stated at the top of ``molsanity/audit/parallel.py``: every
attributor seeds per molecule (``seed + graph_id``), so a molecule's record
does not depend on how many molecules preceded it, on which worker took it, or
on whether it was computed in this process at all. These tests check the
consequence of that property rather than restating it -- a resumed cell is
compared with an uninterrupted one field by field -- and check the guards that
keep a *foreign* partial result from ever being read back as a real one.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torch_geometric")

from molsanity.audit.parallel import (  # noqa: E402
    _cache_dir_is_for,
    _cache_read,
    parallel_audit,
)


def _fixture(n: int = 8):
    """A small real cell: real backbone, real attributor, real audit."""
    from molsanity.attributors import build_attributor
    from molsanity.audit.occlusion import dataset_feature_mean
    from molsanity.data.synthetic import generate_synth_motifs
    from molsanity.models import build_backbone

    graphs = list(generate_synth_motifs(num_graphs=n + 4, num_nodes=12, seed=0))
    model = build_backbone("GINE", graphs[0],
                           {"hidden_channels": 16, "num_layers": 2,
                            "task": "graph-classification", "out_channels": 2})
    model.eval()
    baseline = dataset_feature_mean(graphs, list(range(n, n + 4)))

    def attributor():
        a = build_attributor("IntegratedGradients", model,
                             task="graph-classification", ig_steps=8)
        a.edge_dim = graphs[0].edge_attr.size(1)
        return a

    def run(indices, cache_dir=None, cache_key=None, workers=2):
        return parallel_audit(
            attributor=attributor(), dataset=graphs, indices=indices,
            workers=workers, model=model, dataset_name="SynthMotifs",
            temperature=1.0, task="graph-classification",
            occ_baseline=baseline, early_attr=None,
            cache_dir=cache_dir, cache_key=cache_key)

    return graphs, run, list(range(n))


def _same(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return (math.isnan(a) and math.isnan(b)) or a == b
    return a == b


def _diff(xs, ys) -> list:
    out = []
    for k, (x, y) in enumerate(zip(xs, ys)):
        dx, dy = asdict(x), asdict(y)
        assert dx.keys() == dy.keys()
        out += [(k, f) for f in dx if not _same(dx[f], dy[f])]
    return out


KEY = {"cell_id": "X__GINE__IntegratedGradients__random", "seed": 0,
       "attributor": "IntegratedGradients", "ckpt": "gine_abc.pt",
       "early_ckpt": None, "schema": 6}


# ------------------------------------------------------- the central claim ---
def test_a_cell_resumed_from_a_partial_audit_is_identical_to_an_unbroken_one(
        tmp_path):
    """Kill a cell after some molecules, resume it, compare every field.

    The interruption is simulated the way it actually happens: the cache holds
    the molecules that finished, and the process that would have finished the
    rest is gone. Nothing else is carried over.
    """
    _, run, idx = _fixture()
    whole, _ = run(idx)

    # A first attempt that "died" having recorded all but the last three.
    cache = tmp_path / ".partial"
    partial, _ = run(idx[:-3], cache_dir=cache, cache_key=KEY)
    recorded = sorted(int(p.stem) for p in cache.glob("[0-9]*.json"))
    assert recorded, "the interrupted attempt recorded nothing to resume from"

    # The resumed attempt covers the whole cell and must recompute only what
    # the first one did not reach.
    resumed, first = run(idx, cache_dir=cache, cache_key=KEY)
    assert first is not None, "the case-study figure still needs an attribution"
    assert not _diff(whole, resumed), _diff(whole, resumed)[:5]
    assert len(resumed) == len(whole) == len(idx)
    del partial


def test_the_first_molecule_is_recomputed_so_the_case_study_figure_survives(
        tmp_path):
    """``indices[0]`` is never served from the cache.

    Only a live run yields an attribution object, and the caller draws its
    case-study molecule from the first one. A cache that served it would
    resume a cell into a missing figure.
    """
    _, run, idx = _fixture()
    cache = tmp_path / ".partial"
    run(idx, cache_dir=cache, cache_key=KEY)
    assert (cache / f"{idx[1]}.json").exists()
    served = _cache_read(cache, KEY, idx, skip=idx[0])
    assert idx[0] not in served
    assert set(served) == set(idx[1:])


# ------------------------------------------------------------- the guards ---
def test_a_cache_from_another_checkpoint_is_discarded_not_read(tmp_path):
    """The hazard this guard exists for would be silent.

    A record is a function of the molecule *and* the checkpoint that explained
    it. Resuming against a different checkpoint would mix two models' records
    into one cell and report it as one model's, with nothing in the output to
    show for it.
    """
    _, run, idx = _fixture()
    cache = tmp_path / ".partial"
    run(idx, cache_dir=cache, cache_key=KEY)
    assert (cache / "key.json").exists()

    other = dict(KEY, ckpt="gine_different.pt")
    assert not _cache_dir_is_for(cache, other)
    assert _cache_read(cache, other, idx, skip=idx[0]) == {}
    # And it is removed, so the next attempt cannot read it either.
    assert not cache.exists()


def test_an_early_checkpoint_appearing_invalidates_the_cache(tmp_path):
    """``stability`` is measured against the early checkpoint.

    A record computed before one existed carries a different value for that
    field, so the key names it and a change must not be reusable.
    """
    _, run, idx = _fixture()
    cache = tmp_path / ".partial"
    run(idx, cache_dir=cache, cache_key=KEY)
    with_early = dict(KEY, early_ckpt="gine_abc_e3.pt")
    assert not _cache_dir_is_for(cache, with_early)


def test_a_torn_entry_is_recomputed_rather_than_read(tmp_path):
    """A process killed mid-write must not leave a readable half-record.

    Entries are written to a temporary name and renamed, so this should not
    arise -- but if a truncated file does appear, the molecule is recomputed
    instead of being parsed into whatever the fragment happens to yield.
    """
    _, run, idx = _fixture()
    cache = tmp_path / ".partial"
    whole, _ = run(idx)
    run(idx, cache_dir=cache, cache_key=KEY)

    victim = cache / f"{idx[2]}.json"
    victim.write_text(victim.read_text()[: len(victim.read_text()) // 2])
    served = _cache_read(cache, KEY, idx, skip=idx[0])
    assert idx[2] not in served, "a truncated entry was read back as a record"

    resumed, _ = run(idx, cache_dir=cache, cache_key=KEY)
    assert not _diff(whole, resumed), _diff(whole, resumed)[:5]


def test_an_entry_with_an_unknown_field_is_not_forced_into_a_record(tmp_path):
    """A cache written by a different record schema must not be coerced.

    ``MoleculeAuditRecord(**payload)`` raises on an unexpected key, which is
    the behaviour wanted: the schema version is in the key, but a cache that
    somehow survives a schema change is still refused entry by entry.
    """
    _, run, idx = _fixture()
    cache = tmp_path / ".partial"
    run(idx, cache_dir=cache, cache_key=KEY)
    victim = cache / f"{idx[3]}.json"
    payload = json.loads(victim.read_text())
    payload["a_field_that_does_not_exist"] = 1
    victim.write_text(json.dumps(payload))
    assert idx[3] not in _cache_read(cache, KEY, idx, skip=idx[0])


def test_no_cache_directory_means_the_old_behaviour_exactly(tmp_path):
    """The cache is opt-in; without it nothing is written and nothing read."""
    _, run, idx = _fixture()
    whole, _ = run(idx)
    again, _ = run(idx, cache_dir=None, cache_key=None)
    assert not _diff(whole, again)
    assert not list(tmp_path.iterdir())


def test_the_completed_cell_leaves_no_partials_in_the_artifact_tree():
    """``run_cell`` removes the cache once records.json is written.

    Pinned at the source: a second, half-readable copy of every record living
    beside the real one would be read by anything that globs the audit tree.
    """
    import inspect

    from molsanity import run_all

    src = inspect.getsource(run_all.run_cell)
    assert 'rmtree(rec_dir / ".partial"' in src
    body = src.split('records.json")', 1)
    assert len(body) == 2, "records.json is no longer written here"
    assert ".partial" in body[1], "the cache is cleared before the records land"


def test_a_cached_molecule_is_actually_reused_and_not_quietly_recomputed(
        tmp_path):
    """The optimisation has to do something, and that is observable.

    Every other test here would still pass if the cache were written and then
    ignored -- the records would be right, and the cell would simply take as
    long as it always did, which is the entire problem being fixed. So one
    cached entry is forged with a value the live computation cannot produce,
    and the resumed cell has to carry it. If this fails while the rest pass,
    resumption has silently become a no-op.
    """
    _, run, idx = _fixture()
    cache = tmp_path / ".partial"
    run(idx, cache_dir=cache, cache_key=KEY)

    sentinel, victim = -0.123456789, idx[4]
    payload = json.loads((cache / f"{victim}.json").read_text())
    assert payload["gt_auroc"] != sentinel
    payload["gt_auroc"] = sentinel
    (cache / f"{victim}.json").write_text(json.dumps(payload))

    resumed, _ = run(idx, cache_dir=cache, cache_key=KEY)
    got = asdict(resumed[idx.index(victim)])["gt_auroc"]
    assert got == sentinel, (
        "the cached molecule was recomputed instead of reused -- resumption "
        f"is a no-op (got {got}, forged {sentinel})")
    # And only that molecule came from the cache: the rest are real.
    others = [asdict(r)["gt_auroc"] for k, r in enumerate(resumed)
              if k != idx.index(victim)]
    assert sentinel not in others
