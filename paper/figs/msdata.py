"""Single source of truth for every number that reaches the manuscript.

Reads the **committed `results/` folder** — the output of the `full.yaml` run —
and nothing else. Nothing is hard-coded, interpolated or hand-entered:

  results/RESULTS.md                classification + regression audit matrices
  results/BENCHMARK.md              head-to-head matrix (stability / GraphFramEx
                                    characterisation / PyG-DIG unfaithfulness)
  results/PROGRESS.md               per-cell run ledger: done / failed / skipped
  results/artifacts/audit/<cell>/   per-molecule records + per-cell aggregate
  results/artifacts/run_manifest.json  seed, versions, hardware
  configs/full.yaml                 the planned grid, used to report coverage

Provenance note (important, and enforced in code): ``RESULTS.md`` is keyed by
cell and the last writer wins, so it still contains rows from *earlier*
reduced-budget runs for cells that failed in the latest run. A row is treated as
belonging to the current run only if that cell has per-molecule records under
``results/artifacts/audit/``; everything else is labelled ``carried``.
"""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RES = REPO / "results"
AUDIT = RES / "artifacts" / "audit"

# --- dataset regimes -------------------------------------------------------
# Generated graphs, not molecules. ShapeGGen belongs here and was missing, so
# every "the most X molecular cell" exemplar could be filled by a ShapeGGen
# cell -- and the weakest-model exemplar was. Kept in step with GT_EXACT_SYNTH
# below by the assertion at the end of this block.
SYNTHETIC = {"SynthMotifs", "SynthMotifsXL", "BA-2Motifs", "ShapeGGen"}
REGRESSION = {"ESOL", "FreeSolv", "Lipophilicity"}


def regime_of(dataset: str) -> str:
    if dataset in SYNTHETIC:
        return "synthetic"
    if dataset in REGRESSION:
        return "regression"
    return "classification"


# Exact node ground truth on non-molecular graphs: the motif is injected, so the
# labels are exact, but there is no Bemis-Murcko scaffold and hence no chemical
# shift contrast.
GT_EXACT_SYNTH = {"SynthMotifs", "SynthMotifsXL", "BA-2Motifs", "ShapeGGen"}
assert GT_EXACT_SYNTH <= SYNTHETIC, (
    "a dataset with exact synthetic node labels that SYNTHETIC does not know "
    "about will be selected as a 'molecular' exemplar: " +
    ", ".join(sorted(GT_EXACT_SYNTH - SYNTHETIC)))
# Exact node ground truth on real molecules. For MolMotif/MolMotifHard the
# label IS the presence of the substructure, so its atoms are the ground truth
# by construction; Benzene and FluorideCarbonyl carry the published per-atom
# rationales of Sanchez-Lengeling et al., which we did not author.
GT_EXACT_MOL = {"MolMotif", "MolMotifHard", "Benzene", "FluorideCarbonyl"}
GT_EXACT = GT_EXACT_SYNTH | GT_EXACT_MOL
GT_PROXY = {"MUTAG"}                          # chemically motivated nitro proxy

# The molecular ground-truth arms: the only datasets whose "scaffold" split is
# a chemical shift rather than an arbitrary deterministic partition, and so the
# only ones that may enter a shift contrast. Defined once, here, because it was
# defined twice: make_tables carried the five-arm tuple while fig_lead kept a
# local three-arm one, so the lead figure plotted 33 cells under a caption that
# said 47. Both modules read this now.
MOLECULAR_GT = ("MUTAG", "MolMotif", "MolMotifHard", "Benzene",
                "FluorideCarbonyl")
# The subset available before the GraphXAI loader carried SMILES. Recomputed on
# the same run so the prose can compare against the earlier reported result
# without quoting it.
PRIOR_GT = ("MUTAG", "MolMotif", "MolMotifHard")
# Fixed hue and marker per arm, never cycled, so an arm keeps its identity
# across figures. Okabe-Ito, and shape carries identity too, so it is never
# colour alone.
ARM_COLOR = {"MUTAG": "#D55E00", "MolMotifHard": "#0072B2",
             "MolMotif": "#009E73", "Benzene": "#CC79A7",
             "FluorideCarbonyl": "#000000"}
ARM_MARKER = {"MUTAG": "o", "MolMotifHard": "s", "MolMotif": "^",
              "Benzene": "D", "FluorideCarbonyl": "v"}


