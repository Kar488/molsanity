"""The headline selection result, asked at its widest.

The paper used to lead with 26 of 30: one backbone, one seed whose number the
records do not carry, seven attributors. Two seeded roots between them hold the
same test on five backbones at three recorded seeds, and the author's
instruction was to lead with the most recent, accurate and comprehensive form
of the result. That is `pooled_summary`, and this file pins what pooling is
allowed to mean.

The thing most likely to go quietly wrong here is the attributor pool.
`selection/` carries SubgraphX and `selection_backbones/` does not, and a
seven-way choice misses more often than a six-way one by arithmetic alone --- on
these records, 86.7% against 82.2% for the same GINE families. Pooling the
roots as they stand would therefore have reported a mismatch rate inflated by a
coverage difference and called it a finding.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

PAPER = Path(__file__).resolve().parent.parent / "paper"
ROOT = Path(__file__).resolve().parents[1]
MACROS = ROOT / "paper" / "generated" / "macros.tex"


def _sr():
    spec = importlib.util.spec_from_file_location(
        "_selrerun_pooled", ROOT / "scripts" / "selection_rerun.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _macro(name: str) -> str:
    m = re.search(r"\\newcommand\{\\" + name + r"\}\{(.*?)\}\s*$",
                  MACROS.read_text(), re.M)
    assert m, f"{name} is not generated"
    return m.group(1)


@pytest.fixture(scope="module")
def pooled():
    sr = _sr()
    if not sr.BACKBONES.is_dir():
        pytest.skip("the backbone selection root is not in this tree")
    return sr.pooled_summary()


# --------------------------------------------------------------------------- #
# What pooling required
# --------------------------------------------------------------------------- #
def test_the_pools_are_levelled_before_pooling(pooled):
    assert pooled["dropped_for_common_pool"], (
        "nothing was dropped, so either the two roots now share an attributor "
        "pool -- in which case this test should assert that instead -- or the "
        "levelling stopped happening")
    assert pooled["n_attributors"] == 6


def test_pooling_without_levelling_gives_a_higher_rate(pooled):
    """The reason levelling is not cosmetic, measured rather than asserted."""
    sr = _sr()
    raw, dropped = sr.pooled_report(common_pool=False)
    sel = [s for v in raw.values() for s in v["selections"]]
    mis = sum(1 for s in sel if s["mismatch"])
    assert not dropped
    raw_rate = mis / len(sel)
    pooled_rate = pooled["n_mismatch"] / pooled["n_selections"]
    assert raw_rate > pooled_rate, (
        f"un-levelled pooling gives {raw_rate:.3f} and levelled gives "
        f"{pooled_rate:.3f}; if that ordering has reversed, the comment in "
        "pooled_report explaining why levelling matters needs re-deriving")


def test_the_roots_do_not_overlap(pooled):
    """A collision would silently halve a family rather than raise."""
    sr = _sr()
    report, _ = sr.pooled_report()           # asserts internally
    gine = {k for k in report if k[1] == "GINE"}
    other = {k for k in report if k[1] != "GINE"}
    assert gine and other
    assert len(report) == len(gine) + len(other)


def test_every_backbone_and_dataset_is_represented(pooled):
    assert pooled["n_backbones"] == 5
    assert pooled["n_datasets"] == 5
    assert pooled["n_seeds"] == 3
    assert sorted(pooled["backbones"]) == [
        "AttentiveFP", "GAT", "GCN", "GINE", "MPNN"]


def test_the_family_is_every_selection_not_every_root(pooled):
    """BH is applied over the pooled family: two batches are not two families."""
    assert pooled["n_selections"] == 3 * pooled["n_families"], (
        "three ranking metrics per family; if that changed, the counts below "
        "mean something different")
    assert 0 < pooled["bh_threshold"] <= 0.05


# --------------------------------------------------------------------------- #
# The counts the manuscript quotes
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("macro,key", [
    ("nSelPooledBackbones", "n_backbones"),
    ("nSelPooledDatasets", "n_datasets"),
    ("nSelPooledSeeds", "n_seeds"),
    ("nSelPooledAttributors", "n_attributors"),
    ("nSelPooledFamilies", "n_families"),
    ("nSelPooledSelections", "n_selections"),
    ("nSelPooledMismatch", "n_mismatch"),
    ("nSelPooledSignificant", "n_significant"),
    ("nSelPooledZeroGap", "n_significant_zero_gap"),
    ("nSelPooledCostly", "n_costly"),
    ("nSelPooledMultiseed", "n_multiseed_families"),
    ("nSelPooledAgree", "n_agree"),
    ("nSelPooledGtBestStable", "n_gt_best_stable"),
    ("nSelPooledMismatchInd", "n_mismatch_ind"),
    ("nSelPooledTestsInd", "n_selections_ind"),
    ("nSelPooledMismatchShift", "n_mismatch_shift"),
    ("nSelPooledTestsShift", "n_selections_shift"),
])
def test_the_macro_matches_the_computation(pooled, macro, key):
    assert _macro(macro) == str(pooled[key])


def test_the_costly_count_excludes_the_zero_gap_ones(pooled):
    """The paper reports `costly` as the defensible figure; it must not
    include selections whose median molecule shows no difference at all."""
    assert pooled["n_costly"] + pooled["n_significant_zero_gap"] \
        <= pooled["n_significant"]


def test_the_split_breakdown_adds_up(pooled):
    assert (pooled["n_selections_ind"] + pooled["n_selections_shift"]
            == pooled["n_selections"])
    assert (pooled["n_mismatch_ind"] + pooled["n_mismatch_shift"]
            == pooled["n_mismatch"])


# --------------------------------------------------------------------------- #
# The prose, and the flags it branches on
# --------------------------------------------------------------------------- #
def _body() -> str:
    return (ROOT / "paper" / "body.tex").read_text()


def _paper() -> str:
    """The manuscript's prose, both documents.

    The specialist analyses moved out of body.tex into si_body.tex when the
    Supporting Information became a separate document. A claim that is in the
    SI has not vanished from the paper, so the checks that ask whether a claim
    still exists read both files. Checks about where something sits in the
    main text keep reading body.tex alone.
    """
    out = [_body()]
    si = ROOT / "paper" / "si_body.tex"
    if si.exists():
        out.append(si.read_text())
    return "\n".join(out)


def test_the_flags_follow_the_numbers(pooled):
    macros = MACROS.read_text()
    assert ("\\SelPooledStillMajoritytrue" in macros) == \
        (pooled["n_mismatch"] * 2 > pooled["n_selections"])
    assert ("\\SelPooledNoFamilyAgreestrue" in macros) == \
        (pooled["n_agree"] == 0)
    ind_no_safer = (pooled["n_mismatch_ind"] * pooled["n_selections_shift"]
                    >= pooled["n_mismatch_shift"] * pooled["n_selections_ind"])
    assert ("\\SelPooledIndNoSafertrue" in macros) == ind_no_safer


def test_the_introduction_states_the_pooled_result_and_branches_on_it():
    """The introduction must carry the pooled selection claim, under its flag.

    This test used to require the claim within the first 6000 characters of the
    introduction, as a proxy for "leads with". That requirement was SUPERSEDED
    on 2026-12-27, not relaxed to fit: at the authors' instruction the
    introduction now leads with the problem and then states three research
    questions before any result, so a result cannot be the first thing in it by
    design. The claim sits at roughly char 6.7k of a 13k introduction, after the
    questions and before every other result.

    What is still worth guarding, and is guarded here: the claim is present in
    the introduction at all, and it is branched on its flag rather than
    asserted unconditionally. A positional window was reinstated once and
    removed again because every value for it was chosen by looking at where the
    text happened to land, which tests nothing.
    """
    whole = _body().split("\\section{Introduction}", 1)[1]
    intro = whole[:whole.index("\\section{")]
    assert "\\nSelPooledMismatch{}" in intro, (
        "the introduction no longer states the pooled selection result")
    assert "\\ifHasSelPooled" in intro, \
        "the pooled claim is asserted rather than branched on"


def _selection_section() -> str:
    """The per-cell selection analysis, wherever it now lives.

    It moved from the Results into the Supporting Information when the SI
    became a separate document: the pooled headline stays in the main text
    (introduction, RQ2 and conclusion), and the per-cell tables that support it
    are specialist material. These two tests are about that detailed section,
    so they follow it rather than asserting it is still in body.tex.
    """
    text = _paper()
    assert "\\label{sec:selection}" in text, \
        "the selection analysis is in neither document"
    return text.split("\\label{sec:selection}", 1)[1].split("\\section", 1)[0]


def test_the_selection_section_opens_on_the_widest_form():
    sec = _selection_section()
    assert "The result at its widest" in sec
    for macro in ("\\nSelPooledSelections{}", "\\nSelPooledCostly{}",
                  "\\nSelPooledAttributors{}", "\\selPooledDropped{}"):
        assert macro in sec, f"the opening paragraph no longer quotes {macro}"
    # The per-seed analysis is in the main text while this section is in the
    # Supporting Information, so the pointer is the section's name rather than
    # a number: the reference dependency between the two documents is kept
    # one-way. What matters is that the opening still sends the reader there.
    assert ("\\ref{sec:perseed}" in sec
            or "The answer the test is trying to recover is not stable" in sec), (
        "the opening no longer points at the per-seed analysis")


def test_the_section_says_the_detailed_table_is_single_seed():
    """Table 5 is the worked example, not a smaller version of the headline.
    A reader who misses that will think the two numbers disagree."""
    sec = _selection_section()
    assert "one seed and cannot say" in sec, (
        "the opening should say that the detailed table reports one "
        "unrecorded seed, or the two figures look like a contradiction")


def test_the_conclusion_restates_the_pooled_figure():
    body = _body()
    assert "\\section{Conclusion}" in body
    concl = body.split("\\section{Conclusion}", 1)[1]
    concl = concl.split("\\begin{thebibliography}", 1)[0]
    assert "\\nSelPooledSelections{}" in concl, \
        "the conclusion still restates only the single-backbone figure"
    assert "\\nSelPooledMismatch{}" in concl


def test_the_abstract_widens_the_per_checkpoint_claim(pooled):
    """The abstract's stability sentence was scoped to one backbone. It still
    is, because the gate-repair comparison that follows it is a one-backbone
    comparison -- but the wider evidence is now quoted alongside it."""
    abstract = (ROOT / "paper" / "abstract.tex").read_text()
    for macro in ("\\nSelPooledBackbones{}", "\\nSelPooledAgree{}",
                  "\\nSelPooledMultiseed{}"):
        # The abstract was rewritten to carry all four beats of the paper's
        # argument within the journal's 250-word ceiling, and the pooled
        # selection specifics did not survive that compression. Losing them
        # from the ABSTRACT is an editorial choice; losing them from the PAPER
        # would be a claim silently vanishing, which is what this guards.
        if macro not in abstract:
            body = _paper()
            # A claim can also be carried by a computed conditional rather than
            # by its macro: \nSelPooledAgree is 0, and the body states that as
            # "not one" inside \ifSelPooledNoFamilyAgrees, which make_tables
            # sets from n_agree == 0. That cannot drift -- if the count ever
            # became nonzero the flag would go false and the sentence would
            # disappear -- so it counts as the claim being present.
            guard = {"\\nSelPooledAgree{}": "\\ifSelPooledNoFamilyAgrees"}
            if macro in guard and guard[macro] in body:
                continue
            assert macro in body, (
                f"{macro} is in neither the abstract nor the body, and no "
                f"computed conditional carries it: the claim has vanished from "
                f"the paper, not merely been compressed out of the abstract")
    # The conditional wrapper is only required where the claim it guards is
    # actually quoted. Once the pooled figures moved to the body, an
    # \\ifHasSelPooled in the abstract would guard nothing.
    if any(m in abstract for m in ("\\nSelPooledBackbones{}",
                                   "\\nSelPooledAgree{}",
                                   "\\nSelPooledMultiseed{}")):
        assert "\\ifHasSelPooled" in abstract and "\\fi" in abstract


def test_the_abstract_keeps_the_gate_comparison_on_one_backbone():
    """`raises that to` once pointed at the sentence before it. Something now
    sits in between, so the referent has to be named or the gate repair reads
    as applying to all five backbones -- which it was not measured on."""
    abstract = (ROOT / "paper" / "abstract.tex").read_text()
    # Same reasoning as above: the gate-repair sentence was compressed out of
    # the abstract when it was rewritten to carry four beats. It must still be
    # in the body, naming the figure it raises.
    flat_body = " ".join(_paper().split())
    assert "\\nGateStableAfter{}" in flat_body, (
        "the gate-repair figure is named in neither the abstract, the body nor "
        "the Supporting Information")


def test_the_response_letter_quotes_the_pooled_counts(pooled):
    """R1.5 has gone stale twice: once carried as OPEN after the re-run landed,
    once describing the headline as an undecided author's call after it had been
    decided. The numbers in it are now checked, not trusted."""
    text = " ".join((ROOT / "paper" / "REVIEWS.md").read_text().split())
    assert f"{pooled['n_mismatch']} of {pooled['n_selections']}" in text, (
        "R1.5 no longer quotes the pooled mismatch count")
    assert f"{pooled['n_families']} families" in text
    assert f"{pooled['n_costly']} are both significant" in text
    pct = round(100 * pooled["n_mismatch"] / pooled["n_selections"])
    assert f"{pct}%" in text


def test_the_response_letter_does_not_still_call_the_headline_undecided():
    text = " ".join((ROOT / "paper" / "REVIEWS.md").read_text().split())
    stale = ("whether Table 5 and the abstract should lead with the seeded "
             "root's numbers")
    assert stale not in text, (
        "R1.5 still describes the paper's headline as an open author decision; "
        "it was decided on 2026-12-21 and the paper was changed")


# --------------------------------------------------------------------------- #
# What the pooled records rest on
# --------------------------------------------------------------------------- #
CKPT = ROOT / "results" / "artifacts" / "checkpoints"


def test_the_missing_checkpoints_are_declared_not_discovered_again(pooled):
    """Benzene and FluorideCarbonyl contribute to the pooled result on GAT and
    AttentiveFP, and the weights behind those cells are gone. That is recorded
    in LIMITATIONS.md; this checks the record still matches the disk, so the
    limitation is deleted when it stops being true rather than drifting."""
    missing = []
    for ds in ("Benzene", "FluorideCarbonyl"):
        d = CKPT / ds
        if not d.is_dir():
            pytest.skip(f"{ds} checkpoints are not in this tree at all")
        names = {p.name.split("_")[0] for p in d.glob("*.pt")}
        for bb in ("gat", "attentivefp"):
            if bb not in names:
                missing.append(f"{ds}/{bb}")
    lim = (ROOT / "LIMITATIONS.md").read_text()
    if missing:
        assert "cannot be reproduced" in lim and "selection_backbones" in lim, (
            f"no checkpoint for {missing}, and LIMITATIONS.md does not say so")
    else:
        assert "Four cells in the backbone selection arm cannot be reproduced" \
            not in lim, ("the checkpoints are back; delete the limitation "
                         "rather than leaving a false one standing")


def test_the_attention_config_prices_itself_honestly():
    """The old comment claimed a full cache hit. It is quoted in the new one as
    history, so a bare absence check passes on the quotation -- which is the
    same mistake this file caught in REVIEWS.md. Check for the correction."""
    raw = (ROOT / "configs" / "attention.yaml").read_text()
    # Strip the comment markers before joining lines, or a phrase that wraps
    # comes back with a '#' wedged into the middle of it.
    cfg = " ".join(re.sub(r"(?m)^\s*#", "", raw).split())
    assert "NO checkpoint" in cfg and "24 models" in cfg, (
        "attention.yaml no longer says that four of its ten cells have no "
        "checkpoint to hit and must train first")
    assert "used to end" in cfg, (
        "the correction no longer says what it corrected")
