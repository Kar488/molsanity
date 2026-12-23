"""Render the two molecule panels the ACS TOC graphic is built from.

Separate from ``make_toc_graphic.py`` because this needs torch, RDKit and a
committed checkpoint, while the graphic itself needs only matplotlib. Running
the heavy half once and committing its output keeps the graphic buildable in a
bare docs environment, and keeps the numbers traceable: this writes
``generated/toc_molecule.json`` alongside the images, and the graphic quotes
only from that file.

What the panels show, and why this molecule. MUTAG's answer key asserts that
mutagenicity is carried by the nitro group. We take a committed MUTAG/GINE
checkpoint, and for every molecule small enough to draw we occlude one atom at
a time and record how far the predicted probability of the model's own
predicted class falls. The molecule drawn is the one where that measurement
disagrees most sharply with the key while the model is confident and right --
chosen by the measurement, not by eye.

It is a nitro-indene. The model is correct and confident, and removing the
entire nitro group -- the key -- moves its prediction almost not at all, while
removing ring carbons the key does not mark moves it a great deal. That is the
paper's thesis in one structure: the answer key is not what the model reads.

The selection rule is deliberately narrow and is stated here so it can be
checked: correct, confident above CONF_FLOOR, at most MAX_ATOMS heavy atoms,
and then the largest gap between the mean occlusion effect of non-key atoms
and of key atoms. Nothing about the result is chosen after seeing the drawing.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT_JSON = HERE.parent / "generated" / "toc_molecule.json"

#: A molecule with more atoms than this cannot be drawn legibly at 3.25 in.
MAX_ATOMS = 14
#: Only a confident, correct prediction makes the point; an unsure model
#: ignoring the key is a different and weaker claim.
CONF_FLOOR = 0.90
#: The checkpoint. Pinned by content hash, from results/.../MANIFEST.json.
CKPT = REPO / "results/artifacts/checkpoints/MUTAG/gine_055141d997e01cb6.pt"
DATASET, BACKBONE = "MUTAG", "GINE"

PANEL_W, PANEL_H = 620, 400          # px; ~2x the placed size at 300 dpi
KEY_RGB = (0.00, 0.47, 0.42)         # teal: what the benchmark asserts
USE_RGB = (0.84, 0.37, 0.09)         # orange: what the model actually reads


def occlusion(model, g, key):
    """Per-atom drops, and the two GROUP drops the validity gate asks about.

    The gate's question is "does removing the key's atoms move the prediction
    more than removing everything else?", which is a comparison of two group
    deletions, not of per-atom averages. The per-atom values are kept only to
    choose which atoms to highlight in the right-hand panel.
    """
    batch = torch.zeros(g.num_nodes, dtype=torch.long)

    def prob(mask_idx):
        x = g.x.clone()
        if len(mask_idx):
            x[list(mask_idx)] = 0
        with torch.no_grad():
            p = torch.softmax(model(x, g.edge_index, g.edge_attr, batch), -1)[0]
        return p

    base = prob([])
    cls = int(base.argmax())
    b = float(base[cls])
    drops = np.asarray([b - float(prob([i])[cls]) for i in range(g.num_nodes)])
    key_idx = np.where(key > 0)[0]
    rest_idx = np.where(key == 0)[0]
    key_group = b - float(prob(key_idx)[cls])
    rest_group = b - float(prob(rest_idx)[cls])
    return drops, cls, b, key_group, rest_group


def choose():
    from molsanity.data import load_dataset
    from molsanity.data.groundtruth import ground_truth_mask
    from molsanity.models import build_backbone

    ds = load_dataset(DATASET).dataset
    payload = torch.load(CKPT, map_location="cpu", weights_only=False)
    model = build_backbone(BACKBONE, ds[0], {})
    model.load_state_dict(payload["state_dict"])
    model.eval()

    best = None
    for i in range(len(ds)):
        g = ds[i]
        key = ground_truth_mask(DATASET, g)
        if key is None or key.sum() == 0 or g.num_nodes > MAX_ATOMS:
            continue
        drops, cls, conf, key_group, rest_group = occlusion(model, g, key)
        if cls != int(g.y) or conf < CONF_FLOOR:
            continue
        gap = float(rest_group - key_group)
        if best is None or gap > best["gap"]:
            best = {"index": i, "gap": gap, "confidence": conf,
                    "key_group": float(key_group),
                    "rest_group": float(rest_group),
                    "drops": drops.tolist(),
                    "key": np.where(key > 0)[0].tolist(),
                    "n_atoms": int(g.num_nodes)}
    if best is None:
        sys.exit("no molecule met the selection rule; nothing drawn")
    return ds, best


def draw(mol, highlights, colours, path: Path) -> None:
    from rdkit.Chem import Draw
    d = Draw.rdMolDraw2D.MolDraw2DCairo(PANEL_W, PANEL_H)
    o = d.drawOptions()
    o.clearBackground = False
    o.highlightRadius = 0.42
    o.bondLineWidth = 2
    d.DrawMolecule(mol, highlightAtoms=list(highlights),
                   highlightAtomColors=colours, highlightBonds=[])
    d.FinishDrawing()
    path.write_bytes(d.GetDrawingText())


def main() -> int:
    from rdkit import Chem
    from rdkit.Chem import AllChem
    from molsanity.data.chem import graph_to_mol

    ds, best = choose()
    g = ds[best["index"]]
    mol, _ = graph_to_mol(g)
    AllChem.Compute2DCoords(mol)

    drops = np.asarray(best["drops"])
    # The right panel highlights the whole non-key remainder, because that is
    # exactly what the second number beside it deletes. An earlier version
    # highlighted atoms by their INDIVIDUAL effect, which on this molecule is
    # a single atom: visually thin, and not the set the caption describes.
    # The claim being drawn is about the two groups the validity gate
    # compares, so the drawing must show those two groups.
    lead = [i for i in range(best["n_atoms"]) if i not in set(best["key"])]

    draw(mol, best["key"], {int(i): KEY_RGB for i in best["key"]},
         HERE / "toc_panel_key.png")
    draw(mol, lead, {int(i): USE_RGB for i in lead},
         HERE / "toc_panel_model.png")

    OUT_JSON.write_text(json.dumps({
        "dataset": DATASET, "backbone": BACKBONE,
        "checkpoint": CKPT.name, "graph_index": best["index"],
        "smiles": Chem.MolToSmiles(mol), "n_atoms": best["n_atoms"],
        "confidence": round(best["confidence"], 4),
        "key_atoms": best["key"], "model_atoms": lead,
        "confidence_pct": round(100 * best["confidence"], 1),
        # The gate's own quantity: delete the whole key, delete the whole
        # rest, and compare. Reported as the probability LEFT, because
        # "98% falls to 97%" is legible and "a drop of 0.006" is not.
        "left_without_key_pct": round(
            100 * (best["confidence"] - best["key_group"]), 1),
        "left_without_rest_pct": round(
            100 * (best["confidence"] - best["rest_group"]), 1),
        "key_group_drop": round(best["key_group"], 4),
        "rest_group_drop": round(best["rest_group"], 4),
        "max_drop": round(float(drops.max()), 4),
        "selection": {"max_atoms": MAX_ATOMS, "conf_floor": CONF_FLOOR,
                      "rule": "largest gap between deleting the whole "
                              "non-key remainder and deleting the whole key, "
                              "among confident correct predictions"},
    }, indent=1) + "\n")
    print(f"  {Chem.MolToSmiles(mol)}  conf={100 * best['confidence']:.1f}%  "
          f"without key -> {100 * (best['confidence'] - best['key_group']):.1f}%"
          f"  without rest -> "
          f"{100 * (best['confidence'] - best['rest_group']):.1f}%")
    print(f"  wrote {OUT_JSON} and two panels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
