"""The taxonomy's declared judgements must cite files that exist.

Every row of ``scripts/key_taxonomy.py`` carries an ``evidence`` field naming
where in this repository the claim can be checked. That field is the only thing
standing between a declared judgement and an assertion, so it has to be true.

This test exists because the first version of the taxonomy cited
``results/SOM_VALIDATION.md`` and ``results/CLIFF_VALIDATION.md``, neither of
which has ever existed --- the real files are ``SOM_TEST.md`` and
``CLIFF_TEST.md``. Both names were plausible, both were generated from memory
rather than read off disk, and a reader following either citation would have
found nothing. A fabricated citation is worse than a missing one, because it
looks checked.
"""

from __future__ import annotations

import re

import pytest

from scripts.key_taxonomy import KEYS, REPO

VALID_SAME_QUANTITY = {"yes", "related", "no"}
VALID_PROVENANCE = {"planted", "chemically motivated proxy",
                    "experimentally derived"}


def _paths(evidence: str) -> list[str]:
    out = []
    for ref in evidence.split(";"):
        # Strip a trailing parenthetical gloss such as "(DatasetBlocked path)".
        path = re.sub(r"\s*\(.*\)\s*$", "", ref.strip()).strip()
        if path:
            out.append(path)
    return out


@pytest.mark.parametrize("row", KEYS, ids=lambda r: r["key"])
def test_every_cited_evidence_path_exists(row):
    cited = _paths(row["evidence"])
    assert cited, f"{row['key']}: no evidence cited at all"
    for path in cited:
        assert (REPO / path).exists(), (
            f"{row['key']} cites {path}, which does not exist. A citation "
            f"generated from memory is the failure this test was written for.")


@pytest.mark.parametrize("row", KEYS, ids=lambda r: r["key"])
def test_the_declared_fields_use_the_documented_vocabulary(row):
    # A typo in these would quietly drop a key out of the counts the manuscript
    # quotes, since those count by exact string.
    assert row["provenance"] in VALID_PROVENANCE, row["provenance"]
    assert row["same_quantity"] in VALID_SAME_QUANTITY, row["same_quantity"]
    for field in ("label_asserts", "model_predicts", "note"):
        assert row[field].strip(), f"{row['key']}: empty {field}"


def test_key_names_are_unique():
    names = [r["key"] for r in KEYS]
    assert len(names) == len(set(names)), "duplicate key in the taxonomy"


def test_at_least_one_key_is_marked_as_not_the_predicted_quantity():
    # The whole point of R1.1 is that this distinction is real. If every row
    # said "yes", the taxonomy would have collapsed back into the undifferentiated
    # treatment review objected to.
    assert any(r["same_quantity"] != "yes" for r in KEYS)