def backbone_sweep_arms(rows, attributor="IntegratedGradients", min_bb=4):
    """Molecular arms carrying enough backbones on both splits to compare.

    The backbone comparison is a split contrast, so it is only meaningful on
    an arm whose scaffold split is a chemical regime. Defined here because it
    was defined twice: make_tables selected a molecular arm while
    make_figures kept ``BB_DATASET = "SynthMotifs"``, so the figure plotted a
    non-molecular arm under a caption naming a molecular one.
    """
    out = []
    for ds in MOLECULAR_GT:
        per = {}
        for r in rows:
            if (r["dataset"] == ds and r["attributor"] == attributor
                    and r.get("gt_auroc") is not None):
                per.setdefault(r["split"], set()).add(r["backbone"])
        shared = per.get("random", set()) & per.get("scaffold", set())
        if len(shared) >= min_bb:
            out.append(ds)
    return out


def backbone_sweep_dataset(rows, **kw):
    """The single arm the backbone figure and its macros are read on."""
    cands = backbone_sweep_arms(rows, **kw)
    if not cands:
        return None
    # Prefer the exactly-labelled molecular arm built to resist a
    # single-element shortcut; otherwise take the first available.
    return "MolMotifHard" if "MolMotifHard" in cands else cands[0]

KEY_COLS = {"dataset", "backbone", "attributor", "split", "method A", "method B"}


def _f(tok: str):
    tok = tok.strip().replace("**", "")
    if tok in {"", "—", "-", "–", "n/a", "NA"}:
        return None
    try:
        v = float(tok)
    except ValueError:
        return None
    return None if math.isnan(v) else v


def _md_tables(text: str):
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("|") and i + 1 < len(lines) and re.match(
            r"^\|[\s:|-]+\|$", lines[i + 1].strip()
        ):
            header = [c.strip() for c in line.strip("|").split("|")]
            rows = []
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                j += 1
            yield header, rows
            i = j
        else:
            i += 1


def _to_recs(header, rows) -> list[dict]:
    out = []
    for r in rows:
        if len(r) != len(header):
            continue
        out.append({k: (v.strip() if k in KEY_COLS else _f(v))
                    for k, v in zip(header, r)})
    return out


def cell_key(r) -> tuple:
    return (r["dataset"], r["backbone"], r["attributor"], r["split"])


def cell_dir(key) -> Path:
    return AUDIT / "__".join(key)


@lru_cache(maxsize=1)
def current_cells() -> frozenset:
    """Cells with per-molecule records from the latest committed run."""
    if not AUDIT.exists():
        return frozenset()
    return frozenset(tuple(p.name.split("__")) for p in AUDIT.iterdir()
                     if p.is_dir() and len(p.name.split("__")) == 4)


# --- public loaders --------------------------------------------------------

@lru_cache(maxsize=1)
def load_results() -> tuple[tuple[dict, ...], tuple[dict, ...]]:
    """(classification rows, regression rows) from results/RESULTS.md.

    Each row gains ``provenance`` = "current" (this run produced per-molecule
    records for it) or "carried" (row survives from an earlier run).
    """
    txt = (RES / "RESULTS.md").read_text()
    cls = reg = None
    for header, rows in _md_tables(txt):
        hs = set(header)
        if {"dataset", "backbone", "attributor", "gt_auroc"} <= hs:
            cls = (header, rows)
        elif {"dataset", "backbone", "attributor", "rmse"} <= hs:
            reg = (header, rows)
    if cls is None or reg is None:
        raise KeyError("results/RESULTS.md: expected classification + regression matrices")
    cur = current_cells()
    out = []
    for pack in (cls, reg):
        recs = _collapse_seeds(_to_recs(*pack))
        for r in recs:
            r["regime"] = regime_of(r["dataset"])
            r["provenance"] = "current" if cell_key(r) in cur else "carried"
        out.append(tuple(recs))
    return out[0], out[1]


