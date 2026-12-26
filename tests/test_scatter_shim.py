"""The scatter shim must match torch_scatter's contract, not merely run.

RCExplainer uses the argmax that ``scatter_max`` returns at every call site, so a
shim returning plausible values with wrong arguments would corrupt the method
silently rather than fail. These tests pin the parts that matter: the values, the
argument, the empty-segment convention, and the fact that installing never
shadows a real torch_scatter if one is present.
"""

from __future__ import annotations

import sys

import pytest
import torch

from molsanity.compat.scatter_max import (_selftest, install, scatter_add,
                                          scatter_max)


def test_the_bruteforce_selftest_passes_over_many_random_segmentations():
    # The same check install() runs before registering, at a wider sweep.
    _selftest(trials=300, seed=11)


def test_values_and_arguments_agree_on_a_hand_worked_example():
    src = torch.tensor([1.0, 5.0, 3.0, 2.0, 5.0])
    index = torch.tensor([0, 0, 1, 1, 1])
    vals, args = scatter_max(src, index, dim_size=2)
    assert vals.tolist() == [5.0, 5.0]
    # Segment 0's max is at position 1; segment 1 ties between 2 and 4 and the
    # documented tie-break takes the higher index.
    assert args.tolist() == [1, 4]
    assert src[args[0]] == vals[0]
    assert src[args[1]] == vals[1]


def test_an_empty_segment_reports_minus_one_rather_than_zero():
    # Position 0 would be a legitimate argmax for a non-empty segment, so an
    # empty one must be distinguishable from a segment whose max sits first.
    src = torch.tensor([2.0, 4.0])
    index = torch.tensor([0, 0])
    vals, args = scatter_max(src, index, dim_size=3)
    assert args[1].item() == -1
    assert args[2].item() == -1
    assert args[0].item() == 1


def test_negative_values_do_not_get_clamped_to_zero():
    src = torch.tensor([-7.0, -3.0, -5.0])
    index = torch.tensor([0, 0, 0])
    vals, args = scatter_max(src, index, dim_size=1)
    assert vals.tolist() == [-3.0]
    assert args.tolist() == [1]


def test_scatter_add_sums_scalars_and_feature_vectors():
    src = torch.tensor([1.0, 2.0, 3.0])
    index = torch.tensor([0, 1, 1])
    assert scatter_add(src, index, dim_size=2).tolist() == [1.0, 5.0]

    feats = torch.tensor([[1.0, 0.0], [0.0, 2.0], [3.0, 4.0]])
    out = scatter_add(feats, index, dim_size=2)
    assert out.tolist() == [[1.0, 0.0], [3.0, 6.0]]


def test_a_multidimensional_scatter_max_refuses_rather_than_guessing():
    # GraphFramEx only needs the 1-D case. Returning something for a 2-D call
    # would be a guess at semantics inside someone else's algorithm.
    with pytest.raises(NotImplementedError):
        scatter_max(torch.zeros(4, 2), torch.tensor([0, 0, 1, 1]))


def test_install_leaves_a_real_torch_scatter_alone():
    sentinel = object()
    saved = sys.modules.get("torch_scatter")
    sys.modules["torch_scatter"] = sentinel  # type: ignore[assignment]
    try:
        assert install() is False
        assert sys.modules["torch_scatter"] is sentinel
    finally:
        if saved is None:
            sys.modules.pop("torch_scatter", None)
        else:
            sys.modules["torch_scatter"] = saved


def test_install_marks_what_it_registers_as_a_shim():
    saved = sys.modules.pop("torch_scatter", None)
    try:
        assert install() is True
        mod = sys.modules["torch_scatter"]
        # So a reader of a traceback can tell this is not the real package.
        assert getattr(mod, "__molsanity_shim__", False) is True
        assert hasattr(mod, "scatter_max") and hasattr(mod, "scatter_add")
    finally:
        sys.modules.pop("torch_scatter", None)
        if saved is not None:
            sys.modules["torch_scatter"] = saved
