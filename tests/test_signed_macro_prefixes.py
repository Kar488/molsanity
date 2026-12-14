"""A hard-coded ``+`` in front of a macro must not meet a negative value.

Two formatters feed the manuscript. ``num()`` emits the value unsigned when
positive and ``\\ensuremath{-0.450}`` when negative; ``snum()`` always carries
its own sign. Prose that writes ``$+\\someRho$`` is therefore asserting the
sign itself, and it is right only while the number stays positive. If a future
run turns one of those coefficients negative, the sentence renders

    +-0.450

with no LaTeX error, no undefined macro and nothing in the build log: the
check that catches missing macros cannot see a *wrong* one. The crossed and
revalidation families are already safe, because they use ``snum()`` and carry
no literal ``+``; this pins the rest.

The fix when this fails is not to delete the test. It is to drop the literal
``+`` at that site and let ``snum()`` print the sign, which is what the
crossed families do.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

PAPER = Path(__file__).resolve().parents[1] / "paper"
GENERATED = PAPER / "generated" / "macros.tex"
PROSE = ("body.tex", "abstract.tex")

#: ``$+\macroName`` or ``$+\macroName{}``, the only shape that can render
#: "+-". A sign inside the macro's own value is fine; a sign in front of it is
#: a claim.
PREFIXED = re.compile(r"\+\s*\\([A-Za-z]+)")
DEF = re.compile(r"\\newcommand\s*\{\\([A-Za-z]+)\}\s*\{(.*)\}\s*$")


def _values() -> dict[str, str]:
    if not GENERATED.exists():
        return {}
    out = {}
    for line in GENERATED.read_text().splitlines():
        m = DEF.match(line.strip())
        if m:
            out[m.group(1)] = m.group(2)
    return out


def _prose() -> str:
    return "\n".join((PAPER / f).read_text() for f in PROSE
                     if (PAPER / f).exists())


@pytest.mark.skipif(not GENERATED.exists(),
                    reason="run paper/figs/make_tables.py first")
def test_no_hard_coded_plus_sits_in_front_of_a_negative_value():
    vals = _values()
    bad = []
    for name in sorted(set(PREFIXED.findall(_prose()))):
        v = vals.get(name)
        if v is None:                       # conditional macro, or not ours
            continue
        # Both spellings a negative value can take: the LaTeX minus and the
        # plain hyphen.
        if "-" in v or "\u2212" in v:
            bad.append((name, v))
    assert not bad, (
        "a literal + precedes a macro whose value is negative, which renders "
        "as \"+-\": "
        + "; ".join(f"\\{n} = {v}" for n, v in bad)
        + ". Drop the + and let snum() carry the sign.")


@pytest.mark.skipif(not GENERATED.exists(),
                    reason="run paper/figs/make_tables.py first")
def test_the_check_would_catch_a_negative_one():
    """The guard is only worth having if it can fail.

    A planted negative value at a site the prose prefixes with ``+`` must be
    reported, otherwise the pattern is not matching what it claims to match.
    """
    prefixed = set(PREFIXED.findall(_prose())) & set(_values())
    assert prefixed, (
        "no prose site writes $+\\macro$; if that is now true by design, "
        "delete this file rather than leaving a check that cannot fire")
    vals = dict(_values())
    victim = sorted(prefixed)[0]
    vals[victim] = "\\ensuremath{-0.123}"
    bad = [n for n in prefixed if "-" in vals[n]]
    assert victim in bad, "the negative-value pattern does not match"