@lru_cache(maxsize=1)
def load_results_per_seed() -> tuple[tuple[dict, ...], tuple[dict, ...]]:
    """(classification rows, regression rows) from results/RESULTS.md, *not*
    collapsed over seeds.

    ``load_results`` averages every numeric field across seeds, which is right
    for the tables -- the manuscript reports one row per cell -- and wrong for
    any quality gate. A predictor that is anti-predictive at one seed and
    healthy at two pools to a healthy mean, so a floor applied downstream of
    the collapse cannot see the seed it exists to catch. Anything asking
    "was this particular checkpoint fit to be audited?" must read from here.
    """
    txt = (RES / "RESULTS.md").read_text()
    cls = reg = None
    for header, rows in _md_tables(txt):
        hs = set(header)
        if {"dataset", "backbone", "attributor", "gt_auroc"} <= hs:
            cls = (header, rows)
        elif {"dataset", "backbone", "attributor", "rmse"} <= hs:
            reg = (header, rows)
    if cls is None or reg is None:
        raise KeyError("results/RESULTS.md: expected classification + regression matrices")
    out = []
    for pack in (cls, reg):
        recs = _to_recs(*pack)
        for r in recs:
            r["regime"] = regime_of(r["dataset"])
        out.append(tuple(recs))
    return out[0], out[1]


def predictive_auc_by_seed(dataset: str, backbone: str,
                           split: str) -> dict[float | None, float]:
    """Per-seed test AUC for one cell family: ``{seed: auc}``.

    Every attributor of a cell family shares the predictor, so all of a seed's
    rows carry the same AUC; the value is taken from whichever rows that seed
    has. Seeds with no finite AUC (the regression arms) are absent.
    """
    cls, _ = load_results_per_seed()
    by_seed: dict[float | None, float] = {}
    for r in cls:
        if (r.get("dataset") != dataset or r.get("backbone") != backbone
                or r.get("split") != split):
            continue
        auc = r.get("auc")
        if not isinstance(auc, (int, float)) or math.isnan(float(auc)):
            continue
        by_seed.setdefault(r.get("seed"), float(auc))
    return by_seed


_NON_NUMERIC = {"dataset", "backbone", "attributor", "split", "task", "seed",
                "regime", "provenance"}


def _collapse_seeds(recs: list[dict]) -> list[dict]:
    """One row per cell, averaged over seeds, with the spread kept alongside.

    A multi-seed run writes one RESULTS.md row per (cell, seed). Every table and
    figure in the manuscript is one row per cell, so without this a three-seed
    run would silently triplicate every row. Each numeric field collapses to its
    across-seed mean and the standard deviation is kept as ``<field>_sd``, so a
    caption can state how much of a reported difference is seed noise.

    Single-seed runs pass through unchanged apart from gaining ``n_seeds`` = 1.
    """
    import math
    import statistics as st

    if not recs or not any(r.get("seed") is not None for r in recs):
        for r in recs:
            r["n_seeds"] = 1
        return recs

    groups: dict[tuple, list[dict]] = {}
    for r in recs:
        groups.setdefault(cell_key(r), []).append(r)

    collapsed = []
    for _key, group in groups.items():
        base = dict(group[0])
        seeds = sorted({r.get("seed") for r in group if r.get("seed") is not None})
        base["n_seeds"] = max(1, len(seeds))
        base["seeds"] = seeds
        base.pop("seed", None)
        if len(group) > 1:
            fields = set().union(*(r.keys() for r in group)) - _NON_NUMERIC
            for field in fields:
                vals = [r.get(field) for r in group]
                vals = [float(v) for v in vals
                        if isinstance(v, (int, float)) and not math.isnan(float(v))]
                if not vals:
                    continue
                base[field] = st.mean(vals)
                base[f"{field}_sd"] = st.stdev(vals) if len(vals) > 1 else 0.0
                if field == "auc":
                    # The worst seed survives the collapse, because the
                    # predictive-quality floor is applied to these rows by
                    # ``benchmark.selection`` and a mean cannot answer the
                    # question it asks. Kept for ``auc`` alone rather than
                    # every field: a row gaining a _min/_max for all 14 metrics
                    # is a different object, and the tables iterate these keys.
                    base["auc_min"] = min(vals)
                    base["auc_max"] = max(vals)
        collapsed.append(base)
    return collapsed


@lru_cache(maxsize=1)
def load_benchmark() -> tuple[dict, ...]:
    """Head-to-head matrix from results/BENCHMARK.md (this run's cells only)."""
    txt = (RES / "BENCHMARK.md").read_text()
    for header, rows in _md_tables(txt):
        if {"dataset", "backbone", "attributor", "occ_spearman",
            "stability"} <= set(header):
            recs = _to_recs(header, rows)
            cur = current_cells()
            for r in recs:
                r["regime"] = regime_of(r["dataset"])
                r["provenance"] = "current" if cell_key(r) in cur else "carried"
            return tuple(recs)
    raise KeyError("no head-to-head matrix in results/BENCHMARK.md")


