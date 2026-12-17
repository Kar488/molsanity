"""The crossed design must answer the question the main sweep cannot.

The sweep varies the attributor only on GINE and the backbone only on
Integrated Gradients, so an attributor effect and a backbone effect are never
varied together and no decomposition over the two is identifiable from it. The
manuscript's claim that reliability is a property of the cell is a claim about
that interaction, so it needs a design that crosses the two factors.

These tests pin the reading of that design: seeds kept apart rather than
averaged, attributors compared only where both backbones have them, and the
faithfulness--correctness coupling computed inside each backbone rather than
pooled across a design whose two halves may sit at different levels.
"""
from __future__ import annotations

import json

import pytest

pytest.importorskip("scipy")

from molsanity.benchmark.crossed import (  # noqa: E402
    load_arms, transport, within_backbone_coupling)


def _write(root, cell_id, seed, values):
    """One cell's records, one record per value, under the seeded layout."""
    d = root / cell_id / f"seed-{seed}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "records.json").write_text(json.dumps(
        [{"gt_auroc": v, "occ_spearman": 1.0 - v} for v in values]))


def _design(root, per_cell):
    for (bb, at, seed), vals in per_cell.items():
        _write(root, f"MUTAG__{bb}__{at}__scaffold", seed, vals)


def test_seeds_are_not_silently_averaged(tmp_path):
    """Averaging the seeds would hide seed-to-seed disagreement.

    Two seeds cannot support an estimate of their own spread, so the honest
    reading reports them separately. If `load_arms` collapsed them, a cell
    whose two seeds disagree completely would read as a single middling
    number and the disagreement -- the most important thing on a two-seed
    design -- would not be visible at all.
    """
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9, 0.9],
        ("GINE", "IntegratedGradients", 1): [0.1, 0.1],
    })
    arms = load_arms(tmp_path)
    assert len(arms) == 2
    assert sorted(a.seed for a in arms) == [0, 1]
    assert sorted(round(a.metrics["gt_auroc"], 3) for a in arms) == [0.1, 0.9]


def test_an_inverted_ranking_is_reported_as_inverted(tmp_path):
    """The finding the design exists to detect.

    If the attributor ranking reverses between backbones, an attributor
    recommendation made on one backbone is actively misleading on the other --
    a stronger statement than "the ranking is noisy", and one the sweep could
    not have made.
    """
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9],
        ("GINE", "Saliency", 0): [0.6],
        ("GINE", "GNNExplainer", 0): [0.3],
        ("GPS", "IntegratedGradients", 0): [0.2],
        ("GPS", "Saliency", 0): [0.5],
        ("GPS", "GNNExplainer", 0): [0.8],
    })
    ts = transport(load_arms(tmp_path), "gt_auroc")
    assert len(ts) == 1
    t = ts[0]
    assert t.rho == pytest.approx(-1.0)
    assert t.inverts
    assert not t.same_best
    assert t.best_a == "IntegratedGradients"
    assert t.best_b == "GNNExplainer"


def test_only_attributors_present_on_both_backbones_are_compared(tmp_path):
    """A missing cell must narrow the comparison, not bias it.

    Ranking four attributors on one backbone against three on the other would
    either crash or silently pair the wrong ones. Either way the resulting
    coefficient would be meaningless while looking exactly like a result.
    """
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9],
        ("GINE", "Saliency", 0): [0.6],
        ("GINE", "GNNExplainer", 0): [0.3],
        ("GINE", "GuidedBackprop", 0): [0.4],
        ("GPS", "IntegratedGradients", 0): [0.2],
        ("GPS", "Saliency", 0): [0.5],
        ("GPS", "GNNExplainer", 0): [0.8],
    })
    t = transport(load_arms(tmp_path), "gt_auroc")[0]
    assert t.n_attributors == 3
    assert "GuidedBackprop" not in t.values_a
    assert set(t.values_a) == set(t.values_b)


