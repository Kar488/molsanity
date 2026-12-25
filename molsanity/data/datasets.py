"""Dataset loaders with idempotent caching, checksum verification, provenance.

Each loader returns a :class:`LoadedDataset` bundling the PyG dataset object,
its :class:`DatasetSpec`, and a provenance record (source, licence, checksum,
per-graph count). Downloads are delegated to PyG's own cached downloaders; we
add a content checksum over the processed tensors and write a provenance JSON.
"""
from __future__ import annotations

import hashlib
import math
import random as _random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..utils import get_logger, write_json
from .manifest import BLOCKED, DatasetSpec, get_spec

log = get_logger()

DATA_ROOT = Path("data")


class DatasetBlocked(Exception):
    """Raised when a dataset is gated / unavailable. Callers skip + log."""


@dataclass
class LoadedDataset:
    spec: DatasetSpec
    dataset: Any  # a torch_geometric InMemoryDataset (list of Data)
    provenance: dict

    def __len__(self) -> int:
        return len(self.dataset)


# --------------------------------------------------------------------------- #
# Checksum over materialised graphs (order-independent per-graph, then combined)
# --------------------------------------------------------------------------- #
def dataset_checksum(dataset) -> str:
    """Deterministic content hash over a PyG dataset's tensors."""
    import numpy as np

    h = hashlib.sha256()
    for i in range(len(dataset)):
        g = dataset[i]
        for key in sorted(g.keys()):
            val = g[key]
            try:
                arr = np.ascontiguousarray(val.detach().cpu().numpy())
            except Exception:
                continue
            h.update(key.encode())
            h.update(arr.tobytes())
    return h.hexdigest()


def _write_provenance(spec: DatasetSpec, dataset, cache_dir: Path, checksum: str,
                      build_stats: dict | None = None) -> dict:
    prov = {
        "name": spec.name,
        "tier": spec.tier,
        "task": spec.task,
        "source": spec.source,
        "licence": spec.licence,
        "num_graphs": len(dataset),
        "cache_dir": str(cache_dir),
        "checksum_sha256": checksum,
        "notes": spec.notes,
    }
    # A loader that checks an invariant while building records the measured
    # value here, so the cached artifact carries its own evidence instead of
    # the claim resting on a log line from a run nobody kept.
    if build_stats:
        prov["build"] = build_stats
    write_json(cache_dir / "provenance.json", prov)
    return prov


def _verify_or_record_checksum(spec: DatasetSpec, dataset, cache_dir: Path) -> str:
    """Idempotent checksum: record on first load, verify on later loads."""
    checksum = dataset_checksum(dataset)
    stamp = cache_dir / "checksum.sha256"
    if stamp.exists():
        prev = stamp.read_text(encoding="utf-8").strip()
        if prev != checksum:
            log.warning(
                "%s checksum changed (%s -> %s); data cache may have been "
                "regenerated with different library versions.",
                spec.name, prev[:12], checksum[:12],
            )
    else:
        cache_dir.mkdir(parents=True, exist_ok=True)
        stamp.write_text(checksum, encoding="utf-8")
        log.info("%s checksum recorded: %s", spec.name, checksum[:12])
    return checksum


# --------------------------------------------------------------------------- #
# Individual loaders
# --------------------------------------------------------------------------- #
def _load_mutag(spec: DatasetSpec) -> LoadedDataset:
    from torch_geometric.datasets import TUDataset

    cache_dir = DATA_ROOT / spec.name
    ds = TUDataset(root=str(cache_dir / "TUDataset"), name="MUTAG")
    checksum = _verify_or_record_checksum(spec, ds, cache_dir)
    prov = _write_provenance(spec, ds, cache_dir, checksum)
    log.info("Loaded MUTAG: %d graphs, checksum %s", len(ds), checksum[:12])
    return LoadedDataset(spec, ds, prov)


def _load_ba2motifs(spec: DatasetSpec) -> LoadedDataset:
    from torch_geometric.datasets import BA2MotifDataset

    cache_dir = DATA_ROOT / spec.name
    ds = BA2MotifDataset(root=str(cache_dir / "BA2Motif"))
    checksum = _verify_or_record_checksum(spec, ds, cache_dir)
    prov = _write_provenance(spec, ds, cache_dir, checksum)
    log.info("Loaded BA-2Motifs: %d graphs, checksum %s", len(ds), checksum[:12])
    return LoadedDataset(spec, ds, prov)


def _single_task_view(ds, task_index: int):
    """Reduce a multi-task MoleculeNet dataset to one binary task: select the
    task column, drop molecules with a missing (NaN) label for it, and relabel
    each graph's y to that single task. Keeps x/edge/smiles intact."""
    import math

    import torch

    out = []
    for i in range(len(ds)):
        g = ds[i]
        val = float(g.y.view(-1)[task_index])
        if math.isnan(val):
            continue
        g = g.clone()
        g.y = torch.tensor([[int(val)]], dtype=torch.long)
        out.append(g)
    return out


