"""Pre-registration 5: the reliability signal against an experimental key.

Implements `results/PREREGISTRATION_som.md` exactly as fixed there, and takes
no flag that would let it test something else. There is no `--signal`, no
`--attributor` and no choice of annotation tier, because each of those is a
degree of freedom the pre-registration already spent.

One arm = one (training dataset, backbone, attributor). Each arm is trained
twice, on a random split and on a scaffold split of its clearance dataset, and
BOTH models are scored on the same fixed 95 annotated molecules. The candidate
is the drop in cell-mean ``fidelity_ratio`` between the two; the target is the
drop in cell-mean ``gt_auroc``. The adaptation from Pre-registration 1 -- the
shift applied to the model rather than to the evaluation set -- is argued in
the pre-registration, not here.

Resumable by design, as the project requires of every stage: each arm writes
its own JSON and a completed arm is skipped. A reclaimed container therefore
costs the arm in flight and nothing else.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import math
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

#: Fixed by the pre-registration as amended. Five sets, all single-protocol
#: hepatic metabolic clearance -- the property the key is about.
DATASETS = ["OpenADMET-HLM", "OpenADMET-MLM", "AZ-HLM",
            "Biogen-HLM", "Biogen-RLM"]
#: The five backbones already in the battery.
BACKBONES = ["GINE", "GCN", "GAT", "MPNN", "AttentiveFP"]
#: Five attributors. Amendment 1 drops PGExplainer and SubgraphX: neither runs
#: on a graph-regression task, SubgraphX because DIG's own implementation
#: assumes classification logits and PGExplainer because this project's wrapper
#: does. Neither is patched mid-run -- see the amendment for why.
ATTRIBUTORS = ["IntegratedGradients", "InputXGradient", "Saliency",
               "GuidedBackprop", "GNNExplainer"]
SPLITS = ["random", "scaffold"]

EVAL_NAME = "AZ-SoM"

log = logging.getLogger("som")


def biogen_graphs(csv_path: Path, column: str):
    """One Biogen endpoint. Values are log-transformed by the depositor --
    the column names say LOG -- so no transform is applied here and none is
    chosen; applying another would be a decision this test has no licence to
    make."""
    import torch
    from torch_geometric.utils import from_smiles

    graphs = []
    for rec in csv.DictReader(csv_path.open()):
        smiles = (rec.get("SMILES") or "").strip()
        raw = (rec.get(column) or "").strip()
        if not smiles or not raw:
            continue
        try:
            value = float(raw)
        except ValueError:
            continue
        try:
            g = from_smiles(smiles)
        except Exception:  # noqa: BLE001
            continue
        if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
            continue
        g.y = torch.tensor([[value]], dtype=torch.float)
        g.smiles = smiles
        graphs.append(g)
    return graphs


def az_hlm_graphs(csv_path: Path):
    """The AstraZeneca HLM clearance set, featurised as the OpenADMET loader
    does it: ``from_smiles`` and a log10 target, per
    results/CHEMBL_AZ_TRANSFORM_DECISION.md, which was committed before any
    key or score existed."""
    import torch
    from torch_geometric.utils import from_smiles

    graphs = []
    for rec in csv.DictReader(csv_path.open()):
        smiles = (rec.get("SMILES") or "").strip()
        try:
            value = float(rec["AZ HLM CLint"])
        except (KeyError, TypeError, ValueError):
            continue
        if value <= 0 or not smiles:
            continue
        try:
            g = from_smiles(smiles)
        except Exception:  # noqa: BLE001
            continue
        if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
            continue
        g.y = torch.tensor([[math.log10(value)]], dtype=torch.float)
        g.smiles = smiles
        graphs.append(g)
    return graphs


BIOGEN_COLUMNS = {
    "Biogen-HLM": "LOG HLM_CLint (mL/min/kg)",
    "Biogen-RLM": "LOG RLM_CLint (mL/min/kg)",
}


def load_training_set(name: str, az_csv: Path, biogen_csv: Path):
    from molsanity import data as dataio
    if name == "AZ-HLM":
        return az_hlm_graphs(az_csv)
    if name in BIOGEN_COLUMNS:
        return biogen_graphs(biogen_csv, BIOGEN_COLUMNS[name])
    return dataio.load_dataset(name).dataset


def run_arm(dataset_name, backbone, attributor_name, split_kind,
            eval_graphs, cfg, az_csv, biogen_csv, cache):
    """Train one model and audit the fixed evaluation set with one attributor."""
    import torch

    from molsanity.attributors import build_attributor
    from molsanity.audit import aggregate_records, audit_molecule
    from molsanity.audit.motifs import decompose
    from molsanity.audit.occlusion import dataset_feature_mean
    from molsanity.data import make_split
    from molsanity.models import train_model

    key = (dataset_name, backbone, split_kind)
    if key not in cache:
        dataset = load_training_set(dataset_name, az_csv, biogen_csv)
        split = make_split(dataset, kind=split_kind,
                           frac_train=cfg["split"]["frac_train"],
                           frac_val=cfg["split"]["frac_val"], seed=cfg["seed"])
        model_cfg = {**cfg["model"], "task": "graph-regression",
                     "out_channels": 1}
        train_cfg = {**cfg["train"], "epochs": cfg["budget"]["epochs"]}
        model, train_res = train_model(
            dataset, split, model_cfg, train_cfg,
            ckpt_dir=Path("artifacts/som_checkpoints") / dataset_name,
            seed=cfg["seed"], backbone=backbone)
        occ_baseline = dataset_feature_mean(dataset, split.train)
        cache.clear()  # one model in memory at a time; these are CPU boxes
        cache[key] = (model, train_res, dataset, split, occ_baseline)
    model, train_res, dataset, split, occ_baseline = cache[key]

    train_graphs = ([dataset[i] for i in split.train]
                    if attributor_name == "PGExplainer" else None)
    attributor = build_attributor(
        attributor_name, model, task="graph-regression",
        ig_steps=cfg["budget"]["ig_steps"], train_graphs=train_graphs,
        pg_epochs=cfg["budget"]["pg_epochs"],
        sgx_max_nodes=cfg["budget"]["sgx_max_nodes"],
        sgx_rollouts=cfg["budget"]["sgx_rollouts"],
        probe_graph=eval_graphs[0], seed=cfg["seed"])
    if hasattr(attributor, "edge_dim"):
        probe = eval_graphs[0]
        attributor.edge_dim = (probe.edge_attr.size(1)
                               if probe.edge_attr is not None else 1)

    records = []
    for i, g in enumerate(eval_graphs):
        g.graph_id = i
        attribution = attributor.attribute(g)
        decomp = decompose(g)
        records.append(audit_molecule(
            model, g, attribution, EVAL_NAME,
            temperature=train_res.temperature, decomp=decomp,
            task="graph-regression", occ_baseline=occ_baseline,
            occ_deleting=bool(cfg.get("occlusion_deleting", False))))
    agg = aggregate_records(records)
    return agg if isinstance(agg, dict) else json.loads(json.dumps(agg, default=lambda o: o.__dict__))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--som-csv", type=Path, required=True)
    ap.add_argument("--az-csv", type=Path, required=True)
    ap.add_argument("--biogen-csv", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--epochs", type=int, default=150)
    ap.add_argument("--seed", type=int, default=0)
    # Operational only: how many cell-runs to attempt this invocation. Used to
    # smoke-test the path before committing to the full sweep, and to run the
    # sweep in chunks on a box whose container can be reclaimed. It cannot
    # change WHAT is tested -- the cell list and its order are fixed above --
    # only how much of it one process attempts.
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args.out.mkdir(parents=True, exist_ok=True)

    from molsanity.data.som import load_som_graphs
    eval_graphs, stats = load_som_graphs(args.som_csv)
    log.info("evaluation set: %s", stats)
    (args.out / "eval_set_stats.json").write_text(
        json.dumps(stats, indent=2, sort_keys=True) + "\n")

    cfg = {
        "seed": args.seed,
        "occlusion_deleting": True,
        "split": {"frac_train": 0.6, "frac_val": 0.1},
        "model": {"hidden_channels": 64, "num_layers": 3, "dropout": 0.5,
                  "pool": "mean"},
        "train": {"lr": 0.001, "weight_decay": 0.0005, "batch_size": 64},
        "budget": {"epochs": args.epochs, "ig_steps": 50, "pg_epochs": 30,
                   "sgx_max_nodes": 8, "sgx_rollouts": 20},
    }
    (args.out / "config.json").write_text(
        json.dumps(cfg, indent=2, sort_keys=True) + "\n")

    cache: dict = {}
    todo = [(d, b, a, s) for d in DATASETS for b in BACKBONES
            for s in SPLITS for a in ATTRIBUTORS]
    log.info("%d cell-runs planned (%d arms x %d splits)",
             len(todo), len(todo) // 2, len(SPLITS))

    done = failed = skipped = 0
    for d, b, a, s in todo:
        if args.limit and done + failed >= args.limit:
            log.info("--limit %d reached; %d cell-runs remain for the next "
                     "invocation", args.limit, len(todo) - skipped - done - failed)
            break
        name = f"{d}__{b}__{a}__{s}.json"
        path = args.out / name
        if path.is_file():
            skipped += 1
            continue
        t0 = time.time()
        try:
            agg = run_arm(d, b, a, s, eval_graphs, cfg, args.az_csv,
                          args.biogen_csv, cache)
            payload = {"dataset": d, "backbone": b, "attributor": a,
                       "split": s, "aggregate": agg,
                       "seconds": round(time.time() - t0, 1)}
            path.write_text(json.dumps(payload, indent=1, sort_keys=True,
                                       default=str) + "\n")
            done += 1
            log.info("DONE %s (%.0fs)  [done %d, failed %d, skipped %d]",
                     name, time.time() - t0, done, failed, skipped)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            # One failure never aborts the run: CLAUDE.md's rule, and the only
            # way a 210-cell sweep finishes unattended.
            (args.out / (name + ".failed")).write_text(
                f"{type(exc).__name__}: {exc}\n\n{traceback.format_exc()}")
            log.warning("FAILED %s: %s: %s", name, type(exc).__name__, exc)
    log.info("finished: %d done, %d failed, %d already present",
             done, failed, skipped)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