def test_too_few_shared_attributors_yields_no_claim(tmp_path):
    """Two points always give a perfect rank correlation. It means nothing."""
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9],
        ("GINE", "Saliency", 0): [0.6],
        ("GPS", "IntegratedGradients", 0): [0.2],
        ("GPS", "Saliency", 0): [0.5],
    })
    assert transport(load_arms(tmp_path), "gt_auroc") == []


def test_a_one_backbone_design_supports_no_transport_claim(tmp_path):
    """Which is exactly the main sweep's situation, and why this module exists."""
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.9],
        ("GINE", "Saliency", 0): [0.6],
        ("GINE", "GNNExplainer", 0): [0.3],
    })
    assert transport(load_arms(tmp_path), "gt_auroc") == []


def test_coupling_is_computed_inside_each_backbone(tmp_path):
    """Pooling across backbones can manufacture or destroy the coupling.

    Here each backbone's faithfulness and correctness are perfectly
    anti-correlated by construction (``occ_spearman = 1 - gt_auroc``), but the
    two backbones sit at different levels on both axes. A coefficient pooled
    over all eight cells mixes the within-backbone relationship with that
    offset; computed per backbone it recovers the true one.
    """
    _design(tmp_path, {
        ("GINE", "IntegratedGradients", 0): [0.90],
        ("GINE", "Saliency", 0): [0.80],
        ("GINE", "GNNExplainer", 0): [0.70],
        ("GINE", "GuidedBackprop", 0): [0.60],
        ("GPS", "IntegratedGradients", 0): [0.40],
        ("GPS", "Saliency", 0): [0.30],
        ("GPS", "GNNExplainer", 0): [0.20],
        ("GPS", "GuidedBackprop", 0): [0.10],
    })
    cup = within_backbone_coupling(load_arms(tmp_path))
    assert set(cup) == {"GINE", "GPS"}
    for bb, (rho, p, n, exact) in cup.items():
        assert n == 4
        assert rho == pytest.approx(-1.0), bb
        # n=4 is inside the exact range, so the p must be the permutation one.
        assert exact is True, bb
        assert p == pytest.approx(2 / 24), bb


def test_records_without_the_metric_do_not_become_zero(tmp_path):
    """A cell with no ground truth must be absent, not scored at chance.

    The failure this guards against put GraphMask at a plausible-looking
    number twice; a metric that is missing must read as missing.
    """
    d = tmp_path / "MUTAG__GINE__PGExplainer__scaffold" / "seed-0"
    d.mkdir(parents=True)
    (d / "records.json").write_text(json.dumps(
        [{"occ_spearman": 0.4}, {"occ_spearman": 0.2}]))
    arm = load_arms(tmp_path)[0]
    assert arm.metrics["gt_auroc"] is None
    assert arm.metrics["occ_spearman"] == pytest.approx(0.3)
    assert transport(load_arms(tmp_path), "gt_auroc") == []


# --- exact permutation p-values -------------------------------------------
#
# The transport coefficient is computed over six attributors. scipy's
# spearmanr returns a t-approximation that is not valid at that n: it placed
# the two strongest coefficients in this design at p = 0.042, which the paper
# reported as significant, while the exact enumeration places them at 0.058.
# These tests pin the exact route and the fact that it disagrees.

def test_the_exact_p_value_is_enumerated_not_approximated():
    from molsanity.benchmark.crossed import exact_spearman_p

    # rho = +1 on n ranks can arise from exactly one permutation, and the
    # two-sided tail adds the rho = -1 mirror: 2/n!.
    assert exact_spearman_p(1.0, 6) == pytest.approx(2 / 720)
    assert exact_spearman_p(-1.0, 6) == pytest.approx(2 / 720)
    # The whole distribution is in the two-sided tail of rho = 0.
    assert exact_spearman_p(0.0, 6) == pytest.approx(1.0)


