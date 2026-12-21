"""The class-coverage pass is a repair, not a guarantee — and the paper now says so.

For several drafts the manuscript, the splitter's docstring and a comment in
``run_all`` all said the class-aware scaffold split *guarantees* that every fold
contains every class. The code does not guarantee it. It moves whole scaffold
groups out of train until val and test are covered, and where it cannot do that
without breaking a group it gives up silently.

Two tests below construct the failure; the rest pin what is actually true of
this study's data, and that the prose claims that and not more.

The empirical half deliberately uses only the two smallest classification arms.
A full sweep over all nine reachable ones was run by hand when this was written
(162 folds over 2 split rules and 3 seeds, none missing a class); repeating it
in CI would cost minutes for a fact that moves only when the splitter does.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from molsanity.data.splits import _ensure_class_coverage

ROOT = Path(__file__).resolve().parents[1]


# --------------------------------------------------------------------------- #
# The repair can fail, in two ways, on the same input
# --------------------------------------------------------------------------- #
def _one_group_holds_the_whole_minority_class():
    """Ten molecules; the four of class 1 all share one scaffold group."""
    groups = [[0, 1, 2, 3], [4], [5], [6], [7], [8], [9]]
    labels = {i: (1 if i < 4 else 0) for i in range(10)}
    return groups, labels, [0, 1, 2, 3, 4, 5], [6, 7], [8, 9]


def test_a_fold_can_come_out_still_missing_a_class():
    groups, labels, train, val, test = _one_group_holds_the_whole_minority_class()
    _, _, test_out = _ensure_class_coverage(train, val, test, groups, labels)
    classes = sorted({labels[i] for i in test_out})
    assert classes == [0], (
        "the constructed input is meant to leave test single-class; if the "
        "repair now covers it, the splitter changed and this file's claims "
        f"need re-deriving (test classes: {classes})")


def test_the_repair_can_strip_a_class_from_train_that_was_there_before():
    """Only val and test are repaired, and the groups come out of train."""
    groups, labels, train, val, test = _one_group_holds_the_whole_minority_class()
    before = sorted({labels[i] for i in train})
    train_out, _, _ = _ensure_class_coverage(train, val, test, groups, labels)
    after = sorted({labels[i] for i in train_out})
    assert before == [0, 1]
    assert after == [0], (
        "train went in with both classes and should come out with one: the "
        f"repair moved the only class-1 group away from it (after={after})")


def test_the_repair_raises_nothing_when_it_cannot_succeed():
    """It is silent, which is why the claim went unchecked for so long."""
    groups, labels, train, val, test = _one_group_holds_the_whole_minority_class()
    _ensure_class_coverage(train, val, test, groups, labels)  # must not raise


def test_it_never_breaks_a_scaffold_group_to_achieve_coverage():
    """The thing it does guarantee: no index moves without its whole group."""
    groups, labels, train, val, test = _one_group_holds_the_whole_minority_class()
    folds = _ensure_class_coverage(train, val, test, groups, labels)
    where = {}
    for fold_i, fold in enumerate(folds):
        for i in fold:
            where[i] = fold_i
    for g in groups:
        placed = {where[i] for i in g if i in where}
        assert len(placed) <= 1, f"scaffold group {g} was split across folds"


def test_every_molecule_survives_the_repair():
    groups, labels, train, val, test = _one_group_holds_the_whole_minority_class()
    folds = _ensure_class_coverage(train, val, test, groups, labels)
    assert sorted(i for f in folds for i in f) == sorted(train + val + test)
    assert len({i for f in folds for i in f}) == len(train + val + test), \
        "a molecule landed in two folds"


def test_a_single_class_dataset_is_left_alone():
    groups = [[0, 1], [2], [3]]
    labels = {i: 0 for i in range(4)}
    out = _ensure_class_coverage([0, 1], [2], [3], groups, labels)
    assert out == ([0, 1], [2], [3])


# --------------------------------------------------------------------------- #
# What is actually true of this study's classification arms
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", ["MUTAG", "MolMotif"])
@pytest.mark.parametrize("kind", ["scaffold", "random"])
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_every_fold_of_this_sweeps_arms_carries_every_class(name, kind, seed):
    """The outcome the paper now reports, checked rather than assumed."""
    from molsanity.data import datasets as dio
    from molsanity.data import splits as S

    try:
        loaded = dio.load_dataset(name)
    except Exception as exc:                      # pragma: no cover - env-dependent
        pytest.skip(f"{name} unavailable here: {type(exc).__name__}: {exc}")

    assert loaded.spec.task == "graph-classification"
    dset = loaded.dataset
    labels = [int(dset[i].y.view(-1)[0]) for i in range(len(dset))]
    expected = sorted(set(labels))
    assert len(expected) == 2

    split = S.make_split(dset, kind=kind, seed=seed, labels=labels)
    for fold_name in ("train", "val", "test"):
        idx = getattr(split, fold_name)
        got = sorted({labels[i] for i in idx})
        assert got == expected, (
            f"{name}/{kind}/seed{seed}: the {fold_name} fold carries {got}, "
            f"not {expected} — the paper's Splits paragraph says every fold "
            f"of this sweep does")


# --------------------------------------------------------------------------- #
# The prose must not restate the guarantee
# --------------------------------------------------------------------------- #
def _body() -> str:
    return (ROOT / "paper" / "body.tex").read_text()


def test_the_manuscript_no_longer_calls_it_a_guarantee():
    body = _body()
    bad = re.findall(r"every fold is guaranteed[^.]*", body)
    assert not bad, (
        "the Splits paragraph is back to claiming a guarantee the splitter "
        f"does not provide: {bad}")
    assert re.search(r"guarantee[sd]?\b[^.]{0,80}\bevery fold\b", body) is None, \
        "some other phrasing of the same guarantee reappeared"


def test_the_manuscript_states_the_outcome_and_names_where_it_is_checked():
    body = _body()
    para = body.split("\\paragraph{Splits}", 1)[1].split("\\paragraph", 1)[0]
    assert "best-effort" in para, \
        "the Splits paragraph should say the pass is best-effort"
    assert "test suite" in para, \
        "the Splits paragraph should say where the outcome is checked"


def test_the_splitter_docstring_does_not_promise_what_it_cannot_do():
    src = (ROOT / "molsanity" / "data" / "splits.py").read_text()
    assert "This is NOT a guarantee" in src, \
        "_ensure_class_coverage's docstring lost the correction"
    fn = src.split("def _ensure_class_coverage", 1)[1]
    doc = fn.split('"""')[1]
    assert doc.lstrip().lower().startswith("best-effort"), \
        "the docstring's first words should say what it is, not what it is not"


def test_run_all_does_not_restate_the_guarantee_at_the_call_site():
    src = (ROOT / "molsanity" / "run_all.py").read_text()
    assert "scaffold split guarantees every fold" not in src, \
        "the comment above make_split is back to claiming a guarantee"
    assert "best-effort, not a guarantee" in src, \
        "the call site should say what the repair actually promises"
