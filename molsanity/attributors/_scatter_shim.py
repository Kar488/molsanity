"""A ``scatter_max`` standing in for the ``torch_scatter`` extension.

GraphFramEx's RCExplainer imports ``scatter_max`` from ``torch_scatter``, a
compiled extension that PyTorch Geometric stopped requiring at 2.3 and that this
environment does not build. Only that one function is needed, at three call
sites, and all three pass a 1-D source with a 1-D batch index.

What those sites do with the result decides how careful this has to be: two of
them use the returned *argmax* as an index to select an action, so a shim that
got the values right and the indices wrong would not error -- it would quietly
train a different policy. The scope is therefore restricted to the 1-D case this
explainer actually uses, anything else raises, and
:func:`check_against_reference` verifies the implementation against a brute-force
equivalent so the substitution is tested rather than asserted.

Tie-breaking follows ``torch_scatter``: the lowest index wins. Groups with no
members get a value of 0 and an argmax of ``src.numel()``, which is the sentinel
``torch_scatter`` uses for "no element".
"""

from __future__ import annotations

import torch


def scatter_max(src: torch.Tensor, index: torch.Tensor, dim: int = 0,
                out: torch.Tensor | None = None, dim_size: int | None = None,
                fill_value=None):
    """1-D ``scatter_max``: per-group maximum and the index attaining it."""
    if src.dim() != 1 or index.dim() != 1:
        raise NotImplementedError(
            "this shim covers only the 1-D scatter_max that RCExplainer uses; "
            f"got src.dim()={src.dim()}, index.dim()={index.dim()}. Install "
            "torch_scatter for the general case.")
    if dim not in (0, -1):
        raise NotImplementedError(f"dim={dim} is not supported by this shim")
    if out is not None:
        raise NotImplementedError("the `out` argument is not supported")
    if src.numel() != index.numel():
        raise ValueError(f"src ({src.numel()}) and index ({index.numel()}) "
                         f"must have the same length")

    n = int(src.numel())
    if dim_size is None:
        dim_size = int(index.max().item()) + 1 if n else 0

    values = src.new_full((dim_size,), float("-inf"))
    values.scatter_reduce_(0, index, src, reduce="amax", include_self=True)

    # Argmax by lowest position among the elements equal to their group's max.
    positions = torch.arange(n, device=src.device, dtype=torch.long)
    sentinel = n
    is_max = src == values[index]
    candidates = torch.where(is_max, positions,
                             torch.full_like(positions, sentinel))
    argmax = torch.full((dim_size,), sentinel, dtype=torch.long,
                        device=src.device)
    argmax.scatter_reduce_(0, index, candidates, reduce="amin",
                           include_self=True)

    empty = torch.isinf(values) & (values < 0)
    values = torch.where(empty, torch.zeros_like(values), values)
    return values, argmax


def _reference(src: torch.Tensor, index: torch.Tensor, dim_size: int):
    """Brute-force equivalent, written for clarity rather than speed."""
    vals = [None] * dim_size
    args = [src.numel()] * dim_size
    for i in range(src.numel()):
        g = int(index[i])
        v = float(src[i])
        if vals[g] is None or v > vals[g]:
            vals[g] = v
            args[g] = i
    return ([0.0 if v is None else v for v in vals], args)


def check_against_reference(trials: int = 200, seed: int = 0) -> int:
    """Verify the shim against the brute-force version; returns trials run.

    Covers empty groups, exact ties (where tie-breaking is observable) and
    single-element groups, because those are where a scatter implementation is
    most likely to diverge.
    """
    g = torch.Generator().manual_seed(seed)
    for t in range(trials):
        n = int(torch.randint(1, 20, (1,), generator=g))
        n_groups = int(torch.randint(1, 6, (1,), generator=g))
        index = torch.randint(0, n_groups, (n,), generator=g)
        # Small integer values, so ties occur often and tie-breaking is tested.
        src = torch.randint(0, 3, (n,), generator=g).float()
        values, argmax = scatter_max(src, index, dim_size=n_groups)
        ref_v, ref_a = _reference(src, index, n_groups)
        if [round(float(x), 6) for x in values] != [round(x, 6) for x in ref_v]:
            raise AssertionError(f"values differ at trial {t}: {values} vs "
                                 f"{ref_v} (src={src}, index={index})")
        if [int(x) for x in argmax] != list(ref_a):
            raise AssertionError(f"argmax differs at trial {t}: {argmax} vs "
                                 f"{ref_a} (src={src}, index={index})")
    return trials


def install() -> str:
    """Put this shim in ``sys.modules`` as ``torch_scatter`` if absent.

    Returns ``"torch_scatter"`` when the real extension is present and used, or
    ``"shim"`` when this stands in. Recorded in results so a number computed
    against the shim is never read as computed against the extension.
    """
    import sys

    try:
        import torch_scatter  # type: ignore # noqa: F401
        return "torch_scatter"
    except ModuleNotFoundError:
        pass
    if "torch_scatter" not in sys.modules:
        import types
        check_against_reference()
        mod = types.ModuleType("torch_scatter")
        mod.scatter_max = scatter_max
        sys.modules["torch_scatter"] = mod
    return "shim"