def test_the_exact_p_disagrees_with_scipy_at_six_points():
    from scipy.stats import spearmanr

    from molsanity.benchmark.crossed import exact_spearman_p

    # The observed coefficient of both strongest comparisons in the design,
    # as an exact rational: 1 - 6*sum(d^2)/(n(n^2-1)) with sum(d^2) = 6,
    # which is the permutation [0,1,2,4,5,3] used below.
    rho = 1 - 6 * 6 / (6 * 35)
    assert rho == pytest.approx(0.8285714)
    assert exact_spearman_p(rho, 6) == pytest.approx(42 / 720, abs=1e-9)
    assert exact_spearman_p(rho, 6) > 0.05, (
        "the exact p must not clear 0.05 -- the paper's claim of significance "
        "rested on the approximation")
    # And the approximation really is the more permissive of the two.
    approx = spearmanr([0, 1, 2, 3, 4, 5], [0, 1, 2, 4, 5, 3]).pvalue
    assert approx < 0.05 < exact_spearman_p(rho, 6)


def test_ties_in_the_null_distribution_are_not_split():
    """Regression: the float route mis-binned tied rho values.

    Many permutations share a rho. Enumerating in floating point and
    comparing with ``>=`` split tie groups and undercounted the tail, giving
    p = 0.033 where the exact answer is 0.058 -- which would have flipped the
    significance verdict back the wrong way.
    """
    from molsanity.benchmark.crossed import _rho_distribution

    dist = _rho_distribution(6)
    assert sum(c for _, c in dist) == 720
    assert len({v for v, _ in dist}) < 720, "rho values must be tied in groups"
    # Symmetric about zero.
    pos = {round(v, 12): c for v, c in dist if v > 0}
    neg = {round(-v, 12): c for v, c in dist if v < 0}
    assert pos == neg


def test_the_critical_value_bounds_what_this_design_can_detect():
    from molsanity.benchmark.crossed import exact_spearman_critical

    crit = exact_spearman_critical(6)
    assert crit == pytest.approx(0.8857142857)
    # This is the point of reporting it: the design cannot certify any
    # coefficient weaker than this, however clean the separation looks.
    assert exact_spearman_critical(6, alpha=0.01) > crit


def test_a_comparison_too_large_to_enumerate_says_so():
    """Past the enumerable size the exact p is None, never an approximation.

    The cap moved from 8 to 10 when the distribution was rebinned on the
    integer sum of squared rank differences instead of on Fractions, which is
    what the within-backbone coupling at n=10 needed. 11! is forty times 10!
    and is still refused.
    """
    from molsanity.benchmark.crossed import (_EXACT_MAX_N, exact_spearman_p)

    assert exact_spearman_p(0.5, _EXACT_MAX_N + 1) is None, (
        "must return None rather than hand back an approximation under an "
        "exact name")
    assert exact_spearman_p(0.5, _EXACT_MAX_N) is not None
    # The values the manuscript quotes, so a change of binning cannot move
    # them silently: at n=5 only a perfect coefficient clears 0.05, at n=10
    # the threshold is reachable.
    from molsanity.benchmark.crossed import exact_spearman_critical
    assert exact_spearman_critical(5) == pytest.approx(1.0)
    assert exact_spearman_critical(6) == pytest.approx(0.8857142857, abs=1e-9)
    assert exact_spearman_critical(10) == pytest.approx(0.6484848485, abs=1e-9)


# --- the exact null must follow the data, not an idealised permutation ---

def test_average_ranks_matches_the_convention_spearman_uses():
    from scipy.stats import rankdata

    from molsanity.benchmark.crossed import average_ranks

    for vals in ([3.0, 1.0, 2.0], [1.0, 1.0, 2.0], [5.0, 5.0, 5.0, 1.0],
                 [0.99921875, 0.99921875, 0.5, 0.2, 0.1]):
        assert list(average_ranks(vals)) == pytest.approx(
            list(rankdata(vals))), vals


