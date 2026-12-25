"""Compare the three grouping rules on every real-molecule dataset.

Answers the reviewer's question directly. The objection was that the
Bemis-Murcko rule is the only shift regime in the paper and that it is known to
degenerate; the reply has so far been a disclosure and a guard, not an
alternative. This measures an alternative.

What it reports per (dataset, rule) is not the grouping statistics -- those are
descriptive and a rule can look well-grouped while still handing the test set a
near-copy of a training molecule. The decisive column is **nearest-neighbour
similarity from each test molecule to the training fold**: the share of test
molecules whose closest training neighbour is at ECFP4 Tanimoto >= 0.65, i.e.
the share for which "unseen chemistry" is false. A split rule is a shift regime
to the extent that this number is small.

Random is included as the no-separation control, so the two grouped rules are
read against something rather than only against each other.

**The ECFP4 column is circular in the fingerprint rule's favour, and that is
why there is a second one.** The fingerprint rule clusters at ECFP4 Tanimoto
0.65 and the leakage column counts neighbours at ECFP4 Tanimoto 0.65: it is
being scored on the quantity it optimises, with the same kernel and the same
threshold. It does not score a perfect zero only because Butina is
leader-based -- a molecule can sit within the threshold of a non-centroid
member of another cluster -- so the number is informative but biased. The
MACCS column is the check: 166 hand-written substructure keys, a different
representation with no circular environments in it, at the conventional 0.85
similarity threshold. If the ordering between the rules survives there, it is
not an artefact of the kernel the clustering used. If it does not, the ECFP4
column is measuring the clustering and nothing else, and the report must say
so.

    python scripts/split_rule_comparison.py \
        --json results/split_rule_comparison.json \
        --md results/SPLIT_RULES.md
"""
from __future__ import annotations

import argparse
import gc
import json
import time
import traceback
from pathlib import Path

#: Rules compared. "random" is the control.
RULES = ("random", "scaffold", "fingerprint")

#: Real-molecule datasets. Generated graphs (BA-2Motifs, SynthMotifs*,
#: ShapeGGen*) are excluded on purpose: they are not molecules, so neither a
#: Murcko scaffold nor a Morgan fingerprint of them means anything. The
#: GraphXAI real_world arms (Benzene, FluorideCarbonyl) are excluded because
#: they need the GraphXAI package on PYTHONPATH and this script must run from a
#: clean checkout; they are molecules and belong here once the cache is
#: materialised (TASKS.md).
DATASETS = (
    "MUTAG", "MolMotif", "MolMotifHard", "CrippenLogP",
    "OpenADMET-KSOL", "OpenADMET-LogD", "OpenADMET-MLM",
    "ESOL", "FreeSolv", "Lipophilicity",
    "BBBP", "BACE", "Tox21", "ClinTox", "SIDER",
    "DILI", "hERG",
)

#: The leakage threshold, deliberately the same number as the clustering cutoff
#: (Tanimoto distance 0.35 == similarity 0.65). A test molecule at or above it
#: has, by the fingerprint rule's own definition, a training molecule in its
#: series. Using one threshold for both means the fingerprint rule is held to
#: the standard it sets: on its own folds this share must be near zero, and if
#: it is not, the clustering failed rather than the dataset.
NN_THRESHOLD = 0.65

#: The independent check. MACCS keys are 166 hand-written substructure
#: questions, not circular atom environments, so a near-neighbour found here was
#: not found by the clustering's own kernel. 0.85 is the conventional "similar"
#: threshold for MACCS, which runs far higher than ECFP4 on the same pair; like
#: the ECFP4 threshold it is convention and is not fitted to anything here.
MACCS_THRESHOLD = 0.85

FRAC_TRAIN = 0.6
FRAC_VAL = 0.1
SEED = 0


def _maccs_keys(dataset):
    """MACCS key fingerprints, or ``None`` where the molecule is unreadable.
    Same ``mol_from_data`` path as the Morgan fingerprints, for the same
    reason."""
    from rdkit.Chem import MACCSkeys

    from molsanity.data.chem import mol_from_data

    out = []
    for i in range(len(dataset)):
        mol, source = mol_from_data(dataset[i])
        if mol is None or source == "none":
            out.append(None)
            continue
        try:
            out.append(MACCSkeys.GenMACCSKeys(mol))
        except Exception:
            out.append(None)
    return out


