"""Attribute molecules in parallel, without changing a single number.

SubgraphX runs a Monte-Carlo tree search per molecule and is three orders of
magnitude slower than the gradient family. Profiling one molecule shows why, and
rules out the obvious fixes: 16.9 million Python calls, 9.7 s across 845 model
forwards at 11 ms each on a 30-node graph, and 6.3 s of pure DataLoader
collation. It is framework-overhead bound, not compute bound, so a GPU buys
almost nothing (the arithmetic is already trivial), and a cluster framework buys
less than nothing (it adds serialisation to a problem that is already
serialisation).

Threads do not help much either, for the same reason: 51.6 s per molecule on one
thread against 33 s on four, a 1.55x return on 4x the cores. The Python
interpreter is the bottleneck and a single process cannot escape it.

Separate processes can. Each molecule's attribution is completely independent --
no shared state, no ordering -- so this is embarrassingly parallel, and four
single-threaded workers beat one four-threaded process by about 2.6x.

**Reproducibility is the whole constraint here.** A parallel path that produced
different numbers would be worthless whatever its speed. Two properties make
this safe, and both are tested rather than assumed:

* Every attributor seeds per molecule (``seed + graph_id``), not per call, so a
  molecule's result does not depend on how many molecules preceded it or on
  which worker took it.
* Results are reassembled in the caller's index order, so the record list is
  identical to the serial one even though workers finish out of order.

``fork`` is used deliberately: the model and the attributor are inherited
copy-on-write rather than pickled, which matters because DIG's explainer object
does not pickle. CUDA and ``fork`` are incompatible, so the caller must hand
over a CPU model -- no loss, since the GPU was not helping.
"""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import asdict
from pathlib import Path

from ..utils import get_logger

log = get_logger()

# Set in the parent before the pool is created; inherited by fork.
_CTX: dict = {}


def _init_worker() -> None:
    """One thread per worker.

    With N workers each spawning N torch threads the machine thrashes and the
    parallel version can be slower than the serial one. Single-threaded workers
    cost 51.6 s per molecule against 33 s multi-threaded, but N of them run at
    once, which is the trade that pays.
    """
    import torch

    torch.set_num_threads(1)

    # Hide the accelerator from this child entirely.
    #
    # Moving every module to CPU is necessary but not sufficient. A forked child
    # inherits the parent's initialised CUDA context, which is unusable, and
    # any CUDA call in it raises "initialization error" -- including a mere
    # query. torch.optim.Optimizer._accelerator_graph_capture_health_check runs
    # on every step() and calls torch.accelerator.current_accelerator(), so
    # GNNExplainer, which fits a mask with Adam per molecule, failed on its
    # first optimiser step even with every tensor on the CPU.
    #
    # Nothing in a worker legitimately needs the GPU: the whole point of the
    # pool is that this work is Python-bound. So the child is told there is no
    # accelerator, and the CUDA paths are never entered. Patched in the child
    # only; the parent keeps its GPU.
    torch.accelerator.current_accelerator = lambda *a, **k: None
    torch.accelerator.is_available = lambda *a, **k: False
    torch.cuda.is_available = lambda: False


def to_cpu_for_fork(*objects) -> None:
    """Move every torch module reachable from ``objects`` onto the CPU.

    This must happen in the *parent*, before the pool is created, and moving the
    backbone alone is not enough. An attributor owns modules the backbone does
    not: PGExplainer keeps a mask MLP on ``explainer.algorithm``, and its
    ``attribute`` re-syncs that module to the model's device on every call.

    Inside a forked child, ``tensor.to('cpu')`` on a CUDA tensor still has to
    initialise CUDA to read the source, so a module left on the GPU raises
    ``CUDA error: initialization error`` on the first molecule -- and takes the
    whole cell with it. Every module has to be off the accelerator before the
    fork, not after.
    """
    import torch

    seen = set()

    def walk(obj, depth=0):
        if obj is None or depth > 3 or id(obj) in seen:
            return
        seen.add(id(obj))
        if isinstance(obj, torch.nn.Module):
            obj.to("cpu")
            return
        for name in vars(obj) if hasattr(obj, "__dict__") else ():
            if name.startswith("__"):
                continue
            walk(getattr(obj, name, None), depth + 1)

    for obj in objects:
        walk(obj)


def _attribute_one(index: int):
    """Attribute one molecule inside a worker. Returns (index, Attribution)."""
    attributor = _CTX["attributor"]
    dataset = _CTX["dataset"]
    graph = dataset[index]
    graph.graph_id = index
    return index, attributor.attribute(graph)