def test_tie_free_input_takes_the_cached_tie_free_null_unchanged():
    """The fix must not move a single p-value that was already right."""
    import random

    from scipy.stats import spearmanr

    from molsanity.benchmark.crossed import (exact_spearman_p,
                                             exact_spearman_p_from_values)

    rng = random.Random(0)
    for n in (5, 6, 8):
        for _ in range(12):
            xs = list(range(n))
            ys = rng.sample(range(n), n)
            rho = float(spearmanr(xs, ys).correlation)
            p, tied = exact_spearman_p_from_values(xs, ys)
            assert tied is False
            assert p == pytest.approx(exact_spearman_p(rho, n), abs=1e-12)


def test_a_tie_changes_the_answer_and_can_change_it_either_way():
    r"""The tie-free null is simply the wrong null for a tied comparison.

    It is tempting to assume respecting a tie can only make $p$ larger, since
    tied average ranks shrink the reachable range of $\rho$. That is false:
    the reachable values also thin out, so the observed coefficient can sit
    further into a shorter tail. Both directions occur at $n=5$, which is why
    the manuscript quotes the measured move for its own comparison instead of
    asserting a direction.
    """
    from scipy.stats import spearmanr

    from molsanity.benchmark.crossed import (exact_spearman_p,
                                             exact_spearman_p_from_values)

    def both(xs, ys):
        rho = float(spearmanr(xs, ys).correlation)
        aware, tied = exact_spearman_p_from_values(xs, ys)
        assert tied is True
        return exact_spearman_p(rho, len(xs)), aware

    x = [5.0, 4.0, 3.0, 2.0, 1.0]
    up_free, up_aware = both(x, [2.0, 4.0, 4.0, 1.0, 3.0])
    assert up_aware > up_free, (up_free, up_aware)
    dn_free, dn_aware = both(x, [1.0, 3.0, 3.0, 5.0, 4.0])
    assert dn_aware < dn_free, (dn_free, dn_aware)


def test_the_tied_null_is_a_probability_distribution():
    from molsanity.benchmark.crossed import (_tied_rho_distribution,
                                             average_ranks)

    rx = average_ranks([4.0, 3.0, 2.0, 1.0])
    ry = average_ranks([1.0, 2.0, 2.0, 4.0])
    dist = _tied_rho_distribution(rx, ry)
    assert sum(c for _, c in dist) == 24          # 4! index permutations
    assert all(-1.0 - 1e-9 <= v <= 1.0 + 1e-9 for v, _ in dist)
    # The null is symmetric about zero, as permuting a fixed pair must be.
    assert sum(v * c for v, c in dist) == pytest.approx(0.0, abs=1e-9)


def test_a_constant_ranking_has_no_exact_p_rather_than_a_wrong_one():
    from molsanity.benchmark.crossed import exact_spearman_p_from_values

    assert exact_spearman_p_from_values([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]) is None


def test_the_tie_audit_reports_both_readings_of_the_committed_design():
    """The captions advertise an exact test, so the tie has to be countable."""
    import pathlib

    from molsanity.benchmark.crossed import (discover_crossed_roots, load_arms,
                                             tie_audit)

    if not (pathlib.Path("results") / "artifacts").is_dir():
        pytest.skip("no crossed arms committed in this checkout")
    arms = [a for root in discover_crossed_roots() for a in load_arms(root)]
    if not arms:
        pytest.skip("no crossed arms committed in this checkout")
    got = tie_audit(arms, "gt_auroc", drop="GraphMask")
    assert got["n"] > 0
    if got["n_tied"]:
        _ds, _seed, free, aware = got["worst"]
        # Both readings are reported, and they are genuinely different -- a
        # tie that moved nothing would not be worth a caption.
        assert free != aware
        # Neither reading comes anywhere near significance on this design, so
        # the correction does not rescue or destroy a claim.
        assert min(free, aware) > 0.05


# --- a third seed on the primary arm ------------------------------------

