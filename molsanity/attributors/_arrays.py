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
