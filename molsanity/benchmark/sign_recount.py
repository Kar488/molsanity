"""Count the signs in each attribution map directly, instead of inferring them.

``single_sign_share`` in :mod:`molsanity.benchmark.direction` *detects* a
single-signed map from its score: a map landing exactly on its constant-sign
baseline (or on the complement) is taken to carry one sign. That test is
sufficient but not exclusive. A *mixed*-sign map whose agreeing atoms happen
to carry exactly the majority of the contribution mass ties the same baseline,
so the detected share is in principle an upper bound on the share of maps that
carry no sign structure at all.

Whether it is a loose bound is an empirical question, and this module settles
it by counting the positive and the negative attributions on every audited
molecule, re-deriving the attributions from the arm's own config, split and
cached checkpoints. Determinism is what makes that legitimate: the config,
the seeds and the evaluation indices are the ones the audit used, so the maps
are the maps the audit scored.

The recount also separates a case the detector cannot see at all: a map whose
every scored atom is **zero**. Such a map has no positive and no negative
attributions, so it is single-signed in the vacuous sense, but it does not tie
any baseline either -- weighted agreement is undefined on it -- and so it is
never flagged. ``all_zero`` is reported on its own line for that reason.

The output is written as a logged artifact next to the arm's records so that
every figure derived from it is traceable, and :func:`summarise_sign_counts`
is a pure function of that artifact.

Run with::

    python -m molsanity.benchmark.sign_recount \\
        --config results/artifacts/crippen/crippen.yaml \\
        --out results/artifacts/crippen/sign_recount.json
"""
from __future__ import annotations

import json
from pathlib import Path

SIGN_RECOUNT_NAME = "sign_recount.json"

#: The attributors whose maps carry a usable sign. The arm also audits
#: GNNExplainer, whose node scores are magnitudes by construction, so there
#: is nothing to count there -- it reports no direction at all, which the
#: arm records separately.
SIGNED_ATTRIBUTORS = ("IntegratedGradients", "InputXGradient",
                      "GuidedBackprop", "Deconvolution")


def summarise_sign_counts(counts: dict[str, list]) -> dict:
    """Aggregate raw ``(n_positive, n_negative)`` pairs per attributor.

    ``counts`` maps ``"<attributor>|<split>|<seed>"`` to a list of pairs, one
    per audited molecule. Returns, per attributor, the number of maps that are
    entirely zero, that carry exactly one sign, and that carry both, together
    with the totals the manuscript quotes.

    ``one_sign`` excludes the all-zero maps, so ``all_zero + one_sign + mixed``
    is ``n``. ``no_sign_structure`` is the two degenerate branches added
    together, which is the quantity the detected share is a bound on.
    """
    agg: dict[str, dict] = {}
    for key, rows in counts.items():
        attributor = key.split("|")[0]
        slot = agg.setdefault(attributor,
                              {"all_zero": 0, "one_sign": 0, "mixed": 0,
                               "n": 0})
        for pair in rows:
            # The counts come from an artifact on disk, so the shape is not
            # guaranteed. A malformed pair that fell through was classified
            # into one of the three branches and quietly changed a share.
            if len(pair) != 2:
                raise ValueError(
                    f"{key}: expected (n_positive, n_negative), got {pair!r}")
            n_pos, n_neg = int(pair[0]), int(pair[1])
            if n_pos < 0 or n_neg < 0:
                raise ValueError(
                    f"{key}: sign counts cannot be negative, got {pair!r}")
            slot["n"] += 1
            if n_pos == 0 and n_neg == 0:
                slot["all_zero"] += 1
            elif n_pos == 0 or n_neg == 0:
                slot["one_sign"] += 1
            else:
                slot["mixed"] += 1
    out = {}
    for attributor, slot in sorted(agg.items()):
        n = slot["n"]
        degenerate = slot["all_zero"] + slot["one_sign"]
        out[attributor] = {
            **slot,
            "no_sign_structure": degenerate,
            "one_sign_share": (slot["one_sign"] / n) if n else None,
            "no_sign_structure_share": (degenerate / n) if n else None,
        }
    return out