@lru_cache(maxsize=1)
def load_records() -> dict:
    """{cell_key: [per-molecule record, ...]} from results/artifacts/audit/."""
    out = {}
    for key in sorted(current_cells()):
        p = cell_dir(key) / "records.json"
        if p.exists():
            out[key] = json.loads(p.read_text())
    return out


@lru_cache(maxsize=1)
def load_manifest() -> dict:
    return json.loads((RES / "artifacts" / "run_manifest.json").read_text())


@lru_cache(maxsize=1)
def load_ledger() -> tuple[dict, ...]:
    """The run ledger from results/PROGRESS.md: one entry per attempted cell."""
    txt = (RES / "PROGRESS.md").read_text()
    for header, rows in _md_tables(txt):
        if {"dataset", "backbone", "attributor", "status"} <= set(header):
            out = []
            for r in rows:
                if len(r) != len(header):
                    continue
                d = dict(zip(header, r))
                out.append({"dataset": d["dataset"].strip(),
                            "backbone": d["backbone"].strip(),
                            "attributor": d["attributor"].strip(),
                            "status": d["status"].strip(),
                            "detail": d.get("detail", "").strip()})
            return tuple(out)
    raise KeyError("no cell ledger in results/PROGRESS.md")


def ledger_tally() -> dict:
    led = load_ledger()
    t = {"done": 0, "failed": 0, "skipped": 0, "other": 0}
    for e in led:
        t[e["status"] if e["status"] in t else "other"] += 1
    return t


# --- statistics computed from the committed per-molecule records -----------

def _finite_pairs(a, b):
    out = [(x, y) for x, y in zip(a, b)
           if x is not None and y is not None
           and not math.isnan(x) and not math.isnan(y)]
    return [x for x, _ in out], [y for _, y in out]


def spearman(a, b):
    from scipy.stats import spearmanr
    a, b = _finite_pairs(a, b)
    if len(a) < 3:
        return float("nan"), float("nan")
    r = spearmanr(a, b)
    return float(r.correlation), float(r.pvalue)


def paired_wilcoxon(a, b):
    """Paired Wilcoxon signed-rank over molecules present in both lists.

    ``p`` is two-sided; ``p_greater`` is the one-sided probability under the
    alternative that ``a`` exceeds ``b``, asked of scipy rather than obtained
    by halving ``p``. The two coincide only when the observed effect runs in
    the hypothesised direction, so any directional claim must read
    ``p_greater``. See ``molsanity.audit.stats.paired_wilcoxon``, which carries
    the same contract for the package-side tables.
    """
    from scipy.stats import wilcoxon
    import numpy as np
    a, b = _finite_pairs(a, b)
    if len(a) < 5:
        return {"n": len(a), "median_delta": float("nan"), "p": float("nan"),
                "p_greater": float("nan")}
    d = np.asarray(a) - np.asarray(b)
    med = float(np.median(d))
    if not d.any():
        return {"n": len(a), "median_delta": med, "p": float("nan"),
                "p_greater": float("nan")}
    try:
        p = float(wilcoxon(a, b).pvalue)
    except Exception:
        p = float("nan")
    try:
        p1 = float(wilcoxon(a, b, alternative="greater").pvalue)
    except Exception:
        p1 = float("nan")
    return {"n": len(a), "median_delta": med, "p": p, "p_greater": p1}


def benjamini_hochberg(pvalues) -> list[float]:
    """Benjamini-Hochberg adjusted p-values (q-values) for a family of tests.

    Every paired test in this paper belongs to a family: the attributor-vs-
    attributor contrasts within a cell, and the selection tests across cells.
    Reporting raw p-values across dozens of such tests inflates the false
    discovery rate, which is why the tables previously carried a note saying
    they should be read as descriptive. Controlling the FDR at the family level
    lets the surviving contrasts be read as findings instead.

    Returns adjusted values in the input order. NaN inputs stay NaN and are
    excluded from the family size, since a test that could not be computed is
    not a test that was performed.
    """
    import math

    idx = [i for i, p in enumerate(pvalues)
           if p is not None and not (isinstance(p, float) and math.isnan(p))]
    m = len(idx)
    out = [float("nan")] * len(pvalues)
    if m == 0:
        return out
    order = sorted(idx, key=lambda i: pvalues[i])
    # Step up from the largest p, enforcing monotonicity.
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        q = min(prev, float(pvalues[i]) * m / rank)
        out[i] = q
        prev = q
    return out


