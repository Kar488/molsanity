"""The OpenADMET arms must be honest about having no answer key.

These arms exist because peer review objected that every ground-truth arm in
this work labels a single substructure. They are real measured ADMET
endpoints on real medicinal-chemistry compounds -- and OpenADMET publishes
molecule-level measurements and nothing finer, so they carry no per-atom
rationale at all.

That is the thing these tests guard. An arm marked as having ground truth
when it has none would be graded against an answer key that does not exist,
and the resulting numbers would look like every other row in the matrix. The
rest pins the loader's refusals: a missing file is a logged blocker rather
than a crash, a non-positive assay readout is dropped rather than clipped to
a floor, and a row with no measurement for the endpoint under audit is
dropped rather than imputed.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from molsanity.data.datasets import DatasetBlocked, load_dataset
from molsanity.data.manifest import MANIFEST

ARMS = ["OpenADMET-LogD", "OpenADMET-KSOL", "OpenADMET-MLM"]


# --- the manifest tells the truth about the key -----------------------------

@pytest.mark.parametrize("name", ARMS)
def test_the_arm_declares_no_ground_truth(name):
    """The whole point. OpenADMET has no per-atom rationales, so any arm built
    from it must never enter a ground-truth comparison."""
    assert MANIFEST[name].has_ground_truth is False


@pytest.mark.parametrize("name", ARMS)
def test_the_arm_records_its_licence_and_source(name):
    spec = MANIFEST[name]
    assert "CC-BY-4.0" in spec.licence
    assert "openadmet" in spec.source.lower()
    assert spec.task == "graph-regression"


@pytest.mark.parametrize("name", ARMS)
def test_the_notes_say_there_is_no_atom_level_rationale(name):
    """A reader of the manifest should not have to infer it from a boolean."""
    assert "rationale" in MANIFEST[name].notes.lower()


def test_no_openadmet_arm_is_in_the_molecular_ground_truth_tuple():
    """paper/figs/msdata.py defines the arms allowed into a shift contrast and
    a ground-truth comparison. An OpenADMET arm appearing there would be
    graded against a key that does not exist."""
    import importlib.util

    repo = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "_msdata_gt", repo / "paper" / "figs" / "msdata.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for group in (mod.MOLECULAR_GT, mod.GT_EXACT, mod.GT_PROXY):
        assert not any(a.startswith("OpenADMET") for a in group), (
            f"an OpenADMET arm is in a ground-truth group: {sorted(group)}")


# --- the loader's refusals --------------------------------------------------

def test_a_missing_csv_is_a_logged_blocker_not_a_crash(tmp_path, monkeypatch):
    """Hard Rule 4: a dataset that is not there is skipped and logged, and the
    matrix continues. The message must also say how to fetch it."""
    import molsanity.data.datasets as ds

    monkeypatch.setattr(ds, "DATA_ROOT", tmp_path)
    with pytest.raises(DatasetBlocked) as ei:
        ds.load_dataset("OpenADMET-LogD")
    msg = str(ei.value)
    assert "huggingface.co" in msg, "the blocker does not say where to get it"
    assert "Hard Rule 4" in msg


def test_an_unknown_endpoint_is_refused_rather_than_silently_empty(tmp_path,
                                                                   monkeypatch):
    import molsanity.data.datasets as ds
    from molsanity.data.manifest import DatasetSpec

    d = tmp_path / "OpenADMET"
    d.mkdir()
    (d / "expansion_data_train.csv").write_text(
        "Molecule Name,SMILES,LogD\nX,CCO,1.0\n")
    monkeypatch.setattr(ds, "DATA_ROOT", tmp_path)
    spec = DatasetSpec(
        name="OpenADMET-Nope", tier=2, task="graph-regression",
        source="test", licence="CC-BY-4.0", loader="openadmet",
        has_ground_truth=False, extras={"endpoint": "NotAColumn"})
    monkeypatch.setitem(MANIFEST, "OpenADMET-Nope", spec)
    with pytest.raises(DatasetBlocked, match="not a column"):
        ds.load_dataset("OpenADMET-Nope")


def test_a_nonpositive_reading_is_dropped_not_floored(tmp_path, monkeypatch):
    """A clearance of 0 has no logarithm. Clipping it to a floor would invent
    a measurement and put it in the training target."""
    import molsanity.data.datasets as ds
    from molsanity.data.manifest import DatasetSpec

    d = tmp_path / "OpenADMET"
    d.mkdir()
    with (d / "expansion_data_train.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Molecule Name", "SMILES", "CL"])
        w.writerow(["a", "CCO", "10.0"])
        w.writerow(["b", "CCC", "0.0"])        # no logarithm
        w.writerow(["c", "CCCC", "-3.0"])      # nor this
        w.writerow(["d", "CCCCC", ""])         # not measured
    monkeypatch.setattr(ds, "DATA_ROOT", tmp_path)
    spec = DatasetSpec(
        name="OpenADMET-CL", tier=2, task="graph-regression",
        source="test", licence="CC-BY-4.0", loader="openadmet",
        has_ground_truth=False, extras={"endpoint": "CL", "log10": True})
    monkeypatch.setitem(MANIFEST, "OpenADMET-CL", spec)
    loaded = ds.load_dataset("OpenADMET-CL")
    assert len(loaded.dataset) == 1, "a non-positive reading was kept"
    assert float(loaded.dataset[0].y) == pytest.approx(1.0)  # log10(10)
    stats = loaded.provenance.get("build", {})
    assert stats.get("n_nonpositive_dropped") == 2
    assert stats.get("n_missing_endpoint") == 1


def test_a_row_with_no_measurement_is_dropped_not_imputed(tmp_path,
                                                          monkeypatch):
    import molsanity.data.datasets as ds
    from molsanity.data.manifest import DatasetSpec

    d = tmp_path / "OpenADMET"
    d.mkdir()
    with (d / "expansion_data_train.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Molecule Name", "SMILES", "LogD"])
        w.writerow(["a", "CCO", "1.5"])
        w.writerow(["b", "CCC", ""])
        w.writerow(["c", "CCCC", "   "])
    monkeypatch.setattr(ds, "DATA_ROOT", tmp_path)
    spec = DatasetSpec(
        name="OpenADMET-LD", tier=2, task="graph-regression",
        source="test", licence="CC-BY-4.0", loader="openadmet",
        has_ground_truth=False, extras={"endpoint": "LogD", "log10": False})
    monkeypatch.setitem(MANIFEST, "OpenADMET-LD", spec)
    loaded = ds.load_dataset("OpenADMET-LD")
    assert len(loaded.dataset) == 1
    assert loaded.provenance["build"]["n_missing_endpoint"] == 2


# --- the committed copy, when it is present ---------------------------------

@pytest.mark.parametrize("name", ARMS)
def test_the_real_arm_loads_as_a_regression_task(name):
    try:
        loaded = load_dataset(name)
    except DatasetBlocked as exc:
        pytest.skip(f"{name} not available in this checkout: {exc}")
    assert len(loaded.dataset) > 1000
    g = loaded.dataset[0]
    # Same featurisation as MoleculeNet/TDC, so the backbones are drop-in.
    assert g.x.shape[1] == 9
    assert g.edge_attr.shape[1] == 3
    assert g.y.dtype.is_floating_point, "a regression target must be float"
    assert g.y.shape == (1, 1)


def test_the_endpoints_are_distinct_arms():
    """Three endpoints of the same molecules, not three copies of one."""
    try:
        sizes = {n: len(load_dataset(n).dataset) for n in ARMS}
    except DatasetBlocked as exc:
        pytest.skip(f"OpenADMET not available: {exc}")
    assert len(set(sizes.values())) > 1, f"arms are suspiciously equal: {sizes}"