def _load_moleculenet(spec: DatasetSpec) -> LoadedDataset:
    from torch_geometric.datasets import MoleculeNet

    molnet_name = spec.extras["molnet_name"]
    cache_dir = DATA_ROOT / spec.name
    ds = MoleculeNet(root=str(cache_dir / "MoleculeNet"), name=molnet_name)

    task_index = spec.extras.get("task_index")
    if task_index is not None:
        ds = _single_task_view(ds, task_index)
        log.info("%s: reduced to single task #%d (%s), %d labelled molecules",
                 spec.name, task_index, spec.extras.get("task_name", ""), len(ds))

    checksum = _verify_or_record_checksum(spec, ds, cache_dir)
    prov = _write_provenance(spec, ds, cache_dir, checksum)
    log.info("Loaded %s: %d graphs, checksum %s", spec.name, len(ds), checksum[:12])
    return LoadedDataset(spec, ds, prov)


def _load_synthmotifs(spec: DatasetSpec) -> LoadedDataset:
    from .synthetic import generate_synth_motifs

    cache_dir = DATA_ROOT / spec.name
    ds = generate_synth_motifs(
        num_graphs=spec.extras.get("num_graphs", 200),
        num_nodes=spec.extras.get("num_nodes", 25),
        seed=0,
    )
    checksum = _verify_or_record_checksum(spec, ds, cache_dir)
    prov = _write_provenance(spec, ds, cache_dir, checksum)
    log.info("Loaded SynthMotifs: %d graphs, checksum %s", len(ds), checksum[:12])
    return LoadedDataset(spec, ds, prov)


def _load_molmotif(spec: DatasetSpec) -> LoadedDataset:
    """Real molecules relabelled so the ground truth is exact by construction."""
    from .molmotif import generate_mol_motif

    extras = spec.extras or {}
    src = load_dataset(extras.get("source_dataset", "BBBP"))
    graphs = generate_mol_motif(
        src.dataset,
        motif=extras.get("motif", "halogen_aromatic"),
        max_graphs=int(extras.get("max_graphs", 1000)),
        seed=int(extras.get("seed", 0)),
        radius=int(extras.get("radius", 1)),
    )
    cache_dir = DATA_ROOT / spec.name
    checksum = _verify_or_record_checksum(spec, graphs, cache_dir)
    prov = _write_provenance(spec, graphs, cache_dir, checksum)
    log.info("Loaded MolMotif: %d molecules with exact node ground truth",
             len(graphs))
    return LoadedDataset(spec, graphs, prov)


def _load_crippen(spec: DatasetSpec) -> LoadedDataset:
    """Real molecules relabelled with Crippen logP and signed per-atom targets."""
    from .crippen_arm import build_crippen_arm

    extras = spec.extras or {}
    src = load_dataset(extras.get("source_dataset", "BBBP"))
    stats: dict = {}
    graphs = build_crippen_arm(
        src.dataset,
        max_graphs=int(extras.get("max_graphs", 600)),
        seed=int(extras.get("seed", 0)),
        require_mixed_signs=bool(extras.get("require_mixed_signs", True)),
        min_atoms=int(extras.get("min_atoms", 5)),
        stats=stats,
    )
    cache_dir = DATA_ROOT / spec.name
    checksum = _verify_or_record_checksum(spec, graphs, cache_dir)
    prov = _write_provenance(spec, graphs, cache_dir, checksum, build_stats=stats)
    log.info("Loaded CrippenLogP: %d molecules with signed node ground truth",
             len(graphs))
    return LoadedDataset(spec, graphs, prov)