def by_graph(records) -> dict:
    return {r["graph_id"]: r for r in records}


#: Mean total prediction movement below which the occlusion operator carries no
#: signal, so every quantity derived from it is a ratio of noise to noise.  Set
#: an order of magnitude below the smallest response measured on any molecular
#: dataset, and matched by ``scripts/validity_gate.py``.
INERT_RESPONSE = 0.05

#: The package calls a rationale used when reliance exceeds this
#: (``molsanity/audit/rationale.py``); pinned to that source by a test.
RELIANCE_USES = 0.5


def occlusion_response(records_by_cell=None) -> dict:
    """{dataset: mean total prediction movement under occlusion}.

    Fidelity+ removes the salient atoms and Fidelity- removes the rest, so
    ``|fid+| + |fid-|`` is how far the prediction travels when the molecule is
    taken apart.  This is a property of the *model and the operator*, not of any
    attribution, and unlike the reliance recovery used by the validity gate it
    is defined for datasets that have no ground-truth mask.
    """
    recs = load_records() if records_by_cell is None else records_by_cell
    tot: dict[str, list[float]] = {}
    for key, rows in recs.items():
        for r in rows:
            fp, fm = r.get("fidelity_plus"), r.get("fidelity_minus")
            if fp is None or fm is None:
                continue
            try:
                fp, fm = float(fp), float(fm)
            except (TypeError, ValueError):
                continue
            if fp != fp or fm != fm:
                continue
            tot.setdefault(key[0], []).append(abs(fp) + abs(fm))
    return {ds: sum(v) / len(v) for ds, v in tot.items() if v}


def inert_datasets(records_by_cell=None,
                   threshold: float = INERT_RESPONSE) -> frozenset:
    """Datasets where occlusion does not move the prediction.

    Occlusion zeroes node *features* and leaves ``edge_index`` intact, so a
    model that classifies from topology alone is invisible to it.  Every
    occlusion-derived quantity -- occ_spearman, occ_top1_agreement, fidelity,
    and the rationale reliance the validity gate filters on -- is then noise
    over noise and must not be reported or ranked for those datasets.
    """
    return frozenset(ds for ds, v in occlusion_response(records_by_cell).items()
                     if v < threshold)


def prediction_consensus(records_by_cell=None) -> dict:
    """Which attributor arms were scored against a different predictor.

    Within one (dataset, backbone, split) the checkpoint and the molecules are
    identical, so every arm must record the same predicted class and the same
    confidence for a given molecule.  An explainer that leaves its ``explain``
    flag set, or that is handed an unfrozen model, does not -- the defect found
    for GraphMask on the crossed arms and repaired there by freezing the
    predictor.  This applies the same test to every arm of every cell family.

    Returns ``{(dataset, backbone, split, attributor): {...}}`` for each arm
    comparable against at least two others, counting the molecules where its
    predicted class differs from the other arms' majority and where its
    confidence differs from their median by more than ``1e-4`` (far above the
    ~1e-8 float32 batching noise seen between agreeing arms).
    """
    import statistics as _st

    recs = load_records() if records_by_cell is None else records_by_cell
    mols: dict[tuple, dict] = {}
    for (ds, bb, at, sp), rows in recs.items():
        for r in rows:
            mols.setdefault((ds, bb, sp, r.get("graph_id")), {})[at] = r
    out: dict[tuple, dict] = {}
    for (ds, bb, sp, _gid), arms in mols.items():
        if len(arms) < 3:
            continue
        for at, r in arms.items():
            others = [o for a, o in arms.items() if a != at]
            confs = [float(o["confidence"]) for o in others
                     if o.get("confidence") is not None]
            preds = [o.get("pred") for o in others if o.get("pred") is not None]
            if not confs or not preds:
                continue
            e = out.setdefault((ds, bb, sp, at),
                               {"comparable": 0, "pred_differs": 0,
                                "conf_differs": 0, "max_conf_gap": 0.0})
            e["comparable"] += 1
            if r.get("pred") is not None and r["pred"] != _st.mode(preds):
                e["pred_differs"] += 1
            if r.get("confidence") is not None:
                gap = abs(float(r["confidence"]) - _st.median(confs))
                if gap > 1e-4:
                    e["conf_differs"] += 1
                e["max_conf_gap"] = max(e["max_conf_gap"], gap)
    return out