def test_a_seed_added_later_is_read_by_every_crossed_measurement():
    """A landed seed must reach the coefficients, not just sit on disk.

    The arm's test AUC is parsed from its committed report, and the seed-2 run
    wrote its own; reading only ``RESULTS.md`` left that seed with no AUC and
    no macro, silently. The transport list and the consensus count must see it
    too.
    """
    import pathlib

    from molsanity.benchmark.crossed import (load_arms, predictive_quality,
                                             prediction_consensus, transport)

    root = pathlib.Path("results") / "artifacts" / "crossed"
    if not root.is_dir():
        pytest.skip("no crossed arm committed in this checkout")
    seeds = {a.seed for a in load_arms(root)}
    pq_seeds = {s for _bb, s in predictive_quality(root)}
    assert pq_seeds == seeds, (
        f"test AUC is missing for {sorted(seeds - pq_seeds)}: a seed landed "
        f"without its RESULTS report, so its macros are never emitted")
    five = [a for a in load_arms(root) if a.attributor != "GraphMask"]
    assert {t.seed for t in transport(five, "gt_auroc")} == seeds
    assert {s for _d, _b, _sp, s in prediction_consensus(root)} == seeds


def test_the_primary_arm_no_longer_claims_one_sign():
    """Two seeds agreed on the sign; a third did not, and that must show.

    Pinned because the prose once said "negative at both seeds", which is the
    kind of sentence that keeps typesetting cleanly after a third seed lands.
    If this ever reads as a single sign again, the claim has to be rechecked
    rather than the test relaxed.
    """
    import pathlib

    from molsanity.benchmark.crossed import load_arms, transport

    root = pathlib.Path("results") / "artifacts" / "crossed"
    if not root.is_dir():
        pytest.skip("no crossed arm committed in this checkout")
    ts = transport([a for a in load_arms(root) if a.attributor != "GraphMask"],
                   "gt_auroc")
    if len(ts) < 3:
        pytest.skip("fewer than three seeds landed on the primary arm")
    assert len({t.rho > 0 for t in ts}) > 1, (
        "the primary arm's seeds agree on the sign again; the manuscript "
        "says they do not and the prose must be rechecked")


def test_the_schema_audit_sees_the_code_change_behind_the_third_seed():
    """The confound the manuscript now discloses must be measured, not typed.

    The third seed on the primary arm was described as "nothing changed but
    the seed". Its configuration differs only in the seed; its record schema
    does not. This pins the measurement so the next seed landed on an existing
    arm cannot reintroduce the claim silently. Seeds landed after it share the
    newer schema, so the arm must read as exactly two schemas however many
    seeds it grows to.
    """
    import pathlib

    from molsanity.benchmark.crossed import schema_provenance

    root = pathlib.Path("results") / "artifacts"
    if not (root / "crossed").is_dir():
        pytest.skip("no crossed arm committed in this checkout")
    sp = schema_provenance(root)
    assert "crossed" in sp
    primary = sp["crossed"]
    if len(primary["seeds"]) < 3:
        pytest.skip("fewer than three seeds landed on the primary arm")
    assert not primary["uniform"], (
        "the primary arm now reads as one schema; if the older seeds were "
        "recomputed, the manuscript's disclosure of the confound is stale "
        "and must be removed rather than this test relaxed")
    # The specific shape of the change, so a different drift is not silently
    # described by the sentence written for this one.
    assert primary["removed"] == ["gt_topk_tied"]
    assert all(f.startswith("dir_") for f in primary["added"]
               if f != "gt_topk_n_tied")
    # Every seed after the first two shares the newer schema. Pinning
    # ``newest == [2]`` meant a fourth seed written by the same newer code
    # failed this test for being new, which is the opposite of what it is for:
    # what must not happen is a *third* schema appearing unannounced.
    assert primary["oldest"] == [0, 1]
    assert primary["newest"] == [s for s in primary["seeds"] if s >= 2], (
        "a seed landed on the primary arm carries neither the older schema "
        "nor the newer one; the manuscript describes two, not three")