def _load_shapeggen(spec: DatasetSpec) -> LoadedDataset:
    """ShapeGGen as a graph-classification task, via k-hop enclosing subgraphs.

    ShapeGGen is a *node* classification benchmark on one large graph, while
    every MolSanity axis is defined per instance at the graph level. The two are
    reconciled the way the node-explainability literature already does it: a
    node's explanation lives in its computation graph, i.e. its k-hop
    neighbourhood, where k is the number of message-passing layers. So each
    labelled node becomes one instance, its enclosing k-hop subgraph is the
    "molecule", its class is the graph label, and GraphXAI's per-node
    explanation restricted to that subgraph is the exact node ground truth.

    This adds no new attribution or evaluation logic; it is a data adapter, and
    the audit downstream is unchanged. GraphXAI's setup.py packages only the
    top-level module, so a wheel install is importable but unusable; install
    from a source checkout (and note it needs ``ipdb``).
    """
    import torch
    from torch_geometric.data import Data
    from torch_geometric.utils import k_hop_subgraph

    try:
        from graphxai.datasets import ShapeGGen
    except Exception as exc:  # blocked-tolerant
        raise DatasetBlocked(
            f"ShapeGGen requires GraphXAI, which is not importable ({exc}). "
            "Install it from a source checkout (its published wheel omits the "
            "subpackages). Skipping and logging per Hard Rule 4."
        ) from exc

    extras = spec.extras or {}
    hops = int(extras.get("hops", 2))
    seed = int(extras.get("seed", 0))
    max_graphs = int(extras.get("max_graphs", 400))

    from ..utils import set_global_seed

    set_global_seed(seed)
    src = ShapeGGen(
        model_layers=hops,
        num_subgraphs=int(extras.get("num_subgraphs", 100)),
        prob_connection=float(extras.get("prob_connection", 0.4)),
        subgraph_size=int(extras.get("subgraph_size", 8)),
        seed=seed,
        max_tries_verification=int(extras.get("max_tries_verification", 15)),
    )
    big = src.graph
    n_total = int(big.num_nodes)

    def _explained_nodes(expl) -> set[int]:
        """Node indices GraphXAI marks as the rationale for one node."""
        out: set[int] = set()
        for e in (expl if isinstance(expl, (list, tuple)) else [expl]):
            nm = getattr(e, "node_imp", None)
            idx = getattr(e, "node_reference", None)
            if nm is None:
                continue
            imp = nm.detach().cpu().numpy().reshape(-1)
            if idx is not None:                       # local -> global mapping
                keys = list(idx.keys()) if isinstance(idx, dict) else list(idx)
                for local, g in enumerate(keys):
                    if local < imp.shape[0] and imp[local] > 0:
                        out.add(int(g))
            elif imp.shape[0] == n_total:
                out.update(int(v) for v in imp.nonzero()[0])
        return out

    # --- motif-holdout bookkeeping (pre-registration 2) -------------------
    # A node's rationale is the motif(s) in its 1-hop neighbourhood, which is
    # how ShapeGGen itself defines the explanation (shape_graph.py:329). So the
    # motif is both the grouping variable and the ground truth, and holding
    # motifs out holds out the answer key itself.
    #
    # The boundary drop lives HERE rather than in the splitter because the
    # retained pool depends on the holdout, and the random control is required
    # to run over that same pool: comparing a motif split against a random
    # split over a larger instance set would confound the shift with the
    # discard. The splitter then only reads the side recorded on each graph.
    motif_holdout = bool(extras.get("motif_holdout", False))
    shape_attr = getattr(big, "shape", None)
    if motif_holdout and shape_attr is None:
        raise DatasetBlocked(
            "motif_holdout was requested but this ShapeGGen build exposes no "
            "per-node 'shape' attribute, so motifs cannot be identified.")
    sides: dict[int, int] = {}
    straddled = 0
    if motif_holdout:
        shape_vec = shape_attr.reshape(-1)
        nbr: dict[int, set[int]] = defaultdict(set)
        for a, b in zip(big.edge_index[0].tolist(), big.edge_index[1].tolist()):
            nbr[a].add(b)
            nbr[b].add(a)

        def _rationale_motifs(node: int) -> set[int]:
            return {int(shape_vec[m]) for m in (nbr[node] | {node})
                    if int(shape_vec[m]) != 0}

        motif_rationale = {n: _rationale_motifs(n)
                           for n in range(n_total)}
        motif_ids = sorted({m for r in motif_rationale.values()
                            for m in r})
        k = len(motif_ids)
        if k < 4:
            raise DatasetBlocked(
                f"motif_holdout needs at least 4 motifs to partition; this "
                f"parent graph has {k}.")
        n_test_m = max(1, round(float(extras.get("motif_test_frac", 0.35)) * k))
        n_val_m = max(1, round(float(extras.get("motif_val_frac", 0.10)) * k))
        test_m = set(motif_ids[-n_test_m:])
        val_m = set(motif_ids[-(n_test_m + n_val_m):-n_test_m])
        train_m = set(motif_ids) - test_m - val_m
        for node, rat in motif_rationale.items():
            if not rat:
                continue
            hit = [bool(rat & train_m), bool(rat & val_m), bool(rat & test_m)]
            if sum(hit) != 1:
                straddled += 1
                continue   # straddles the boundary: discarded from every fold
            sides[node] = 0 if hit[0] else (1 if hit[1] else 2)

    graphs, skipped = [], 0
    for node in range(n_total):
        if len(graphs) >= max_graphs:
            break
        if motif_holdout and node not in sides:
            # Either no motif in the rationale, or discarded at the boundary.
            skipped += 1
            continue
        subset, edge_index, mapping, _ = k_hop_subgraph(
            node, hops, big.edge_index, relabel_nodes=True, num_nodes=n_total)
        if int(subset.numel()) < 3 or int(edge_index.numel()) == 0:
            skipped += 1
            continue
        rationale = _explained_nodes(src.explanations[node])
        gt = torch.tensor([1.0 if int(g) in rationale else 0.0 for g in subset],
                          dtype=torch.float32)
        if gt.sum() == 0 or gt.sum() == gt.numel():
            # A degenerate mask cannot be scored; drop rather than score it.
            skipped += 1
            continue
        g = Data(
            x=big.x[subset].float(),
            edge_index=edge_index,
            edge_attr=torch.ones(edge_index.size(1), 1),
            y=torch.tensor([int(big.y[node])], dtype=torch.long),
            num_nodes=int(subset.numel()),
        )
        g.node_gt = gt
        g.seed_node = int(mapping[0])
        if motif_holdout:
            # The fold this instance belongs to under the pre-registered
            # motif holdout. Read by splits.motif_split; ignored otherwise.
            g.motif_side = int(sides[node])
            g.motif_ids = sorted(motif_rationale[node])
        graphs.append(g)

    if len(graphs) < 20:
        raise DatasetBlocked(
            f"ShapeGGen produced only {len(graphs)} scoreable subgraphs "
            f"({skipped} skipped as too small or degenerately masked); "
            "not enough to audit."
        )

    build_stats: dict[str, Any] = {}
    if motif_holdout:
        # Validity gate (results/PREREGISTRATION_synthetic_transfer.md).
        # Leakage is the number that decides whether this is a shift regime at
        # all, so it is recomputed from the emitted graphs rather than trusted
        # from the assignment above.
        tr = [g for g in graphs if g.motif_side == 0]
        te = [g for g in graphs if g.motif_side == 2]
        train_motifs = {m for g in tr for m in g.motif_ids}
        leaked = sum(1 for g in te if set(g.motif_ids) & train_motifs)
        n_cand = len(graphs) + straddled
        build_stats = {
            "motif_holdout": True,
            "n_train": len(tr), "n_val": sum(1 for g in graphs
                                             if g.motif_side == 1),
            "n_test": len(te),
            "n_straddled_dropped": straddled,
            "frac_straddled": straddled / max(1, n_cand),
            "n_motifs": len(motif_ids),
            "leaked_test_instances": leaked,
            "frac_leaked": leaked / max(1, len(te)),
        }
        log.info("ShapeGGen motif holdout: %d motifs, train %d / val %d / "
                 "test %d, %d straddling instances dropped (%.1f%%), "
                 "leakage %d/%d (%.1f%%)",
                 len(motif_ids), build_stats["n_train"], build_stats["n_val"],
                 len(te), straddled, 100 * build_stats["frac_straddled"],
                 leaked, len(te), 100 * build_stats["frac_leaked"])
        if leaked:
            log.warning(
                "ShapeGGen motif holdout LEAKS: %d of %d test instances have a "
                "rationale motif that is also a training rationale. The "
                "pre-registered validity gate requires exactly 0; this run is "
                "void as a shift regime and must not be reported as a null.",
                leaked, len(te))
        if build_stats["frac_straddled"] >= 0.35:
            log.warning(
                "ShapeGGen motif holdout dropped %.1f%% of instances at the "
                "boundary, at or above the pre-registered 35%% ceiling; the "
                "retained pool is a different population, not a partition.",
                100 * build_stats["frac_straddled"])

    cache_dir = DATA_ROOT / spec.name
    checksum = _verify_or_record_checksum(spec, graphs, cache_dir)
    prov = _write_provenance(spec, graphs, cache_dir, checksum,
                             build_stats=build_stats or None)
    log.info("Loaded ShapeGGen: %d %d-hop subgraphs from %d nodes (%d skipped)",
             len(graphs), hops, n_total, skipped)
    return LoadedDataset(spec, graphs, prov)