def divergent_arms(records_by_cell=None, min_pred_differs: int = 1) -> dict:
    """The arms of ``prediction_consensus`` that disagree about the model."""
    return {k: v for k, v in prediction_consensus(records_by_cell).items()
            if v["pred_differs"] >= min_pred_differs}


def odd_sample_arms(records_by_cell=None) -> dict:
    """Arms that audited a different set of molecules from their siblings.

    The crossed design compares attributors on the *same* molecules, and every
    within-block comparison -- the bolded winner of a dataset x split block, the
    selection test, the rank-transport tables -- assumes that holds.  An arm
    whose audited ``graph_id`` set differs from the majority set in its
    (dataset, backbone, split) family breaks the assumption, and the numbers for
    that arm are not comparable with the rest of its block.

    Returns ``{(dataset, backbone, attributor, split): n_outside_majority}``.
    """
    recs = load_records() if records_by_cell is None else records_by_cell
    fam: dict[tuple, dict] = {}
    for (ds, bb, at, sp), rows in recs.items():
        fam.setdefault((ds, bb, sp), {})[at] = frozenset(
            r.get("graph_id") for r in rows)
    out: dict[tuple, int] = {}
    for (ds, bb, sp), arms in fam.items():
        if len(arms) < 3:
            continue
        tally: dict[frozenset, int] = {}
        for s in arms.values():
            tally[s] = tally.get(s, 0) + 1
        majority = max(tally, key=lambda s: (tally[s], len(s)))
        if tally[majority] < 2:
            continue
        for at, s in arms.items():
            if s != majority:
                out[(ds, bb, at, sp)] = len(s - majority)
    return out


def attributor_cells(dataset: str, backbone: str, split: str) -> dict:
    """{attributor: records} for every audited attributor of one cell family."""
    out = {}
    for key, recs in load_records().items():
        if key[0] == dataset and key[1] == backbone and key[3] == split:
            out[key[2]] = recs
    return out


def cell_mean(records, field) -> float:
    vals = [r.get(field) for r in records]
    vals = [v for v in vals if v is not None and not math.isnan(v)]
    return sum(vals) / len(vals) if vals else float("nan")


def bootstrap_ci(records, field, n_boot: int = 2000, seed: int = 0):
    import numpy as np
    vals = np.array([r.get(field) for r in records if r.get(field) is not None],
                    dtype=float)
    vals = vals[np.isfinite(vals)]
    if vals.size < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    means = vals[rng.integers(0, vals.size, (n_boot, vals.size))].mean(axis=1)
    return (float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)))


FAITH_METRICS = ["occ_spearman", "fidelity_plus", "characterization"]


def predictive_auc(dataset: str, backbone: str, split: str) -> float:
    """The *worst seed's* test AUC for one cell family, or NaN.

    The worst seed and not the mean, because the floor's whole purpose is to
    catch a single checkpoint that came out anti-predictive, and an across-seed
    mean is precisely what hides one: 0.24, 0.90 and 0.90 pool to 0.68 and sail
    over a 0.50 floor.

    This read used to be ``min`` over ``load_results()``. That looked like the
    right guard and was not one. ``load_results`` runs ``_collapse_seeds``, so
    by the time the rows arrived here each cell was already one seed-averaged
    row per attributor, and every attributor of a cell shares the predictor --
    so the ``min`` ranged over identical numbers and returned the pooled mean.
    The docstring claimed the protection; the call to the collapsing loader,
    one line down, removed it. Checked against the committed corpus: of 74
    classification cell families, none had a pooled AUC at or below 0.50 while
    two (ShapeGGen/GINE on both splits) had a seed at 0.455 and 0.448. The
    floor was excluding nothing at all.
    """
    by_seed = predictive_auc_by_seed(dataset, backbone, split)
    return min(by_seed.values()) if by_seed else float("nan")