def test_a_uniform_arm_reads_as_uniform():
    """The audit must not flag an arm that has no drift."""
    import pathlib

    from molsanity.benchmark.crossed import schema_provenance

    root = pathlib.Path("results") / "artifacts"
    sp = schema_provenance(root)
    uniform = [k for k, v in sp.items() if v["uniform"]]
    if not uniform:
        pytest.skip("every committed arm is split")
    for k in uniform:
        assert sp[k]["added"] == [] and sp[k]["removed"] == []
        assert len(set(sp[k]["seeds"].values())) == 1


def test_reproduction_diff_reports_zero_against_itself(tmp_path):
    """An arm diffed against a copy of itself has nothing to report.

    The control for the schema audit is a recomputation diff, so the diff has
    to read zero when nothing differs -- including on a NaN, which is why it
    goes through the same equality the revalidation uses.
    """
    import json
    import math

    from molsanity.benchmark.crossed import reproduction_diff

    recs = [{"gt_auroc": 0.7, "pred": 1, "occ_spearman": math.nan},
            {"gt_auroc": math.nan, "pred": 0, "occ_spearman": 0.3}]
    for root in ("a", "b"):
        d = tmp_path / root / "MUTAG__GINE__IntegratedGradients__scaffold" / "seed-0"
        d.mkdir(parents=True)
        (d / "records.json").write_text(json.dumps(recs))
    got = reproduction_diff(tmp_path / "a", tmp_path / "b")
    assert got["n_cells"] == 1 and got["n_records"] == 2
    assert got["n_differing"] == 0 and got["fields"] == {}
    assert got["missing"] == []


def test_reproduction_diff_counts_the_field_and_the_molecule(tmp_path):
    """And it must report *which* field moved, not only that something did."""
    import json

    from molsanity.benchmark.crossed import reproduction_diff

    base = [{"gt_auroc": 0.7, "pred": 1}, {"gt_auroc": 0.5, "pred": 0}]
    moved = [{"gt_auroc": 0.7, "pred": 1}, {"gt_auroc": 0.6, "pred": 1}]
    for root, recs in (("a", base), ("b", moved)):
        d = tmp_path / root / "MUTAG__GINE__Saliency__scaffold" / "seed-1"
        d.mkdir(parents=True)
        (d / "records.json").write_text(json.dumps(recs))
    got = reproduction_diff(tmp_path / "a", tmp_path / "b")
    assert got["fields"] == {"gt_auroc": 1, "pred": 1}
    assert got["n_differing"] == 2
    assert got["cells"][("MUTAG__GINE__Saliency__scaffold", 1)] == 2
    # Restricted to one field, only that field is counted.
    one = reproduction_diff(tmp_path / "a", tmp_path / "b", ("gt_auroc",))
    assert one["fields"] == {"gt_auroc": 1} and one["n_differing"] == 1


def test_the_tied_resolution_limit_is_lower_not_higher():
    """The direction two drafts asserted wrongly, pinned by measurement.

    Both drafts said a tie makes the quoted tie-free limit "optimistic". On
    both tied comparisons in this design the limit computed from the observed
    ranks is *lower* than the tie-free one -- and at n=5 the tie-free limit is
    a perfect coefficient the ranks cannot reach at all, so quoting it says the
    comparison can never be significant when its own extreme can.
    """
    from molsanity.benchmark.crossed import (
        exact_spearman_critical, exact_spearman_critical_from_values)

    # The real tied pattern: average ranks (1, 3.5, 3.5, 2, 5) against a
    # tie-free ranking, as it occurs on MolMotif seed 1.
    xs = [0.10, 0.30, 0.30, 0.20, 0.40]
    ys = [0.40, 0.20, 0.10, 0.30, 0.35]
    got = exact_spearman_critical_from_values(xs, ys)
    assert got is not None
    crit, reach, tied = got
    assert tied
    free = exact_spearman_critical(5)
    assert free == 1.0
    assert crit < free, "the tie-aware limit is not lower; the prose asserts it is"
    assert reach < free, (
        "the tie-free limit is reachable by these ranks, so the manuscript's "
        "'unreachable' clause is wrong")
    assert crit == pytest.approx(reach), (
        "at n=5 the only significant value under this tied null is the "
        "extreme; if that changed, the sentence built on it must be rechecked")