def resolve_workers(requested, n_items: int) -> int:
    """How many workers to actually use.

    Never more than there is work for, never more than the machine has, and
    never so few that the pool costs more than it saves.
    """
    if not requested:
        return 1
    if requested in ("auto", -1):
        requested = os.cpu_count() or 1
    workers = max(1, min(int(requested), n_items, os.cpu_count() or 1))
    return workers if workers > 1 and n_items > 1 else 1


def parallel_attributions(attributor, dataset, indices, workers: int):
    """Attributions for ``indices``, in ``indices`` order, computed in parallel.

    Falls back to the serial path for a single worker, so the caller has one
    code path and the serial behaviour is untouched when parallelism is off.
    """
    indices = list(indices)
    workers = resolve_workers(workers, len(indices))

    if workers == 1:
        out = []
        for i in indices:
            graph = dataset[i]
            graph.graph_id = i
            out.append(attributor.attribute(graph))
        return out

    import multiprocessing as mp

    _CTX.clear()
    _CTX.update({"attributor": attributor, "dataset": dataset})
    try:
        ctx = mp.get_context("fork")
        with ctx.Pool(workers, initializer=_init_worker) as pool:
            done = {}
            for index, attribution in pool.imap_unordered(
                    _attribute_one, indices, chunksize=1):
                done[index] = attribution
    finally:
        _CTX.clear()

    missing = [i for i in indices if i not in done]
    if missing:
        raise RuntimeError(
            f"{len(missing)} molecule(s) returned nothing from the worker pool "
            f"(first: {missing[0]}). Refusing to report a cell with holes in it.")
    # Reassembled in the caller's order: workers finish out of order, the
    # record list must not.
    return [done[i] for i in indices]


def _audit_one(index: int):
    """Attribute *and* audit one molecule inside a worker.

    Parallelising attribution alone was optimising the wrong half. Measured on
    the live run, an Integrated Gradients cell spends 0.6-0.7 s per molecule of
    which attribution is milliseconds: the cost is the audit around it --
    occlusion faithfulness runs a forward pass per motif, and cross-checkpoint
    stability attributes the molecule a second time against the early
    checkpoint. Both are per-molecule and independent, so both belong here.
    """
    from ..audit import audit_molecule, cross_checkpoint_stability
    from ..audit.motifs import decompose

    ctx = _CTX
    graph = ctx["dataset"][index]
    graph.graph_id = index
    attribution = ctx["attributor"].attribute(graph)

    # The decomposition depends only on the molecule, so it is computed once
    # and shared between the coherence/occlusion audit and the stability check.
    decomp = decompose(graph)
    record = audit_molecule(ctx["model"], graph, attribution, ctx["dataset_name"],
                            temperature=ctx["temperature"], decomp=decomp,
                            task=ctx["task"], occ_baseline=ctx["occ_baseline"],
                            occ_deleting=ctx.get("occ_deleting", False))
    early = ctx.get("early_attr")
    if early is not None:
        try:
            record.stability = cross_checkpoint_stability(
                early, graph, decomp, attribution.node_attr)
        except Exception:  # noqa: BLE001 - one molecule must not fail a cell
            pass
    return index, record, attribution


def _cache_dir_is_for(cache_dir: Path, cache_key: dict) -> bool:
    """Whether ``cache_dir`` holds records for exactly this cell and model.

    A per-molecule record is a function of the molecule *and* the checkpoint
    that explained it, so reusing one computed against a different checkpoint
    would silently mix two models' records into one cell. The key names both
    checkpoints and the attributor; anything else is treated as a foreign
    cache and removed rather than read.
    """
    try:
        return json.loads((cache_dir / "key.json").read_text(encoding="utf-8")) == cache_key
    except Exception:  # noqa: BLE001 - absent or unreadable is "not ours"
        return False


def _cache_read(cache_dir: Path | None, cache_key: dict, indices, skip) -> dict:
    """Records a previous, interrupted run of this exact cell already computed.

    ``skip`` is never read from the cache: the caller needs that molecule's
    *attribution* object for its case-study figure, and only a live run
    produces one. Recomputing a single molecule is cheap next to losing the
    figure.
    """
    if cache_dir is None:
        return {}
    if not cache_dir.is_dir():
        return {}
    if not _cache_dir_is_for(cache_dir, cache_key):
        shutil.rmtree(cache_dir, ignore_errors=True)
        return {}
    from .run import MoleculeAuditRecord

    out: dict = {}
    for i in indices:
        if i == skip:
            continue
        try:
            payload = json.loads((cache_dir / f"{i}.json").read_text(encoding="utf-8"))
            out[i] = MoleculeAuditRecord(**payload)
        except Exception:  # noqa: BLE001 - a torn or absent entry is recomputed
            continue
    return out