def selection_test(dataset: str, backbone: str, split: str,
                   auc_floor: float = 0.5) -> dict | None:
    """Would ranking attributors by a faithfulness metric pick the attributor
    the ground truth ranks best?  Recomputed here from the committed
    per-molecule records, because results/BENCHMARK_GT.md is empty for this run
    (its two target cells produced no records — see results/PROGRESS.md).

    A cell whose predictor does not rank above chance is not asked the
    question. Ranking attributors by how well they explain a model that is
    wrong is not a selection test: an anti-predictive model inverts the very
    quantity ``gt_auroc`` measures, so the attributor it crowns is an artefact
    of the inversion rather than a finding about attributors. Observed in the
    *pre-guard* pass of the selection re-run: MUTAG/GINE/scaffold seed 2
    trained to test AUC 0.240, and PGExplainer then "won" that cell at GT AUROC
    0.994 while Saliency scored 0.014 on the same molecules. Under the warmup
    guard that same cell selects epoch 122 and tests at 0.752, so the landed
    re-run (``results/artifacts/selection/``) contains no sub-chance checkpoint
    and this floor excludes nothing there either -- the example above is why
    the floor exists, not something still on disk.

    Such a cell is returned with ``excluded`` set rather than as ``None``, so
    that it is reported rather than quietly shrinking the denominator of a
    count. ``auc_floor=None`` disables the check, which is for reproducing a
    pre-guard number and not for ordinary use.
    """
    cells = attributor_cells(dataset, backbone, split)
    cells = {a: r for a, r in cells.items()
             if not math.isnan(cell_mean(r, "gt_auroc"))}
    if len(cells) < 2:
        return None
    by_seed = predictive_auc_by_seed(dataset, backbone, split)
    predictor = {"auc_by_seed": by_seed,
                 "auc_worst_seed": min(by_seed.values()) if by_seed else float("nan"),
                 "n_seeds": len(by_seed)}
    if auc_floor is not None:
        auc = predictor["auc_worst_seed"]
        if not math.isnan(auc) and auc <= auc_floor:
            # The per-seed values travel with the exclusion so a caption can
            # say *which* checkpoint failed, rather than quoting one scalar
            # that a reader cannot trace back to a seed.
            return {"dataset": dataset, "backbone": backbone, "split": split,
                    "excluded": {"reason": "predictor at or below chance",
                                 "test_auc": auc, "floor": auc_floor,
                                 "auc_by_seed": by_seed},
                    "predictor": predictor,
                    "attributors": sorted(cells), "selections": [],
                    "per_attributor": {}, "rank_correlation": {}}
    attrs = sorted(cells)
    gt = {a: cell_mean(cells[a], "gt_auroc") for a in attrs}
    gt_best = max(attrs, key=lambda a: gt[a])

    per_attr = {a: {"n_mol": len(cells[a]), "gt_auroc_mean": gt[a],
                    "gt_auroc_ci": bootstrap_ci(cells[a], "gt_auroc"),
                    **{m: cell_mean(cells[a], m) for m in FAITH_METRICS}}
                for a in attrs}

    selections, rank_corr = [], {}
    for m in FAITH_METRICS:
        vals = {a: cell_mean(cells[a], m) for a in attrs}
        if all(math.isnan(v) for v in vals.values()):
            continue
        pick = max(attrs, key=lambda a: (not math.isnan(vals[a]), vals[a]))
        rho, p_rho = spearman([vals[a] for a in attrs], [gt[a] for a in attrs])
        rank_corr[m] = {"rho": rho, "pvalue": p_rho}
        row = {"faithfulness_metric": m, "faithfulness_pick": pick,
               "faithfulness_pick_gt_auroc": gt[pick], "gt_best": gt_best,
               "gt_best_gt_auroc": gt[gt_best], "mismatch": pick != gt_best,
               "paired_gt_gap_median": None, "paired_gt_pvalue": None,
               "paired_gt_pvalue_onesided": None, "n_paired": None}
        if pick != gt_best:
            A, B = by_graph(cells[gt_best]), by_graph(cells[pick])
            shared = sorted(set(A) & set(B))
            w = paired_wilcoxon([A[g]["gt_auroc"] for g in shared],
                                [B[g]["gt_auroc"] for g in shared])
            # Both sidednesses travel together so the table can print either
            # without a reader having to transform one into the other.
            row.update(paired_gt_gap_median=w["median_delta"],
                       paired_gt_pvalue=w["p"],
                       paired_gt_pvalue_onesided=w["p_greater"],
                       n_paired=w["n"])
        selections.append(row)
    return {"dataset": dataset, "backbone": backbone, "split": split,
            "attributors": attrs, "gt_best": gt_best, "per_attributor": per_attr,
            "selections": selections, "rank_correlation": rank_corr,
            "predictor": predictor}


