"""Measure the test-set overlap between the fingerprint and random rules.

The SI asserted that no molecule appears on both sides of a matched pair.
The attribution artifact does not record that, so it is measured here from
the split rules themselves, which are deterministic given the dataset and
seed.
"""
import json, sys, pathlib

#: Bumped when the measurement changes.
SPLIT_OVERLAP_VERSION = 1
REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from molsanity.data.datasets import load_dataset
from molsanity.data.splits import make_split

art = json.load(open(REPO / "results" / "fingerprint_attribution.json"))
names = set()
for m in art["metrics"].values():
    for d in m.get("largest_drops", []):
        names.add(d["cell"][0])
seeds = sorted({d["cell"][3] for m in art["metrics"].values()
                for d in m.get("largest_drops", [])})
out = {"datasets": {}, "reference": art["reference"], "seeds": seeds}
for name in sorted(names):
    try:
        ld = load_dataset(name)
        ds = getattr(ld, "dataset", ld)
        per = {}
        for seed in seeds:
            fp = make_split(ds, kind="fingerprint", seed=seed)
            rd = make_split(ds, kind=art["reference"], seed=seed)
            a, b = set(fp.test), set(rd.test)
            per[str(seed)] = {"n_fingerprint_test": len(a),
                              "n_reference_test": len(b),
                              "n_shared": len(a & b),
                              "jaccard": round(len(a & b) / len(a | b), 4) if a | b else None}
        out["datasets"][name] = per
        print(name, per, flush=True)
    except Exception as e:
        out["datasets"][name] = {"error": f"{type(e).__name__}: {e}"}
        print(name, "FAILED", e, flush=True)
out["version"] = SPLIT_OVERLAP_VERSION
(REPO / "results" / "split_overlap.json").write_text(
    json.dumps(out, indent=1) + "\n", encoding="utf-8")
print("done")