# Where each GraphXAI real-world dataset lives. Its ``.npz`` sits beside the
# module, so the module file locates the data without hard-coding a path.
_GRAPHXAI_MODULES = {
    "Benzene": "graphxai.datasets.real_world.benzene.benzene",
    "FluorideCarbonyl":
        "graphxai.datasets.real_world.fluoride_carbonyl.fluoride_carbonyl",
    "AlkaneCarbonyl":
        "graphxai.datasets.real_world.alkane_carbonyl.alkane_carbonyl",
}


def _graphxai_load_graphs(name: str, class_name: str):
    """Graphs and explanations from a GraphXAI real-world dataset.

    Deliberately bypasses the dataset *class* and calls ``load_graphs`` on the
    packaged ``.npz`` directly. ``Benzene.__init__`` reads the file and then
    calls ``GraphDataset.__init__``, which builds train/val/test indices with
    sklearn; on numpy 2 that raises

        'numpy.float32' object cannot be interpreted as an integer

    and takes the whole dataset down with it. The first sweep to schedule these
    arms lost all 84 cell-runs to it. We never use GraphXAI's splits --
    MolSanity does its own Bemis-Murcko and random splitting -- so the split
    code is pure liability here, and skipping it is a fix rather than a
    workaround.

    The class is still tried as a fallback, in case a future version moves the
    loading out of ``load_graphs``.
    """
    import importlib
    import os

    mod_path = _GRAPHXAI_MODULES.get(class_name)
    if mod_path is None:
        raise DatasetBlocked(
            f"{name}: no GraphXAI module registered for '{class_name}'.")
    try:
        from graphxai.datasets.real_world.extract_google_datasets import (
            load_graphs)
        mod = importlib.import_module(mod_path)
    except Exception as exc:  # blocked-tolerant, Hard Rule 4
        raise DatasetBlocked(
            f"{name} requires GraphXAI's {class_name}, which is not importable "
            f"({exc}). GraphXAI's published wheel omits its subpackages; "
            "install from a source checkout. Skipping and logging."
        ) from exc

    # The module names its data file in a *_datapath constant; fall back to the
    # only .npz sitting next to it rather than hard-coding either.
    datapath = next((v for k, v in vars(mod).items()
                     if k.endswith("datapath") and isinstance(v, str)), None)
    if datapath is None or not os.path.exists(datapath):
        here = os.path.dirname(getattr(mod, "__file__", "") or "")
        cands = sorted(f for f in os.listdir(here or ".") if f.endswith(".npz")) \
            if here else []
        if not cands:
            raise DatasetBlocked(
                f"{name}: no .npz data file beside {mod_path}. GraphXAI ships "
                "it in the source checkout; a wheel install has the class but "
                "not the data.")
        datapath = os.path.join(here, cands[0])

    # Read the .npz ourselves first. GraphXAI's own load_graphs reads the same
    # file correctly and then builds Explanation objects on top of it --
    # edge_mask_from_node_mask, set_whole_graph -- and that machinery raises
    # "'numpy.float32' object cannot be interpreted as an integer" on numpy 2.
    # Two sweeps lost all 84 cell-runs to it. None of those objects are used
    # here: the audit needs node importances, and the file already holds them.
    try:
        return _graphs_from_npz(datapath)
    except Exception as exc:
        log.warning("%s: reading %s directly failed (%s); trying GraphXAI's "
                    "own loader", name, os.path.basename(datapath), exc)
    try:
        out = load_graphs(datapath)
        return out[0], out[1]
    except Exception as exc:
        log.warning("%s: load_graphs failed (%s); trying the dataset class",
                    name, exc)
    try:
        import graphxai.datasets as gxd
        src = getattr(gxd, class_name)()
        return getattr(src, "graphs", None), getattr(src, "explanations", None)
    except Exception as exc:
        raise DatasetBlocked(
            f"{name}: {class_name} could not be read directly, via load_graphs, "
            f"or via its class ({exc}). Skipping per Hard Rule 4.") from exc