def regime_table(records, fields=("gt_auroc", "occ_spearman", "stability")) -> dict:
    """Confidence/correctness regime stratification from per-molecule records."""
    out = {}
    for reg in ("confident_correct", "confident_error", "borderline"):
        sub = [r for r in records if r.get("regime") == reg]
        out[reg] = {"n": len(sub),
                    **{f: cell_mean(sub, f) if sub else float("nan")
                       for f in fields}}
    return out


def calibration_linkage(records, metric="occ_spearman") -> dict:
    """Spearman(1 - |confidence - correct|, reliability) over molecules."""
    conf = [r.get("confidence") for r in records]
    corr = [r.get("correct") for r in records]
    rel = [r.get(metric) for r in records]
    x = [1.0 - abs(c - k) if c is not None and k is not None else None
         for c, k in zip(conf, corr)]
    rho, p = spearman(x, rel)
    n = len(_finite_pairs(x, rel)[0])
    return {"spearman": rho, "pvalue": p, "n": n, "metric": metric}


# --- coverage --------------------------------------------------------------

def planned_cells() -> list[dict]:
    txt = (REPO / "configs" / "full.yaml").read_text()
    cells = [{"dataset": m.group(1), "backbone": m.group(2),
              "attributor": m.group(3)}
             for m in re.finditer(
                 r"-\s*\{dataset:\s*([\w\-]+),\s*backbone:\s*(\w+),"
                 r"\s*attributor:\s*(\w+)\}", txt)]
    splits = ["scaffold"]
    m = re.search(r"^extra_splits:\s*\[([^\]]*)\]", txt, re.M)
    if m:
        splits += [s.strip() for s in m.group(1).split(",") if s.strip()]
    return [{**c, "split": s} for c in cells for s in splits]


def coverage() -> dict:
    cur = current_cells()
    cls, reg = load_results()
    rows = list(cls) + list(reg)
    carried = {cell_key(r) for r in rows if r["provenance"] == "carried"}
    planned = {(c["dataset"], c["backbone"], c["attributor"], c["split"])
               for c in planned_cells()}
    tally = ledger_tally()
    return {
        "n_planned": len(planned),
        "n_current": len(cur),
        "n_current_in_plan": len(planned & set(cur)),
        "n_carried": len(carried),
        "n_rows": len(rows),
        "pending": sorted(planned - set(cur)),
        "extra": sorted(set(cur) - planned),
        "ledger": tally,
        "datasets_current": sorted({k[0] for k in cur}),
        "backbones_current": sorted({k[1] for k in cur}),
        "attributors_current": sorted({k[2] for k in cur}),
        "carried_cells": sorted(carried),
    }


def failure_reasons() -> dict:
    """Group failed ledger entries by the (truncated) error they reported."""
    out: dict[str, list] = {}
    for e in load_ledger():
        if e["status"] != "failed":
            continue
        msg = e["detail"].split("(see ")[0].strip()
        out.setdefault(msg, []).append(e)
    return out


def fmt(v, nd=3, dash="—"):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return dash
    return f"{v:.{nd}f}"


if __name__ == "__main__":
    cls, reg = load_results()
    bench = load_benchmark()
    cov = coverage()
    recs = load_records()
    man = load_manifest()
    print(f"run          : {man['config_name']} @ {man['timestamp']} "
          f"(cuda={man['cuda']['available']}, seed={man['seed']})")
    print(f"ledger       : {cov['ledger']}")
    print(f"RESULTS.md   : {len(cls)} classification rows, {len(reg)} regression rows")
    print(f"  provenance : {sum(1 for r in list(cls)+list(reg) if r['provenance']=='current')}"
          f" current / {cov['n_carried']} carried from earlier runs")
    print(f"BENCHMARK.md : {len(bench)} cells")
    print(f"audit records: {len(recs)} cells, "
          f"{sum(len(v) for v in recs.values())} molecule records")
    print(f"coverage     : {cov['n_current_in_plan']}/{cov['n_planned']} planned "
          f"cell-runs produced records this run")
    print("\nfailures by reason:")
    for msg, cells in failure_reasons().items():
        print(f"  {len(cells):2d} × {msg[:80]}")
    print("\ncarried-over cells (row present, no records this run):")
    for k in cov["carried_cells"]:
        print("   ", " × ".join(k))