def _nn_similarity(fps, train_idx, test_idx):
    """For every test molecule, the highest Tanimoto to any training molecule
    under whichever fingerprint it is handed. Returns the list of those maxima,
    and the count of test molecules with no readable fingerprint (which have no
    neighbour and are not scored)."""
    from rdkit import DataStructs

    train_fps = [fps[i] for i in train_idx if fps[i] is not None]
    out, unreadable = [], 0
    if not train_fps:
        return out, len(test_idx)
    for i in test_idx:
        if fps[i] is None:
            unreadable += 1
            continue
        out.append(max(DataStructs.BulkTanimotoSimilarity(fps[i], train_fps)))
    return out, unreadable


def measure(name: str) -> dict:
    import numpy as np

    from molsanity.data import load_dataset, make_split
    from molsanity.data.splits import _morgan_fingerprints

    t0 = time.time()
    ld = load_dataset(name)
    ds = ld.dataset
    n = len(ds)

    task = getattr(ld.spec, "task", None)
    labels = None
    if task == "graph-classification":
        labels = [int(ds[i].y.view(-1)[0]) for i in range(n)]

    fps = _morgan_fingerprints(ds)
    maccs = _maccs_keys(ds)
    n_unreadable = sum(1 for f in fps if f is None)

    out = {"dataset": name, "n_molecules": n, "task": task,
           "n_unreadable_fingerprints": n_unreadable, "rules": {}}

    for rule in RULES:
        try:
            sp = make_split(ds, kind=rule, frac_train=FRAC_TRAIN,
                            frac_val=FRAC_VAL, seed=SEED, labels=labels)
        except Exception as exc:  # one rule failing must not lose the dataset
            out["rules"][rule] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        nn, nn_unreadable = _nn_similarity(fps, sp.train, sp.test)
        arr = np.asarray(nn, dtype=float)
        mk, _ = _nn_similarity(maccs, sp.train, sp.test)
        marr = np.asarray(mk, dtype=float)
        out["rules"][rule] = {
            "n_groups": int(sp.n_scaffolds),
            "frac_grouped": round(float(sp.frac_grouped), 4),
            "degenerate": bool(sp.degenerate),
            "n_train": len(sp.train), "n_val": len(sp.val),
            "n_test": len(sp.test),
            "nn_scored": int(arr.size),
            "nn_unscored_unreadable": int(nn_unreadable),
            "nn_median": round(float(np.median(arr)), 4) if arr.size else None,
            "nn_mean": round(float(arr.mean()), 4) if arr.size else None,
            "nn_p90": (round(float(np.percentile(arr, 90)), 4)
                       if arr.size else None),
            "frac_test_with_train_analogue": (
                round(float((arr >= NN_THRESHOLD).mean()), 4)
                if arr.size else None),
            # The independent check, under a representation the clustering did
            # not use.
            "maccs_scored": int(marr.size),
            "maccs_nn_median": (round(float(np.median(marr)), 4)
                                if marr.size else None),
            "frac_test_with_train_analogue_maccs": (
                round(float((marr >= MACCS_THRESHOLD).mean()), 4)
                if marr.size else None),
        }
    out["seconds"] = round(time.time() - t0, 1)
    return out


