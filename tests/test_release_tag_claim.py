"""The manuscript must not claim an archived tag it does not match.

The availability section used to read "the state corresponding to this
manuscript is tag ``v1.0.0-jcheminf``" and, in the reproducibility section,
that the same tag was "the version of record for this manuscript and the state
a reader should obtain". Both were false by the time they were read: that tag
was cut for the Journal of Cheminformatics submission, and the arms added
afterwards -- the crossed design, the Crippen direction arm, the GraphMask
revalidation -- are not in its tree. A reader who fetched it could not have
reproduced the second half of the abstract.

Nothing in the build would have caught that, because it is a claim about git
rather than about a number. These tests close it: whatever the tag holds, the
prose has to agree with ``git ls-tree``, and the macro the prose branches on
has to equal what git says rather than what someone typed.

Skipped, not failed, where git or the tag is unavailable (a shallow clone, an
export, a tarball). A test that cannot measure must not pass by asserting
nothing, so the skip says which of the two it was.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BODY = ROOT / "paper" / "body.tex"
MACROS = ROOT / "paper" / "generated" / "macros.tex"

# Claims that assert the tag IS this manuscript's state. Any of these in the
# body is a lie whenever the tag is missing an arm the manuscript reads.
FORBIDDEN_WHEN_STALE = (
    "the version of record for this manuscript",
    "state corresponding to this manuscript",
    "the state a reader should obtain",
)


def _tag_name() -> str:
    """The tag the manuscript names, read from the body rather than assumed."""
    text = BODY.read_text()
    found = sorted(set(re.findall(r"v\d+\.\d+\.\d+-[A-Za-z0-9.]+", text)))
    if not found:
        pytest.skip("the manuscript names no release tag")
    assert len(found) == 1, (
        f"the manuscript names more than one release tag ({found}); this test "
        "checks one, and two would need the prose to say which is which")
    return found[0]


def _git(*args: str) -> str:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                             text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:  # pragma: no cover
        pytest.skip(f"git is unavailable ({type(exc).__name__}: {exc})")
    if out.returncode != 0:
        pytest.skip(f"git {' '.join(args)} failed: "
                    f"{out.stderr.strip()[:200] or 'no message'}")
    return out.stdout


def _arms() -> tuple[set[str], set[str]]:
    """(arms on disk, arms in the tag's tree), checkpoints excluded."""
    tag = _tag_name()
    listing = _git("ls-tree", "-r", "--name-only", tag, "--",
                   "results/artifacts")
    in_tag = {p.split("/")[2] for p in listing.split() if p.count("/") >= 3}
    on_disk = {p.name for p in (ROOT / "results" / "artifacts").iterdir()
               if p.is_dir() and p.name != "checkpoints"}
    if not on_disk:
        pytest.skip("no artifact arms on disk to compare against")
    return on_disk, in_tag - {"checkpoints"}


def test_the_prose_matches_what_the_tag_actually_holds():
    on_disk, in_tag = _arms()
    missing = sorted(on_disk - in_tag)
    body = BODY.read_text()
    if missing:
        for claim in FORBIDDEN_WHEN_STALE:
            assert claim not in body, (
                f"the manuscript says {claim!r} of a tag whose tree is missing "
                f"{len(missing)} artifact arm(s) ({', '.join(missing)}). "
                "Either cut a fresh tag and re-archive, or say in the prose "
                "which arms the tag predates.")
        assert "\\ifHasArchiveTagGap" in body, (
            f"the tag is missing {', '.join(missing)} but the body has no "
            "\\ifHasArchiveTagGap branch, so nothing in the manuscript tells the "
            "reader that fetching the tag will not reproduce these numbers.")
    else:
        # The happy case still has to be stated by the generated flag, not by
        # a hand-written sentence that would rot the next time an arm lands.
        assert "\\ifHasArchiveTagGap" in body, (
            "the tag currently holds every arm, but the body states that "
            "unconditionally; keep the generated branch so the claim is "
            "recomputed when the next arm lands.")


def test_the_generated_gap_macro_equals_what_git_says():
    if not MACROS.exists():
        pytest.skip("macros.tex has not been generated")
    macros = MACROS.read_text()
    if "\\HasArchiveTagMeasurementtrue" not in macros:
        pytest.skip("the build could not measure the tag (no git, or no tag)")
    on_disk, in_tag = _arms()
    want = {
        "archiveNArms": len(on_disk),
        "archiveNArmsInTag": len(on_disk & in_tag),
        "archiveNArmsNotInTag": len(sorted(on_disk - in_tag)),
    }
    for name, expected in want.items():
        m = re.search(r"\\newcommand\{\\" + name + r"\}\{(\d+)\}", macros)
        assert m, f"\\{name} is not defined in macros.tex"
        assert int(m.group(1)) == expected, (
            f"\\{name} is {m.group(1)} in macros.tex but git says {expected}. "
            "Re-run paper/figs/make_tables.py.")
    flag_set = "\\HasArchiveTagGaptrue" in macros
    assert flag_set == bool(on_disk - in_tag), (
        f"\\ifHasArchiveTagGap is {'true' if flag_set else 'false'} but git says "
        f"{len(on_disk - in_tag)} arm(s) are missing from the tag.")


def test_the_arms_the_prose_names_are_the_arms_that_are_missing():
    """The listed arm names must be the measured ones, not a stale hand list."""
    if not MACROS.exists():
        pytest.skip("macros.tex has not been generated")
    macros = MACROS.read_text()
    if "\\HasArchiveTagMeasurementtrue" not in macros:
        pytest.skip("the build could not measure the tag (no git, or no tag)")
    on_disk, in_tag = _arms()
    missing = sorted(on_disk - in_tag)
    m = re.search(r"\\newcommand\{\\archiveArmsNotInTag\}\{(.*)\}", macros)
    if not missing:
        assert not m or not m.group(1).strip(), (
            "nothing is missing from the tag, but \\archiveArmsNotInTag names "
            "arms")
        return
    assert m, "\\archiveArmsNotInTag is not defined in macros.tex"
    named = set(re.findall(r"\\texttt\{([A-Za-z0-9\\_]+)\}", m.group(1)))
    named = {s.replace("\\_", "_") for s in named}
    assert named == set(missing), (
        f"\\archiveArmsNotInTag names {sorted(named)} but git says {missing}")