class _NodeImportance:
    """One published rationale: a per-node importance vector."""

    __slots__ = ("node_imp",)

    def __init__(self, v):
        self.node_imp = v


def _npz_smiles(raw, n_graphs: int):
    """The SMILES column of the archive's ``smiles`` table, or None.

    GraphXAI reads ``data['smiles'][:, 1]`` for ZINC ids, so the table has at
    least two columns and the layout is not documented beyond that. Rather than
    assume an index, find the column RDKit can actually parse: a scaffold split
    that silently degenerates is far more expensive than a failed import, and
    this project has now paid for that lesson twice.
    """
    import numpy as np

    tbl = raw.get("smiles") if hasattr(raw, "get") else None
    if tbl is None or getattr(tbl, "ndim", 0) != 2 or tbl.shape[0] < n_graphs:
        return None
    try:
        from rdkit import Chem
        from rdkit import RDLogger
        RDLogger.DisableLog("rdApp.*")
    except Exception:
        return None

    probe = min(20, n_graphs)
    for col in range(tbl.shape[1]):
        vals = [str(v) for v in np.asarray(tbl[:probe, col]).reshape(-1)]
        ok = sum(1 for s in vals if s and Chem.MolFromSmiles(s) is not None)
        if ok >= max(1, int(0.8 * probe)):
            log.info("npz smiles: column %d parses for %d/%d probed molecules",
                     col, ok, probe)
            return [str(v) for v in np.asarray(tbl[:, col]).reshape(-1)]
    log.warning("npz smiles: no column parsed as SMILES; the scaffold split "
                "for this dataset will be degenerate.")
    return None


