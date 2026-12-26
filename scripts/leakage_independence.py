"""Is the fingerprint split's leakage advantage real, or circular? (R1.4)

Review asked that similarity leakage be measured with an independent similarity
measure as well as with the clustering measure. The reason is circularity: the
fingerprint split rule clusters molecules by ECFP4 Tanimoto at 0.65, and the
leakage column counts test molecules with a training neighbour at ECFP4 Tanimoto
0.65. Scoring a split with the kernel it optimises against is not a test of the
split; it is a restatement of what the split was told to do.

``scripts/split_rule_comparison.py`` already records both: the ECFP4 columns and
an independent MACCS-keys column (166 predefined substructure keys, not circular
fingerprints, so a different notion of similarity rather than a reparameterised
one). This script reads that committed artifact and asks the question the two
columns were collected to answer.

For each dataset it computes the fingerprint rule's leakage advantage over the
scaffold rule under each measure:

    advantage = leakage(scaffold) - leakage(fingerprint)

Positive means fingerprint leaks less. The comparison of interest is whether an
advantage under ECFP4 survives under MACCS, and in how many datasets it reverses
sign. A sign test over datasets gives an exact p-value under the null that the
advantage is as likely to be negative as positive.

Nothing is trained and nothing is re-split: this is an analysis of numbers
already committed.

Usage::

    python scripts/leakage_independence.py --json results/leakage_independence.json
"""

from __future__ import annotations

import argparse
import json
import sys
from math import comb
from pathlib import Path

LEAKAGE_INDEPENDENCE_VERSION = 1

REPO = Path(__file__).resolve().parent.parent

ECFP4 = "frac_test_with_train_analogue"
MACCS = "frac_test_with_train_analogue_maccs"


def sign_test(wins: int, losses: int) -> float | None:
    """Two-sided exact sign test; ties excluded, as the test requires."""
    n = wins + losses
    if n == 0:
        return None
    k = min(wins, losses)
    tail = sum(comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--source", type=Path,
                    default=REPO / "results" / "split_rule_comparison.json")
    ap.add_argument("--tol", type=float, default=0.01,
                    help="advantages within this of zero count as a tie")
    args = ap.parse_args(argv)

    src = json.loads(args.source.read_text(encoding="utf-8"))
    rows = []
    for x in src["datasets"]:
        if "error" in x:
            continue
        fp = x["rules"].get("fingerprint", {})
        sc = x["rules"].get("scaffold", {})
        if fp.get("degenerate") or sc.get("degenerate"):
            continue
        if any(fp.get(k) is None or sc.get(k) is None for k in (ECFP4, MACCS)):
            continue
        row = {
            "dataset": x["dataset"],
            "ecfp4_scaffold": sc[ECFP4], "ecfp4_fingerprint": fp[ECFP4],
            "maccs_scaffold": sc[MACCS], "maccs_fingerprint": fp[MACCS],
            "advantage_ecfp4": sc[ECFP4] - fp[ECFP4],
            "advantage_maccs": sc[MACCS] - fp[MACCS],
        }
        row["reversed_sign"] = (row["advantage_ecfp4"] > args.tol
                                and row["advantage_maccs"] < -args.tol)
        row["shrank"] = (row["advantage_ecfp4"] > args.tol
                         and row["advantage_maccs"] < row["advantage_ecfp4"])
        rows.append(row)

    def tally(field):
        wins = sum(1 for r in rows if r[field] > args.tol)
        losses = sum(1 for r in rows if r[field] < -args.tol)
        ties = len(rows) - wins - losses
        return {"fingerprint_leaks_less": wins, "leaks_more": losses,
                "ties": ties, "sign_test_p": sign_test(wins, losses),
                "median_advantage": sorted(r[field] for r in rows)[len(rows) // 2]
                if rows else None}

    report = {
        "version": LEAKAGE_INDEPENDENCE_VERSION,
        "source": str(args.source.name),
        "tie_tolerance": args.tol,
        "n_datasets": len(rows),
        "ecfp4": tally("advantage_ecfp4"),
        "maccs": tally("advantage_maccs"),
        "n_reversed_sign": sum(1 for r in rows if r["reversed_sign"]),
        "n_shrank": sum(1 for r in rows if r["shrank"]),
        "rows": rows,
    }

    e, m = report["ecfp4"], report["maccs"]
    print(f"{len(rows)} datasets with both rules non-degenerate", file=sys.stderr)
    print(f"ECFP4 (the clustering kernel): fingerprint leaks less in "
          f"{e['fingerprint_leaks_less']}, more in {e['leaks_more']}, "
          f"median advantage {e['median_advantage']:+.3f}, p={e['sign_test_p']}",
          file=sys.stderr)
    print(f"MACCS (independent):           fingerprint leaks less in "
          f"{m['fingerprint_leaks_less']}, more in {m['leaks_more']}, "
          f"median advantage {m['median_advantage']:+.3f}, p={m['sign_test_p']}",
          file=sys.stderr)
    print(f"advantage reverses sign in {report['n_reversed_sign']} datasets; "
          f"shrinks in {report['n_shrank']}", file=sys.stderr)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
