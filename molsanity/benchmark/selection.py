"""Is the ground-truth-best attributor actually identified?

The selection test asks whether ranking attributors by a faithfulness metric
picks the one the ground truth ranks best. That question presupposes the
ground truth ranks one best. Across three seeds each attributor's localisation
moves, and where the top two overlap there is no fact of the matter about
which is best -- so "the metric picked the wrong one" is an argmax event
between tied methods, not a finding.

Two things this module establishes, both from committed artifacts.

**Identifiability.** For each cell, is the leading attributor's worst seed
still above the runner-up's best? If not, the cell cannot adjudicate a
selection test and should not carry one.

**What the seed files can and cannot support.** ``SEED_VARIANCE.md`` records
mean, sd, min and max per cell. With three seeds the three *values* follow
(mid = 3*mean - min - max), but not which seed produced which. Aligning them
across attributors -- treating every attributor's minimum as the same seed --
is an assumption, and a selection test built on it is not a per-seed result.
What the committed data does support is a **bound**: the best and worst
mismatch counts over all seed assignments. A per-seed test needs the
per-molecule records, which the old seed-less layout overwrote.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, NamedTuple

SEED_VARIANCE = Path("results") / "SEED_VARIANCE.md"


class Spread(NamedTuple):
    """One cell's across-seed spread for one metric."""

    mean: float
    sd: float
    lo: float
    hi: float

    def values(self, n_seeds: int = 3) -> list[float]:
        """The seed values, as a multiset. Their seed identity is NOT known."""
        if n_seeds != 3:
            return [self.lo, self.hi]
        return sorted([self.lo, 3 * self.mean - self.lo - self.hi, self.hi])


def load_spreads(path: Path = SEED_VARIANCE) -> dict[str, dict[tuple, Spread]]:
    """metric heading -> (dataset, backbone, attributor, split) -> Spread."""
    out: dict[str, dict[tuple, Spread]] = {}
    if not Path(path).is_file():
        return out
    section = None
    for line in Path(path).read_text().splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            out.setdefault(section, {})
            continue
        if not line.startswith("|") or section is None:
            continue
        parts = [c.strip() for c in line.strip("|").split("|")]
        if len(parts) != 8 or parts[0] in ("dataset", "---"):
            continue
        try:
            mean, sd, lo, hi = (float(x) for x in parts[4:8])
        except ValueError:
            continue
        out[section][tuple(parts[:4])] = Spread(mean, sd, lo, hi)
    return out


class Identifiability(NamedTuple):
    """Whether one cell can adjudicate a selection test at all."""

    arm: str
    backbone: str
    split: str
    best: str
    runner_up: str
    best_lo: float
    runner_hi: float
    n_overlapping: int      # attributors whose range meets the leader's

    @property
    def identified(self) -> bool:
        """True when the leader's worst seed beats the runner-up's best."""
        return self.best_lo > self.runner_hi


def identifiability(spreads: dict[tuple, Spread], arms: Iterable[str] | None = None,
                    ) -> list[Identifiability]:
    """Per (arm, backbone, split): is the ground-truth-best attributor pinned?"""
    arms = set(arms) if arms is not None else None
    cells: dict[tuple, dict[str, Spread]] = {}
    for (ds, bb, at, sp), s in spreads.items():
        if arms is not None and ds not in arms:
            continue
        cells.setdefault((ds, bb, sp), {})[at] = s

    out = []
    for (ds, bb, sp), by_attr in sorted(cells.items()):
        if len(by_attr) < 2:
            continue
        order = sorted(by_attr.items(), key=lambda kv: -kv[1].mean)
        (best, bs), (runner, rs) = order[0], order[1]
        overlap = sum(1 for a, s in by_attr.items()
                      if a != best and s.hi >= bs.lo)
        out.append(Identifiability(ds, bb, sp, best, runner, bs.lo, rs.hi, overlap))
    return out


def chance_match_rate(n_attributors: int, n_tests: int) -> float:
    """Matches expected if the metric chose uniformly at random.

    The manuscript reports 4 matches in 30 tests. Uniform choice among seven
    attributors predicts 4.3. A mismatch count near chance means the metric
    carries no information about which attributor is best -- which is a weaker
    and different claim from the metric being actively misleading.
    """
    return n_tests / n_attributors if n_attributors else float("nan")


def format_identifiability(rows: Iterable[Identifiability]) -> str:
    rows = list(rows)
    lines = ["| arm | backbone | split | GT-best | runner-up | best min | "
             "runner max | identified |",
             "| --- | --- | --- | --- | --- | ---: | ---: | --- |"]
    for r in rows:
        lines.append(
            f"| {r.arm} | {r.backbone} | {r.split} | {r.best} | {r.runner_up} | "
            f"{r.best_lo:.3f} | {r.runner_hi:.3f} | "
            f"{'yes' if r.identified else 'NO'} |")
    n = sum(1 for r in rows if r.identified)
    lines.append(f"\n{n} of {len(rows)} cells identify a ground-truth-best "
                 "attributor across seeds.")
    return "\n".join(lines)


__all__ = ["Spread", "load_spreads", "Identifiability", "identifiability",
           "chance_match_rate", "format_identifiability", "SEED_VARIANCE"]