def _sign_test(a: int, b: int) -> float:
    """Exact two-sided binomial sign test on ``a`` wins against ``b``.

    Ties are excluded, which is the standard handling and the conservative one
    here: a tie is evidence for neither rule. Returns 1.0 when there is nothing
    to test."""
    from math import comb

    n = a + b
    if n == 0:
        return 1.0
    k = min(a, b)
    tail = sum(comb(n, i) for i in range(0, k + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def report(res: dict) -> str:
    L: list[str] = []
    A = res["datasets"]
    L.append("# Split rules compared: scaffold, fingerprint clustering, random")
    L.append("")
    L.append(f"Generated by `scripts/split_rule_comparison.py` on "
             f"{res['generated']}. Every number here is computed by that "
             f"script from the cached datasets; nothing is quoted from "
             f"elsewhere.")
    L.append("")
    L.append("## What this answers")
    L.append("")
    L.append("Review asked for an alternative to the Bemis-Murcko split, whose "
             "failure mode the paper discloses and guards but did not replace. "
             "This measures one: Taylor-Butina clustering of ECFP4 "
             f"fingerprints at Tanimoto distance {1 - NN_THRESHOLD:.2f} "
             f"(similarity {NN_THRESHOLD:.2f}), assigning whole clusters to "
             "folds by the same rule the scaffold split uses.")
    L.append("")
    L.append("The column that decides the question is **analogue**: the share "
             "of test molecules whose nearest training molecule sits at ECFP4 "
             f"Tanimoto >= {NN_THRESHOLD:.2f}. For those molecules the test "
             "set is not unseen chemistry, whatever the grouping statistics "
             "say. Lower is a harder, more honest shift regime. `random` is "
             "the no-separation control.")
    L.append("")
    L.append("### The ECFP4 column is circular, which is why there are two")
    L.append("")
    L.append(f"The fingerprint rule clusters at ECFP4 Tanimoto "
             f"{NN_THRESHOLD:.2f} and the `analogue` column counts neighbours "
             f"at ECFP4 Tanimoto {NN_THRESHOLD:.2f}. It is scored on the "
             f"quantity it optimises, with the same kernel and the same "
             f"threshold, so a win there is close to guaranteed and must not "
             f"be read as an independent result. (It is not a guaranteed zero "
             f"only because Butina is leader-based: a molecule can sit within "
             f"the threshold of a non-centroid member of another cluster.)")
    L.append("")
    L.append(f"`maccs` is the check. MACCS keys are 166 hand-written "
             f"substructure questions -- a different representation with no "
             f"circular atom environments in it -- at the conventional "
             f"{MACCS_THRESHOLD:.2f} similarity threshold. The scaffold rule "
             f"has no advantage there either, so the two grouped rules meet on "
             f"neutral ground. **Read the `maccs` column, not the ECFP4 one, "
             f"for whether the rules actually differ.**")
    L.append("")

    ok = [d for d in A if "error" not in d]
    L.append("## Per dataset")
    L.append("")
    L.append("| dataset | n | rule | groups | grouped | degen | NN median | "
             "NN p90 | analogue | MACCS NN median | analogue (MACCS) |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for d in A:
        if "error" in d:
            L.append(f"| {d['dataset']} | — | — | — | — | — | — | — | — | — | "
                     f"FAILED: {d['error'][:60]} |")
            continue
        for rule in RULES:
            r = d["rules"].get(rule, {})
            if "error" in r:
                L.append(f"| {d['dataset']} | {d['n_molecules']} | {rule} | "
                         f"— | — | — | — | — | — | — | FAILED |")
                continue
            L.append(
                f"| {d['dataset']} | {d['n_molecules']} | {rule} | "
                f"{r['n_groups']} | {r['frac_grouped']:.3f} | "
                f"{'YES' if r['degenerate'] else 'no'} | "
                f"{r['nn_median']:.3f} | {r['nn_p90']:.3f} | "
                f"{r['frac_test_with_train_analogue']:.3f} | "
                f"{r['maccs_nn_median']:.3f} | "
                f"{r['frac_test_with_train_analogue_maccs']:.3f} |")
    L.append("")

    # The summary the paper needs: which rule leaves fewer analogues, counted
    # over datasets rather than averaged, because the datasets differ in size by
    # more than an order of magnitude and a mean would be one dataset's answer.
    def _tally(key):
        wins = {"fingerprint": 0, "scaffold": 0, "tie": 0}
        deltas = []
        for d in ok:
            f = d["rules"].get("fingerprint", {}).get(key)
            s = d["rules"].get("scaffold", {}).get(key)
            if f is None or s is None:
                continue
            deltas.append((d["dataset"], f - s))
            if abs(f - s) < 1e-9:
                wins["tie"] += 1
            elif f < s:
                wins["fingerprint"] += 1
            else:
                wins["scaffold"] += 1
        return wins, deltas

    ecfp_wins, ecfp_deltas = _tally("frac_test_with_train_analogue")
    maccs_wins, maccs_deltas = _tally("frac_test_with_train_analogue_maccs")

    L.append("## Which rule separates chemistry better")
    L.append("")
    if not maccs_deltas:
        L.append("No dataset produced both rules; nothing to compare.")
        L.append("")
    else:
        L.append(f"Counted over {len(maccs_deltas)} datasets rather than "
                 f"averaged, because the datasets differ in size by more than "
                 f"an order of magnitude and a mean would be the largest "
                 f"dataset's answer under a name that sounds like everyone's.")
        L.append("")
        L.append("| measure | fingerprint fewer analogues | scaffold fewer | "
                 "tie |")
        L.append("| --- | --- | --- | --- |")
        L.append(f"| ECFP4 >= {NN_THRESHOLD:.2f} (circular) | "
                 f"{ecfp_wins['fingerprint']} | {ecfp_wins['scaffold']} | "
                 f"{ecfp_wins['tie']} |")
        L.append(f"| MACCS >= {MACCS_THRESHOLD:.2f} (independent) | "
                 f"{maccs_wins['fingerprint']} | {maccs_wins['scaffold']} | "
                 f"{maccs_wins['tie']} |")
        L.append("")
        n = len(maccs_deltas)
        # A majority of one is not a result. The verdict is decided by an exact
        # two-sided sign test on the wins, not by which count is larger: 8 of 15
        # reads as "survives" to a reader who only sees the inequality, and it
        # is indistinguishable from a coin.
        p_sign = _sign_test(maccs_wins["fingerprint"], maccs_wins["scaffold"])
        L.append(f"Exact two-sided sign test on the {n} datasets: "
                 f"$p = {p_sign:.3f}$.")
        L.append("")
        if p_sign < 0.05 and maccs_wins["fingerprint"] > maccs_wins["scaffold"]:
            L.append(f"**The ordering survives the independent measure**: on "
                     f"{maccs_wins['fingerprint']} of {n} datasets the "
                     f"fingerprint rule leaves fewer test molecules with a "
                     f"MACCS near-neighbour in training, more often than chance "
                     f"would give. The ECFP4 result is not only an artefact of "
                     f"the clustering kernel.")
        elif p_sign < 0.05:
            L.append(f"**The ordering reverses under the independent "
                     f"measure**: on {maccs_wins['scaffold']} of {n} datasets "
                     f"the *scaffold* rule leaves fewer test molecules with a "
                     f"MACCS near-neighbour in training. The ECFP4 column is "
                     f"then measuring the clustering and not the separation, "
                     f"and the fingerprint rule must not be presented as the "
                     f"harder regime.")
        else:
            L.append(f"**The independent measure does not separate the two "
                     f"rules.** The fingerprint rule leaves fewer analogues on "
                     f"{maccs_wins['fingerprint']} of {n} datasets and the "
                     f"scaffold rule on {maccs_wins['scaffold']}, which a sign "
                     f"test cannot distinguish from a coin. The clean "
                     f"{ecfp_wins['fingerprint']}--{ecfp_wins['scaffold']} "
                     f"result in the ECFP4 column is therefore attributable to "
                     f"the shared kernel, and **the fingerprint rule may not be "
                     f"reported as the harder regime in general**. What it may "
                     f"be reported as is an alternative grouping that does not "
                     f"depend on a shared ring system, measured and available, "
                     f"whose folds differ from the scaffold rule's on every "
                     f"dataset here.")
        L.append("")
        L.append("| dataset | fingerprint − scaffold, ECFP4 | "
                 "fingerprint − scaffold, MACCS |")
        L.append("| --- | --- | --- |")
        emap = dict(ecfp_deltas)
        for name, dv in sorted(maccs_deltas, key=lambda t: t[1]):
            e = emap.get(name)
            L.append(f"| {name} | {e:+.3f} | {dv:+.3f} |"
                     if e is not None else f"| {name} | — | {dv:+.3f} |")
        L.append("")

        # Post-hoc, and labelled as such. The ordering by dataset size was not
        # predicted and nothing here tests it; it is recorded because a reader
        # looking at the table will see it anyway and should see it named.
        sizes = {d["dataset"]: d["n_molecules"] for d in ok}
        fp_better = [nm for nm, dv in maccs_deltas if dv < 0]
        sc_better = [nm for nm, dv in maccs_deltas if dv > 0]
        if fp_better and sc_better:
            med_fp = sorted(sizes[nm] for nm in fp_better)[len(fp_better) // 2]
            med_sc = sorted(sizes[nm] for nm in sc_better)[len(sc_better) // 2]
            L.append(f"*Post-hoc, not predicted and not tested here.* The "
                     f"datasets where the fingerprint rule leaves fewer MACCS "
                     f"analogues have a median size of {med_fp} molecules, "
                     f"against {med_sc} where the scaffold rule does. That is "
                     f"the direction the documented size-dependence of the "
                     f"ECFP4 threshold would predict, but this is an "
                     f"observation about {len(maccs_deltas)} datasets ordered "
                     f"after the fact, not a result.")
            L.append("")

    degen = [(d["dataset"], rule) for d in ok for rule in RULES
             if d["rules"].get(rule, {}).get("degenerate")]
    L.append("## Degenerate groupings")
    L.append("")
    if degen:
        L.append("A grouping is degenerate when under 10% of molecules share a "
                 "group with another, so the partition is deterministic but "
                 "separates no chemistry. Anything measured across it must not "
                 "be reported as shift.")
        L.append("")
        for name, rule in degen:
            L.append(f"- **{name}**, `{rule}`")
        L.append("")
    else:
        L.append("No grouping on any dataset here was degenerate.")
        L.append("")

    failed = [d for d in A if "error" in d]
    if failed:
        L.append("## Datasets that did not load")
        L.append("")
        for d in failed:
            L.append(f"- **{d['dataset']}** — {d['error']}")
        L.append("")

    L.append("## What this does not settle")
    L.append("")
    L.append("- A harder test set is not automatically the right test set. "
             "Both rules are reported; neither is retired.")
    L.append(f"- Both thresholds are conventions. {NN_THRESHOLD:.2f} on ECFP4 "
             f"and {MACCS_THRESHOLD:.2f} on MACCS are the usual working "
             f"values, not values chosen here, and the analogue shares move "
             f"with them. The *ordering* between rules is what this report "
             f"claims; the levels are threshold-dependent.")
    L.append("- A near-neighbour is not proof of leakage, and its absence is "
             "not proof of none. Two molecules below any similarity threshold "
             "can still share the substructure that drives the endpoint, which "
             "is the whole reason this paper measures attributions rather than "
             "trusting distances.")
    L.append("- No audit cell has been run under the fingerprint split yet. "
             "This measures the partitions, not what the attributions do "
             "across them. The split is wired into the pipeline "
             "(`FINGERPRINT_SPLIT_VERSION`) so a run can be, and until one is, "
             "the paper may claim only that an alternative rule exists and how "
             "its folds compare.")
    L.append(f"- The cutoff is convention, not a fit. Morgan radius-2 "
             f"environments repeat along a chain, so n-alkanol homologues have "
             f"*identical* fingerprints and cluster at any cutoff; and the "
             f"threshold is size-dependent, holding a 25-heavy-atom series "
             f"together while splitting a 16-heavy-atom one. Both are measured "
             f"in `tests/test_fingerprint_split.py`.")
    L.append("")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/split_rule_comparison.json")
    ap.add_argument("--md", default="results/SPLIT_RULES.md")
    ap.add_argument("--datasets", nargs="*", default=None)
    args = ap.parse_args()

    from datetime import datetime, timezone

    names = args.datasets if args.datasets else list(DATASETS)
    rows = []
    for name in names:
        try:
            rows.append(measure(name))
            r = rows[-1]
            print(f"[ok] {name}: n={r['n_molecules']} " + " ".join(
                f"{k}={v.get('frac_test_with_train_analogue')}"
                for k, v in r["rules"].items()), flush=True)
        except Exception as exc:
            rows.append({"dataset": name,
                         "error": f"{type(exc).__name__}: {exc}"})
            print(f"[FAIL] {name}: {exc}", flush=True)
            traceback.print_exc()
        gc.collect()

    res = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "nn_threshold": NN_THRESHOLD, "maccs_threshold": MACCS_THRESHOLD,
           "frac_train": FRAC_TRAIN,
           "frac_val": FRAC_VAL, "seed": SEED, "rules": list(RULES),
           "datasets": rows}
    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    Path(args.md).write_text(report(res), encoding="utf-8")
    print(f"wrote {args.json} and {args.md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
