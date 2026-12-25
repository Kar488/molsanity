"""Pre-registration 5's test, computed exactly as fixed in advance.

Mirrors `scripts/preregistered_test.py`: it takes no `--signal`, no
`--candidate` and no choice of scale, because each is a degree of freedom
`results/PREREGISTRATION_som.md` already spent. Changing what it tests means
editing this file, which leaves a diff.

  signal     fidelity_ratio, and only fidelity_ratio
  candidate  drop in cell-mean fidelity_ratio, random-trained -> scaffold-trained
  target     drop in cell-mean gt_auroc over the same two models
  unit       one arm = one (training dataset, backbone, attributor)
  direction  positive
  test       Spearman rho, one-tailed in the positive direction
  threshold  p < 0.05, uncorrected
  minimum    12 arms, below which the result is inconclusive, not negative

As Amendment 2 of Pre-registration 1 establishes, `refuted` is not an outcome
available at any power this project can reach. The outcomes are `confirmed`
and `not_confirmed`, and the achieved power is computed from the realised arm
count and reported with either, so a reader of a null can see what it was
capable of detecting.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SIGNAL = "fidelity_ratio"
TARGET = "gt_auroc"
MIN_ARMS = 12
ALPHA = 0.05


def _prereg_module():
    """Reuse Pre-registration 1's power function rather than reimplementing it,
    so the two tests cannot disagree about what power a given n buys."""
    spec = importlib.util.spec_from_file_location(
        "_prereg", REPO / "scripts" / "preregistered_test.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _mean(agg, key):
    v = agg.get(key)
    if isinstance(v, dict):
        m = v.get("mean")
        return float(m) if m is not None else None
    return float(v) if isinstance(v, (int, float)) else None


def collect(run_dir: Path) -> tuple[list[dict], dict]:
    """One row per arm that has BOTH splits. Arms missing a split are counted
    and excluded: a drop cannot be computed from one model."""
    by_arm: dict[tuple, dict] = defaultdict(dict)
    n_files = 0
    for path in sorted(run_dir.glob("*.json")):
        if path.name in ("config.json", "eval_set_stats.json"):
            continue
        blob = json.loads(path.read_text(encoding="utf-8"))
        agg = blob.get("aggregate") or {}
        arm = (blob["dataset"], blob["backbone"], blob["attributor"])
        by_arm[arm][blob["split"]] = agg
        n_files += 1

    rows, incomplete, undefined = [], 0, 0
    for arm, splits in sorted(by_arm.items()):
        if "random" not in splits or "scaffold" not in splits:
            incomplete += 1
            continue
        sig_r = _mean(splits["random"], SIGNAL)
        sig_s = _mean(splits["scaffold"], SIGNAL)
        tgt_r = _mean(splits["random"], TARGET)
        tgt_s = _mean(splits["scaffold"], TARGET)
        if None in (sig_r, sig_s, tgt_r, tgt_s):
            undefined += 1
            continue
        rows.append({
            "dataset": arm[0], "backbone": arm[1], "attributor": arm[2],
            "signal_random": sig_r, "signal_scaffold": sig_s,
            "target_random": tgt_r, "target_scaffold": tgt_s,
            "candidate_drop": sig_r - sig_s,
            "target_drop": tgt_r - tgt_s,
        })
    stats = {"cell_runs_found": n_files, "arms_complete": len(rows),
             "arms_missing_a_split": incomplete,
             "arms_with_undefined_metric": undefined}
    return rows, stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--markdown", type=Path)
    args = ap.parse_args(argv)

    from scipy import stats as sps

    prereg = _prereg_module()
    rows, counts = collect(args.run_dir)
    n = len(rows)

    out = {"preregistration": "results/PREREGISTRATION_som.md",
           "signal": SIGNAL, "target": TARGET, "alpha": ALPHA,
           "predicted_rho": prereg.PREDICTED_RHO, **counts}

    if n < MIN_ARMS:
        out["outcome"] = "inconclusive"
        out["reason"] = (f"{n} arms, below the pre-registered floor of "
                         f"{MIN_ARMS}. Not a negative result.")
    else:
        rho, p_two = sps.spearmanr([r["candidate_drop"] for r in rows],
                                   [r["target_drop"] for r in rows])
        # One-tailed in the POSITIVE direction, as fixed. A negative rho gets
        # p > 0.5 rather than a small p from halving a two-tailed value.
        p_one = p_two / 2.0 if rho > 0 else 1.0 - p_two / 2.0
        achieved = prereg.power(prereg.PREDICTED_RHO, n, ALPHA)
        out.update({
            "n_arms": n, "rho": round(float(rho), 4),
            "p_one_tailed": float(p_one),
            "achieved_power": round(float(achieved), 3) if achieved else None,
            "outcome": "confirmed" if (rho > 0 and p_one < ALPHA)
                       else "not_confirmed",
        })
        out["note"] = (
            "refuted is not an available outcome; see Amendment 2 of "
            "Pre-registration 1. A not_confirmed result at this power is "
            "consistent with both no effect and the predicted effect unseen.")
    out["arms"] = rows

    text = [f"# Pre-registration 5 result: {out['outcome'].upper()}", "",
            f"- signal: `{SIGNAL}` (drop, random-trained to scaffold-trained)",
            f"- target: `{TARGET}` (drop over the same two models)",
            f"- arms: {out.get('n_arms', n)}",
            f"- cell-runs found: {counts['cell_runs_found']}",
            f"- arms missing a split: {counts['arms_missing_a_split']}",
            f"- arms with an undefined metric: "
            f"{counts['arms_with_undefined_metric']}"]
    if "rho" in out:
        text += [f"- Spearman rho: {out['rho']}",
                 f"- p (one-tailed, positive): {out['p_one_tailed']:.5g}",
                 f"- achieved power against rho={prereg.PREDICTED_RHO}: "
                 f"{out['achieved_power']}"]
    if "reason" in out:
        text += ["", out["reason"]]
    if "note" in out:
        text += ["", out["note"]]
    body = "\n".join(text) + "\n"

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(body, encoding="utf-8")
    print(body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
