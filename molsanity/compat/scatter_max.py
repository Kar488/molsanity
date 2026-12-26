"""A ``scatter_max`` equivalent, so GraphFramEx's explainers import without
``torch_scatter``.

GraphFramEx's RCExplainer is the only thing in its ``explainer/`` tree that needs
``torch_scatter``, and it needs exactly one symbol: ``scatter_max``. Installing
the real package here fails for a reason unrelated to the method -- its
``setup.py`` reaches for ``install_layout``, which modern setuptools removed, so
the C++ sources compile and the wheel step then dies. Pinning setuptools below 69
does not help; the attribute is gone in this environment's build at any pin
tried.

PyG 2.x scatters natively, so the dependency is avoidable. This module provides
``scatter_max`` over ``torch_geometric.utils.scatter`` with the same two-value
return, and :func:`install` registers it under the name the explainer imports.

This is a compatibility shim for a dependency, not a reimplementation of an
attribution method: the project's rule against reimplementing published
explainers is about the explainers, and wrapping their canonical code is the
whole point of doing it this way.

Correctness is not assumed. :func:`_selftest` brute-forces the same answer with a
Python loop over random inputs, including the awkward cases -- empty segments,
ties, negative values, a single segment -- and :func:`install` runs it before
registering, so an import that succeeds has been checked rather than hoped for.

``torch_scatter.scatter_max`` returns ``(values, argmax)``, and RCExplainer uses
the argmax at all three of its call sites, so returning values alone would have
been silently wrong rather than loudly missing.
"""

from __future__ import annotations

import sys
import types

import torch


def scatter_max(src: torch.Tensor, index: torch.Tensor, dim: int = 0,
                out: torch.Tensor | None = None,
                dim_size: int | None = None,
                fill_value: float | None = None):
    """Segment maximum and its argument, over a 1-D ``src``.

    Returns ``(values, argmax)``. For a segment with no members the value is the
    identity for max (``-inf`` reduced to 0 by PyG's scatter, matching
    ``torch_scatter``'s default of filling with zero) and the argument is -1,
    which is what ``torch_scatter`` reports for an empty segment.
    """
    if src.dim() != 1:
        raise NotImplementedError(
            "this shim covers the 1-D case, which is all GraphFramEx's "
            "RCExplainer uses; a multi-dimensional call would need the real "
            "torch_scatter rather than a silently wrong answer here")
    from torch_geometric.utils import scatter as _scatter

    n = int(index.max().item()) + 1 if index.numel() else 0
    size = dim_size if dim_size is not None else n
    values = _scatter(src, index, dim=0, dim_size=size, reduce="max")
    # Argmax by scattering positions, keeping only positions that attain their
    # segment's maximum. Ties go to the highest index, which is what scattering
    # with reduce="max" gives and is a documented tie-break rather than an
    # accident.
    pos = torch.arange(src.numel(), device=src.device)
    attains = src == values.index_select(0, index)
    masked = torch.where(attains, pos, torch.full_like(pos, -1))
    argmax = _scatter(masked, index, dim=0, dim_size=size, reduce="max")
    # An empty segment gets -1 for the argument; scatter leaves 0 there.
    counts = torch.zeros(size, dtype=torch.long, device=src.device)
    counts.scatter_add_(0, index, torch.ones_like(index))
    argmax = torch.where(counts > 0, argmax, torch.full_like(argmax, -1))
    return values, argmax


def scatter_add(src: torch.Tensor, index: torch.Tensor, dim: int = 0,
                out: torch.Tensor | None = None,
                dim_size: int | None = None,
                fill_value: float = 0.0):
    """Segment sum, the second symbol GraphFramEx needs (GSAT imports it).

    Unlike ``scatter_max`` this returns a single tensor, matching
    ``torch_scatter``. A trailing feature dimension is supported, because GSAT
    scatters per-edge vectors and not only scalars.
    """
    from torch_geometric.utils import scatter as _scatter

    if dim != 0:
        raise NotImplementedError(
            "this shim covers dim=0, which is what GraphFramEx uses")
    size = dim_size if dim_size is not None else (
        int(index.max().item()) + 1 if index.numel() else 0)
    return _scatter(src, index, dim=0, dim_size=size, reduce="sum")


def _selftest(trials: int = 200, seed: int = 0) -> None:
    """Brute-force the same answer with a loop and compare."""
    g = torch.Generator().manual_seed(seed)
    for t in range(trials):
        n_seg = int(torch.randint(1, 6, (1,), generator=g).item())
        n_src = int(torch.randint(0, 20, (1,), generator=g).item())
        if n_src == 0:
            continue
        index = torch.randint(0, n_seg, (n_src,), generator=g)
        # Integer-valued floats so ties occur often enough to be tested.
        src = torch.randint(-4, 5, (n_src,), generator=g).float()
        vals, args = scatter_max(src, index, dim_size=n_seg)
        for s in range(n_seg):
            members = (index == s).nonzero(as_tuple=True)[0]
            if members.numel() == 0:
                assert args[s].item() == -1, f"trial {t}: empty segment argmax"
                continue
            want = src[members].max()
            assert vals[s] == want, f"trial {t}: segment {s} value"
            # The reported argument must itself attain the maximum.
            assert src[args[s]] == want, f"trial {t}: segment {s} argument"
            assert index[args[s]] == s, f"trial {t}: argument outside segment"
        # scatter_add, scalar and with a trailing feature dimension.
        sums = scatter_add(src, index, dim_size=n_seg)
        feats = torch.randint(-3, 4, (n_src, 3), generator=g).float()
        fsum = scatter_add(feats, index, dim_size=n_seg)
        assert tuple(fsum.shape) == (n_seg, 3), f"trial {t}: 2-D sum shape"
        for s in range(n_seg):
            members = (index == s).nonzero(as_tuple=True)[0]
            want = src[members].sum() if members.numel() else torch.tensor(0.0)
            assert torch.isclose(sums[s], want), f"trial {t}: sum, segment {s}"
            want_f = (feats[members].sum(0) if members.numel()
                      else torch.zeros(3))
            assert torch.allclose(fsum[s], want_f), f"trial {t}: 2-D sum"


def install(module_name: str = "torch_scatter") -> bool:
    """Register the shim under ``module_name`` if the real package is absent.

    Returns True if the shim was installed, False if the real package is already
    importable and was left alone. Runs :func:`_selftest` first, so a registered
    shim is a checked one.
    """
    try:
        __import__(module_name)
        return False
    except ImportError:
        pass
    _selftest()
    mod = types.ModuleType(module_name)
    mod.scatter_max = scatter_max  # type: ignore[attr-defined]
    mod.scatter_add = scatter_add  # type: ignore[attr-defined]
    mod.__doc__ = ("Compatibility shim installed by "
                   "molsanity.compat.scatter_max; provides scatter_max and scatter_add only.")
    mod.__molsanity_shim__ = True  # type: ignore[attr-defined]
    sys.modules[module_name] = mod
    return True
