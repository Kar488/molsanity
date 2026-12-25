"""Pre-registration 6: the reliability signal against an activity-cliff key.

Implements `results/PREREGISTRATION_cliff.md`, committed at a7334a3 before the
key existed. Decides nothing the pre-registration does not fix.

The structural difference from `som_validation.py` is the selection rule. For
each arm the trained model predicts potency for both members of every pair, and
only pairs it orders correctly are scored.

Amendment 1 corrects what this docstring originally claimed. It said that on a
retained pair the model "demonstrably used the differing atom". It does not.
Conditioning on correct ordering *enriches* the retained set in proportion to
how far the arm's ordering accuracy exceeds chance, and establishes nothing
about any individual pair. An arm ordering at chance retains an arbitrary half
of the pairs and carries no evidence about attribution faithfulness at all;
such arms are counted and reported, never filtered. The declared floor is 0.55
and `scripts/cliff_test.py` reports how many arms fall below it.

Each cell writes its own JSON and is skipped if present, so the sweep resumes.
A failing cell writes `<name>.json.failed` and never aborts the run.
"""
from __future__ import annotations

import argparse
import json
import logging
import time
import traceback
from pathlib import Path

import yaml

# ---- fixed by Pre-registration 6 --------------------------------------------
TARGETS = ["CHEMBL234_Ki", "CHEMBL214_Ki", "CHEMBL233_Ki",
           "CHEMBL244_Ki", "CHEMBL264_Ki"]
BACKBONES = ["GINE", "GCN", "GAT", "MPNN", "AttentiveFP"]
ATTRIBUTORS = ["IntegratedGradients", "InputXGradient", "Saliency",
               "GuidedBackprop", "GNNExplainer"]
SPLITS = ["random", "scaffold"]
EVAL_NAME = "ActivityCliff"
# -----------------------------------------------------------------------------

log = logging.getLogger("cliff")


def predict_all(model, graphs) -> dict[int, float]:
    """Model prediction for every evaluation graph, keyed by list index."""
    import torch
    from torch_geometric.loader import DataLoader

    model.eval()
    preds: dict[int, float] = {}
    with torch.no_grad():
        for start in range(0, len(graphs), 64):
            batch = graphs[start:start + 64]
            loader = DataLoader(batch, batch_size=len(batch), shuffle=False)
            for b in loader:
                out = model(b.x, b.edge_index, b.edge_attr, b.batch)
                out = out.view(-1).tolist()
                for k, v in enumerate(out):
                    preds[start + k] = float(v)
    return preds


