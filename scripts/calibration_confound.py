"""Does localisation track the architecture, or its accuracy and calibration? (R1.6)

Review asked that architecture effects be separated from accuracy, calibration,
seed variation and implementation differences, and that explanations be compared
on comparable-performing models. The manuscript's backbone comparison does not do
that: it varies the backbone and reports the localisation that results, with
nothing holding predictive quality fixed.

This script asks the question directly on the one arm where the evidence is
committed. The SynthMotifs checkpoints record ``test_acc`` and ``test_ece`` on
their own held-out split, and ``results/edge_attribution.json`` records
localisation per (backbone, attributor) over the same molecules. Joining them
gives, per backbone, a predictive-quality pair and a localisation score.

Two caveats that belong in front of the numbers rather than after them.

**Five backbones is five points.** A rank correlation over five values has very
little power; it can show a strong monotone pattern but cannot establish absence
of one. The script reports the coefficient with its n and declines to attach a
p-value where n is below six, because a p-value there would invite exactly the
"failure to reject means no effect" reading review warned against.

**Held-out accuracy on this dataset is coarse.** The test split is small enough
that accuracy takes a handful of distinct values (0.60, 0.85, 0.90, 1.00), so
ties are common and the ranking is weak. That is a property of the arm, not of
the method, and it is reported rather than smoothed.

What the script cannot do is match on calibration, as opposed to measuring it:
matching needs several checkpoints per backbone trained to a common calibration
band, which these are not. It measures the confound, which is the prerequisite.

Usage::

    python scripts/calibration_confound.py --json results/calibration_confound.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CALIBRATION_CONFOUND_VERSION = 1

REPO = Path(__file__).resolve().parent.parent
MIN_N_FOR_P = 6


def _spearman(xs: list[float], ys: list[float]) -> float | None:
    """Rank correlation, without scipy, returning None when undefined."""
    n = len(xs)
    if n < 3 or len(ys) != n:
        return None

    def ranks(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    rx, ry = ranks(xs), ranks(ys)
    mx = sum(rx) / n
    my = sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = sum((a - mx) ** 2 for a in rx) ** 0.5
    dy = sum((b - my) ** 2 for b in ry) ** 0.5
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def checkpoint_quality(dataset: str) -> dict[str, dict]:
    """Per-backbone held-out accuracy and expected calibration error."""
    import torch

    from molsanity.models.backbones import _BACKBONES

    canon = {b.lower(): b for b in _BACKBONES}
    out: dict[str, dict] = {}
    for p in sorted((REPO / "artifacts" / "checkpoints" / dataset).glob("*.pt")):
        if p.stem.endswith("_early"):
            continue
        bb = canon.get(re.split(r"_[0-9a-f]{8,}$", p.stem)[0].lower())
        if bb is None or bb in out:
            continue
        d = torch.load(p, map_location="cpu", weights_only=False)
        out[bb] = {"checkpoint": p.name,
                   "test_acc": d.get("test_acc"), "val_acc": d.get("val_acc"),
                   "test_ece": d.get("test_ece"), "val_ece": d.get("val_ece")}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", default="SynthMotifs")
    ap.add_argument("--edge-json", type=Path,
                    default=REPO / "results" / "edge_attribution.json")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    quality = checkpoint_quality(args.dataset)
    cells = [c for c in json.loads(
        args.edge_json.read_text(encoding="utf-8"))["cells"] if "error" not in c]

    per_backbone: dict[str, dict] = {}
    for bb, q in quality.items():
        mine = [c for c in cells if c["backbone"] == bb]
        node = [c["node_auroc_native"] for c in mine
                if c.get("node_auroc_native") is not None]
        edge = [c["edge_auroc"] for c in mine if c.get("edge_auroc") is not None]
        if not node and not edge:
            continue
        per_backbone[bb] = {
            **q,
            "n_attributors": len(mine),
            "node_auroc_mean": sum(node) / len(node) if node else None,
            "node_auroc_max": max(node) if node else None,
            "edge_auroc_mean": sum(edge) / len(edge) if edge else None,
            "edge_auroc_max": max(edge) if edge else None,
        }

    bbs = sorted(per_backbone)
    report = {"version": CALIBRATION_CONFOUND_VERSION,
              "dataset": args.dataset,
              "n_backbones": len(bbs),
              "per_backbone": per_backbone,
              "correlations": {},
              "p_values_withheld_below_n": MIN_N_FOR_P}

    for quality_field in ("test_acc", "test_ece"):
        for loc_field in ("node_auroc_mean", "edge_auroc_mean"):
            xs = [per_backbone[b][quality_field] for b in bbs]
            ys = [per_backbone[b][loc_field] for b in bbs]
            if any(v is None for v in xs + ys):
                report["correlations"][f"{quality_field}~{loc_field}"] = {
                    "rho": None, "n": len(bbs),
                    "note": "a backbone is missing one of the two values"}
                continue
            report["correlations"][f"{quality_field}~{loc_field}"] = {
                "rho": _spearman(xs, ys), "n": len(bbs),
                "distinct_quality_values": len(set(xs)),
                "p_value": None,
                "p_note": (f"withheld: n={len(bbs)} is below {MIN_N_FOR_P}, and a "
                           "non-significant p here would invite reading failure "
                           "to reject as evidence of no effect"),
            }

    for b in bbs:
        q = per_backbone[b]
        print(f"{b:<13} acc={q['test_acc']} ece={q['test_ece']} "
              f"node={q['node_auroc_mean']:.3f} edge={q['edge_auroc_mean']:.3f}"
              if q.get("node_auroc_mean") is not None and
              q.get("edge_auroc_mean") is not None else f"{b:<13} {q}",
              file=sys.stderr)
    for k, v in report["correlations"].items():
        print(f"{k:<32} rho={v['rho']} n={v['n']}", file=sys.stderr)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