def _graphs_from_npz(datapath: str):
    """Build graphs and rationales straight out of a Sanchez-Lengeling .npz.

    The archive holds ``attr``, ``X``, ``y`` and ``smiles``. ``X[0]`` is the
    list of graphs, each a dict of ``nodes``/``edges``/``receivers``/
    ``senders``; ``attr[i][0]['nodes']`` is a (num_nodes, num_rationales)
    importance matrix, one column per published pathway, because a molecule can
    contain the rationale substructure more than once.

    This mirrors GraphXAI's load_graphs for the parts we use and stops there.
    """
    import numpy as np
    import torch
    from torch_geometric.data import Data

    raw = np.load(datapath, allow_pickle=True)
    att, X, y = raw["attr"], raw["X"], raw["y"]
    X = X[0]
    labels = [y[i][0] for i in range(y.shape[0])]
    smiles = _npz_smiles(raw, len(X))

    graphs, expls = [], []
    for i in range(len(X)):
        xi = X[i]
        e1 = torch.from_numpy(np.asarray(xi["receivers"])).long().reshape(-1)
        e2 = torch.from_numpy(np.asarray(xi["senders"])).long().reshape(-1)
        g = Data(
            x=torch.from_numpy(np.asarray(xi["nodes"])).float(),
            edge_index=torch.stack([e1, e2]),
            edge_attr=torch.from_numpy(np.asarray(xi["edges"])).float(),
            y=torch.tensor([int(labels[i])], dtype=torch.long),
        )
        if smiles is not None:
            # Without this the graph has no molecule to reconstruct, every
            # molecule lands in its own Bemis-Murcko bucket, and the "scaffold"
            # split is an arbitrary deterministic partition. The first run of
            # these arms did exactly that: 0.0% of molecules shared a scaffold
            # and scaffold_split logged DEGENERATE for all six splits.
            g.smiles = smiles[i]
        imp = np.asarray(att[i][0]["nodes"], dtype=np.float64)
        if imp.ndim == 1:
            imp = imp[:, None]
        graphs.append(g)
        expls.append([
            _NodeImportance(torch.from_numpy((imp[:, j] > 0).astype("float32")))
            for j in range(imp.shape[1])])
    if not graphs:
        raise ValueError(f"{datapath}: no graphs in the archive")
    return graphs, expls


