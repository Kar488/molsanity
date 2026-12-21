"""The response letter must not quote numbers the manuscript has moved past.

`paper/body.tex` is forbidden from carrying hand-typed statistics
(`test_no_hand_typed_statistics_in_the_prose`), for a reason the paper states:
a literal expands cleanly forever and goes stale in silence. `REVIEWS.md` was
never held to that rule, and it is the file an editor reads beside the
manuscript. On 2026-12-21 a sweep of it against the generated macros found six
numbers that no longer matched:

  * the attributor-transport agreement, 22 of 120 at 18.3% against 25 at 20.8%
  * its exact binomial p, 0.624 against 0.221
  * the seed control, 58.7% against 62.0%
  * PGExplainer's worst cell, "last of six on GINE (0.409)" against GAT (0.441)
  * the flagship table's occlusion tie marks, 12 of 16 against 8 of 12
  * a claim that the abstract quotes the homogeneity power, true when written
    and false after the abstract was restructured

All six had been right when typed. The grid gained a third seed, GraphMask was
revalidated, the abstract was rewritten; the manuscript followed because it
reads macros, and this file did not because it reads nothing.

So the rule is ported. Every decimal literal here must be a value some macro
holds, or be listed below with a reason. Integers are not swept -- too many of
them are dates, counts of comments and section numbers -- so the counted claims
that matter are asserted individually instead.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REVIEWS = ROOT / "paper" / "REVIEWS.md"
MACROS = ROOT / "paper" / "generated" / "macros.tex"


def _macro_values() -> dict[str, str]:
    out = {}
    for m in re.finditer(r"\\newcommand\{\\(\w+)\}\{(.*?)\}\s*$",
                         MACROS.read_text(), re.M):
        out[m.group(1)] = m.group(2)
    return out


def _value(name: str) -> str:
    vals = _macro_values()
    assert name in vals, f"{name} is not a generated macro"
    return vals[name]


def _reviews() -> str:
    return REVIEWS.read_text()


# Decimals that are not results read off this run. Each needs a reason.
ALLOWED_DECIMALS = {
    "0.05": "the significance threshold, a definition",
    "0.5": "chance AUROC / the reliance threshold",
    "0.10": "the gap floor, scripts/selection_rerun.GAP_FLOOR",
    "1.0": "a probability of one, not a measurement",
    "2608.30636": "an arXiv identifier (MolLedger)",
    "10.1021": "a DOI prefix",
    "0.35": "the Butina cutoff, molsanity/data/splits.FP_CUTOFF -- a definition",
    "18.3": "recorded, once, as the transport rate this file used to carry",
    "58.7": "recorded, once, as the seed control this file used to carry",
    "0.018": "recorded, once, as the AUC spread this file used to carry",
    "0.441": "PGExplainer on GAT, named once in the note about the broken tie",
}


def test_every_decimal_in_the_response_letter_is_a_macro_value():
    text = _reviews()
    # Strip fenced code and inline backticked spans: those quote file contents
    # and command lines, not claims about results.
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"`[^`]*`", "", text)

    values = set(_macro_values().values())
    # A macro may hold "+0.283" or "0.841"; compare on the bare number too.
    bare = {v.lstrip("+$").rstrip("%") for v in values}
    bare |= {v.lstrip("+$-").rstrip("%") for v in values}
    # Macros that hold a list ("0.12, 0.34") contribute each element.
    for v in list(values):
        for part in re.split(r"[,;\s]+", v):
            part = part.strip("+$-%()")
            if part:
                bare.add(part)

    unknown = []
    for lit in re.findall(r"(?<![0-9A-Za-z.\-])\d+\.\d+", text):
        if lit in ALLOWED_DECIMALS or lit in bare:
            continue
        # Section numbers like "5.3" are navigation, not results.
        if re.fullmatch(r"\d\.\d", lit) and lit.split(".")[0] in "1234567":
            continue
        unknown.append(lit)

    assert not unknown, (
        "decimal literals in paper/REVIEWS.md that no generated macro holds: "
        + ", ".join(sorted(set(unknown)))
        + "\nEach is either stale or a definition. If it is a definition, add "
          "it to ALLOWED_DECIMALS with a reason; otherwise quote the macro's "
          "current value.")


# --------------------------------------------------------------------------- #
# The counted claims, asserted individually because integers are not swept
# --------------------------------------------------------------------------- #
def test_the_transport_agreement_matches_the_grid():
    text = _reviews()
    agree, total = _value("transportGtTopOneAgree"), _value("nTransportGtComparisons")
    assert f"picks the same leader {agree} times of {total}" in text, (
        f"the R1.3 row should say {agree} times of {total}; the grid's "
        "macros moved and this file did not")
    assert f"{_value('transportGtTopOnePct')}%" in text
    assert f"p = {_value('transportGtChanceP')}" in text
    assert f"the leader agrees {_value('transportGtCtrlTopOnePct')}% of the time" in text


def test_the_swing_attributor_row_names_the_right_backbone():
    text = _reviews()
    worst_bb = _value("transportSwingWorstBackbone")
    worst_v = _value("transportSwingWorstValue")
    best_bb = _value("transportSwingBestBackbone")
    best_v = _value("transportSwingBestValue")
    assert f"on {worst_bb} ({worst_v})" in text, (
        f"R1.3 should name {worst_bb} at {worst_v} as PGExplainer's worst "
        "cell; it named GINE at 0.409 until 2026-12-21")
    assert f"**first on {best_bb}** ({best_v})" in text


def test_the_tie_mark_counts_match_the_flagship_table():
    text = _reviews()
    assert (f"{_value('tierOneNTiedGt')} of {_value('tierOneNBlocksGt')} blocks "
            "on GT AUROC") in text
    assert (f"{_value('tierOneNTiedOcc')} of {_value('tierOneNBlocksOcc')} on "
            "occlusion") in text


def test_the_admet_numbers_match_the_endpoint_run():
    text = _reviews()
    for macro in ("admetWorstTopOne", "admetWorstTopOneShift",
                  "admetWorstRtwo", "admetWorstRtwoShift", "admetWorstRatio"):
        assert _value(macro) in text, (
            f"the R1.2 row no longer quotes {macro}'s value ({_value(macro)})")
    assert f"{_value('admetCellRuns')} cell runs" in text


def test_the_per_seed_counts_match_the_rerun():
    text = _reviews()
    flat = re.sub(r"\s+", " ", text)
    assert (f"{_value('nSeedMismatch')} of {_value('nSeedSelections')} per-seed "
            "selections are mismatches") in flat
    assert f"0 of the {_value('nSeedFamilies')} families" in flat


# --------------------------------------------------------------------------- #
# Claims about where a number appears, which move when the paper is restructured
# --------------------------------------------------------------------------- #
def test_the_letter_does_not_claim_the_abstract_carries_the_meta_analysis():
    """It did, until the abstract was rewritten to lead with the gate."""
    abstract = (ROOT / "paper" / "abstract.tex").read_text()
    text = _reviews()

    carries = any(m in abstract for m in
                  ("\\metaQPowerObserved", "\\metaQPowerModest",
                   "\\metaPredLo", "\\metaPredHi"))
    claims = "the abstract itself quotes the homogeneity power" in text
    assert claims == carries, (
        "REVIEWS.md and abstract.tex disagree about whether the abstract "
        f"quotes the homogeneity power (letter says {claims}, abstract "
        f"{'does' if carries else 'does not'})")


def test_every_macro_the_letter_cites_by_name_exists():
    """A row that cites \\fooBar as its source must cite one that is real."""
    vals = _macro_values()
    cited = set(re.findall(r"`\\(\w+)`", _reviews()))
    # LaTeX environments and conditionals the letter mentions in passing.
    # Generated macro names are camelCase: a lowercase first letter and at
    # least one capital later. \ContinuedFloat, \Delta_m and \S are LaTeX,
    # mentioned in passing, and are not this file's to check.
    generated_shape = re.compile(r"[a-z]\w*[A-Z]")
    missing = sorted(n for n in cited
                     if generated_shape.match(n) and n not in vals
                     and not n.startswith("if"))
    # nSelMismatch/nSelectionTests are real; they are skipped only because the
    # letter cites them inside a sentence that also quotes their values.
    assert all(n in vals for n in ("nSelMismatch", "nSelectionTests"))
    assert not missing, (
        "REVIEWS.md cites macros that make_tables.py does not emit: "
        + ", ".join(missing))


@pytest.mark.parametrize("stale", [
    "22 times of 120",
    "18.3%",
    "p = 0.624",
    "58.7%",
    "12 of 16 on occlusion",
])
def test_the_six_corrected_numbers_do_not_return(stale):
    body = _reviews()
    # They survive once each, inside the parenthetical that records what this
    # file used to say. Twice would mean the correction was undone.
    assert body.count(stale) <= 1, (
        f"{stale!r} appears {body.count(stale)} times; it should appear only "
        "in the note recording that it was wrong")


# --------------------------------------------------------------------------- #
# The tie that the generator used to break by dict order
# --------------------------------------------------------------------------- #
def test_the_named_swing_cell_is_the_extreme_one_not_the_first_listed():
    """PGExplainer ranks last of six on three backbones of five.

    ``max(rank, key=rank.get)`` returned whichever of them the dict listed
    first, which was GAT at 0.441, while the attributor's genuinely lowest
    score -- 0.409 -- sat on GINE, the backbone the argument is about. The
    manuscript named GAT for as long as that stood. The tie is now broken on
    the score, and this checks the published pair against the transport report
    rather than against the generator that produced it.
    """
    import json

    report = ROOT / "results" / "attributor_transport.json"
    if not report.exists():
        pytest.skip("transport report not committed in this tree")
    R = json.loads(report.read_text())
    pooled = R["pooled"]["gt_auroc"]

    rank = {}
    for bb in pooled["backbones"]:
        for i, at in enumerate(pooled["winners"][bb]["order"]):
            rank.setdefault(at, {})[bb] = i + 1
    swing = max(rank, key=lambda a: max(rank[a].values()) - min(rank[a].values()))

    worst_rank = max(rank[swing].values())
    tied = [bb for bb, r in rank[swing].items() if r == worst_rank]
    extreme = min(tied, key=lambda bb: pooled["cell"][swing][bb]["mean"])

    named = _value("transportSwingWorstBackbone")
    assert named == extreme, (
        f"the manuscript names {named} as {swing}'s worst cell, but {extreme} "
        f"is the lowest-scoring of the {len(tied)} backbones tied at rank "
        f"{worst_rank}. A tie broken by iteration order is not a finding.")
    assert _value("transportSwingWorstValue") == \
        f"{pooled['cell'][swing][extreme]['mean']:.3f}"