def run_arm(target, backbone, attributor_name, split_kind,
            eval_graphs, pairs, cfg, data_dir, cache):
    from molsanity.attributors import build_attributor
    from molsanity.audit import aggregate_records, audit_molecule
    from molsanity.audit.motifs import decompose
    from molsanity.audit.occlusion import dataset_feature_mean
    from molsanity.data import make_split
    from molsanity.data.cliff import load_cliff_training, retained_pairs
    from molsanity.models import train_model

    key = (target, backbone, split_kind)
    if key not in cache:
        dataset, _st = load_cliff_training(Path(data_dir) / f"{target}.csv")
        split = make_split(dataset, kind=split_kind,
                           frac_train=cfg["split"]["frac_train"],
                           frac_val=cfg["split"]["frac_val"], seed=cfg["seed"])
        model_cfg = {**cfg["model"], "task": "graph-regression",
                     "out_channels": 1}
        train_cfg = {**cfg["train"], "epochs": cfg["budget"]["epochs"]}
        model, train_res = train_model(
            dataset, split, model_cfg, train_cfg,
            ckpt_dir=Path("artifacts/cliff_checkpoints") / target,
            seed=cfg["seed"], backbone=backbone)
        occ_baseline = dataset_feature_mean(dataset, split.train)
        cache.clear()          # one model in memory at a time; CPU box
        cache[key] = (model, train_res, dataset, split, occ_baseline)
    model, train_res, dataset, split, occ_baseline = cache[key]

    # ---- the selection rule, applied before anything is attributed ----------
    preds = predict_all(model, eval_graphs)
    kept = retained_pairs(pairs, preds)
    kept_idx = sorted({p["a"] for p in kept} | {p["b"] for p in kept})
    # Declared failure mode 1: conditioning may select an easier subset, so the
    # gap distribution of retained pairs is reported against the full set and
    # not summarised away.
    all_gaps = sorted(p["gap"] for p in pairs)
    kept_gaps = sorted(p["gap"] for p in kept)
    selection = {
        "pairs_total": len(pairs),
        "pairs_retained": len(kept),
        "graphs_scored": len(kept_idx),
        "median_gap_all": all_gaps[len(all_gaps) // 2] if all_gaps else None,
        "median_gap_retained": (kept_gaps[len(kept_gaps) // 2]
                                if kept_gaps else None),
        "mean_gap_all": (sum(all_gaps) / len(all_gaps)) if all_gaps else None,
        "mean_gap_retained": ((sum(kept_gaps) / len(kept_gaps))
                              if kept_gaps else None),
    }
    if not kept_idx:
        # Not an error: a model that resolves no pair has told us something.
        return {"aggregate": {}, "selection": selection,
                "note": "no pair retained; nothing scored for this arm"}

    train_graphs = ([dataset[i] for i in split.train]
                    if attributor_name == "PGExplainer" else None)
    probe = eval_graphs[kept_idx[0]]
    attributor = build_attributor(
        attributor_name, model, task="graph-regression",
        ig_steps=cfg["budget"]["ig_steps"], train_graphs=train_graphs,
        pg_epochs=cfg["budget"]["pg_epochs"],
        sgx_max_nodes=cfg["budget"]["sgx_max_nodes"],
        sgx_rollouts=cfg["budget"]["sgx_rollouts"],
        probe_graph=probe, seed=cfg["seed"])
    if hasattr(attributor, "edge_dim"):
        attributor.edge_dim = (probe.edge_attr.size(1)
                               if probe.edge_attr is not None else 1)

    records = []
    for i in kept_idx:
        g = eval_graphs[i]
        attribution = attributor.attribute(g)
        decomp = decompose(g)
        records.append(audit_molecule(
            model, g, attribution, EVAL_NAME,
            temperature=train_res.temperature, decomp=decomp,
            task="graph-regression", occ_baseline=occ_baseline,
            occ_deleting=bool(cfg.get("occlusion_deleting", False))))
    agg = aggregate_records(records)
    agg = (agg if isinstance(agg, dict)
           else json.loads(json.dumps(agg, default=lambda o: o.__dict__)))
    return {"aggregate": agg, "selection": selection}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--key", default="results/cliff_key.json.gz")
    ap.add_argument("--config", default="configs/full.yaml")
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=150)
    ap.add_argument("--limit", type=int,
                    help="operational only: stop after N cells. Never used to "
                         "select which cells count.")
    ap.add_argument("--backbones", default=None,
                    help="POST HOC ONLY. Comma-separated backbones to run "
                         "instead of the five Pre-registration 6 fixes. The "
                         "pre-registered result is computed from the five and "
                         "nothing added here enters it; a run using this flag "
                         "writes to a separate --out and is reported as post "
                         "hoc. Added to test whether the AttentiveFP "
                         "localisation effect is a property of attention or of "
                         "that one architecture, which one attention backbone "
                         "cannot distinguish.")
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    cfg["budget"]["epochs"] = args.epochs

    from molsanity.data.cliff import load_cliff_pairs

    # Evaluation sets are loaded once and reused, so every arm for a target
    # scores the same pairs before selection.
    eval_sets = {}
    stats_all = {}
    for t in TARGETS:
        graphs, pairs, st = load_cliff_pairs(Path(args.key), t)
        # Set graph_id on EVERY graph, once, here. These sets are reused across
        # all 50 arms of a target; assigning it per arm leaves some graphs
        # carrying the attribute and others not, and PyG's collate rejects a
        # batch whose members disagree on which keys exist.
        for i, g in enumerate(graphs):
            g.graph_id = i
        eval_sets[t] = (graphs, pairs)
        stats_all[t] = st
    (out / "eval_set_stats.json").write_text(
        json.dumps(stats_all, indent=2, sort_keys=True))
    total_pairs = sum(s["pairs_kept"] for s in stats_all.values())
    log.info("evaluation set: %d pairs over %d targets", total_pairs,
             len(TARGETS))

    backbones = ([b.strip() for b in args.backbones.split(",") if b.strip()]
                 if args.backbones else BACKBONES)
    if backbones != BACKBONES:
        log.warning("POST HOC RUN: backbones %s replace the five fixed by "
                    "Pre-registration 6; nothing here enters that result",
                    backbones)
    todo = [(t, b, a, s) for t in TARGETS for b in backbones
            for s in SPLITS for a in ATTRIBUTORS]
    log.info("%d cell-runs planned (%d arms x 2 splits)",
             len(todo), len(todo) // 2)

    (out / "config.json").write_text(json.dumps({
        "preregistration": "results/PREREGISTRATION_cliff.md",
        "targets": TARGETS, "backbones": backbones,
        "post_hoc_backbone_override": backbones != BACKBONES,
        "attributors": ATTRIBUTORS, "epochs": args.epochs,
        "seed": cfg["seed"], "eval_name": EVAL_NAME,
    }, indent=2, sort_keys=True))

    cache: dict = {}
    done = failed = skipped = 0
    for n, (t, b, a, s) in enumerate(todo):
        if args.limit and n >= args.limit:
            break
        name = f"{t}__{b}__{a}__{s}.json"
        if (out / name).exists():
            skipped += 1
            continue
        t0 = time.time()
        try:
            graphs, pairs = eval_sets[t]
            res = run_arm(t, b, a, s, graphs, pairs, cfg, args.data_dir, cache)
            payload = {"target": t, "backbone": b, "attributor": a,
                       "split": s, "seconds": round(time.time() - t0, 1),
                       **res}
            (out / name).write_text(json.dumps(payload, indent=1,
                                               sort_keys=True, default=str))
            done += 1
            log.info("DONE %s (%ds)  [done %d, failed %d, skipped %d]",
                     name, int(time.time() - t0), done, failed, skipped)
        except Exception:                        # noqa: BLE001
            failed += 1
            (out / f"{name}.failed").write_text(traceback.format_exc(), encoding="utf-8")
            log.warning("FAILED %s -- logged and continuing", name)
    log.info("finished: %d done, %d failed, %d already present",
             done, failed, skipped)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