def test_a_tie_free_comparison_gets_the_tie_free_limit():
    """And the new entry point must not disturb the untied case."""
    from molsanity.benchmark.crossed import (
        exact_spearman_critical, exact_spearman_critical_from_values)

    for n in (5, 6, 8, 10):
        xs = list(range(n))
        ys = [x * 1.7 + 0.3 for x in xs]
        got = exact_spearman_critical_from_values(xs, ys)
        assert got is not None
        crit, reach, tied = got
        assert not tied
        assert crit == pytest.approx(exact_spearman_critical(n))
        assert reach == pytest.approx(1.0)


def test_the_coupling_tie_audit_finds_the_coupling_the_other_audit_missed():
    """`tie_audit` iterates transport() only; one coupling is tied as well."""
    import pathlib

    from molsanity.benchmark.crossed import (coupling_tie_audit, load_arms,
                                             tie_audit)

    parent = pathlib.Path("results") / "artifacts"
    arms = [a for root in sorted(parent.glob("crossed*"))
            for a in load_arms(root) if a.attributor != "GraphMask"]
    if not arms:
        pytest.skip("no crossed arms committed in this checkout")
    cup = {}
    for root in sorted(parent.glob("crossed*")):
        sub = [a for a in load_arms(root) if a.attributor != "GraphMask"]
        if sub:
            got = coupling_tie_audit(sub)
            cup[root.name] = got
    assert any(v["n_tied"] for v in cup.values()), (
        "no coupling reads as tied; if the data changed, the body's coupling "
        "tie sentence is stale and must be removed rather than this relaxed")
    # And the transport audit, which covers a different set, still reports its
    # own tie -- the two audits are not substitutes for one another.
    assert tie_audit(arms, "gt_auroc")["n_tied"] >= 1


def test_two_disagreeing_reports_in_one_arm_raise(tmp_path):
    """A stray RESULTS file must not silently supply an arm's test AUC."""
    from molsanity.benchmark.crossed import predictive_quality

    table = ("| backbone | seed | auc |\n| --- | --- | --- |\n"
             "| GINE | 0 | {} |\n")
    (tmp_path / "RESULTS.md").write_text(table.format("0.943"))
    assert predictive_quality(tmp_path) == {("GINE", 0): 0.943}
    # A backup file is ignored by the exact pattern.
    (tmp_path / "RESULTS_OLD.md").write_text(table.format("0.111"))
    assert predictive_quality(tmp_path) == {("GINE", 0): 0.943}
    # A per-seed report that contradicts the main one is an error, not a
    # silent first-wins.
    (tmp_path / "RESULTS_seed0.md").write_text(table.format("0.222"))
    with pytest.raises(ValueError, match="disagree"):
        predictive_quality(tmp_path)


# --- The Monte Carlo permutation null used past the enumerable range -------
#
# The couplings sat at n=15 after the third seeds and fell back to scipy's
# t-approximation -- the same approximation this work disavows for its n=5
# transport coefficients. These pin the replacement.

