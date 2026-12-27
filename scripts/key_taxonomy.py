"""Classify every answer key by provenance, and check it against what the model predicts (R1.1).

Review asked for three things that the manuscript ran together: distinguish
planted rationales from chemically motivated proxies and from experimentally
derived atom labels; verify that a real label relates to the *exact* property
being predicted; and stop treating a null result on an unsuitable reference as
evidence that a method fails.

The third follows from the first two. A null on a key that labels a different
quantity than the model predicts is a fact about the key. Reporting it as a fact
about the attributor is the error, and it is only avoidable if the taxonomy is
explicit.

**What is declared and what is computed.** Provenance class, what the label
asserts, and what the model is trained on are judgements about each dataset, so
they are declared here as data with the evidence each rests on, and a reader can
disagree with a row without re-running anything. Everything numeric --- how many
molecules carry a usable key, how much of each molecule is labelled, whether a
model-blind baseline already answers it --- is read from committed artifacts
(``results/baseline_floor.json``) or computed from the loader, never typed.

The column that does the work is ``same_quantity``: whether the atoms the key
labels are atoms that determine the property the model is trained to predict. It
has three values, and the middle one is the honest answer for most real keys:

``yes``
    The label and the target are the same quantity by construction.
``related``
    The label is a determinant of a related property, not of the target. A null
    here is uninformative about the attributor.
``no``
    The label describes a different quantity. Scoring an attributor against it
    tests agreement with that other quantity.

Usage::

    python scripts/key_taxonomy.py --json results/key_taxonomy.json --markdown
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KEY_TAXONOMY_VERSION = 1

REPO = Path(__file__).resolve().parent.parent

#: Declared judgements, one row per key. ``evidence`` names where in this
#: repository the claim can be checked, so no row rests on assertion alone.
KEYS: list[dict] = [
    {
        "key": "SynthMotifs",
        "provenance": "planted",
        "label_asserts": "atoms of an injected house or cycle motif",
        "model_predicts": "which motif was injected",
        "same_quantity": "yes",
        "note": "The label is the generative cause of the target, so the key is "
                "correct by construction. Its weakness is elsewhere: a ring "
                "detector answers it, see baseline_answered.",
        "evidence": "molsanity/data/synthetic.py; results/baseline_floor.json",
    },
    {
        "key": "MolMotif",
        "provenance": "planted",
        "label_asserts": "atoms of an RDKit substructure match",
        "model_predicts": "presence of that substructure",
        "same_quantity": "yes",
        "note": "Planted like SynthMotifs but on molecules, and not answered by "
                "any model-blind baseline tried.",
        "evidence": "molsanity/data/molmotif.py; results/baseline_floor.json",
    },
    {
        "key": "MolMotifHard",
        "provenance": "planted",
        "label_asserts": "atoms of a substructure under a harder decoy regime",
        "model_predicts": "presence of that substructure",
        "same_quantity": "yes",
        "note": "Built so that a decoy shares part of the motif, which is why "
                "its baseline scores sit below chance rather than above.",
        "evidence": "molsanity/data/molmotif.py; results/baseline_floor.json",
    },
    {
        "key": "Benzene",
        "provenance": "planted",
        "label_asserts": "atoms of a benzene ring",
        "model_predicts": "presence of a benzene ring",
        "same_quantity": "yes",
        "note": "GraphXAI. An earlier version of this file recorded the key as "
                "unloadable and predicted that a ring detector would answer it "
                "as it answers SynthMotifs, marking that a prediction rather "
                "than a result. With GraphXAI installed from a source checkout "
                "the key loads and the prediction is confirmed: ring "
                "membership reaches 0.803 AUROC over 500 molecules without "
                "consulting any model.",
        "evidence": "results/baseline_floor.json",
    },
    {
        "key": "FluorideCarbonyl",
        "provenance": "planted",
        "label_asserts": "atoms of a fluoride or carbonyl group",
        "model_predicts": "presence of that group",
        "same_quantity": "yes",
        "note": "GraphXAI. Loadable since the source checkout, and unlike "
                "Benzene no model-blind rule reaches the threshold on it: the "
                "best scores 0.497 over 500 molecules, at chance. A "
                "conjunction of two small groups is not what a ring detector "
                "or a degree counter finds.",
        "evidence": "results/baseline_floor.json",
    },
    {
        "key": "AlkaneCarbonyl",
        "provenance": "planted",
        "label_asserts": "atoms of an unbranched alkane chain and a carbonyl",
        "model_predicts": "joint presence of both groups",
        "same_quantity": "yes",
        "note": "The third GraphXAI real-molecule key. It carried no dataset "
                "spec until 2026-12-27, so every sweep that named it failed "
                "with 'Unknown dataset' and the floor was reported on six keys "
                "rather than seven. Measured now: the best model-blind rule "
                "reaches 0.498 over 375 molecules, at chance. Together with "
                "FluorideCarbonyl this bounds the Benzene result: a blind rule "
                "answers a key shaped like a ring, and does not answer the two "
                "keys that are conjunctions.",
        "evidence": "results/baseline_floor.json",
    },
    {
        "key": "CrippenLogP",
        "provenance": "chemically motivated proxy",
        "label_asserts": "atoms with the largest Crippen per-atom logP "
                         "contribution",
        "model_predicts": "the molecule's Crippen logP",
        "same_quantity": "yes",
        "note": "The one proxy where label and target are the same quantity by "
                "construction, because the target IS the sum of the labelled "
                "contributions. This makes it a strong test of the audit and a "
                "weak test of chemistry: agreement shows the model learned an "
                "additive descriptor, not that it learned lipophilicity.",
        "evidence": "molsanity/data/crippen.py; RESULTS.md (pre-registration 4)",
    },
    {
        "key": "AZ-SoM",
        "provenance": "experimentally derived",
        "label_asserts": "experimentally annotated sites of metabolism",
        "model_predicts": "human liver microsomal intrinsic clearance",
        "same_quantity": "related",
        "note": "The strongest real key available and still not the same "
                "quantity: a site of metabolism is where an enzyme acts, while "
                "the target is how fast the whole molecule clears. A null here "
                "is uninformative about the attributor, which is exactly the "
                "inference review warned against.",
        "evidence": "scripts/som_validation.py; results/SOM_TEST.md; results/SOM_LOCALISATION.md",
    },
    {
        "key": "ActivityCliff",
        "provenance": "experimentally derived",
        "label_asserts": "the substituted position in a matched pair with at "
                         "least a tenfold potency gap",
        "model_predicts": "potency on that target",
        "same_quantity": "yes",
        "note": "The only real key whose labelled atoms are causal for the "
                "trained quantity: the pair differs at that position and the "
                "potency differs with it. Its limit is statistical, not "
                "conceptual --- few eligible pairs per target.",
        "evidence": "molsanity/data/cliff.py; results/CLIFF_TEST.md; results/CLIFF_ROUTE.md",
    },
    {
        "key": "MMP-ADME",
        "provenance": "experimentally derived",
        "label_asserts": "the substituted position in a matched pair whose "
                         "measured endpoint shifts",
        "model_predicts": "that endpoint",
        "same_quantity": "yes",
        "note": "Same construction as ActivityCliff on ADME endpoints. Recovered "
                "on KSOL and LogD, inverted on MLM CLint, and void on the "
                "corporate release whose atoms appear in too few pairs.",
        "evidence": "results/MMP_KEY.md; results/CHEMBL_AZ_PROBE.md",
    },
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--baseline-floor", type=Path,
                    default=REPO / "results" / "baseline_floor.json")
    args = ap.parse_args(argv)

    # Join the computed half: baseline answerability, measured not assumed.
    floor: dict[str, dict] = {}
    threshold = None
    if args.baseline_floor.exists():
        d = json.loads(args.baseline_floor.read_text(encoding="utf-8"))
        threshold = d.get("answered_by_baseline_threshold")
        for row in d.get("datasets", []):
            if "error" not in row:
                floor[row["dataset"]] = row

    rows = []
    for k in KEYS:
        r = dict(k)
        f = floor.get(k["key"])
        if f is None:
            r["baseline_best_auroc"] = None
            r["baseline_answered"] = None
            r["baseline_status"] = "not measured in this environment"
        else:
            r["baseline_best_auroc"] = f.get("best_baseline_auroc")
            r["baseline_answered"] = f.get("key_answered_by_baseline")
            r["baseline_status"] = "measured"
            r["graphs_with_a_usable_key"] = f.get("graphs_with_a_usable_key")
            r["labelled_fraction"] = f.get("labelled_fraction")
        rows.append(r)

    by_prov: dict[str, int] = {}
    for r in rows:
        by_prov[r["provenance"]] = by_prov.get(r["provenance"], 0) + 1

    report = {
        "version": KEY_TAXONOMY_VERSION,
        "answered_by_baseline_threshold": threshold,
        "n_keys": len(rows),
        "by_provenance": by_prov,
        "n_same_quantity_yes": sum(1 for r in rows if r["same_quantity"] == "yes"),
        "n_same_quantity_related": sum(1 for r in rows
                                       if r["same_quantity"] == "related"),
        "n_experimental": sum(1 for r in rows
                              if r["provenance"] == "experimentally derived"),
        "n_experimental_same_quantity": sum(
            1 for r in rows if r["provenance"] == "experimentally derived"
            and r["same_quantity"] == "yes"),
        "n_answered_by_baseline": sum(1 for r in rows
                                      if r.get("baseline_answered")),
        "keys": rows,
    }

    for r in rows:
        print(f"{r['key']:<18}{r['provenance']:<28}{r['same_quantity']:<9}"
              f"baseline={r.get('baseline_best_auroc')}", file=sys.stderr)
    print(f"\n{report['n_experimental']} experimentally derived keys, of which "
          f"{report['n_experimental_same_quantity']} label the predicted "
          f"quantity; {report['n_answered_by_baseline']} key(s) answered by a "
          f"model-blind baseline.", file=sys.stderr)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    if args.markdown:
        print("| key | provenance | label asserts | model predicts | "
              "same quantity | best baseline |")
        print("| --- | --- | --- | --- | :-: | ---: |")
        for r in rows:
            b = r.get("baseline_best_auroc")
            print(f"| {r['key']} | {r['provenance']} | {r['label_asserts']} | "
                  f"{r['model_predicts']} | {r['same_quantity']} | "
                  f"{'not measured' if b is None else f'{b:.3f}'} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
