#!/usr/bin/env python3
"""Where does an answer key put its atoms, and does that decide the score?

POST HOC. Not part of any pre-registration and not a hypothesis test.

Motivation. The first completed cells of the Pre-registration 6 sweep put
``gt_auroc`` systematically *below* chance. Before that is reported as a
property of the attributors it has to be checked against the simplest
competing explanation: that the key's labelled atoms sit where any scoring
function favouring the scaffold ranks them last.

The check needs no attributions and no model. It ranks atoms by purely
structural quantities -- ring membership, degree, topological centrality --
and scores those rankings against the key, with the same AUROC code the audit
uses. A structural baseline far below chance means the key's geometry alone
can push a scaffold-focused attributor below chance, whatever that attributor
has or has not found.

It runs over every node-level key in the project, synthetic and real, through
one graph-based path, so the keys are comparable: a synthetic benchmark on
which attributions score well and a real key on which they do not can then be
asked whether they differ in geometry rather than in difficulty.

Baselines are fixed below before any of them is computed, and all of them are
reported including the ones that say nothing.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from molsanity.audit.groundtruth import attribution_gt_scores  # noqa: E402

#: Fixed before any baseline is computed. Each maps a molecular graph to a
#: per-atom score; higher means "this ranking thinks the atom matters more".
#: The audit's AUROC ranks by *magnitude* (``minmax_normalise`` takes absolute
#: values, the sign being handled by a separate signed metric), so every
#: baseline here must be non-negative or negating it would change nothing.
BASELINES = (
    "in_ring",         # ring atoms first -- the scaffold-first hypothesis
    "degree",          # high-degree atoms first (branch points, junctions)
    "centrality",      # atoms near the topological centre first
    "peripherality",   # atoms far from the centre first -- the inverse
    "random",          # control: must land at chance, or the probe is wrong
)


def _graph(n: int, edges: list[tuple[int, int]]):
    import networkx as nx

    g = nx.Graph()
    g.add_nodes_from(range(n))
    g.add_edges_from(edges)
    return g


def _atom_scores(g, which: str, rng: np.random.Generator) -> np.ndarray:
    import networkx as nx

    n = g.number_of_nodes()
    if which == "random":
        return rng.random(n)
    if which == "degree":
        return np.array([float(g.degree(i)) for i in range(n)])
    if which == "in_ring":
        in_ring = set()
        for cycle in nx.cycle_basis(g):
            in_ring.update(cycle)
        return np.array([1.0 if i in in_ring else 0.0 for i in range(n)])
    # Eccentricity on each connected component; an isolated atom gets 0, which
    # is the most central value and the honest one for a lone fragment.
    ecc = np.zeros(n, dtype=float)
    for comp in nx.connected_components(g):
        sub = g.subgraph(comp)
        if sub.number_of_nodes() < 2:
            continue
        for node, e in nx.eccentricity(sub).items():
            ecc[node] = float(e)
    if which == "peripherality":
        return ecc
    if which == "centrality":
        return float(ecc.max()) - ecc
    raise ValueError(which)


def _from_smiles(smiles: str, atoms: list[int]):
    """(graph, mask) from a SMILES string and the labelled atom indices."""
    from rdkit import Chem

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    n = mol.GetNumAtoms()
    idx = [i for i in atoms if 0 <= i < n]
    if len(idx) != len(atoms) or not idx:
        return None
    edges = [(b.GetBeginAtomIdx(), b.GetEndAtomIdx()) for b in mol.GetBonds()]
    mask = np.zeros(n, dtype=int)
    mask[idx] = 1
    return _graph(n, edges), mask


def _from_pyg(data, dataset_name: str | None = None):
    """(graph, mask) from a PyG graph.

    The mask comes from the audit's own dispatcher where a dataset name is
    given, so a synthetic key is read exactly as the audit reads it rather
    than through a second implementation that could disagree.
    """
    if dataset_name is None:
        gt = getattr(data, "node_gt", None)
    else:
        from molsanity.data.groundtruth import ground_truth_mask
        gt = ground_truth_mask(dataset_name, data)
    if gt is None:
        return None
    mask = np.asarray(gt).reshape(-1).astype(int)
    n = int(data.num_nodes)
    if mask.size != n:
        return None
    ei = np.asarray(data.edge_index)
    edges = [(int(a), int(b)) for a, b in zip(ei[0], ei[1])]
    return _graph(n, edges), mask


# --------------------------------------------------------------- key sources

def _cliff_items(args):
    import gzip
    kp = Path(args.cliff_key)
    if not kp.exists():
        return None
    key = (json.loads(gzip.open(kp, "rt").read()) if kp.suffix == ".gz"
           else json.loads(kp.read_text(encoding="utf-8")))
    out = []
    for _target, blk in sorted(key["targets"].items()):
        for pair in blk["pairs"]:
            for side in ("a", "b"):
                got = _from_smiles(pair[side]["smiles"], pair[side]["atoms"])
                if got is not None:
                    out.append(got)
    return out


def _som_items(args):
    p = Path(args.som_csv)
    if not p.exists():
        return None
    from molsanity.data.som import load_som_graphs

    graphs, _stats = load_som_graphs(p)
    return [g for g in (_from_pyg(d) for d in graphs) if g is not None]


def _dataset_items(name: str):
    """Any node-GT dataset the audit already knows how to mask."""
    from molsanity.data.datasets import load_dataset

    loaded = load_dataset(name)
    items = []
    for d in loaded.dataset:
        got = _from_pyg(d, dataset_name=name)
        if got is not None and 0 < int(got[1].sum()) < got[1].size:
            items.append(got)
    return items


def _ci(xs: list[float]):
    if not xs:
        return (float("nan"), float("nan"), float("nan"), 0)
    m = st.mean(xs)
    if len(xs) < 2:
        return (m, float("nan"), float("nan"), len(xs))
    se = st.stdev(xs) / (len(xs) ** 0.5)
    return (m, m - 1.96 * se, m + 1.96 * se, len(xs))


def _score(items, rng) -> dict:
    per: dict[str, list[float]] = {b: [] for b in BASELINES}
    frac_labelled = []
    frac_label_in_ring = []
    for g, mask in items:
        if mask.sum() == 0 or mask.sum() == mask.size:
            continue
        frac_labelled.append(float(mask.sum()) / float(mask.size))
        ring = _atom_scores(g, "in_ring", rng)
        frac_label_in_ring.append(float(ring[mask > 0].mean()))
        for b in BASELINES:
            s = attribution_gt_scores(_atom_scores(g, b, rng), mask)
            if s["auroc"] == s["auroc"]:
                per[b].append(s["auroc"])
    out = {"n_molecules": len(frac_labelled), "baselines": {}}
    if frac_labelled:
        out["mean_frac_atoms_labelled"] = st.mean(frac_labelled)
        out["mean_frac_labelled_atoms_in_ring"] = st.mean(frac_label_in_ring)
    for b in BASELINES:
        m, lo, hi, n = _ci(per[b])
        out["baselines"][b] = {
            "mean_auroc": m, "ci_lo": lo, "ci_hi": hi, "n": n,
            "excludes_chance": bool(n >= 2 and (hi < 0.5 or lo > 0.5)),
            "below_chance": bool(n >= 2 and hi < 0.5),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cliff-key", default="results/cliff_key.json.gz")
    ap.add_argument("--som-csv", default="/home/user/som_data/som.csv")
    ap.add_argument("--datasets", default="MUTAG,SynthMotifs,FluorideCarbonyl,"
                                          "MolMotif,MolMotifHard")
    ap.add_argument("--json", default="results/key_geometry.json")
    ap.add_argument("--markdown", default="results/KEY_GEOMETRY.md")
    ap.add_argument(
        "--run-dirs", default="AZ-SoM=/home/user/som_run,"
                              "ActivityCliff=/home/user/cliff_run",
        help="key=dir pairs. For each, the mean measured gt_auroc per "
             "attributor is put beside that key's structural baselines, so a "
             "score that merely reproduces a baseline is visible as such.")
    args = ap.parse_args()

    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")

    # Seeded: the random control is reproducible like everything else.
    rng = np.random.default_rng(0)

    sources: list[tuple[str, str]] = [("ActivityCliff", "real"), ("AZ-SoM", "real")]
    sources += [(d.strip(), "synthetic") for d in args.datasets.split(",") if d.strip()]

    results: dict[str, dict] = {}
    for name, kind in sources:
        try:
            if name == "ActivityCliff":
                items = _cliff_items(args)
            elif name == "AZ-SoM":
                items = _som_items(args)
            else:
                items = _dataset_items(name)
            if not items:
                results[name] = {"kind": kind, "skipped": "no items"}
                continue
            r = _score(items, rng)
            r["kind"] = kind
            results[name] = r
        except Exception as exc:  # one key must never abort the probe
            results[name] = {"kind": kind, "skipped": f"{type(exc).__name__}: {exc}"}

    # Measured localisation per attributor, beside the baselines, per key.
    measured: dict[str, dict] = {}
    for item in args.run_dirs.split(","):
        if "=" not in item:
            continue
        key_name, run_dir = item.split("=", 1)
        key_name, run_dir = key_name.strip(), run_dir.strip()
        d = Path(run_dir)
        if not d.is_dir():
            measured[key_name] = {"skipped": f"no run dir {run_dir}"}
            continue
        per: dict[str, list[float]] = {}
        for f in sorted(d.glob("*.json")):
            if f.name.startswith(("config", "eval_set")):
                continue
            parts = f.stem.split("__")
            if len(parts) < 4:
                continue
            try:
                j = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            g = (j.get("aggregate") or {}).get("gt_auroc", {}).get("mean")
            if g is None or g != g:
                continue
            per.setdefault(parts[-2], []).append(float(g))
        measured[key_name] = {
            "run_dir": run_dir,
            "cells": sum(len(v) for v in per.values()),
            "complete": None,
            "per_attributor": {a: {"mean_gt_auroc": st.mean(v), "n": len(v)}
                               for a, v in sorted(per.items())},
        }

    out = {"post_hoc": True, "not_a_hypothesis_test": True, "keys": results,
           "measured_localisation": measured}
    Path(args.json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Where each answer key puts its atoms",
        "",
        "**Post hoc.** Not part of any pre-registration and not a hypothesis",
        "test. Each baseline below ranks atoms by a structural property alone",
        "-- no model, no attribution -- and is scored against the key with the",
        "same AUROC code the audit uses. `random` is a control and must land",
        "at chance.",
        "",
        "A baseline far below 0.5 means that ranking atoms by that property",
        "puts the key's atoms last, so an attributor which concentrates there",
        "will score below chance on this key whatever it has found.",
        "",
        "That is a possible explanation for a low score, not a licence to",
        "discount one. Read the synthetic rows before using geometry to excuse",
        "anything: where a synthetic key is as peripheral as a real one and",
        "attributions still localise it well, geometry is not sufficient to",
        "depress a score, and a low score on the real key has to be explained",
        "some other way.",
        "",
        "| key | kind | mols | labelled | in ring | in_ring | degree | "
        "centrality | peripherality | random |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, _kind in sources:
        r = results.get(name, {})
        if "skipped" in r:
            lines.append(f"| {name} | {r.get('kind','')} | — | — | — | — | — | "
                         f"— | — | *{r['skipped']}* |")
            continue

        def cell(b: str) -> str:
            d = r["baselines"][b]
            star = "*" if d["excludes_chance"] else ""
            return f"{d['mean_auroc']:.3f}{star}"

        lines.append(
            f"| {name} | {r['kind']} | {r['n_molecules']} | "
            f"{r['mean_frac_atoms_labelled']*100:.1f}% | "
            f"{r['mean_frac_labelled_atoms_in_ring']*100:.1f}% | "
            + " | ".join(cell(b) for b in BASELINES) + " |")
    lines += [
        "",
        "`labelled` is the mean share of a molecule's atoms the key marks.",
        "`in ring` is the mean share of the *labelled* atoms that sit in a",
        "ring. A `*` marks a baseline whose 95% interval excludes chance.",
        "",
        "## Measured localisation beside the baselines",
        "",
        "The mean `gt_auroc` each attributor actually achieved on a key, next",
        "to that key's structural baselines. An attributor whose score sits on",
        "a baseline has not been shown to *be* that baseline -- these are means",
        "over cells, not a comparison of the rankings themselves, which would",
        "need the per-atom attributions and those are not persisted. It is a",
        "coincidence worth naming and not more than that.",
        "",
    ]
    for key_name, blk in measured.items():
        if "skipped" in blk:
            lines += [f"**{key_name}**: {blk['skipped']}", ""]
            continue
        base = results.get(key_name, {}).get("baselines", {})
        lines += [
            f"**{key_name}** ({blk['cells']} cells from `{blk['run_dir']}`)",
            "",
            "| attributor | cells | mean gt_auroc | key's in_ring baseline |",
            "| --- | ---: | ---: | ---: |",
        ]
        bi = base.get("in_ring", {}).get("mean_auroc")
        for a, v in blk["per_attributor"].items():
            bs = f"{bi:.3f}" if bi is not None and bi == bi else "—"
            lines.append(f"| {a} | {v['n']} | {v['mean_gt_auroc']:.3f} | {bs} |")
        lines.append("")
    Path(args.markdown).write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