def load_sign_recount(root: Path | str) -> dict | None:
    """Read the recount artifact under ``root``, or ``None`` if absent.

    Returns ``{"counts": ..., "summary": ..., "provenance": ...}``. The
    summary is recomputed from the stored counts rather than trusted, so a
    stale summary in the file cannot reach a figure.
    """
    path = Path(root) / SIGN_RECOUNT_NAME
    if not path.exists():
        return None
    try:
        blob = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    counts = blob.get("counts")
    if not isinstance(counts, dict) or not counts:
        return None
    mols = blob.get("molecules")
    return {"counts": counts,
            "summary": summarise_sign_counts(counts),
            "molecules": mols if isinstance(mols, dict) else None,
            "n_distinct_molecules": (distinct_molecules(mols)
                                     if isinstance(mols, dict) else None),
            "provenance": blob.get("provenance", {})}


def compare_with_detector(summary: dict, detected: dict) -> dict:
    """Line up the recount against ``single_sign_share``'s detected counts.

    ``detected`` is that function's ``{attributor: (k, n)}``. Returns, per
    attributor, the detected count, the counted one-sign count, and their
    difference. A positive difference means the detector flagged maps that do
    carry both signs, i.e. it over-counted; a negative one means it missed
    maps that really are single-signed.

    ``populations_match`` is reported alongside, because the difference is
    only interpretable when both sides scored the same number of maps. The
    two apply independent filters (the detector's NaN guards and
    ``dir_n_scored``; the recount's own ``min_scored`` and shape checks), and
    on an arm with a second backbone or a per-attributor evaluation override
    they can diverge. A net difference of zero across mismatched populations
    means nothing, so a caller must check this before quoting the delta.
    """
    out = {}
    for attributor, row in summary.items():
        if attributor not in detected:
            continue
        k, n = detected[attributor]
        out[attributor] = {
            "detected": int(k),
            "counted_one_sign": int(row["one_sign"]),
            "counted_all_zero": int(row["all_zero"]),
            "n_detector": int(n),
            "n_counted": int(row["n"]),
            "detector_minus_counted": int(k) - int(row["one_sign"]),
            "populations_match": int(n) == int(row["n"]),
        }
    return out


def distinct_molecules(counts_by_cell: dict) -> int | None:
    """How many *molecules* the per-attributor map count covers.

    Not the same number. The scaffold split here is deterministic given the
    dataset -- it carries no label and no seed -- so the two seeds of a
    scaffold cell audit the identical molecules, and a share quoted over
    ``n`` maps is quoted over fewer distinct molecules than that. The prose
    has to say which it means.

    ``counts_by_cell`` maps a cell key to a list of molecule identifiers.
    Returns ``None`` when the artifact does not carry identifiers.
    """
    seen: set = set()
    for ids in counts_by_cell.values():
        if ids is None:
            return None
        seen |= set(ids)
    return len(seen) if seen else None


TIE_REACHABILITY_NAME = "tie_reachability.json"