def _cache_write(cache_dir: Path | None, index: int, record) -> None:
    """Persist one finished molecule, atomically.

    Written to a temporary name and renamed, so a process killed mid-write
    leaves either the old entry or the new one and never a half-parsed record
    that would be read back as a real result.
    """
    if cache_dir is None:
        return
    tmp = cache_dir / f".{index}.json.tmp"
    try:
        tmp.write_text(json.dumps(asdict(record), default=str), encoding="utf-8")
        tmp.replace(cache_dir / f"{index}.json")
    except Exception:  # noqa: BLE001 - the cache is an optimisation only
        log.debug("could not cache molecule %s", index, exc_info=True)


def parallel_audit(*, attributor, dataset, indices, workers: int, model,
                   dataset_name: str, temperature, task: str, occ_baseline,
                   early_attr=None, cache_dir=None, cache_key=None,
                   occ_deleting: bool = False):
    """Per-molecule records for ``indices``, in ``indices`` order.

    Returns ``(records, first_attribution)`` so the caller can still draw its
    case-study figure from the first molecule's attribution.

    ``cache_dir`` makes a cell resumable at the molecule. Each finished
    molecule is written out as it arrives, and a later call over the same
    ``cache_key`` dispatches only the molecules that are missing. This is safe
    for exactly the reason the parallelism above is safe, and the reason is
    the module docstring's first property: every attributor seeds per molecule
    (``seed + graph_id``), so a molecule's record does not depend on how many
    molecules preceded it, on which worker took it, or on whether it was
    computed in this process at all. Without that property resumption would
    change numbers; with it, a resumed cell is byte-identical to an
    uninterrupted one, which ``tests/test_parallel_audit_resume.py`` asserts
    against real records rather than assuming.

    A cell interrupted near its end used to cost the whole cell: the audit ran
    for 37 minutes and wrote nothing, because records were only persisted once
    every molecule was in. On the SubgraphX cells, which take about 45 minutes
    each, that was the dominant cost of running under a wall-clock limit.
    """
    indices = list(indices)
    workers = resolve_workers(workers, len(indices))
    if workers == 1:
        raise ValueError("caller should use its own serial loop for one worker")

    import multiprocessing as mp

    _CTX.clear()
    _CTX.update({"attributor": attributor, "dataset": dataset, "model": model,
                 "dataset_name": dataset_name, "temperature": temperature,
                 "task": task, "occ_baseline": occ_baseline,
                 "occ_deleting": occ_deleting,
                 "early_attr": early_attr})
    cache_dir = Path(cache_dir) if cache_dir is not None else None
    cache_key = dict(cache_key or {})
    cached = _cache_read(cache_dir, cache_key, indices, skip=indices[0])
    todo = [i for i in indices if i not in cached]
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / "key.json").write_text(json.dumps(cache_key, default=str), encoding="utf-8")
        if cached:
            log.info("resuming: %d of %d molecules already recorded",
                     len(cached), len(indices))

    try:
        ctx = mp.get_context("fork")
        with ctx.Pool(workers, initializer=_init_worker) as pool:
            done = {}
            for index, record, attribution in pool.imap_unordered(
                    _audit_one, todo, chunksize=1):
                done[index] = (record, attribution)
                _cache_write(cache_dir, index, record)
    finally:
        _CTX.clear()

    # A cached molecule is as finished as a freshly computed one; it carries no
    # attribution object, which only ``indices[0]`` needs and never comes from
    # the cache.
    for i, record in cached.items():
        done.setdefault(i, (record, None))

    missing = [i for i in indices if i not in done]
    if missing:
        raise RuntimeError(
            f"{len(missing)} molecule(s) returned nothing from the worker pool "
            f"(first: {missing[0]}). Refusing to report a cell with holes in it.")
    records = [done[i][0] for i in indices]
    return records, done[indices[0]][1]


__all__ = ["parallel_attributions", "parallel_audit", "resolve_workers",
           "to_cpu_for_fork"]
