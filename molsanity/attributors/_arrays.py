"""Array handling for attribution masks, kept free of torch so it is testable.

``_unpack_masks`` lives in ``base.py``, which imports torch at module level, so
a test of its logic can only run where the deep-learning stack is installed.
The part worth testing is not the torch call -- it is the decision about what
magnitude and sign mean when a node mask has a feature dimension, and that is
pure array arithmetic.
"""
from __future__ import annotations

import numpy as np


def magnitude_and_sign(raw) -> tuple[np.ndarray, np.ndarray]:
    """Split a node or edge mask into (magnitude, signed) arrays.

    A node mask may carry a feature dimension. The two reductions differ, and
    the difference is the point:

    * magnitude sums the absolute contribution of each feature, so a node whose
      features pull hard in opposite directions is still strongly attributed;
    * signed sums the contributions, so the same node nets toward zero.

    The first answers "did the model look here", the second "which way did it
    push". Taking the absolute value before summing, as the code did, collapses
    the second into the first and cannot be undone downstream.
    """
    a = np.asarray(raw, dtype=np.float64)
    if a.ndim > 1:
        return np.abs(a).sum(axis=1), a.sum(axis=1)
    return np.abs(a), a


def unpack_masks(node_mask, edge_mask, num_nodes: int):
    """The full mask contract: ``(node_mag, edge_mag, node_signed, edge_signed)``.

    Pure numpy, so the arity and the None handling are testable without the
    deep-learning stack. They were not, and a four-tuple met a caller
    unpacking three -- which would have crashed every gradient-family and
    GNNExplainer cell on the next run. The torch half is now one conversion
    line in ``base.py``; everything that can be wrong lives here.

    ``None`` for a mask means the attributor did not produce one. It stays
    ``None`` rather than becoming a vector of zeros, because a zero is a
    measured value and "not reported" is not.
    """
    if node_mask is None:
        node_mag = np.zeros(num_nodes, dtype=np.float64)
        node_signed = None
    else:
        node_mag, node_signed = magnitude_and_sign(node_mask)
    if edge_mask is None:
        edge_mag = edge_signed = None
    else:
        edge_mag, edge_signed = magnitude_and_sign(edge_mask)
    return node_mag, edge_mag, node_signed, edge_signed


#: Methods whose attributions carry a direction, established by running them
#: (see tests/test_signed_attribution.py). The rest return magnitudes, and
#: reporting those as signed asserts something the method never measured:
#:
#:   IntegratedGradients, InputXGradient, Deconvolution   signed
#:   GuidedBackprop                                       signed
#:   Saliency      Captum takes |grad| by default         magnitude
#:   GNNExplainer  sigmoid feature mask in [0, 1]         magnitude
#:   PGExplainer   learned edge selection importance      magnitude
#:   SubgraphX     binary subgraph membership             magnitude
#:
#: Declared rather than detected per molecule: a signed method can return an
#: all-positive vector for one input, and inferring "no direction" from that
#: would make the axis depend on which molecule was audited.
SIGNED_METHODS = frozenset({
    "IntegratedGradients", "InputXGradient", "GuidedBackprop", "Deconvolution",
})


def reports_direction(method: str) -> bool:
    """Whether ``method``'s attributions mean "which way", not just "how much"."""
    return method in SIGNED_METHODS