def tie_reachability(records_root: Path | str, dataset_name: str,
                     min_scored: int = 5) -> dict:
    """On how many audited molecules could a mixed-sign map have tied?

    The recount's headline is that the detector's single-sign flag never
    misfired on this arm. That is only a finding if misfiring was possible,
    which is a property of the molecules rather than of the attributors: it
    needs a set of atoms, drawing on both sides of the label, whose
    contribution mass equals the constant-sign baseline exactly. This counts
    the audited molecules that admit one, so the manuscript can say the test
    could have failed instead of asserting it.

    Reads the audited molecule ids from the committed records, so it measures
    the molecules the audit actually scored.
    """
    import json as _json

    import numpy as np

    from .. import data as dataio
    from ..audit.paths import iter_record_files
    from .direction import mixed_sign_tie_is_reachable

    ids: set[int] = set()
    for rf in iter_record_files(Path(records_root)):
        try:
            recs = _json.loads(rf.path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for r in recs:
            gid = r.get("graph_id")
            if gid is not None:
                ids.add(int(gid))

    dataset = dataio.load_dataset(dataset_name).dataset
    reachable: list[int] = []
    scored: list[int] = []
    for i in sorted(ids):
        gt = np.asarray(dataset[int(i)].node_gt_signed,
                        dtype=np.float64).ravel()
        nz = gt[gt != 0.0]
        if nz.size < min_scored:
            continue
        scored.append(int(i))
        if mixed_sign_tie_is_reachable(nz):
            reachable.append(int(i))
    return {"n_reachable": len(reachable), "n_molecules": len(scored),
            "reachable_graph_ids": reachable,
            "dataset": dataset_name, "min_scored": int(min_scored)}


def recount(config_path: Path | str, ckpt_root: Path | str,
            attributors: tuple[str, ...] | None = SIGNED_ATTRIBUTORS,
            min_scored: int = 5) -> dict:
    """Re-derive every audited map and count its positive/negative atoms.

    Reads the arm's committed config so that the cells, the seeds, the
    training budget and the evaluation indices are the audited ones.
    ``ckpt_root`` is the checkpoint directory to train into or reuse; with the
    arm's own checkpoints present nothing is retrained.

    The dataset, backbone and split list all come from ``cfg["cells"]``,
    ``cfg["split"]["kind"]`` and ``cfg["extra_splits"]``, so a second backbone
    is recounted rather than silently audited as the first: an arm on GPS was
    added after this function was written, and with the backbone fixed at GINE
    the recount would have compared one arm's maps against another arm's
    detected counts without saying so. ``attributors`` narrows the config's
    cells; pass ``None`` to take whatever the config lists.

    What is still not honoured is the per-attributor ``max_eval_molecules``
    override that ``effective_budget`` applies, so on an arm that uses one the
    two sides would score different molecule sets. Every caller must therefore
    still check ``populations_match`` from :func:`compare_with_detector` before
    quoting a difference.
    """
    import numpy as np
    import yaml

    from .. import data as dataio
    from ..attributors import build_attributor
    from ..models import train_model

    cfg_all = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    wanted = None if attributors is None else set(attributors)

    # Cells as the arm declared them, grouped by what a checkpoint is keyed
    # by. Order is the config's, so the printed log matches the run's.
    groups: dict[tuple[str, str], list[str]] = {}
    for cell in cfg_all.get("cells", []):
        ds = cell.get("dataset")
        bb = cell.get("backbone")
        at = cell.get("attributor")
        if not (ds and bb and at) or (wanted is not None and at not in wanted):
            continue
        slot = groups.setdefault((ds, bb), [])
        if at not in slot:
            slot.append(at)
    if not groups:
        raise ValueError(
            f"{config_path}: no cells match {sorted(wanted) if wanted else 'any'}")

    split_kinds = ([cfg_all["split"]["kind"]]
                   + list(cfg_all.get("extra_splits", [])))

    counts: dict[str, list] = {}
    molecules: dict[str, list] = {}
    for (dataset_name, backbone), names in groups.items():
        loaded = dataio.load_dataset(dataset_name)
        dataset = loaded.dataset
        task = getattr(loaded, "task", "graph-regression")
        for split_kind in split_kinds:
            for seed in cfg_all["seeds"]:
                cfg = {**cfg_all, "seed": seed}
                split = dataio.make_split(
                    dataset, kind=split_kind,
                    frac_train=cfg["split"]["frac_train"],
                    frac_val=cfg["split"]["frac_val"], seed=seed, labels=None)
                model_cfg = {**cfg["model"], "task": task, "out_channels": 1}
                train_cfg = {**cfg["train"],
                             "epochs": cfg["budget"]["epochs"]}
                model, _ = train_model(
                    dataset, split, model_cfg, train_cfg,
                    ckpt_dir=Path(ckpt_root) / dataset_name, seed=seed,
                    backbone=backbone,
                    save_intermediate_epoch=max(
                        1, cfg["budget"]["epochs"] // 5))
                model.eval()
                eval_idx = list(
                    split.test)[:cfg["budget"]["max_eval_molecules"]]

                for name in names:
                    attr = build_attributor(
                        name, model, task=task,
                        ig_steps=cfg["budget"]["ig_steps"], seed=seed)
                    rows: list = []
                    ids: list = []
                    for i in eval_idx:
                        g = dataset[i]
                        signed = attr.attribute(g).node_attr_signed
                        if signed is None:
                            continue
                        gt = np.asarray(g.node_gt_signed,
                                        dtype=np.float64).ravel()
                        signed = np.asarray(signed, dtype=np.float64).ravel()
                        if signed.shape != gt.shape:
                            continue
                        nz = gt != 0.0
                        if nz.sum() < min_scored:
                            continue
                        v = signed[nz]
                        rows.append([int((v > 0).sum()), int((v < 0).sum())])
                        ids.append(int(i))
                    # The backbone joins the key. ``summarise_sign_counts``
                    # aggregates on the first field, so a three-field key
                    # written by an earlier run still reads correctly.
                    key = f"{name}|{backbone}|{split_kind}|{seed}"
                    counts[key] = rows
                    molecules[key] = ids
                    print(f"{key}: n={len(rows)} one_sign="
                          f"{sum(1 for p, q in rows if p == 0 or q == 0)}",
                          flush=True)
    return {"counts": counts, "molecules": molecules}


def _ver(mod: str) -> str:
    try:
        import importlib
        return str(getattr(importlib.import_module(mod), "__version__",
                           "unknown"))
    except Exception:  # noqa: BLE001
        return "absent"


def _git_rev() -> str:
    import subprocess
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"],
                              capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def _sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _provenance(config_path: Path | str, ckpt_root: Path | str,
                min_scored: int, seeds, loaded: dict) -> dict:
    import platform
    import sys

    import torch

    import molsanity

    return {
        "config": str(config_path),
        # The checkpoints the recount actually loaded, hashed. Without these
        # "re-derived from the arm's own cached checkpoints" is unverifiable
        # from anything committed: the audited checkpoints for this arm live
        # outside the repository.
        "ckpt_root": str(ckpt_root),
        "checkpoints": loaded,
        "seeds": list(seeds),
        "git_rev": _git_rev(),
        "molsanity_version": getattr(molsanity, "__version__", "unknown"),
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "numpy": _ver("numpy"),
        "scipy": _ver("scipy"),
        "rdkit": _ver("rdkit"),
        "captum": _ver("captum"),
        "platform": platform.platform(),
        "min_scored": int(min_scored),
        "note": ("Positive/negative attribution counts per audited molecule, "
                 "re-derived from the arm's own config, splits and cached "
                 "checkpoints. Compared against the detected single-sign "
                 "share in molsanity.benchmark.direction.single_sign_share."),
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    import yaml

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True)
    ap.add_argument("--ckpt-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-scored", type=int, default=5)
    args = ap.parse_args(argv)

    got = recount(args.config, args.ckpt_root, min_scored=args.min_scored)
    counts, molecules = got["counts"], got["molecules"]
    summary = summarise_sign_counts(counts)
    # Hash whatever checkpoints the run actually loaded, so "cached
    # checkpoints" is a checkable statement rather than a description. The
    # datasets come from the config for the same reason the cells do: an arm
    # on another dataset would otherwise record an empty checkpoint list and
    # still claim to have been re-derived from cached checkpoints.
    cfg_all = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    loaded = {}
    for ds in sorted({c.get("dataset") for c in cfg_all.get("cells", [])
                      if c.get("dataset")}):
        ckpt_dir = Path(args.ckpt_root) / ds
        if ckpt_dir.exists():
            loaded.update({f"{ds}/{f.name}": _sha256(f)
                           for f in sorted(ckpt_dir.glob("*.pt"))})
    seeds = cfg_all.get("seeds", [])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(
        {"counts": counts, "molecules": molecules, "summary": summary,
         "provenance": _provenance(args.config, args.ckpt_root,
                                   args.min_scored, seeds, loaded)},
        indent=2, sort_keys=True))
    for attributor, row in summary.items():
        print(f"{attributor:24s} n={row['n']:3d} all_zero={row['all_zero']:2d}"
              f" one_sign={row['one_sign']:2d}"
              f" ({100 * row['one_sign_share']:.1f}%)"
              f" mixed={row['mixed']:2d}")
    nd = distinct_molecules(molecules)
    print(f"distinct molecules across all cells: {nd}")
    print(f"wrote {out}")
    return 0


__all__ = ["SIGN_RECOUNT_NAME", "TIE_REACHABILITY_NAME",
           "SIGNED_ATTRIBUTORS", "summarise_sign_counts",
           "tie_reachability",
           "load_sign_recount", "compare_with_detector",
           "distinct_molecules", "recount", "main"]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
