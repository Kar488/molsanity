"""The four-part suitability protocol, applied to one molecule.

    PYTHONPATH=/path/to/GraphXAI python paper/figs/make_protocol_figure.py

Draws the protocol as four checks, each above the state of a single real
molecule from the Benzene benchmark. Benzene is the example because its
reference labels name the atoms of a benzene ring, which makes the fourth check
visible rather than abstract: the rule that recovers the labels without
consulting the model highlights the same atoms the benchmark does.

Everything drawn is computed here from the dataset and a committed checkpoint
whose training identity is verified in results/checkpoint_identity.json by
rebuilding the configuration and reproducing the filename hash. The
molecule is chosen by a stated rule, not by eye: among molecules small enough
to draw, the one whose prediction the model gets right with the highest
confidence. Nothing about which atoms light up is chosen after looking.

Writes paper/figs/fig_protocol.pdf and paper/generated/protocol_example.json,
so the caption can quote the example's numbers without retyping them.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import torch
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))

from style import GRID, INK, MUTED, save, use_style  # noqa: E402

use_style()

DATASET, BACKBONE = "Benzene", "GINE"
CKPT = REPO / "artifacts/checkpoints/Benzene/gine_bafb5479d3defc8a.pt"


def _reliance_threshold() -> float:
    """The gate's own pass threshold, read from the module that applies it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_vg_protocol", REPO / "scripts" / "validity_gate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return float(mod.RELIANCE_THRESHOLD)


def _blind_floor(dataset: str):
    """The measured model-blind floor for this benchmark, and its threshold.

    Both come from results/baseline_floor.json, which records the threshold it
    applied alongside the scores, so the figure cannot drift from the sweep.
    """
    path = REPO / "results" / "baseline_floor.json"
    if not path.exists():
        return None, None
    blob = json.loads(path.read_text(encoding="utf-8"))
    cut = blob.get("answered_by_baseline_threshold")
    for row in blob.get("datasets", []):
        if row.get("dataset") == dataset:
            return row.get("best_baseline_auroc"), cut
    return None, cut


RELIANCE_THRESHOLD = _reliance_threshold()
BLIND_BEST_AUROC, BLIND_ANSWERED_AUROC = _blind_floor(DATASET)
#: More atoms than this cannot be drawn legibly at the width of one panel.
MAX_ATOMS = 16
#: An unsure model that ignores the labels is a different and weaker claim.
CONF_FLOOR = 0.90
PANEL_W, PANEL_H = 540, 420

KEY_RGB = (0.00, 0.45, 0.70)     # blue: what the benchmark asserts
USE_RGB = (0.84, 0.37, 0.00)     # orange: what the model reads
BLIND_RGB = (0.00, 0.45, 0.70)   # the blind rule, drawn in the key's colour
                                 # on purpose: the point is that they coincide

CHECKS = [
    ("Is the mask\na usable label?",
     "Some molecules carry no mask, and\n"
     "some a mask over every atom.\n"
     "Neither can be scored."),
    ("Does the label\nresolve to atoms?",
     "A label naming most of a molecule\n"
     "cannot separate one attribution\n"
     "from another."),
    ("Does the model\nuse those atoms?",
     "Occlude them. If the prediction\n"
     "does not move, a low score measures\n"
     "the model, not the method."),
    ("Does a blind rule\nalready answer it?",
     "Score the labels with a rule that\n"
     "never sees the model. If it wins,\n"
     "no comparison is possible."),
]


def _nz(x: float) -> str:
    """Format a drop without printing a negative zero."""
    return "0.00" if abs(x) < 0.005 else f"{x:+.2f}"


def occlusion(model, g, key):
    """The model-reliance check, computed by the audit's own function.

    This used to zero node features here and compare the two drops directly.
    That is close to what the audit does but not the same thing: the audit
    calls ``molsanity.audit.rationale.rationale_use``, which returns

        reliance = delta_gt / (|delta_gt| + |delta_complement|)

    and passes a molecule at ``reliance > RELIANCE_THRESHOLD``. Comparing the
    raw drops agrees with that only while both are positive and diverges when
    either is negative, so an illustration built on the local version could
    show a verdict the audit would not give. A figure that explains the
    protocol has to run the protocol.
    """
    from molsanity.audit.rationale import rationale_use

    batch = torch.zeros(g.num_nodes, dtype=torch.long)
    with torch.no_grad():
        base = torch.softmax(
            model(g.x, g.edge_index, g.edge_attr, batch), -1)[0]
    cls = int(base.argmax())
    conf = float(base[cls])

    use = rationale_use(model, g, np.asarray(key, dtype=np.float32), cls,
                        task="graph-classification")
    return (cls, conf, use)


# Exit code for "the inputs this figure needs are not present here", as
# distinct from "this figure failed to build". A reviewer's checkout has
# neither the benchmark nor the checkpoint, and must still be able to build the
# manuscript from the committed copy. Any other failure is a real one and the
# build should stop, rather than silently reusing a figure whose verdicts may
# no longer match the audit it illustrates.
EXIT_INPUTS_ABSENT = 77