def test_the_montecarlo_null_agrees_with_enumeration_where_both_exist():
    """At n <= 10 the two can be compared directly, so they must agree."""
    import random
    from molsanity.benchmark.crossed import (
        exact_spearman_p_from_values, permutation_spearman_p_from_values)
    rng = random.Random(11)
    checked = 0
    for _ in range(8):
        n = rng.choice([5, 6, 7, 8])
        xs = [rng.random() for _ in range(n)]
        ys = [rng.random() for _ in range(n)]
        ex = exact_spearman_p_from_values(xs, ys)
        mc = permutation_spearman_p_from_values(xs, ys, n_resamples=40_000)
        if ex is None or mc is None:
            continue
        checked += 1
        p_mc, se = mc
        assert abs(ex[0] - p_mc) < 5 * se + 0.005, (n, ex[0], p_mc, se)
    assert checked >= 5, "too few comparable draws to be a real check"


def test_it_is_deterministic():
    """A seed that moved between runs would move a reported number."""
    from molsanity.benchmark.crossed import permutation_spearman_p_from_values
    xs = [3.0, 1.0, 4.0, 1.5, 5.0, 9.0, 2.0, 6.0]
    ys = [2.0, 7.0, 1.0, 8.0, 2.5, 8.5, 0.5, 4.0]
    a = permutation_spearman_p_from_values(xs, ys, n_resamples=20_000)
    b = permutation_spearman_p_from_values(xs, ys, n_resamples=20_000)
    assert a == b


def test_it_never_returns_zero():
    """A permutation test is not entitled to report probability zero."""
    from molsanity.benchmark.crossed import permutation_spearman_p_from_values
    xs = list(range(12))
    ys = list(range(12))          # a perfect, unmissable correlation
    p, se = permutation_spearman_p_from_values(xs, ys, n_resamples=5_000)
    assert 0 < p <= 1
    assert p == pytest.approx(1 / 5_001, rel=1e-6)


def test_a_constant_ranking_has_no_test():
    from molsanity.benchmark.crossed import permutation_spearman_p_from_values
    assert permutation_spearman_p_from_values([1, 1, 1, 1], [1, 2, 3, 4]) is None


def test_the_couplings_never_use_the_t_approximation(tmp_path):
    """Past the enumerable range the p must be Monte Carlo, not asymptotic.

    Checked by method rather than by value: the two agree closely at n=15,
    so an equality check against scipy would pass under either.
    """
    from pathlib import Path
    from scipy.stats import spearmanr
    from molsanity.benchmark.crossed import (coupling_p_detail,
                                             exact_spearman_p_from_values,
                                             permutation_spearman_p_from_values,
                                             crossed_arms_by_dataset,
                                             within_backbone_coupling)
    root = Path(__file__).resolve().parents[1] / "results" / "artifacts"
    if not root.is_dir():
        pytest.skip("no committed arms")
    groups = crossed_arms_by_dataset(root)
    seen = 0
    for ds, arms in groups.items():
        five = [a for a in arms if a.attributor != "GraphMask"]
        det = coupling_p_detail(five)
        for bb, (_r, p, n, ex) in within_backbone_coupling(five).items():
            seen += 1
            assert bb in det and det[bb]["n"] == n
            sub = [a for a in five if a.backbone == bb
                   and a.metrics.get("occ_spearman") is not None
                   and a.metrics.get("gt_auroc") is not None]
            xs = [a.metrics["occ_spearman"] for a in sub]
            ys = [a.metrics["gt_auroc"] for a in sub]
            if ex:
                assert det[bb]["method"] == "enumerated"
                assert p == exact_spearman_p_from_values(xs, ys)[0]
            else:
                assert det[bb]["method"] == "montecarlo", (ds, bb)
                assert det[bb]["n_resamples"] >= 100_000
                assert 0 < det[bb]["mc_se"] < 0.01
                # The returned p must BE the permutation one. Checking only
                # the method descriptor passed while the coupling itself
                # went back to scipy: the two agree closely at n=15, so an
                # approximate comparison would not have caught it either.
                assert p == permutation_spearman_p_from_values(xs, ys)[0]
                assert p != float(spearmanr(xs, ys).pvalue), (ds, bb)
            assert 0 < p <= 1
    assert seen, "no couplings found to check"