def _load_graphxai_mol(spec: DatasetSpec) -> LoadedDataset:
    """A real-molecule attribution benchmark from GraphXAI's ``real_world`` set.

    These are the Sanchez-Lengeling et al. (NeurIPS 2020) tasks as repackaged
    by GraphXAI: real molecules (ZINC-derived) with per-atom ground-truth
    rationales, published by a third party. That last property is the point.
    Every other exactly-labelled molecular arm in this study is one we built
    (MolMotif, MolMotifHard), and a benchmark constructed by the authors of the
    audit is worth less as corroboration than one that already existed.

    A graph may carry *several* explanations, because a molecule can contain
    several instances of the rationale substructure (two benzene rings, say).
    Any of them is a valid rationale, so the mask is their union: an atom
    belonging to any published pathway counts as ground truth. Taking only the
    first would mark real rationale atoms as negatives and score a correct
    attribution as wrong.

    Negatives keep an all-zero mask, as in MolMotif: they are needed to train
    the classifier, and ``attribution_gt_scores`` already returns NaN where a
    mask has one class, so they contribute to accuracy and not to GT AUROC.
    """
    import torch

    class_name = spec.extras.get("graphxai_class")
    seed = int(spec.extras.get("seed", 0))
    max_graphs = int(spec.extras.get("max_graphs", 1000))
    balance = bool(spec.extras.get("balance", True))

    graphs_in, expl_in = _graphxai_load_graphs(spec.name, class_name)
    if not graphs_in or expl_in is None or len(expl_in) != len(graphs_in):
        raise DatasetBlocked(
            f"{spec.name}: {class_name} exposed {len(graphs_in or [])} graphs "
            f"and {len(expl_in or [])} explanation sets; cannot align them.")

    def _union_mask(expls, n_nodes: int) -> "torch.Tensor":
        mask = torch.zeros(n_nodes, dtype=torch.float32)
        for e in (expls if isinstance(expls, (list, tuple)) else [expls]):
            imp = getattr(e, "node_imp", None)
            if imp is None:
                continue
            v = imp.detach().cpu().reshape(-1).float()
            if v.numel() != n_nodes:
                continue          # shape mismatch: skip rather than pad
            mask = torch.maximum(mask, (v > 0).float())
        return mask

    pos, neg, dropped = [], [], 0
    for g, expls in zip(graphs_in, expl_in):
        n = int(g.num_nodes)
        mask = _union_mask(expls, n)
        label = int(g.y.reshape(-1)[0])
        if label == 1:
            if mask.sum() == 0 or mask.sum() == n:
                dropped += 1     # a mask covering none or all cannot be scored
                continue
        else:
            mask = torch.zeros(n, dtype=torch.float32)
        (pos if label == 1 else neg).append((g, mask, label))

    rng = _random.Random(seed)
    if balance:
        k = min(len(pos), len(neg), max(max_graphs // 2, 1))
        if k == 0:
            raise DatasetBlocked(
                f"{spec.name}: {len(pos)} positive and {len(neg)} negative "
                "molecules with a scoreable mask; cannot build a balanced task.")
        pos, neg = rng.sample(pos, k), rng.sample(neg, k)
    picked = pos + neg
    rng.shuffle(picked)
    picked = picked[:max_graphs]

    graphs = []
    for g, mask, label in picked:
        d = g.clone() if hasattr(g, "clone") else g
        d.x = d.x.float()
        if d.edge_attr is not None:
            d.edge_attr = d.edge_attr.float()
        d.y = torch.tensor([label], dtype=torch.long)
        d.node_gt = mask
        graphs.append(d)

    n_pos = sum(1 for _, _, y in picked if y == 1)
    cache_dir = DATA_ROOT / spec.name
    checksum = _verify_or_record_checksum(spec, graphs, cache_dir)
    prov = _write_provenance(spec, graphs, cache_dir, checksum)
    log.info("Loaded %s (GraphXAI %s): %d molecules (%d positive), %d dropped "
             "for an unscoreable mask, checksum %s",
             spec.name, class_name, len(graphs), n_pos, dropped, checksum[:12])
    return LoadedDataset(spec, graphs, prov)


_TDC_GROUPS = {
    "Tox": "single_pred.Tox",
    "ADME": "single_pred.ADME",
    "HTS": "single_pred.HTS",
}


def _load_tdc(spec: DatasetSpec) -> LoadedDataset:
    """Load a Therapeutics Data Commons single-prediction task.

    TDC serves SMILES + a binary label; we featurise with the *same* PyG
    ``from_smiles`` encoding MoleculeNet uses (x: 9-dim, edge_attr: 3-dim), so
    the backbones are drop-in compatible. Molecules RDKit cannot parse are
    skipped and counted. Blocked-tolerant: a missing PyTDC or an unreachable
    download raises :class:`DatasetBlocked` so the run logs it and continues.
    """
    try:
        from tdc import single_pred  # noqa: F401
        from torch_geometric.utils import from_smiles
    except Exception as exc:  # blocked-tolerant
        raise DatasetBlocked(
            f"{spec.name} requires PyTDC which is not installed ({exc}). "
            "Skipping and logging per Hard Rule 4."
        ) from exc

    import torch

    group = spec.extras["tdc_group"]
    tdc_name = spec.extras["tdc_name"]
    if group not in _TDC_GROUPS:
        raise DatasetBlocked(f"Unsupported TDC group '{group}' for {spec.name}.")

    cache_dir = DATA_ROOT / spec.name
    cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        loader_cls = getattr(single_pred, group)
        df = loader_cls(name=tdc_name, path=str(cache_dir / "tdc")).get_data()
    except Exception as exc:  # network / server / gating — stay blocked-tolerant
        raise DatasetBlocked(
            f"{spec.name}: TDC fetch failed ({exc}). Skipping per Hard Rule 4."
        ) from exc

    graphs = []
    n_skipped = 0
    for idx, row in enumerate(df.itertuples(index=False)):
        smiles = getattr(row, "Drug")
        label = int(getattr(row, "Y"))
        try:
            g = from_smiles(smiles)
        except Exception:
            n_skipped += 1
            continue
        if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
            n_skipped += 1
            continue
        g.y = torch.tensor([[label]], dtype=torch.long)
        g.smiles = smiles
        graphs.append(g)
    if not graphs:
        raise DatasetBlocked(f"{spec.name}: no parseable molecules from TDC.")
    if n_skipped:
        log.info("%s: skipped %d unparseable molecules", spec.name, n_skipped)

    checksum = _verify_or_record_checksum(spec, graphs, cache_dir)
    prov = _write_provenance(spec, graphs, cache_dir, checksum)
    log.info("Loaded %s (TDC %s/%s): %d graphs, checksum %s",
             spec.name, group, tdc_name, len(graphs), checksum[:12])
    return LoadedDataset(spec, graphs, prov)


def _load_openadmet(spec: DatasetSpec) -> LoadedDataset:
    """One endpoint of the OpenADMET--ExpansionRx release, as a regression arm.

    Why this is here. Peer review objected that every ground-truth arm in this
    work labels a *single* substructure, so the audit is demonstrated on toy
    keys. These are real measured ADMET endpoints on real medicinal-chemistry
    compounds, and they carry **no per-atom rationale at all** -- OpenADMET
    publishes molecule-level measurements and nothing finer (checked against
    openadmet.org/datasetsmodels on 2026-12-20). So this arm cannot be graded
    against an answer key, and ``has_ground_truth`` is False by fact rather
    than by choice. What it *can* carry is every axis of the audit that needs
    no key: the coherence battery, cross-checkpoint stability, calibration
    linkage, regime stratification and the abstention analysis.

    The CSV is one row per molecule with nine endpoint columns, sparsely
    populated, which is what real assay panels look like. One MolSanity
    dataset is one endpoint; rows with no value for that endpoint are dropped
    and counted rather than imputed.

    Featurised with the same PyG ``from_smiles`` encoding (x: 9-dim,
    edge_attr: 3-dim) as MoleculeNet and TDC, so the backbones are drop-in.
    Blocked-tolerant per Hard Rule 4: a missing local copy raises
    :class:`DatasetBlocked` with the command that fetches it, so a run logs it
    and continues rather than aborting the matrix.
    """
    import csv

    import torch

    from torch_geometric.utils import from_smiles

    extras = spec.extras or {}
    endpoint = extras["endpoint"]
    cache_dir = DATA_ROOT / "OpenADMET"
    csv_path = cache_dir / extras.get("csv", "expansion_data_train.csv")
    if not csv_path.exists():
        raise DatasetBlocked(
            f"{spec.name}: {csv_path} is not present. It is a public, "
            "ungated CC-BY-4.0 file; fetch it with\n"
            "  curl -L -o " + str(csv_path) + " \\\n"
            "    https://huggingface.co/datasets/openadmet/"
            "openadmet-expansionrx-challenge-data/resolve/main/"
            + csv_path.name + "\n"
            "Skipping and logging per Hard Rule 4."
        )

    with csv_path.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    if rows and endpoint not in rows[0]:
        raise DatasetBlocked(
            f"{spec.name}: endpoint {endpoint!r} is not a column of "
            f"{csv_path.name}. Columns: {sorted(rows[0])}")

    # Several endpoints are intrinsic clearances and solubilities spanning
    # orders of magnitude. Modelling those on a linear scale makes the loss a
    # function of the largest few molecules, so the log-scaled ones say so in
    # the manifest rather than being transformed silently here.
    log10 = bool(extras.get("log10", False))

    graphs = []
    n_missing = n_unparseable = n_nonpositive = 0
    for row in rows:
        raw = (row.get(endpoint) or "").strip()
        if not raw:
            n_missing += 1
            continue
        try:
            value = float(raw)
        except ValueError:
            n_missing += 1
            continue
        if log10:
            if value <= 0:
                # A non-positive assay readout has no logarithm. Dropped and
                # counted, never clipped to a floor -- a floor would invent a
                # measurement and put it in the training target.
                n_nonpositive += 1
                continue
            value = math.log10(value)
        smiles = (row.get("SMILES") or "").strip()
        if not smiles:
            n_unparseable += 1
            continue
        try:
            g = from_smiles(smiles)
        except Exception:  # noqa: BLE001
            n_unparseable += 1
            continue
        if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
            n_unparseable += 1
            continue
        g.y = torch.tensor([[value]], dtype=torch.float)
        g.smiles = smiles
        graphs.append(g)

    if not graphs:
        raise DatasetBlocked(
            f"{spec.name}: no usable molecules for endpoint {endpoint!r}.")

    stats = {"n_rows": len(rows), "n_kept": len(graphs),
             "n_missing_endpoint": n_missing, "n_unparseable": n_unparseable,
             "n_nonpositive_dropped": n_nonpositive, "endpoint": endpoint,
             "log10": log10, "csv": csv_path.name}
    checksum = _verify_or_record_checksum(spec, graphs, cache_dir / spec.name)
    prov = _write_provenance(spec, graphs, cache_dir / spec.name, checksum,
                             build_stats=stats)
    log.info("Loaded %s (OpenADMET %s%s): %d of %d molecules, "
             "%d missing endpoint, %d unparseable, checksum %s",
             spec.name, endpoint, " log10" if log10 else "", len(graphs),
             len(rows), n_missing, n_unparseable, checksum[:12])
    return LoadedDataset(spec, graphs, prov)


_LOADERS = {
    "openadmet": _load_openadmet,
    "mutag": _load_mutag,
    "ba2motifs": _load_ba2motifs,
    "synthmotifs": _load_synthmotifs,
    "moleculenet": _load_moleculenet,
    "shapeggen": _load_shapeggen,
    "molmotif": _load_molmotif,
    "crippen": _load_crippen,
    "tdc": _load_tdc,
    "graphxai_mol": _load_graphxai_mol,
}


def load_dataset(name: str) -> LoadedDataset:
    """Load a dataset by manifest name. Raises DatasetBlocked for gated data."""
    if name in BLOCKED:
        raise DatasetBlocked(
            f"{name} is a credential-gated modality out of scope for MolSanity "
            "(Hard Rule 4). Skipping."
        )
    spec = get_spec(name)
    loader = _LOADERS.get(spec.loader)
    if loader is None:
        raise DatasetBlocked(f"No loader registered for '{spec.loader}'.")
    return loader(spec)