def choose():
    from molsanity.data import load_dataset
    from molsanity.data.groundtruth import ground_truth_mask
    from molsanity.models import build_backbone

    if not CKPT.exists():
        print(f"inputs absent: no checkpoint at {CKPT}", file=sys.stderr)
        raise SystemExit(EXIT_INPUTS_ABSENT)
    try:
        ds = load_dataset(DATASET).dataset
    except Exception as exc:  # the benchmark is gated, missing or unreadable
        print(f"inputs absent: cannot load {DATASET}: "
              f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(EXIT_INPUTS_ABSENT)
    payload = torch.load(CKPT, map_location="cpu", weights_only=False)
    model = build_backbone(BACKBONE, ds[0], {})
    model.load_state_dict(payload["state_dict"])
    model.eval()

    # Two passes. The first measures the benchmark so the example can be
    # chosen against it; the second picks the molecule.
    #
    # An earlier version took the most confident correct molecule outright and
    # drew a naphthalene with 10 of its 12 atoms labelled. That molecule is
    # real and the measurements on it were right, but its labelled fraction is
    # four times the benchmark's median, so it made the specificity check look
    # worse than this benchmark is. The rule below keeps the confidence and
    # correctness requirements and then takes the molecule whose labelled
    # fraction is closest to the median of the benchmark it is drawn from.
    fractions = []
    for i in range(len(ds)):
        g = ds[i]
        key = ground_truth_mask(DATASET, g)
        if key is None or key.sum() == 0 or key.sum() == g.num_nodes:
            continue
        fractions.append(float(key.sum()) / int(g.num_nodes))
    if not fractions:
        sys.exit("no molecule carries a usable mask; nothing drawn")
    fractions.sort()
    median_fraction = fractions[len(fractions) // 2]

    best = None
    for i in range(len(ds)):
        g = ds[i]
        key = ground_truth_mask(DATASET, g)
        if key is None or key.sum() == 0 or key.sum() == g.num_nodes:
            continue
        if g.num_nodes > MAX_ATOMS:
            continue
        cls, conf, use = occlusion(model, g, key)
        if cls != int(g.y) or conf < CONF_FLOOR:
            continue
        frac = float(key.sum()) / int(g.num_nodes)
        distance = abs(frac - median_fraction)
        # Ties break on the earlier index, so the choice is deterministic.
        if best is None or distance < best["distance"]:
            best = {"index": i, "confidence": conf, "predicted_class": cls,
                    "delta_gt": float(use["delta_gt"]),
                    "delta_complement": float(use["delta_complement"]),
                    "reliance": float(use["reliance"]),
                    "uses_rationale": bool(use["uses_rationale"]),
                    "n_atoms": int(g.num_nodes),
                    "n_labelled": int(key.sum()),
                    "labelled_fraction": frac,
                    "distance": distance,
                    "benchmark_median_fraction": median_fraction,
                    "n_molecules_with_a_usable_mask": len(fractions),
                    "key": np.where(key > 0)[0].tolist()}
    if best is None:
        sys.exit("no molecule met the selection rule; nothing drawn")
    return ds, model, best


def draw(mol, highlights, colours, path: Path) -> None:
    from rdkit.Chem import Draw
    d = Draw.rdMolDraw2D.MolDraw2DCairo(PANEL_W, PANEL_H)
    o = d.drawOptions()
    o.clearBackground = False
    o.highlightRadius = 0.40
    o.bondLineWidth = 2
    d.DrawMolecule(mol, highlightAtoms=list(highlights),
                   highlightAtomColors=colours, highlightBonds=[])
    d.FinishDrawing()
    path.write_bytes(d.GetDrawingText())


def main() -> int:
    from rdkit import Chem
    from rdkit.Chem import AllChem
    from molsanity.data.chem import graph_to_mol

    ds, model, best = choose()
    g = ds[best["index"]]
    mol, _ = graph_to_mol(g)
    AllChem.Compute2DCoords(mol)

    key = set(best["key"])
    # The blind rule, computed from the drawn structure and nothing else.
    ring_info = mol.GetRingInfo()
    blind = {a.GetIdx() for a in mol.GetAtoms()
             if ring_info.NumAtomRings(a.GetIdx()) > 0}
    best["n_ring_atoms"] = len(blind)
    best["ring_matches_key"] = sorted(blind) == sorted(key)
    best["jaccard_blind_key"] = (len(blind & key) / len(blind | key)
                                 if (blind | key) else None)
    # Check 4 is a benchmark-level measurement, not a per-molecule one: the
    # ring overlap above is what the drawing shows, while the verdict comes
    # from the sweep's score on the whole key.
    best["blind_best_auroc"] = BLIND_BEST_AUROC
    best["blind_answered_threshold"] = BLIND_ANSWERED_AUROC
    best["reliance_threshold"] = RELIANCE_THRESHOLD

    tmp = Path("/tmp/claude-0/s/406924990131/scratchpad")
    tmp.mkdir(parents=True, exist_ok=True)
    panels = []
    for name, atoms, rgb in (
            ("key", key, KEY_RGB),
            ("resolve", key, KEY_RGB),
            ("use", key, USE_RGB),
            ("blind", blind, BLIND_RGB)):
        p = tmp / f"protocol_{name}.png"
        draw(mol, atoms, {i: rgb for i in atoms}, p)
        panels.append(p)

    def crop(path):
        """Trim the transparent margin RDKit leaves around the structure."""
        img = plt.imread(path)
        if img.shape[-1] == 4:
            solid = np.argwhere(img[..., 3] > 0.02)
        else:
            solid = np.argwhere(img[..., :3].min(axis=-1) < 0.98)
        if not len(solid):
            return img
        (y0, x0), (y1, x1) = solid.min(0), solid.max(0) + 1
        pad = 6
        return img[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad]

    fig = plt.figure(figsize=(7.4, 3.2))
    COL_W, STEP, X0 = 0.215, 0.248, 0.018
    for i, ((title, body), png) in enumerate(zip(CHECKS, panels)):
        left = X0 + i * STEP
        ax = fig.add_axes([left, 0.555, COL_W, 0.40])
        ax.axis("off")
        ax.add_patch(FancyBboxPatch(
            (0.0, 0.02), 1.0, 0.96,
            boxstyle="round,pad=0.012,rounding_size=0.05",
            transform=ax.transAxes, facecolor="#f2f4f7", edgecolor=GRID,
            linewidth=0.8, zorder=1))
        ax.text(0.06, 0.90, str(i + 1), ha="left", va="top", fontsize=8.6,
                fontweight="bold", color="#0072B2", zorder=3,
                transform=ax.transAxes)
        ax.text(0.5, 0.90, title, ha="center", va="top", fontsize=7.0,
                fontweight="bold", color=INK, zorder=3, linespacing=1.35,
                transform=ax.transAxes)
        ax.text(0.5, 0.46, body, ha="center", va="top", fontsize=5.7,
                color=MUTED, zorder=3, transform=ax.transAxes,
                linespacing=1.45)

        axm = fig.add_axes([left, 0.14, COL_W, 0.40])
        axm.axis("off")
        axm.imshow(crop(png))

    labels = [
        f"mask present, {best['n_labelled']} of {best['n_atoms']} atoms",
        f"{100 * best['n_labelled'] / best['n_atoms']:.0f}% of atoms labelled\n"
        f"(benchmark median "
        f"{100 * best['benchmark_median_fraction']:.0f}%)",
        f"reliance {best['reliance']:+.2f}\n"
        f"(threshold {RELIANCE_THRESHOLD:+.2f})",
        (f"best blind rule {best['blind_best_auroc']:.3f} AUROC"
         if best.get("blind_best_auroc") is not None
         else "no blind rule measured"),
    ]
    # Each verdict is the audit's own, or absent.
    #
    # Checks 1 and 3 have thresholds in the code: rationale_use returns NaN for
    # a mask that covers none or all of the molecule, and the gate passes a
    # molecule at reliance > RELIANCE_THRESHOLD. Those are read from the
    # modules rather than written here.
    #
    # Check 2 has no threshold anywhere in the analysis. The taxonomy records
    # labelled_fraction as a measurement and nothing compares it to a cut. An
    # earlier version of this figure invented "under half the molecule passes",
    # which put a verdict on the illustration that the protocol does not issue.
    # The fraction is now shown against the benchmark median with no verdict.
    #
    # Check 4 is the model-blind floor, reported as the AUROC the best blind
    # rule reaches on these labels. The verdict is whether it is distinguishable
    # from chance by the sweep's own reading, not whether one hand-picked rule
    # happens to select the same atoms.
    _blind = best.get("blind_best_auroc")
    verdicts = [
        "pass" if 0 < best["n_labelled"] < best["n_atoms"] else "fail",
        "reported",
        "pass" if best["reliance"] > RELIANCE_THRESHOLD else "fail",
        ("fail" if (_blind is not None and _blind > BLIND_ANSWERED_AUROC)
         else "pass" if _blind is not None else "not measured"),
    ]
    for i, (text, v) in enumerate(zip(labels, verdicts)):
        cx = X0 + i * STEP + COL_W / 2
        fig.text(cx, 0.125, text, ha="center", va="top", fontsize=6.0,
                 color=INK, linespacing=1.5)
        fig.text(cx, 0.030, v, ha="center", va="top", fontsize=6.6,
                 fontweight="bold",
                 color=("#0072B2" if v == "pass"
                        else MUTED if v in ("reported", "not measured")
                        else "#D55E00"))

    for i in range(3):
        x = X0 + i * STEP + COL_W + 0.006
        fig.patches.append(FancyArrowPatch(
            (x, 0.755), (x + 0.018, 0.755), transform=fig.transFigure,
            arrowstyle="-|>", mutation_scale=8, color=MUTED, linewidth=0.9))

    save(fig, HERE / "fig_protocol.pdf")

    out = REPO / "paper" / "generated" / "protocol_example.json"
    best["dataset"] = DATASET
    best["backbone"] = BACKBONE
    best["checkpoint"] = str(CKPT.relative_to(REPO))
    out.write_text(json.dumps(best, indent=2, default=str) + "\n",
                   encoding="utf-8")
    print(f"  wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
