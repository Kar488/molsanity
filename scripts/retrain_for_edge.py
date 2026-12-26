"""Train SynthMotifs checkpoints whose training partition is verifiable (R1.3).

The checkpoints committed under ``artifacts/checkpoints/`` were committed on
2026-07-31, three days before commit ``cb76ffc`` ("Key checkpoints on the
partition, not the split's name") put ``split_digest(split)`` into the checkpoint
hash. Their hash was therefore computed over the split's *name*, which is why one
hash --- ``gat_c4cc6bdaa0dbd4df`` --- appears under both MUTAG (188 graphs) and
SynthMotifs (1000), whose partitions cannot possibly coincide.

The consequence is sharper than "the payload records no split". Recomputing the
hash the current code expects for SynthMotifs/GAT over every (split, seed)
combination matches none of them, so ``run_all`` would not serve those files at
all: it would retrain. They are orphans of a superseded cache key. The edge
attribution arm used them only because that script globbed ``*.pt`` and took what
it found.

This trains five backbones on a stated partition so the arm rests on checkpoints
whose provenance is checkable by construction: the hash in the filename is a
function of the partition digest, so a file that loads under the recomputed hash
*is* the model trained on that partition.

It is deliberately narrow --- one dataset, one split rule, one seed, five
backbones --- because the open reviewer items do not call for more and a wider
sweep would spend hours answering nothing.

Usage::

    python scripts/retrain_for_edge.py --split random --seed 0
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

BACKBONES = ("AttentiveFP", "GAT", "GCN", "GINE", "MPNN")


def main(argv=None) -> int:
    import yaml

    from molsanity.data.datasets import load_dataset
    from molsanity.data.splits import make_split, split_digest
    from molsanity.models.train import train_model
    from molsanity.utils import MODEL_SELECTION_VERSION, hash_config

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", default="SynthMotifs")
    ap.add_argument("--split", default="random")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--config", type=Path, default=REPO / "configs" / "full.yaml")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    model_cfg = cfg.get("model", {})
    train_cfg = cfg.get("train", {})

    ld = load_dataset(args.dataset)
    dataset = getattr(ld, "dataset", ld)
    split = make_split(dataset, kind=args.split, seed=args.seed)
    if getattr(split, "degenerate", False):
        raise SystemExit(
            f"{args.split} is degenerate on {args.dataset}; its test partition is "
            f"not a shift regime, so training against it would not give the arm "
            f"the held-out evidence it needs.")

    digest = split_digest(split)
    ckpt_dir = REPO / "artifacts" / "checkpoints" / args.dataset
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    out = {"dataset": args.dataset, "split": args.split, "seed": args.seed,
           "partition_digest": digest, "n_train": len(split.train),
           "n_val": len(split.val), "n_test": len(split.test),
           "config": str(args.config.name), "checkpoints": []}

    for backbone in BACKBONES:
        expected = hash_config({"model": model_cfg, "train": train_cfg,
                                "split": split.kind, "partition": digest,
                                "seed": args.seed, "backbone": backbone,
                                "model_selection": MODEL_SELECTION_VERSION})
        print(f"{backbone:<13} expected hash {expected} ...", file=sys.stderr,
              flush=True)
        try:
            _, res = train_model(dataset, split, model_cfg, train_cfg, ckpt_dir,
                                 seed=args.seed, backbone=backbone)
            path = Path(res.ckpt_path)
            rec = {"backbone": backbone, "expected_hash": expected,
                   "checkpoint": str(path.relative_to(REPO)),
                   "hash_in_filename": path.stem.split("_", 1)[-1],
                   "test_acc": res.test_acc if hasattr(res, "test_acc") else None,
                   "epochs_run": getattr(res, "epochs_run", None)}
            # The whole point: the filename's hash must be the one recomputed
            # from the partition, or the file is not provenanced after all.
            rec["provenance_verified"] = rec["hash_in_filename"] == expected
            out["checkpoints"].append(rec)
            print(f"{backbone:<13} -> {rec['checkpoint']} acc={rec['test_acc']} "
                  f"verified={rec['provenance_verified']}", file=sys.stderr,
                  flush=True)
        except Exception as exc:
            out["checkpoints"].append({"backbone": backbone,
                                       "expected_hash": expected,
                                       "error": f"{type(exc).__name__}: {exc}"})
            print(f"{backbone:<13} FAILED {exc}", file=sys.stderr, flush=True)

    ok = sum(1 for c in out["checkpoints"] if c.get("provenance_verified"))
    out["n_verified"] = ok
    print(f"\n{ok}/{len(BACKBONES)} checkpoints with verified provenance",
          file=sys.stderr)
    if args.json:
        args.json.write_text(json.dumps(out, indent=2, default=str) + "\n",
                             encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
