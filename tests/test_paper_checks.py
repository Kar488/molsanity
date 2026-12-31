"""The paper build's two gates: no undefined macros, no arXiv-hostile fonts.

Both exist because of failures that actually happened. The manuscript quotes
results only through macros generated from the committed data, which means a
passage can lose its macros the run after a finding stops reproducing -- and a
figure written by the audit run can carry Type 3 fonts that arXiv rejects while
every other figure in the same run is fine.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

FIGS = Path(__file__).resolve().parents[1] / "paper" / "figs"
sys.path.insert(0, str(FIGS))

check_macros = pytest.importorskip("check_macros")


LOG_WITH_UNDEFINED = r"""
This is XeTeX, Version 3.141592653
(./main.tex
[14] [15]
! Undefined control sequence.
l.881 ...ry audited molecule, including \degenCell
                                                  {}
! Undefined control sequence.
<recently read> \degenVal
l.882 ($\degenVal
                 {}$, $n=\degenN{}$). Zero between-molecule variance means the
[16]
Output written on main.pdf (18 pages).
"""

CLEAN_LOG = """
This is XeTeX, Version 3.141592653
(./main.tex
[1] [2] (./main.aux)
Output written on main.pdf (18 pages).
"""


def test_undefined_control_sequences_are_extracted_from_the_log():
    got = check_macros.undefined_control_sequences(LOG_WITH_UNDEFINED)
    assert got == ["degenCell", "degenVal"], got


def test_a_clean_log_reports_nothing():
    assert check_macros.undefined_control_sequences(CLEAN_LOG) == []


def test_each_name_is_reported_once():
    doubled = LOG_WITH_UNDEFINED + LOG_WITH_UNDEFINED
    assert check_macros.undefined_control_sequences(doubled) == [
        "degenCell", "degenVal"]


def test_fstring_built_macro_names_are_recognised():
    """``add(f"{pre}Best", ...)`` must make ``\\bbIndBest`` a known macro.

    Without this, the fifteen backbone-sweep macros that vanished when
    Integrated Gradients failed were reported as typos rather than as
    data-conditional, which points the reader at the wrong fix.
    """
    literal, patterns = check_macros.emittable_macro_names()
    assert "degenCell" in literal
    assert any(p.match("bbIndBest") for p in patterns), (
        "the f-string add() calls were not turned into patterns")
    assert any(p.match("bbShiftWorstVal") for p in patterns)
    # It must not match everything.
    assert not any(p.match("thisIsNotAMacroWeEmit") for p in patterns)


def test_newif_flags_count_as_defined():
    """A flag defines three control sequences, not one."""
    names = check_macros.defined_macro_names(
        "\\newif\\ifHasTox\n\\HasToxfalse\n\\newcommand{\\foo}{1}")
    assert {"ifHasTox", "HasToxtrue", "HasToxfalse", "foo"} <= names


def test_the_committed_manuscript_has_no_undefined_macros():
    """The real gate. Skipped where the paper has not been built."""
    log = FIGS.parent / "main.log"
    if not log.exists():
        pytest.skip("paper/main.log absent; run 'make -C paper' first")
    undefined = check_macros.undefined_control_sequences(
        log.read_text(errors="ignore"))
    assert undefined == [], (
        f"the manuscript quotes undefined macros: {undefined}. Guard the "
        "passage with a flag from add_flag() rather than defaulting them.")


def test_generated_macros_define_the_flags_the_prose_branches_on():
    """Every ``\\ifFoo`` in the prose must have a matching ``\\newif``."""
    import re

    paper = FIGS.parent
    macros = paper / "generated" / "macros.tex"
    if not macros.exists():
        pytest.skip("paper/generated/macros.tex absent; run 'make -C paper tables'")
    defined = check_macros.defined_macro_names(macros.read_text())
    body = (paper / "body.tex").read_text()
    used = set(re.findall(r"\\(ifHas[A-Za-z]+)", body))
    missing = sorted(f for f in used if f not in defined)
    assert not missing, f"prose branches on undefined flags: {missing}"


def test_every_cross_reference_has_a_label():
    r"""``\ref{sec:foo}`` must point at a ``\label{sec:foo}`` that exists.

    LaTeX renders a dangling reference as a bare ``??`` and carries on, so a
    mistyped target survives a build and reaches a reviewer as a broken
    pointer in the middle of an argument. The macro guards above catch an
    undefined ``\foo{}``; nothing caught an undefined ``\ref``, and two got
    into the direction section this way -- one to a section label that had
    been renamed, one to a figure that had not been included in the
    manuscript at all.
    """
    import re

    paper = Path(__file__).resolve().parents[1] / "paper"
    # The manuscript is two documents since the Supporting Information was
    # split out: a table included from si_body.tex is used, not orphaned.
    sources = [paper / "body.tex"]
    sources += [p for p in [paper / "si_body.tex"] if p.exists()]
    sources += sorted((paper / "generated").glob("tab_*.tex"))
    sources += [p for p in [paper / "main.tex", paper / "si.tex"] if p.exists()]

    labels: set[str] = set()
    refs: dict[str, str] = {}
    for src in sources:
        if not src.exists():
            continue
        text = src.read_text()
        # A label inside a commented-out line defines nothing.
        text = "\n".join(ln for ln in text.splitlines()
                         if not ln.lstrip().startswith("%"))
        labels |= set(re.findall(r"\\label\{([^}]+)\}", text))
        # \nameref is included: the manuscript's contribution list uses it to
        # pull section titles, and a dangling one is just as silent.
        for target in re.findall(r"\\(?:auto|c|eq|name|page)?ref\{([^}]+)\}",
                                 text):
            # A '#' can only be a macro parameter: \siref is defined as
            # \newcommand{\siref}[1]{... \ref{SI-#1}}, and the target of that
            # \ref is whatever the caller passes, not a label named "SI-#1".
            if "#" in target:
                continue
            refs.setdefault(target, src.name)

    # Labels the main text reaches through xr-hyper live in the other
    # document's .aux under a prefix, so they are not \label definitions in
    # either source. Resolve them against the unprefixed labels instead; a
    # pointer to an SI section that does not exist still fails.
    SI_PREFIX = "SI-"
    labels |= {SI_PREFIX + name for name in labels}

    dangling = sorted((t, where) for t, where in refs.items()
                      if t not in labels)
    assert not dangling, (
        "cross-references with no matching \\label (LaTeX would typeset "
        f"these as '??'): {dangling}")


def _macros() -> dict[str, str]:
    import re

    path = Path(__file__).resolve().parents[1] / "paper" / "generated" / "macros.tex"
    if not path.exists():
        pytest.skip("paper macros not generated")
    return dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", path.read_text()))


def _num(s: str) -> float:
    """Parse a macro value back to a number, undoing the LaTeX it carries."""
    s = s.replace("\\ensuremath{-}", "-").replace("\\ensuremath{", "")
    return float(s.rstrip("}").replace(",", "").replace("\\%", ""))


def test_paper_numbers_match_the_committed_artifacts():
    """A reviewer who clones the repo must find the paper's numbers in it.

    Every figure the manuscript quotes comes from a macro generated out of
    results/, so this cannot drift by hand-editing -- but it *can* drift if the
    generator and the published reports fall out of step, which is exactly what
    happened once already when BENCHMARK_GT.md kept a hard-coded conclusion
    while the data moved underneath it. This pins the headline numbers to the
    committed artifacts directly, not to the generator that produced them.
    """
    import glob
    import json

    root = Path(__file__).resolve().parents[1]
    M = _macros()

    gt_path = root / "results" / "BENCHMARK_GT.json"
    if not gt_path.exists():
        pytest.skip("no committed BENCHMARK_GT.json")
    by = {(r["dataset"], r["split"]): r for r in json.loads(gt_path.read_text())
          if "error" not in r}
    if ("MUTAG", "scaffold") not in by or ("MUTAG", "random") not in by:
        pytest.skip("committed run has no MUTAG regime pair")
    shift, ind = by[("MUTAG", "scaffold")], by[("MUTAG", "random")]

    assert _num(M["mutShiftRhoOccspearman"]) == pytest.approx(
        shift["rank_correlation"]["occ_spearman"]["rho"], abs=5e-4)
    assert _num(M["mutIndRhoOccspearman"]) == pytest.approx(
        ind["rank_correlation"]["occ_spearman"]["rho"], abs=5e-4)
    assert _num(M["mutShiftGtBestVal"]) == pytest.approx(
        shift["per_attributor"][shift["gt_best"]]["gt_auroc_mean"], abs=5e-4)
    assert M["mutShiftGtBest"].startswith(shift["gt_best"][:6])

    # The record count the abstract quotes must be the number of records on disk.
    n_disk = sum(len(json.loads(Path(f).read_text()))
                 for f in glob.glob(str(root / "results/artifacts/audit/*/records.json")))
    if n_disk:
        assert int(_num(M["nRecords"])) == n_disk, (
            f"abstract quotes {M['nRecords']} records, {n_disk} are committed")


def test_no_claim_survives_without_the_data_that_supports_it():
    """Data-conditional passages must be guarded by a flag, not by luck.

    Every \\ifHas... used in the body must be emitted by the generator. A
    passage guarded by a flag that no longer exists silently becomes
    unconditional prose describing a finding that may not be there.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    body = (root / "body.tex").read_text() + (root / "abstract.tex").read_text()
    used = set(re.findall(r"\\if(Has\w+)", body))
    if not used:
        pytest.skip("no conditional passages in the manuscript")
    macros_path = root / "generated" / "macros.tex"
    if not macros_path.exists():
        pytest.skip("paper macros not generated")
    declared = set(re.findall(r"\\newif\\if(Has\w+)", macros_path.read_text()))
    missing = sorted(used - declared)
    assert not missing, f"body uses undeclared conditionals: {missing}"


def test_prose_does_not_contradict_the_data():
    """Prose goes stale silently; the macro checker cannot see it.

    Every number in the manuscript is a generated macro, so a number can never
    drift. Sentences *about* those numbers can, and did: across three review
    rounds the paper still said it withdrew the regression cells (the operator
    was corrected and 0 of 12 are now negative), that SubgraphX "will populate
    the matrix on the next sweep" (it had), that BA-2Motifs was unscored (it is
    scored), and that each cell is a "single split, single seed" (three seeds,
    with a variance report). Each claim was true of an earlier run and false of
    the committed one.

    So: for a claim the data can settle, assert the data and the prose agree.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    body = (root / "body.tex").read_text() + (root / "abstract.tex").read_text()
    mac = root / "generated" / "macros.tex"
    if not mac.exists():
        pytest.skip("paper macros not generated")
    M = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", mac.read_text()))

    def val(name, default="0"):
        return _num(M.get(name, default))

    forbidden = []
    # (condition that makes the phrase false, phrase, what the data says)
    rules = [
        (val("nRegNeg") == 0, "withdraw its numbers",
         "nRegNeg = 0: the regression operator is corrected and no cell is negative"),
        (val("nRegNeg") == 0, "excluded from every\nfaithfulness claim",
         "nRegNeg = 0: the regression cells are no longer excluded"),
        (val("nPooledSeeds", "1") > 1, "Single split, single seed",
         f"nPooledSeeds = {M.get('nPooledSeeds')}"),
        (val("nPooledSeeds", "1") > 1, "one deterministic split at\none seed",
         f"nPooledSeeds = {M.get('nPooledSeeds')}"),
        (True, "will populate the matrix on the next sweep",
         "the sweep that populates it is the one being reported"),
        (True, "postdates this\nsweep", "the fix is in the committed sweep"),
        (True, "predate that\nfix", "the fix is in the committed sweep"),
    ]
    for stale, phrase, why in rules:
        if stale and phrase in body:
            forbidden.append(f"{phrase!r} -- but {why}")
    assert not forbidden, "prose contradicts the committed data:\n  " + "\n  ".join(forbidden)


def test_no_hand_typed_statistics_in_the_prose():
    """A statistic typed as a literal cannot go stale loudly -- only silently.

    Three review rounds after the sweep changed, the selection section still
    read "MUTAG strongly (+0.36 to -0.75)" while the macros, the table and the
    figure all said +0.143 to -0.643. Nothing caught it: the macro checker only
    sees macros that fail to expand, and a literal always expands.

    So the rule the paper already claims to follow is now enforced. Decimal
    literals are allowed only where they are a *definition* the code shares --
    a threshold, a percentile, a resample count -- and each such literal is
    listed here with the code that defines it. Anything else must be a macro.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    body = (root / "body.tex").read_text() + (root / "abstract.tex").read_text()

    # value -> where the same number is defined in code, so a reviewer can check
    ALLOWED = {
        "0.5": "chance AUROC; also the TwoSlopeNorm centre in make_figures.py",
        "0.05": "alpha, stats.bootstrap_ci / significance threshold",
        "0.9": "make_tables.py NAboveNine bunching threshold",
        "0.6": "make_tables.py nMotifInBand lower edge",
        "0.8": "audit threshold tau_c",
        "0.495": "figure width fraction, not a statistic",
    }
    # The bibliography is DOIs, arXiv ids and lengths, none of them results.
    text = body.split("\\begin{thebibliography}")[0]
    # Strip comments, \includegraphics options and URLs before looking.
    text = re.sub(r"(?<!\\)%.*", "", text)
    text = re.sub(r"\\includegraphics\[[^]]*\]", "", text)
    text = re.sub(r"\\(url|href)\{[^}]*\}", "", text)

    bad = []
    for lit in re.findall(r"(?<![0-9A-Za-z.=])[0-9]+\.[0-9]+", text):
        if lit not in ALLOWED:
            bad.append(lit)
    assert not bad, (
        "decimal literals in the manuscript that are not generated macros: "
        + ", ".join(sorted(set(bad)))
        + "\nEvery statistic must come from paper/generated/macros.tex. If one "
          "of these is a definition rather than a result, add it to ALLOWED "
          "with the code that defines it.")


def test_split_tables_lose_no_rows():
    """Splitting a table across floats is where rows go missing quietly.

    The ground-truth matrix was one oversized landscape float until it was
    split into four, and the molecular matrix into two. This counted rows in
    the generated files and passed -- while body.tex only \\input the first
    three, so 22 of the 142 ground-truth cells were generated, counted, and
    never printed. Counting the generator proves the generator; the manuscript
    is what a reviewer reads, so count what the manuscript includes.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    gen = root / "generated"
    if not (gen / "macros.tex").exists():
        pytest.skip("paper tables not generated")
    sys.path.insert(0, str(FIGS))
    D = pytest.importorskip("msdata")
    cls, reg = D.load_results()
    rows = list(cls) + list(reg)
    # Either document counts as inclusion. The Supporting Information became a
    # separate document, and a float typeset there is part of the manuscript,
    # not an orphan.
    _docs = (root / "body.tex").read_text()
    if (root / "si_body.tex").exists():
        _docs += (root / "si_body.tex").read_text()
    included = set(re.findall(r"\\input\{generated/([a-z0-9_]+)\}", _docs))

    def emitted(prefix):
        n = 0
        for stem in sorted(included):
            if not stem.startswith(prefix):
                continue
            t = (gen / f"{stem}.tex").read_text()
            if "\\midrule" not in t:
                continue
            body = t.split("\\midrule", 1)[1].split("\\bottomrule")[0]
            n += sum(1 for l in body.splitlines()
                     if "&" in l and l.strip().endswith("\\\\"))
        return n

    n_gt = sum(1 for r in rows if r.get("gt_auroc") is not None)
    assert emitted("tab_tier1_") == n_gt, (
        f"the manuscript prints {emitted('tab_tier1_')} ground-truth rows but "
        f"the data has {n_gt}; a split float is generated and not \\input")


def test_every_generated_table_is_used_or_declared_unused():
    """A generated float nobody includes is invisible until someone counts.

    tab_tier1_4 sat in generated/ for several revisions, complete and correct
    and absent from the PDF. Generation is not inclusion, so every table the
    generator writes must either be \\input by the manuscript or named here as
    deliberately unused, with the reason.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    gen = root / "generated"
    if not gen.exists():
        pytest.skip("paper tables not generated")
    # Deliberately not in the manuscript, and why.
    UNUSED = {
        # The same data is shown as Figure 8 with the numbers quoted from
        # macros in the prose; the table would duplicate it.
        "tab_regime",
        # The run ledger. Reviewer 2: it "shows only that the experiments ran
        # successfully" and should not take a main-text table. The counts it
        # carried are quoted from macros in the coverage paragraph and the
        # ledger itself ships with the released artifacts, so the table is
        # still generated but no longer typeset.
        "tab_ledger",
    }
    # Either document counts as inclusion. The Supporting Information became a
    # separate document, and a float typeset there is part of the manuscript,
    # not an orphan.
    _docs = (root / "body.tex").read_text()
    if (root / "si_body.tex").exists():
        _docs += (root / "si_body.tex").read_text()
    included = set(re.findall(r"\\input\{generated/([a-z0-9_]+)\}", _docs))
    built = {f.stem for f in gen.glob("tab_*.tex")}
    orphaned = built - included - UNUSED
    assert not orphaned, (
        f"generated but never included in the manuscript: {sorted(orphaned)}. "
        "Add an \\input, or add it to UNUSED with the reason.")
    stale = UNUSED & included
    assert not stale, f"listed as unused but actually included: {sorted(stale)}"



def test_no_selection_verdict_is_asserted_by_hand():
    """A verdict about a selection test must come from the record, not prose.

    This is the error that survived eight regenerations of the macro set. The
    manuscript said, of MUTAG on the random split, that occlusion rho and
    Fidelity+ "both select GuidedBP, which is also the ground-truth-best" --
    while the very table on the facing page, built from the same JSON, recorded
    all three metrics as mismatches, the occlusion pick at GT AUROC 0.037
    against GNNExplainer's 0.858, median paired gap 0.978, p < 0.001. Every
    *number* in the sentence was a generated macro and every number was right.
    The word that made it a claim -- "also" -- was typed, so nothing checked it,
    and the paper's headline ("in distribution it mostly does not") was built on
    top of it.

    A verdict phrase is only safe if it is derived. So: forbid the phrasings
    that assert agreement between a faithfulness pick and the ground truth, and
    require any such claim to be spelled with the mismatch-count macros, which
    are recomputed from the records on every build.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    body = " ".join((root / "body.tex").read_text().split())
    body += " " + " ".join((root / "abstract.tex").read_text().split())
    banned = [
        r"which is also the ground-?truth-?best",
        r"correctly (?:selects|picks|identifies) the ground-?truth-?best",
        r"(?:selects|picks) the ground-?truth-?best attributor",
        r"agrees with the ground truth on (?:all|every)",
        r"harmless in distribution",
        r"in distribution it mostly does not",
    ]
    hits = [p for p in banned if re.search(p, body, re.I)]
    assert not hits, (
        "the prose asserts a selection verdict instead of deriving it: "
        + "; ".join(hits)
        + "\nUse \\nSelMismatch/\\nSelMismatchInd/\\nSelMismatchShift, which are "
          "recomputed from the selection records on every build.")


def test_every_arm_the_prose_names_is_in_the_pooled_arm_set():
    """An arm excluded from the pool must not be argued from in the pool.

    Benzene and FluorideCarbonyl were audited for one reported sweep while
    sitting outside MOLECULAR_GT, because a loader bug made their scaffold
    splits degenerate. That exclusion was correct then and wrong the moment the
    loader was fixed -- an exclusion criterion that outlives its justification
    is a criterion applied to the result. This asserts the two lists agree: any
    dataset the selection table treats as a molecular ground-truth arm is also
    an arm the pooled estimate is computed over.
    """
    import importlib.util

    root = Path(__file__).resolve().parents[1] / "paper"
    if not (root / "generated" / "macros.tex").exists():
        pytest.skip("paper tables not generated")
    sys.path.insert(0, str(FIGS))
    pytest.importorskip("msdata")
    spec = importlib.util.spec_from_file_location(
        "make_tables", root / "figs" / "make_tables.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    arms = {ds for ds, _, _ in mod.ARMS}
    pooled = set(mod.MOLECULAR_GT) if hasattr(mod, "MOLECULAR_GT") else None
    if pooled is None:
        pytest.skip("MOLECULAR_GT is local to build(); checked via macros instead")
    assert arms <= pooled, (
        f"arms in the selection table but not the pooled estimate: {sorted(arms - pooled)}")


def test_the_pasted_abstract_matches_the_manuscript():
    """The abstract a reader sees first is the one nothing was checking.

    SUBMISSION.md carried a hand-pasted plain-text abstract for preprint
    servers and submission forms. It went stale silently -- still quoting a
    pooled correlation of -0.353 at p = 0.044 over 33 cells after the five-arm
    run had replaced those numbers -- and unlike the PDF nothing regenerated
    it. It is now generated from abstract.tex with the committed macros
    expanded; this asserts the copy on disk is what the generator produces.
    """
    import importlib.util
    import subprocess

    root = Path(__file__).resolve().parents[1] / "paper"
    gen = root / "make_submission_abstract.py"
    if not (root / "generated" / "macros.tex").exists():
        pytest.skip("paper macros not generated")
    r = subprocess.run([sys.executable, str(gen), "--check"],
                       capture_output=True, text=True, cwd=root)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_pasted_abstract_carries_no_latex():
    """A plain-text abstract with a stray \\macro in it is pasted as-is.

    Preprint forms take the text verbatim, so an unexpanded command or a
    leftover brace ships to readers. Cheap to assert, and the detex pass is
    regex-based, so it is worth asserting.
    """
    root = Path(__file__).resolve().parents[1] / "paper"
    md = (root / "SUBMISSION.md").read_text()
    head = "## Abstract (plain text)"
    if head not in md:
        pytest.skip("no plain-text abstract section")
    body = md.split(head, 1)[1].split("\n## ", 1)[0]
    bad = [tok for tok in ("\\", "{", "}", "$", "~") if tok in body]
    assert not bad, f"LaTeX leaked into the pasted abstract: {bad}"


def test_no_direction_word_contradicts_the_macro_it_describes():
    """Numbers are generated; the adjectives beside them were not.

    Every number in the manuscript is a macro and cannot drift. The words that
    say which *way* a number points are typed, and they drifted the moment two
    new arms changed which cell was extreme:

      - "its attributions are the most anti-faithful ... (rho = 0.270)"  --
        a positive coefficient described as anti-faithful, because the
        exemplar was selected on AUC and the sentence asserted the sign.
      - "ROC-AUC 0.894, barely better than chance."
      - "the faithfulness-truth rank correlation is negative for every
        metric: -0.643, -0.321, +0.036."
      - "GuidedBP at 0.013, the worst of the 7" -- it is sixth; Saliency is
        lower at 0.002.

    Each passed the macro checker, the hand-typed-statistics test and a human
    read. So: for a direction word near a macro, assert the macro points that
    way. Rules are evaluated against the committed macros, so a rule cannot
    itself go stale -- if the data changes, the assertion changes with it.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    mac = root / "generated" / "macros.tex"
    if not mac.exists():
        pytest.skip("paper macros not generated")
    text = mac.read_text()
    M = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}", text))
    flags = dict(re.findall(r"\\(\w+)(true|false)\b", text))

    def rendered(path):
        """The prose a reader actually sees: false \\if branches removed.

        Without this the scan reads both sides of every conditional and flags
        text LaTeX never sets -- which it did on its first run, against a
        sentence correctly guarded by \\ifHasmutShiftAllRhoNeg. A check that
        cries wolf on correct code gets switched off, so it has to model the
        conditionals rather than ignore them.
        """
        src = path.read_text()
        out, i = [], 0
        pat = re.compile(r"\\(if[A-Za-z]\w*)\b|\\else\b|\\fi\b")
        keep = [True]
        for m in pat.finditer(src):
            if keep[-1]:
                out.append(src[i:m.start()])
            i = m.end()
            tok = m.group(0)
            if m.group(1):
                name = m.group(1)[2:]           # ifHasFoo -> HasFoo
                keep.append(keep[-1] and flags.get(name, "true") == "true")
            elif tok == r"\else" and len(keep) > 1:
                parent = keep[-2]
                keep[-1] = parent and not keep[-1]
            elif tok == r"\fi" and len(keep) > 1:
                keep.pop()
        if keep[-1]:
            out.append(src[i:])
        return " ".join("".join(out).split())

    body = rendered(root / "body.tex") + " " + rendered(root / "abstract.tex")

    def val(name):
        return _num(M[name]) if name in M else None

    def near(macro, window=420):
        """Text around each use of \\macro, where an adjective would sit."""
        out = []
        for m in re.finditer(r"\\" + macro + r"(?![A-Za-z])", body):
            out.append(body[max(0, m.start() - window):m.end() + window])
        return out

    NEG = re.compile(r"anti-?\s*faith|anti-?\s*aligned|\bnegative\b|reverse "
                     r"of|below chance", re.I)
    problems = []

    # A signed coefficient must not be called anti-anything when it is positive.
    for macro in ("bestAucOcc", "mostFaithfulOcc", "weakFaithfulOcc"):
        v = val(macro)
        if v is None or v < 0:
            continue
        for ctx in near(macro):
            if NEG.search(ctx):
                problems.append(f"\\{macro} = {v:+.3f} but its sentence says "
                                f"anti-faithful/negative")

    # "negative for every metric" has to be true of every metric.
    if "negative for every metric" in body:
        rhos = [val(f"mutShiftRho{t}") for t in
                ("Occspearman", "Fidelityplus", "Characterization")]
        if any(r is None or r >= 0 for r in rhos):
            problems.append(f'"negative for every metric" but the three are '
                            f'{rhos}')

    # A superlative must match the generated ordinal.
    for pre, metric in (("mutShift", "Occspearman"), ("mutInd", "Occspearman")):
        rank = M.get(f"{pre}Rank{metric}")
        if rank is None:
            continue
        for ctx in near(f"{pre}PickGt{metric}"):
            if re.search(r"\bthe worst of\b", ctx) and rank != "seventh":
                problems.append(f"{pre} pick is described as the worst but "
                                f"\\{pre}Rank{metric} is {rank!r}")

    # Adjectives that assert a level, checked against the level.
    for phrase, macro, ok, why in [
        ("barely better than chance", "mostFaithfulAuc", lambda v: v < 0.62,
         "an AUC well above 0.5 is not barely better than chance"),
        ("barely above chance", "mostFaithfulAuc", lambda v: v < 0.62, ""),
        ("as low as $\\minHighAccAuc", "minHighAccAuc", lambda v: v < 0.90,
         "quoting a high AUC as if it were low does not show accuracy misleads"),
    ]:
        v = val(macro)
        if phrase in body and v is not None and not ok(v):
            problems.append(f"{phrase!r} but \\{macro} = {v}. {why}")

    assert not problems, "a direction word contradicts its macro:\n  " + \
        "\n  ".join(problems)


def test_no_shift_claim_is_read_off_a_degenerate_split():
    """A scaffold-split comparison is only a shift comparison on molecules.

    The backbone sweep was read on SynthMotifs for several revisions. The
    paper states in three places that SynthMotifs has no Bemis-Murcko scaffold
    and that its "scaffold" partition is an arbitrary deterministic one -- and
    then used a rank correlation across exactly that partition to conclude the
    backbone ordering "does not survive the change of split". It gave
    rho = +0.100. On the three molecular arms carrying all five backbones the
    same computation gives +0.70 to +0.90: the ordering is largely preserved,
    and the published claim was an artefact of the arm.

    So: any dataset a split-contrast macro is computed on must be molecular.
    """
    import importlib.util

    root = Path(__file__).resolve().parents[1] / "paper"
    if not (root / "generated" / "macros.tex").exists():
        pytest.skip("paper tables not generated")
    sys.path.insert(0, str(FIGS))
    D = pytest.importorskip("msdata")
    spec = importlib.util.spec_from_file_location(
        "make_tables", root / "figs" / "make_tables.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    import re
    M = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{(.*)\}",
                        (root / "generated" / "macros.tex").read_text()))
    bad = []
    # Every dataset named by a macro that a split contrast is drawn from.
    for macro in ("bbDataset", "armShiftRhoMinDataset", "armShiftRhoMaxDataset"):
        ds = M.get(macro)
        if ds and ds in D.SYNTHETIC:
            bad.append(f"\\{macro} = {ds}, which has no Bemis-Murcko scaffold")
    for ds, _, _ in mod.ARMS:
        if ds in D.SYNTHETIC:
            bad.append(f"{ds} is a selection-test arm but is not molecular")
    for ds in mod.MOLECULAR_GT:
        if ds in D.SYNTHETIC:
            bad.append(f"{ds} is in the pooled shift estimate but is not molecular")
    assert not bad, ("a shift claim rests on a non-molecular split:\n  "
                     + "\n  ".join(bad))


def test_the_bibliography_has_no_duplicate_entry():
    """Two keys for one paper is two numbers for one reference.

    sanchez2020 and sanchezlengeling were the same NeurIPS paper, cited under
    both keys, and appeared twice in the reference list under [9] and [15].
    """
    import re
    from collections import Counter

    body = (Path(__file__).resolve().parents[1] / "paper" / "body.tex").read_text()
    items = re.findall(r"\\bibitem\{(\w+)\}(.*?)(?=\\bibitem\{|\\end\{thebibliography\})",
                       body, flags=re.S)
    keys = Counter(k for k, _ in items)
    assert not [k for k, n in keys.items() if n > 1], \
        f"duplicate bibitem keys: {[k for k, n in keys.items() if n > 1]}"

    def sig(text):
        """Author surnames plus the title's first words -- enough to match two
        renderings of one paper that differ only in how initials are set."""
        t = " ".join(text.split())
        t = re.sub(r"\\emph\{[^}]*\}", " ", t)
        t = re.sub(r"[^A-Za-z ]", " ", t).lower()
        return tuple(w for w in t.split() if len(w) > 3)[:14]

    seen = {}
    dupes = []
    for k, text in items:
        s = sig(text)
        if s in seen:
            dupes.append(f"{seen[s]} and {k} are the same reference")
        seen[s] = k
    assert not dupes, "duplicate references:\n  " + "\n  ".join(dupes)


def test_every_citation_resolves_to_a_bibitem():
    """An unresolved \\cite prints "[?]" in the PDF.

    ``\\cite{schlichtkrull2021}`` -- the GraphMask reference, in the paragraph
    that argues the adversarial case -- had no ``\\bibitem`` at all. LaTeX
    says so only as a warning, and the PDF had not been rebuilt in fourteen
    commits, so the single citation carrying that argument shipped as "[?]"
    unnoticed. A warning nobody reads is not a check.
    """
    import re

    paper = Path(__file__).resolve().parents[1] / "paper"
    src = "".join((paper / f).read_text()
                  for f in ("body.tex", "abstract.tex", "main.tex"))
    defined = set(re.findall(r"\\bibitem\{(\w+)\}", src))
    cited: set = set()
    for group in re.findall(r"\\cite[tp]?\*?(?:\[[^\]]*\])*\{([^}]*)\}", src):
        cited |= {k.strip() for k in group.split(",") if k.strip()}
    assert cited, "no citations found -- the pattern stopped matching"
    assert not (cited - defined), \
        f"cited but never defined: {sorted(cited - defined)}"


def test_the_manuscript_does_not_narrate_its_own_drafting():
    """Negative results belong in the paper; the story of writing it does not.

    Reporting a superseded claim is good practice and stays. Narrating the
    revision history around it is not the same thing, and the manuscript had
    drifted into it: "an earlier version of this analysis read this sweep on
    SynthMotifs", "we did not interpret that pattern", "our own first instinct
    was to do that", "we keep the record of the wrong diagnosis ... only how
    hard we looked". Each of those describes the authors rather than the
    method, and belongs in the repository history, a cover letter or a
    response to reviewers.

    The distinction this enforces: state what the protocol does and what the
    data shows, in the present tense. A superseded *number* may be reported --
    the macros for it exist and are used -- but not as an anecdote.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    body = " ".join((root / "body.tex").read_text().split())
    body += " " + " ".join((root / "abstract.tex").read_text().split())
    banned = [
        r"an earlier (?:version|sweep|run|draft) of (?:this|the) (?:analysis|paper|matrix)",
        r"we (?:did not|didn't) interpret",
        r"our own first instinct",
        r"we record (?:it|the sequence) (?:here )?because",
        r"we keep the record of",
        r"only how hard we looked",
        r"we were not exempt",
        r"rather than quietly fixing",
        r"the wrong diagnosis",
        r"in the direction that flattered",
        r"we would rather report",
    ]
    hits = [p for p in banned if re.search(p, body, re.I)]
    assert not hits, (
        "the manuscript narrates its own drafting: " + "; ".join(hits)
        + "\nState the protocol and the result in the present tense. A "
          "superseded number may be reported; the story of arriving at it "
          "belongs in the repository history.")


def test_a_figure_and_its_caption_name_the_same_dataset():
    """The caption is generated; the panels were not.

    Figure 7's caption is built from \\bbDataset, which make_tables computes.
    make_figures kept its own BB_DATASET constant. When the backbone sweep
    moved to a molecular arm only the first changed, so the caption read
    "across the 5 backbones on MolMotifHard" above two panels titled
    "SynthMotifs - Integrated Gradients". Both now read one selector in
    msdata; this asserts they agree.
    """
    root = Path(__file__).resolve().parents[1] / "paper"
    if not (root / "generated" / "macros.tex").exists():
        pytest.skip("paper macros not generated")
    sys.path.insert(0, str(FIGS))
    pytest.importorskip("msdata")
    mf = pytest.importorskip("make_figures")
    M = _macros()
    assert M["bbDataset"] == mf.BB_DATASET, (
        f"caption says \\bbDataset = {M['bbDataset']}, panels plot "
        f"{mf.BB_DATASET}")


# --- The pasted abstract must take ONE branch of a conditional --------------

def _abstract_mod():
    import importlib.util
    root = Path(__file__).resolve().parents[1] / "paper"
    spec = importlib.util.spec_from_file_location(
        "_mksa", root / "make_submission_abstract.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_conditionals_take_one_branch_not_both():
    """\\if/\\else/\\fi in abstract.tex must be evaluated, not stripped.

    The de-TeX pass removes unknown commands and keeps the surrounding text,
    so a stripped \\else kept BOTH readings and the pasted abstract asserted a
    claim and its negation in consecutive sentences. It stayed invisible while
    every conditional in the abstract was true and had no \\else.
    """
    m = _abstract_mod()
    flags = {"Yes": True, "No": False}
    assert m._resolve_conditionals(r"a \ifYes b \else c \fi d", flags) \
        == "a  b  d"
    assert m._resolve_conditionals(r"a \ifNo b \else c \fi d", flags) \
        == "a  c  d"
    # No \else: a false flag contributes nothing.
    assert m._resolve_conditionals(r"a \ifNo b \fi d", flags) == "a  d"
    assert m._resolve_conditionals(r"a \ifYes b \fi d", flags) == "a  b  d"
    # Nested, and the inner \else must not be read as the outer one.
    assert m._resolve_conditionals(
        r"\ifYes A \ifNo B \else C \fi D \else E \fi", flags) == " A  C  D "
    # A flag the macro file does not declare is left for the caller to strip,
    # rather than guessed at in either direction.
    out = m._resolve_conditionals(r"x \ifUnknown y \fi z", flags)
    assert r"\ifUnknown" in out


def test_the_split_rule_verdict_in_the_pdf_follows_its_flag():
    """The new split rule is the one place the manuscript reports a comparison
    whose favourable reading is circular. Both branches are written, so the
    rendered page must carry exactly the one the flag selects -- and when the
    flag is false the page must not contain the sentence calling the
    fingerprint rule the harder regime.
    """
    import re
    import subprocess

    root = Path(__file__).resolve().parents[1] / "paper"
    mac = root / "generated" / "macros.tex"
    # The split-rule passage moved into the Supporting Information, so the
    # verdict is rendered in si.pdf rather than main.pdf. Both are searched:
    # the claim has to appear in the built paper, and which of the two PDFs
    # carries it is an editorial matter, not a correctness one.
    pdfs = [q for q in (root / "main.pdf", root / "si.pdf") if q.exists()]
    if not mac.exists() or not pdfs:
        pytest.skip("paper has not been built")
    text = mac.read_text()
    if r"\newif\ifSplitRuleSurvives" not in text:
        pytest.skip("split-rule macros not generated")
    survives = r"\SplitRuleSurvivestrue" in text

    out = ""
    for q in pdfs:
        try:
            out += subprocess.run(["pdftotext", str(q), "-"],
                                  capture_output=True, text=True,
                                  timeout=180).stdout
        except (FileNotFoundError, subprocess.TimeoutExpired):  # pragma: no cover
            pytest.skip("pdftotext unavailable")
    flat = re.sub(r"\s+", " ", out)

    harder = "is the harder regime of the two on these datasets"
    disclaim = "we do not claim the fingerprint rule is the harder regime"
    if survives:
        assert harder in flat, "flag is true but the page does not say so"
        assert disclaim not in flat
    else:
        assert disclaim in flat, "flag is false but the page omits the retraction"
        assert harder not in flat, (
            "the page claims the fingerprint rule is harder while the "
            "independent measure does not support it")
    # Either way the circularity must be stated before the number is read.
    assert "That comparison is circular and we do not report it as a result" \
        in flat


def test_every_conditional_in_the_body_is_closed():
    """An unterminated \\if is a latent truncation of the whole paper.

    Found 2026-12-21, pre-existing: `\\ifHasCrossedTie` in the crossed-design
    section opened and never closed. LaTeX only *warns* -- "(\\end occurred when
    \\iftrue was incomplete)" -- and the PDF came out right, because the flag
    was true and TeX simply ran the body. Had the flag ever been false, TeX
    would have skipped forward looking for the matching \\fi, failed to find
    one, and swallowed every remaining section. The arm that sets the flag is
    optional, so that was one re-run away.

    The macro checker cannot see this: it reads the log for *undefined* control
    sequences, and an unbalanced conditional defines nothing.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    tok = re.compile(r"\\(if[A-Za-z]*|else|fi)(?![A-Za-z])")
    problems = []
    for name in ("body.tex", "abstract.tex"):
        path = root / name
        if not path.exists():
            continue
        stack = []
        for ln, raw in enumerate(path.read_text().split("\n"), 1):
            line = re.sub(r"(?<!\\)%.*", "", raw)
            for m in tok.finditer(line):
                k = m.group(1)
                if k == "fi":
                    if stack:
                        stack.pop()
                    else:
                        problems.append(f"{name}:{ln} \\fi with nothing open")
                elif k == "else":
                    if not stack:
                        problems.append(f"{name}:{ln} \\else with nothing open")
                else:
                    stack.append((k, ln))
        problems += [f"{name}:{ln} \\{k} is never closed" for k, ln in stack]
    assert not problems, "unbalanced conditionals:\n  " + "\n  ".join(problems)


def test_the_build_log_reports_no_incomplete_conditional():
    """The same defect, caught from the other side. The test above reads the
    source; this reads what TeX actually did with it, so a conditional opened
    inside an \\input generated table is caught too."""
    log = Path(__file__).resolve().parents[1] / "paper" / "main.log"
    if not log.exists():
        pytest.skip("paper has not been built")
    text = log.read_text(errors="replace")
    bad = [l for l in text.split("\n") if "was incomplete" in l]
    assert not bad, "LaTeX reported an incomplete conditional:\n  " + \
        "\n  ".join(bad)


def test_the_live_abstract_states_the_significance_claim_once():
    """Regression for the real instance: both branches shipped at once.

    Retargeted 2026-12-19, and again 2026-12-23. The abstract was rewritten
    to carry all four beats of the argument, and in making room the
    gate-stability sentence this test last guarded was cut -- it survives in
    the body. The failure mode itself (a conditional whose branches both reach
    the page, or whose claim ships when its flag is false) is unchanged, so
    the test follows the abstract to the two conditionals that are live in it
    now: the attention result under ``HasAttention`` and the void verdict
    under ``MmpVoid``. Each claim must appear exactly when its flag is set and
    not otherwise.

    The gate hedge is still checked, conditionally: if a future edit restores
    that sentence, the one-branch rule applies to it again.
    """
    root = Path(__file__).resolve().parents[1] / "paper"
    if not (root / "generated" / "macros.tex").exists():
        pytest.skip("paper macros not generated")
    # Whitespace-normalised: render() hard-wraps, so the hedge can straddle a
    # line break. Matching the raw string made this test fail for a reason
    # (a word trimmed earlier in the abstract moved the wrap) that has nothing
    # to do with the failure mode it guards.
    text = _abstract_mod().render()
    flat = " ".join(text.split())
    # "cannot *yet* power" was retired on 2026-12-20: the design that would
    # have powered it -- the cross-backbone extension -- has since run, and
    # improved 0 of 29 cells. "Yet" promised a settling that has happened and
    # gone the other way, so the hedge no longer offers one.
    macros = (root / "generated" / "macros.tex").read_text()

    # The gate hedge, only while the abstract still makes that claim.
    hedge = "a direction this design cannot power"
    significant = "\\GateStabilitySignificanttrue" in macros
    if "Restricting to molecules whose key" in flat:
        assert flat.count(hedge) == (0 if significant else 1), text

    # The two conditionals the abstract carries now. A claim that ships while
    # its flag is false is the same defect in a new place.
    # The needle tracks the claim, not a particular wording: it was updated when
    # the sentence was fixed from "its attention locates their own planted key",
    # which pinned a number disagreement into the abstract.
    # Retargeted again 2026-12-27. The abstract was rewritten around the three
    # questions and the attention sentence moved to the body, so the flag this
    # test followed is no longer live in it. The failure mode is unchanged -- a
    # claim that ships while its flag is false -- so the test follows the
    # abstract to the conditionals that are live now.
    # Retargeted 2026-12-27 again: the abstract was rewritten to lead with the
    # problem rather than with the paper's own vocabulary, and the void verdict
    # it used to state conditionally is no longer one of its claims. Only the
    # model-blind sentence remains conditional, so that is what is guarded.
    for flag, needle in (("HasModelBlindFloor",
                          "without consulting the trained models"),):
        on = f"\\{flag}true" in macros
        assert flat.count(needle) == (1 if on else 0), (flag, on, text)

    # The rule that a p-value is always stated was RETIRED on 2026-12-27, and
    # inverted. The abstract used to quote the transfer test's one-tailed p,
    # which is computed over 120 arms as though they were independent. They are
    # 4 datasets x 5 backbones x 6 attributors; permuting whole datasets gives
    # p = 0.375, and with 4 datasets the smallest attainable p is 0.042, so that
    # number cannot be reached at the dataset level by any arrangement of the
    # data (results/transfer_clustering.json). Quoting it in the abstract
    # asserted a precision the design does not have, so the abstract now states
    # the effect without it. This guards the replacement: the registered p must
    # not come back to the abstract without the clustered caveat beside it.
    _m = re.search(r"\\newcommand\{\\transferP\}\{([^}]*)\}", macros)
    registered_p = _m.group(1) if _m else None
    if registered_p:
        assert registered_p not in flat, (
            "the abstract quotes the registered transfer p-value, which assumes "
            "the 120 arms are independent; see results/transfer_clustering.json")


def test_the_readmes_checkpoint_counts_match_the_committed_tree():
    """Both READMEs quote hand-typed checkpoint counts; keep them honest.

    These numbers went stale once already. ``MANIFEST.json`` itself listed 35
    checkpoints while 438 were committed, because the manifest had been
    generated inside a single run directory and copied in rather than
    regenerated over the committed tree, and the two READMEs quoted the stale
    figure (22 and 35 models, 68 ``.pt`` files, 7.7 MB) long after the tree had
    grown to 839 files and 410 MB. Nothing in the build reads these counts, so
    only a test keeps them true.
    """
    import json
    import re

    root = Path(__file__).resolve().parents[1]
    ckpts = root / "results" / "artifacts" / "checkpoints"
    if not ckpts.is_dir():
        pytest.skip("no committed checkpoints in this tree")

    pts = list(ckpts.rglob("*.pt"))
    final = [p for p in pts if not p.stem.endswith("_early")]
    n_all, n_final, n_early = len(pts), len(final), len(pts) - len(final)
    megabytes = round(sum(p.stat().st_size for p in pts) / 1024 ** 2)

    manifest = json.loads(
        (ckpts / "MANIFEST.json").read_text().replace("NaN", "null"))
    assert len(manifest) == n_final, (
        f"MANIFEST.json lists {len(manifest)} checkpoints but {n_final} final "
        "checkpoints are committed. Re-run "
        "`python -m molsanity.models.checkpoint_manifest` from results/.")
    n_datasets = len({r["dataset"] for r in manifest})

    top = (root / "README.md").read_text()
    assert re.search(rf"\b{n_final} models\b", top), (
        f"README.md does not say '{n_final} models'; the committed tree holds "
        f"that many final checkpoints")
    assert re.search(rf"\b{n_datasets} datasets\b", top), (
        f"README.md does not say '{n_datasets} datasets'")
    assert re.search(rf"\b{n_all} `\.pt` files\b", top), (
        f"README.md does not say '{n_all} `.pt` files'")

    paper = (root / "paper" / "README.md").read_text()
    assert re.search(rf"\b{n_all} `\.pt` files\b", paper), (
        f"paper/README.md does not say '{n_all} `.pt` files'")
    assert re.search(rf"\b{n_final} final\b", paper), (
        f"paper/README.md does not say '{n_final} final'")
    assert re.search(rf"\b{n_early} `_early` intermediates\b", paper), (
        f"paper/README.md does not say '{n_early} `_early` intermediates'")
    assert re.search(rf"\b{megabytes} MB total\b", paper), (
        f"paper/README.md does not say '{megabytes} MB total'")


def test_every_manifest_path_resolves_to_a_committed_checkpoint():
    """paper/README.md promises this to reviewers; hold it to the promise."""
    import json

    root = Path(__file__).resolve().parents[1]
    results = root / "results"
    manifest = results / "artifacts" / "checkpoints" / "MANIFEST.json"
    if not manifest.is_file():
        pytest.skip("no committed checkpoint manifest in this tree")
    rows = json.loads(manifest.read_text().replace("NaN", "null"))
    missing = [r["path"] for r in rows if not (results / r["path"]).is_file()]
    assert not missing, (
        f"{len(missing)} manifest paths do not resolve, e.g. {missing[:3]}")


def test_the_flagship_tables_ties_are_marked_and_counted():
    """Bold in Table 1 must not read as a ranking the seeds do not support.

    Every value in the ground-truth table is a mean over the arm's seeds and
    the table bolds a leader in every dataset x split block. On most blocks
    that leader is ahead of its runner-up by less than the larger of their two
    across-seed standard deviations, so bold alone reports an ordering that
    Section 'Separating the attributor from the backbone' spends itself
    arguing against. Those values carry a dagger, the caption quotes how many,
    and both come from one call to ``tier1_rows`` -- this checks the generated
    files actually agree with it.
    """
    import re
    import sys

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "paper" / "figs"))
    gen = root / "paper" / "generated"
    if not (gen / "macros.tex").is_file():
        pytest.skip("tables have not been generated in this tree")
    make_tables = pytest.importorskip("make_tables")

    _, _, best, tied, counts, _inert, _odd = make_tables.tier1_rows()
    macros = (gen / "macros.tex").read_text()

    def macro(name):
        m = re.search(r"\\newcommand\{\\" + name + r"\}\{([^}]*)\}", macros)
        assert m, f"{name} is not generated"
        return m.group(1)

    for metric, short in (("gt_auroc", "Gt"), ("occ_spearman", "Occ")):
        n_tied, n_blocks = counts[metric]
        assert macro(f"tierOneNTied{short}") == str(n_tied)
        assert macro(f"tierOneNBlocks{short}") == str(n_blocks)
        assert n_tied <= n_blocks
        # A tie is a subset of the bolded winners, never a value that is not
        # bolded at all -- a dagger on an unbolded cell would mark nothing.
        assert tied[metric] <= best[metric], \
            f"{metric}: a tie was recorded on a value that is not bolded"

    parts = sorted(gen.glob("tab_tier1*.tex"))
    assert parts, "no tier-1 table was generated"
    daggers = sum(len(re.findall(r"\\textsuperscript\{\\dag\}", p.read_text()))
                  for p in parts)
    in_caption = sum(
        len(re.findall(r"\\textsuperscript\{\\dag\}",
                       re.search(r"\\caption\{.*?\n\\label", p.read_text(),
                                 re.S).group(0)))
        for p in parts if re.search(r"\\caption\{.*?\n\\label",
                                    p.read_text(), re.S))
    expected = counts["gt_auroc"][0] + counts["occ_spearman"][0]
    assert daggers - in_caption == expected, (
        f"{daggers - in_caption} daggers in the table body against "
        f"{expected} ties counted; the caption and the marks disagree")


def test_a_tied_leader_really_is_within_the_across_seed_spread():
    """The rule itself, checked against the data rather than against itself."""
    import sys

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "paper" / "figs"))
    make_tables = pytest.importorskip("make_tables")

    _, blocks, _, tied, _, inert, odd = make_tables.tier1_rows()
    checked = 0
    for metric in ("gt_auroc", "occ_spearman"):
        for (dataset, _split), block in blocks.items():
            # Blocks the table does not compare are not compared here either:
            # occlusion on a dataset the operator cannot move, and arms that
            # audited a different molecule sample. Both exclusions are measured
            # and are tested in tests/test_occlusion_inertness.py.
            if metric == "occ_spearman" and dataset in inert:
                continue
            v = [r for r in block
                 if (r["dataset"], r["backbone"], r["attributor"],
                     r["split"]) not in odd]
            vv = sorted((r for r in v if r.get(metric) is not None),
                        key=lambda r: r[metric], reverse=True)
            if len(vv) < 2:
                continue
            winner, runner = vv[0], vv[1]
            sd = max(winner.get(f"{metric}_sd") or 0.0,
                     runner.get(f"{metric}_sd") or 0.0)
            margin = winner[metric] - runner[metric]
            if id(winner) in tied[metric]:
                assert margin < sd, (
                    f"{metric}: marked tied but leads by {margin} against "
                    f"an across-seed sd of {sd}")
            else:
                assert margin >= sd, (
                    f"{metric}: not marked tied but leads by {margin} "
                    f"against an across-seed sd of {sd}")
            checked += 1
    assert checked, "no blocks were comparable; the rule was never exercised"


def test_the_lead_figures_scatters_carry_the_across_seed_spread():
    """Reviewer 2: panels (a) and (b) average over seeds with no error bars.

    Each point in those panels is a cell mean over several seeds, and the
    spread between them is large enough to change how the panel reads, so the
    bars are part of the claim rather than decoration. The property pinned
    here is that both panels draw them and that their extents are the
    across-seed standard deviations the data carry, not an arbitrary constant.
    """
    import sys

    pytest.importorskip("matplotlib")
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "paper" / "figs"))
    F = pytest.importorskip("make_figures")

    import matplotlib.pyplot as plt

    calls = []
    real = plt.Axes.errorbar

    def errorbar(self, *a, **kw):
        calls.append((self, kw))
        return real(self, *a, **kw)

    monkey = pytest.MonkeyPatch()
    try:
        monkey.setattr(plt.Axes, "errorbar", errorbar)
        out = root / "paper" / "figs" / "_errorbar_probe.pdf"
        F.fig_lead(out)
    finally:
        monkey.undo()
        for suffix in (".pdf", ".eps", ".png", ".svg"):
            p = out.with_suffix(suffix)
            if p.exists():
                p.unlink()

    if not calls:
        pytest.skip("fig_lead skipped: too few paired molecular cells")
    axes = {id(ax) for ax, _ in calls}
    assert len(axes) == 2, (
        f"error bars drawn on {len(axes)} panels; (a) and (b) both average "
        f"over seeds and both need them")
    drawn = [v for _ax, kw in calls
             for key in ("xerr", "yerr") for v in kw[key]]
    assert drawn, "errorbar was called with no extents"
    assert any(v > 0 for v in drawn), (
        "every error bar has zero length; the seed spread is not reaching "
        "the figure")
    assert all(v >= 0 for v in drawn), "an error bar has a negative extent"

    # The extents must be the sds the data carry, not a fixed value.
    import msdata as D
    sds = {round(r[f"{f}_sd"], 10)
           for r in F.CLS if r["dataset"] in D.MOLECULAR_GT
           for f in ("gt_auroc", "occ_spearman")
           if r.get(f"{f}_sd") is not None}
    assert {round(v, 10) for v in drawn} <= sds | {0.0}, (
        "an error bar extent is not an across-seed standard deviation of the "
        "cell it belongs to")


def test_the_related_work_table_is_named_after_the_method():
    """Reviewer 2: the caption said "the audit" where it meant MolSanity."""
    import re

    root = Path(__file__).resolve().parents[1]
    gen = root / "paper" / "generated" / "tab_related.tex"
    if not gen.exists():
        pytest.skip("paper tables not generated")
    caption = re.search(r"\\caption\{(.*?)\}\s*\n\\label\{tab:related\}",
                        gen.read_text(), re.S)
    assert caption, "tab_related has no caption to check"
    text = caption.group(1)
    assert "MolSanity" in text, (
        "the related-work caption must name the method, not call it "
        "'the audit'")
    assert "the audit sits" not in text, (
        "the pre-review wording is back in the related-work caption")


def test_a_table_split_across_floats_keeps_one_number():
    """Reviewer 2: combine the parts of a split table under one number.

    A table whose rows do not fit on a page is emitted as several floats.
    Without \\ContinuedFloat LaTeX numbers each one separately, so a reader
    cross-referencing "Table 6" finds four unrelated tables. Every
    continuation part must carry it; the first must not.
    """
    import re

    root = Path(__file__).resolve().parents[1]
    gen = root / "paper" / "generated"
    if not gen.exists():
        pytest.skip("paper tables not generated")

    families: dict[str, list[Path]] = {}
    for f in sorted(gen.glob("tab_*_[0-9].tex")):
        families.setdefault(f.stem.rsplit("_", 1)[0], []).append(f)
    families = {k: v for k, v in families.items() if len(v) > 1}
    if not families:
        pytest.skip("no table is currently split across floats")

    for stem, parts in families.items():
        parts.sort(key=lambda p: int(p.stem.rsplit("_", 1)[1]))
        first, rest = parts[0], parts[1:]
        assert "\\ContinuedFloat" not in first.read_text(), (
            f"{first.name} is the first part of {stem} and must not be "
            f"continued from anything")
        for p in rest:
            assert "\\ContinuedFloat" in p.read_text(), (
                f"{p.name} would be numbered as a table of its own; the "
                f"parts of {stem} are one table")
        # And exactly one of them defines the number everything refers to.
        labels = [len(re.findall(r"\\label\{", p.read_text())) for p in parts]
        assert labels[0] == 1, f"{first.name} carries no label to refer to"


def test_the_rendered_abstract_fits_the_journal_word_limit():
    """JCIM caps the abstract at 250 words, and the limit is enforced on the
    pasted plain text, not on the LaTeX source.

    Counted on ``make_submission_abstract.render()`` -- the exact string that
    goes into the submission form, with every macro already expanded to its
    value -- because the source counts fewer words than the form does: one
    ``\\nGateMolecules{}`` is one token in the .tex and one number in the form,
    but a stray ``---`` renders as a token of its own and a journal's counter
    will bill for it. The abstract has been over this limit before, and the
    only reason it is not a recurring edit is that the count is asserted here.
    """
    words = _abstract_mod().render().split()
    assert len(words) <= 250, (
        f"the rendered abstract is {len(words)} words, over the 250-word "
        f"limit; trim paper/abstract.tex rather than raising this number")
    # Also guard the floor: a macro block that silently fails to expand would
    # shorten the abstract rather than lengthen it, and would pass a bare
    # upper bound.
    assert len(words) > 200


# --------------------------------------------------------------------------- #
# Claims the generated macros could have falsified, but which were hand-typed
# --------------------------------------------------------------------------- #
def test_the_coverage_sentence_reads_its_verdict_off_the_ledger():
    """"none failed, none skipped" sat next to the two macros that measure it.

    Both were 0, so the sentence was true -- and would have stayed word for
    word identical on the first sweep where it was not. The completion verdict
    is now a flag and the two counts are macros, so a failure changes the
    sentence instead of hiding behind it.
    """
    import re
    root = Path(__file__).resolve().parents[1] / "paper"
    body = (root / "body.tex").read_text()
    para = body.split("\\paragraph{Coverage, and what it does not support}", 1)
    assert len(para) == 2, "the Coverage paragraph was renamed"
    para = para[1].split("\\paragraph", 1)[0]

    assert "none failed" not in para and "none skipped" not in para, \
        "the hand-typed completion claim is back in the Coverage paragraph"
    for macro in ("\\nFailed{}", "\\nSkipped{}", "\\ifSweepComplete"):
        assert macro in para, f"the Coverage paragraph no longer uses {macro}"

    macros = (root / "generated" / "macros.tex").read_text()
    assert "\\newif\\ifSweepComplete" in macros, \
        "make_tables.py no longer emits the SweepComplete flag"


def test_the_sweep_complete_flag_agrees_with_the_two_counts():
    import re
    root = Path(__file__).resolve().parents[1] / "paper" / "generated"
    macros = (root / "macros.tex").read_text()

    def count(name):
        m = re.search(r"\\newcommand\{\\" + name + r"\}\{(\d+)\}", macros)
        assert m, f"{name} is not generated"
        return int(m.group(1))

    on = "\\SweepCompletetrue" in macros
    assert on == (count("nFailed") == 0 and count("nSkipped") == 0), (
        "SweepComplete disagrees with nFailed/nSkipped — the flag and the "
        "counts come from the same ledger and cannot differ")


def test_the_transcription_claim_has_no_exception_left_to_disclose():
    """The disclosed exception outlived the measurement it disclosed.

    The data-availability statement excepted "the GPU-versus-CPU drift quoted
    under Device policy, which was measured once off-pipeline". This revision
    does not make that measurement: the Supporting Information says in as many
    words that GPU-against-CPU agreement was not measured and no claim is made
    about it. The two documents contradicted each other, and the main text was
    the stale one. The drift values are gone from the prose, so the rule now
    stands unqualified -- and this test fails if either the exception or a
    hand-typed drift value comes back.
    """
    import re
    root = Path(__file__).resolve().parents[1] / "paper"
    body = (root / "body.tex").read_text()
    si = (root / "si_body.tex").read_text()

    m = re.search(r"no statistic in this manuscript is transcribed by hand[^.]*",
                  body)
    assert m, "the data-availability statement lost the transcription claim"
    assert "exception" not in m.group(0), (
        "the transcription claim discloses an exception again; if a value is "
        "genuinely hand-typed, say so, and make the Supporting Information "
        "agree")

    for doc, name in ((body, "body.tex"), (si, "si_body.tex")):
        for lit in ("0.003", "0.012"):
            assert lit not in doc, (
                f"{name} quotes {lit}, the off-pipeline GPU-versus-CPU drift "
                "this revision does not measure")

    assert "GPU-versus-CPU drift" not in body, (
        "the main text quotes a drift the Supporting Information says was "
        "not measured")


def test_the_per_seed_section_says_it_is_the_headline_test():
    """R1.5 asked for the selection test per seed. It was run, and reported --
    but the section never said it was the same test, so a reader checking the
    response against the paper had to infer it. REVIEWS.md meanwhile carried
    the comment as OPEN for most of a day after the re-run landed.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    body = (root / "body.tex").read_text()
    sec = body.split("\\label{sec:perseed}", 1)
    assert len(sec) == 2, "the per-seed subsection lost its label"
    sec = sec[1].split("\\subsection", 1)[0]

    assert "headline selection test" in sec, (
        "the per-seed section no longer identifies itself as the headline "
        "test asked per checkpoint")
    # The detailed selection analysis moved to the Supporting Information, so
    # this pointer is \siref rather than a same-document \ref. Either form
    # satisfies the requirement, which is that the section send the reader to
    # the test it re-asks.
    assert ("\\ref{sec:selection}" in sec
            or "\\siref{sec:selection}" in sec), \
        "the per-seed section should point at the test it re-asks"
    assert "\\ifSeedRateMatchesPooled" in sec, \
        "the rate comparison is asserted rather than branched on"
    for macro in ("\\pctSeedMismatch{}", "\\pctPooledMismatch{}"):
        assert macro in sec, f"the per-seed section no longer quotes {macro}"


def test_the_rate_comparison_flag_follows_the_two_rates():
    import re

    gen = Path(__file__).resolve().parents[1] / "paper" / "generated"
    macros = (gen / "macros.tex").read_text()

    def val(name):
        m = re.search(r"\\newcommand\{\\" + name + r"\}\{([^}]*)\}", macros)
        assert m, f"{name} is not generated"
        return m.group(1)

    on = "\\SeedRateMatchesPooledtrue" in macros
    seed_pct, pooled_pct = val("pctSeedMismatch"), val("pctPooledMismatch")
    if on:
        assert seed_pct == pooled_pct, (
            "SeedRateMatchesPooled is set but the two percentages differ "
            f"({seed_pct} vs {pooled_pct}); the flag compares exact ratios, "
            "so a disagreement here means one of them is mis-rounded")
    # The ratio test itself, from the counts rather than the rounded percents.
    exact = (int(val("nSelMismatch")) * int(val("nSeedSelections"))
             == int(val("nSeedMismatch")) * int(val("nSelectionTests")))
    assert on == exact, (
        "the flag disagrees with the ratio it is supposed to report")


def test_reviews_does_not_call_the_per_seed_rerun_unrun():
    """The row said "still not run per seed" for 15 hours after it was run."""
    import re

    reviews = (Path(__file__).resolve().parents[1] / "paper"
               / "REVIEWS.md").read_text()
    # The first sentinel is the old row's own opening sentence. The bare
    # phrase "still not run per seed" survives deliberately, inside quotation
    # marks, as the record of what this row used to say.
    for stale in ("`\\nSelectionTests`), still not run per seed",
                  "it is queued behind the fourth seeds",
                  "`configs/selection.yaml` is that re-run; it is in progress"):
        assert stale not in reviews, (
            f"REVIEWS.md is back to describing the per-seed re-run as pending: "
            f"{stale!r}")
    row = reviews.split("### R1.5", 1)
    assert len(row) == 2, "the R1.5 row was renamed"
    row = row[1].split("\n### ", 1)[0]
    assert "**PARTLY**" in row, "R1.5's verdict changed without this test"
    assert "results/artifacts/selection/" in row, \
        "the R1.5 row should name the root that holds the per-seed records"


def test_neither_document_has_an_undefined_cross_reference():
    """Both built PDFs must resolve every reference they make.

    This exists because of a mistake made while splitting the Supporting
    Information out of the manuscript. The split left 64 dangling references in
    the manuscript and 31 in the SI, and they were reported as zero for several
    builds, because the pattern used to count them was ``Reference X
    undefined`` while LaTeX actually writes ``Reference `X' on page N
    undefined``. The words are not adjacent, so the count was always zero and
    the build looked clean while the PDF typeset '??'.

    The pattern below is the one the Makefile's own archive check uses. Both
    logs are read: a reference that dangles only in the SI is still a reference
    that dangles.
    """
    import re

    root = Path(__file__).resolve().parents[1] / "paper"
    logs = [p for p in (root / "main.log", root / "si.log") if p.exists()]
    if not logs:
        pytest.skip("paper has not been built")
    bad = {}
    for log in logs:
        text = log.read_text(errors="replace")
        names = re.findall(r"Reference `([^']+)' on page [0-9]+ undefined",
                           text)
        # The generic form too, in case a future LaTeX drops the page clause.
        names += re.findall(r"LaTeX Warning: Reference `([^']+)' undefined",
                            text)
        if names:
            bad[log.name] = sorted(set(names))
    assert not bad, (
        f"undefined cross-references in the built documents: {bad}. "
        "LaTeX typesets these as '??'.")


def test_the_ai_disclosure_describes_what_was_actually_done():
    """The disclosure must not understate the assistant's role.

    An earlier version said the assistant "was not used to generate, select or
    interpret results" and mentioned manuscript preparation only in passing.
    That reads as though the text were written by hand with the assistant
    confined to tooling, which is not what happened: it drafted manuscript and
    Supporting Information prose, wrote most of the analysis code, built the
    figures, and proposed analyses. The claim worth making, and the one that is
    true, is narrower: no reported quantity was supplied by the assistant,
    because every quantity is computed by released code from committed
    artifacts.
    """
    body = (Path(__file__).resolve().parents[1] / "paper" / "body.tex").read_text(
        encoding="utf-8")
    i = body.find(r"\paragraph{Generative AI disclosure}")
    assert i != -1, "the manuscript has no generative AI disclosure"
    # The disclosure runs to several paragraphs now, so read to the next
    # sectioning command rather than to the first blank line.
    para = body[i:body.index(r"\section", i)]

    assert "not used to generate, select or interpret results" not in para, (
        "the disclosure has reverted to the wording that understates the "
        "assistant's role in drafting the manuscript and proposing analyses")

    lowered = " ".join(para.split()).lower()
    for phrase, why in (
            ("claude code", "ACS asks which tool was used, by name"),
            ("chatgpt", "the second tool used must be named too"),
            ("drafting and revision of the manuscript",
             "the assistant drafted manuscript prose"),
            ("proposals for analyses and interpretations",
             "the assistant proposed analyses"),
            ("take responsibility for the scientific reasoning",
             "the authors must accept responsibility"),
    ):
        assert phrase in lowered, f"disclosure is missing {phrase!r}: {why}"

    # The one exculpatory claim the paper does make has to stay tied to the
    # reproducibility section that backs it.
    assert "sec:repro" in para, (
        "the disclosure claims every value is computed from committed "
        "artifacts; it must point at the section that documents that")


def test_the_revision_tag_check_detects_a_tag_that_predates_the_results():
    """A stale reproducibility tag must be visible in the built manuscript.

    The first version of this check counted artifact *arm directories* present
    in the tag's tree. That passed at 16 of 16 while the tag was already stale:
    the AlkaneCarbonyl measurement changed results/baseline_floor.json and
    results/key_taxonomy.json without creating a new arm directory, so the
    count could not move and the manuscript kept asserting that the tag held
    the state behind its numbers. The check now diffs the paths that feed
    results, and this test pins that it is the content check and not the arm
    count that drives the claim.
    """
    macros = (Path(__file__).resolve().parents[1] / "paper" / "generated"
              / "macros.tex")
    if not macros.exists():
        pytest.skip("macros have not been generated")
    text = macros.read_text(encoding="utf-8")
    if r"\HasRevisionTagtrue" not in text:
        pytest.skip("no revision tag in this clone")

    assert (r"\HasRevisionTagStaletrue" in text
            or r"\HasRevisionTagStalefalse" in text), (
        "the revision-tag block must emit a content-staleness flag; an "
        "arm-directory count cannot see a result file that changed in place")

    body = (Path(__file__).resolve().parents[1] / "paper" / "body.tex").read_text(
        encoding="utf-8")
    assert r"\ifHasRevisionTagStale" in body, (
        "the manuscript must branch on the staleness flag rather than assert "
        "that the tag is current")

    # When the flag is true the manuscript has to say so in words a reader
    # would notice, not merely stop making the positive claim.
    if r"\HasRevisionTagStaletrue" in text:
        i = body.find(r"\ifHasRevisionTagStale")
        branch = body[i:body.find(r"\else", i)]
        assert "not" in branch and "draft" in branch, (
            "with the tag stale, the availability section must say the tag is "
            "not the state behind the numbers and that this copy is a draft")



def test_no_generator_input_lives_under_a_gitignored_path():
    """Everything the macro generator reads has to be in the repository.

    Building the release tag in a clean clone failed on an undefined
    \\dirArmResidual: make_tables.py read four values from
    data/CrippenLogP/provenance.json, data/ is gitignored because it holds
    caches that are rebuilt rather than shipped, and the clone therefore had no
    file to read. The working tree had one, so nothing in the suite noticed.

    Checking macro names used against macro names emitted does not catch this,
    because the prose that uses them sits inside conditionals that are false
    when the input is missing, and plenty of legitimate macros are only ever
    expanded under a true flag. The precise statement is the one below: a path
    the generator opens must not be ignored.
    """
    root = Path(__file__).resolve().parents[1]
    gen = root / "paper" / "figs" / "make_tables.py"
    src = gen.read_text(encoding="utf-8")

    # Each literal D.REPO / "a" / "b" expression, with the position it sits at,
    # so an excuse can be tied to the same code site rather than to any file in
    # results/ that happens to share a name.
    found = []
    for m in re.finditer(r'D\.REPO((?:\s*/\s*"[^"]+")+)', src):
        parts = re.findall(r'"([^"]+)"', m.group(1))
        found.append((m.start(), parts, root.joinpath(*parts)))

    assert found, "no generator inputs found; the pattern this test scans for changed"

    existing = [(pos, parts, q) for pos, parts, q in found if q.exists()]
    if not existing:
        pytest.skip("no generator inputs present in this checkout")

    # Relative paths in, relative paths out. Passing absolute paths makes git
    # echo absolute paths, and comparing those against relative ones silently
    # matches nothing, which is how the first version of this test passed with
    # the bug still present.
    rels = [str(q.relative_to(root)) for _, _, q in existing]
    proc = subprocess.run(
        ["git", "check-ignore", "--no-index", *rels],
        cwd=root, capture_output=True, text=True)
    ignored = {line.strip() for line in proc.stdout.splitlines() if line.strip()}
    assert ignored or proc.returncode == 1, (
        f"git check-ignore failed: {proc.stderr.strip()[:200]}")

    unexcused = []
    for pos, parts, q in existing:
        rel = str(q.relative_to(root))
        if rel not in ignored:
            continue
        # Excused only when the SAME code site prefers a tracked path first:
        # the generator reads results/<name> and falls back to the ignored one.
        window = src[max(0, pos - 500):pos]
        alts = re.findall(r'D\.REPO\s*/\s*"results"\s*/\s*"([^"]+)"', window)
        if not any((root / "results" / a).exists() for a in alts):
            unexcused.append(rel)

    assert not unexcused, (
        "the macro generator reads these paths, git ignores them, and no "
        "tracked alternative is read first at the same place in the code, so "
        "a clean checkout cannot build the manuscript: " + ", ".join(unexcused))


def test_recovered_checkpoint_keys_hold_no_contradiction():
    """No two checkpoints may be assigned the same configuration.

    One (dataset, backbone, split, seed) names exactly one trained model. The
    first version of the recovery joined the checkpoint manifest to the audit
    records on accuracy, checked only that the accuracy was unique among the
    candidates, and reported 36 recoveries -- 14 of which assigned the same
    split and seed to two different checkpoints. Those were contradictions
    printed as results, and the paper now quotes this file's counts, so the
    property needs pinning rather than remembering.
    """
    path = Path(__file__).resolve().parents[1] / "results" / "checkpoint_keys.json"
    if not path.exists():
        pytest.skip("checkpoint key recovery has not been run")

    import json as _json
    data = _json.loads(path.read_text())

    seen = {}
    clashes = []
    for r in data["recovered"]:
        key = (r["dataset"], r["backbone"], r["split"], r["seed"])
        if key in seen:
            clashes.append((key, seen[key], r["checkpoint"]))
        seen[key] = r["checkpoint"]

    assert not clashes, (
        "two checkpoints were assigned the same configuration, and one "
        "configuration names one model: "
        + "; ".join(f"{k} claimed by {a} and {b}" for k, a, b in clashes[:4]))

    # A recovered entry must carry the evidence it was recovered from, so the
    # count the manuscript quotes can be checked rather than taken on trust.
    for r in data["recovered"]:
        assert r.get("matched_on"), f"{r['checkpoint']} records no basis"
        assert r.get("audit_accuracy") is not None, (
            f"{r['checkpoint']} records no accuracy to have matched on")

    # Ambiguous and unmatched entries must not carry an assignment.
    for r in data["ambiguous"] + data["unmatched"]:
        assert "split" not in r and "seed" not in r, (
            f"{r.get('checkpoint')} is reported as undetermined but carries "
            f"an assignment anyway")


def test_the_bond_to_atom_count_compares_bonds_with_atoms():
    """The bond-to-atom crossing must be computed from the bond score.

    The published version reported 6 pooled and 7 per-molecule cells as going
    "above chance on bonds and below chance on atoms". Both counts compared
    node_auroc_native with node_auroc_projected -- two atom scores -- and never
    touched edge_auroc. The true bond-to-atom count is 1 either way, and that
    cell's interval contains chance.

    Two atom scores can never answer a question about bonds against atoms, so
    this pins the comparison each macro is computed from.
    """
    root = Path(__file__).resolve().parents[1]
    art = root / "results" / "edge_attribution.json"
    if not art.exists():
        pytest.skip("the edge arm has not been run")

    import json as _json
    cells = _json.loads(art.read_text())["cells"]

    usable = [c for c in cells
              if c.get("edge_auroc") is not None
              and c.get("node_auroc_projected") is not None
              and (c.get("node_per_molecule_projected") or {}).get("median")
              is not None
              and (c.get("edge_per_molecule") or {}).get("median") is not None]
    assert usable, "no cell carries both a bond score and a projected atom score"

    bond_pool = [c for c in usable
                 if c["edge_auroc"] > 0.5 >= c["node_auroc_projected"]]
    bond_perm = [c for c in usable
                 if c["edge_per_molecule"]["median"] > 0.5
                 >= c["node_per_molecule_projected"]["median"]]

    macros = (root / "paper" / "generated" / "macros.tex").read_text()

    def macro(name):
        m = re.search(r"\\newcommand\{\\" + name + r"\}\{([^}]*)\}", macros)
        return m.group(1) if m else None

    for name, want in (("edgeNBondToAtomPooled", len(bond_pool)),
                       ("edgeNBondToAtomPerMolecule", len(bond_perm))):
        got = macro(name)
        assert got is not None, f"{name} is not emitted"
        assert got == str(want), (
            f"{name} is {got} but recomputing it from edge_auroc against "
            f"node_auroc_projected gives {want}; the macro is probably "
            f"comparing two atom scores again")

    # The prose must not describe the native-against-projected count as a
    # statement about bonds. Those macros exist and are legitimate, but the
    # sentence they sit in has to be about atom scoring, not about bonds.
    si = (root / "paper" / "si_body.tex").read_text()
    body = (root / "paper" / "body.tex").read_text()
    for doc, label in ((si, "si_body.tex"), (body, "body.tex")):
        for bad in (r"\edgeNCrossPooled", r"\edgeNCrossPerMolecule"):
            assert bad not in doc, (
                f"{label} still uses {bad}, the macro that conflated the two "
                f"comparisons")

    assert "costs the sign" not in si and "costs the sign" not in body, (
        "the claim that projection costs the sign rests on one crossing whose "
        "interval contains chance")


def test_the_protocol_illustration_uses_the_audit_criteria():
    """The figure that explains the protocol must run the protocol.

    Two faults are pinned here, both found by a reader recomputing the figure.

    The illustration used to zero node features itself and pass a molecule when
    the labelled-atom drop exceeded the rest-of-molecule drop. The audit passes
    on ``reliance = delta_gt / (|delta_gt| + |delta_complement|)`` above
    ``validity_gate.RELIANCE_THRESHOLD``. The two agree only while both drops
    are positive, so the figure could show a verdict the audit would not give.

    It also marked check 2 pass or fail at "under half the molecule is
    labelled". No threshold on labelled fraction exists anywhere in the
    analysis; the taxonomy records it as a measurement. That verdict was
    invented for the figure.
    """
    root = Path(__file__).resolve().parents[1]
    src = (root / "paper" / "figs" / "make_protocol_figure.py").read_text()

    assert "rationale_use" in src, (
        "the illustration no longer calls the audit's own reliance function")
    assert "RELIANCE_THRESHOLD" in src, (
        "the illustration does not read the gate's threshold")
    assert re.search(r"labelled_fraction.{0,20}<\s*0\.5", src) is None, (
        "the illustration is thresholding the labelled fraction again; the "
        "analysis has no such threshold")

    payload = root / "paper" / "generated" / "protocol_example.json"
    if not payload.exists():
        pytest.skip("the protocol example has not been generated")

    import json as _json
    pe = _json.loads(payload.read_text())

    for field in ("reliance", "reliance_threshold", "delta_gt",
                  "delta_complement", "uses_rationale"):
        assert field in pe, f"the example records no {field}"

    # The drawn verdict and the audit's own boolean must agree.
    assert (pe["reliance"] > pe["reliance_threshold"]) == pe["uses_rationale"], (
        "the figure's check-3 verdict disagrees with uses_rationale from the "
        "audit function")

    # The gate's constant, read from the module that applies it.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_vg_test", root / "scripts" / "validity_gate.py")
    vg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vg)
    assert pe["reliance_threshold"] == vg.RELIANCE_THRESHOLD, (
        f"the figure used {pe['reliance_threshold']} but the gate applies "
        f"{vg.RELIANCE_THRESHOLD}")

    # Check 4's threshold must be the sweep's, not the figure's.
    floor = root / "results" / "baseline_floor.json"
    if floor.exists() and pe.get("blind_answered_threshold") is not None:
        want = _json.loads(floor.read_text())["answered_by_baseline_threshold"]
        assert pe["blind_answered_threshold"] == want, (
            f"the figure used {pe['blind_answered_threshold']} but the "
            f"baseline sweep applies {want}")

    # The caption must not claim a pass on the check that has no threshold.
    caption = (root / "paper" / "body.tex").read_text()
    assert r"Check~2 passes" not in caption, (
        "the caption claims check 2 passes, but no threshold in the analysis "
        "issues that verdict")


def test_no_claim_that_a_partition_is_recoverable_from_a_filename_hash():
    """A hash does not invert, so that sentence was never true as written.

    Three places said a checkpoint's "training partition is recoverable from
    the hash in the file name". A reader cannot recover anything from a hash;
    what is possible is to rebuild a candidate configuration and check that it
    reproduces the hash, which is what scripts/verify_checkpoint_identity.py
    does and what the text now claims.

    The same artifact records a second thing the sentence got wrong: the hash
    covers the partition's indices, not the molecules they index, so two
    benchmarks of equal size split alike share a filename.
    """
    root = Path(__file__).resolve().parents[1]
    for rel in ("paper/body.tex", "paper/si_body.tex",
                "paper/figs/make_tables.py",
                "paper/figs/make_protocol_figure.py"):
        text = (root / rel).read_text()
        for phrase in ("recoverable from the hash",
                       "verifiable from the hash"):
            assert phrase not in text, (
                f"{rel} claims a partition is {phrase}; a hash does not "
                f"invert, so verify the configuration reproduces it instead")

    art = root / "results" / "checkpoint_identity.json"
    if not art.exists():
        pytest.skip("checkpoint identity verification has not been run")

    import json as _json
    data = _json.loads(art.read_text())

    # Every verified entry must name the configuration that reproduces it.
    for v in data["verified"]:
        for field in ("config", "config_form", "split", "seed",
                      "partition_digest", "config_hash"):
            assert v.get(field) is not None, (
                f"{v['checkpoint']} is called verified but records no {field}")

    # If the hash does not identify the dataset, the paper has to say so.
    body = (root / "paper" / "body.tex").read_text()
    if not data.get("hash_identifies_dataset"):
        assert "CkIdHashIdentifiesDataset" in body, (
            "the checkpoint hash collides across datasets and the manuscript "
            "does not branch on it")
        assert data["n_cross_dataset_collisions"] > 0, (
            "hash_identifies_dataset is false but no collision is recorded")


def test_the_main_text_does_not_narrate_this_study_s_own_history():
    """Experimental history belongs in the technical record, not the paper.

    The main text carried a running account of what earlier versions of the
    analysis had said and why each changed: a superseded crossed-design
    paragraph, three "an earlier version of this paragraph" clauses, and a
    sentence that opened by describing what peer review had objected to. All of
    it is true and none of it is a result. It now lives in the Supporting
    Information and in RESULTS.md.
    """
    root = Path(__file__).resolve().parents[1]
    body = (root / "paper" / "body.tex").read_text()

    banned = [
        ("an earlier version", "narrates what a previous draft said"),
        ("peer review", "discloses the review process"),
        ("we previously reported", "narrates a previous report"),
        ("in an earlier draft", "narrates a previous draft"),
    ]
    found = [(phrase, why) for phrase, why in banned
             if phrase in body.lower()]
    assert not found, (
        "the main text narrates its own history: "
        + "; ".join(f"{p!r} ({w})" for p, w in found))

    # The superseded material must still exist, in the Supporting Information,
    # rather than having been deleted outright.
    si = (root / "paper" / "si_body.tex").read_text()
    assert r"\label{sec:superseded}" in si, (
        "the superseded crossed-design material is not in the Supporting "
        "Information; it should be moved there, not dropped")
    assert r"\siref{sec:superseded}" in body, (
        "the main text does not point at the superseded material")


def test_the_rq2_answer_quotes_the_interval_the_analysis_supports():
    """The concluding answer must not contradict the analysis above it.

    The RQ2 interval was widened to the model-level cluster bootstrap in the
    body, and the "Answer to RQ2" paragraph went on quoting the narrower
    pair-level one and asserting that the gap exceeds what predictive quality
    accounts for. Both statements were in the same section, three pages apart.
    """
    root = Path(__file__).resolve().parents[1]
    body = (root / "paper" / "body.tex").read_text()

    i = body.index(r"\paragraph{Answer to RQ2}")
    j = body.index(r"\subsection{RQ3", i)
    answer = body[i:j]

    assert r"\mdepModelCiLo" in answer and r"\mdepModelCiHi" in answer, (
        "the RQ2 answer does not quote the model-level interval")
    assert r"\bbmMedianCiLo" not in answer, (
        "the RQ2 answer still quotes the pair-level interval, which the "
        "dependence analysis superseded")

    # The causal reading must stay withdrawn wherever it was asserted.
    for claim in ("by more than predictive quality",
                  "not attributable to accuracy or calibration"):
        assert claim not in answer, (
            f"the RQ2 answer reasserts a causal reading: {claim!r}")


def test_verified_checkpoints_are_not_described_as_covering_every_conclusion():
    """The verified set is two generated benchmarks, not the whole study.

    Rebuilding configurations and reproducing filename hashes verifies ten
    checkpoints. All ten are Benzene and SynthMotifs: they support the RQ1
    protocol illustration and the bond-level comparison, and not the trained
    models behind the matched RQ2 analysis. The text said "the checkpoints the
    conclusions in this paper rest on", which reads as all of them.
    """
    root = Path(__file__).resolve().parents[1]
    import json as _json
    blob = _json.loads(
        (root / "results" / "checkpoint_identity.json").read_text())

    datasets = {v["dataset"] for v in blob["verified"]}
    assert datasets, "no verified checkpoints recorded"

    body = (root / "paper" / "body.tex").read_text()
    assert "the checkpoints the conclusions in this paper rest on" not in body, (
        "the manuscript claims the verified set covers every conclusion")

    # The scope must be named, and the gap stated.
    assert r"\ckIdVerifiedDatasets" in body, (
        "the manuscript does not say which benchmarks the verified set covers")
    assert "does not cover" in body and r"\mdepNModels" in body, (
        "the manuscript does not state that the matched RQ2 models are "
        "outside the verified set")

    # And that scoping must be in the main text, where the claim is made.
    si = (root / "paper" / "si_body.tex").read_text()
    assert r"\ckIdVerifiedDatasets" not in si, (
        "the provenance scoping drifted into the Supporting Information; it "
        "belongs beside the reproducibility claim in the main text")


def test_no_mangled_possessives_from_escaped_apostrophes():
    r"""A backslash before an apostrophe is a LaTeX accent, not punctuation.

    Writing LaTeX from a Python raw string leaves \' intact, so a possessive
    typed as GraphMask\'s reaches LaTeX as an acute accent over the s and
    renders "GraphMaskś". It compiles cleanly, resolves every reference, and is
    only visible in the rendered page.

    Accented names (Barab\'asi, Veli\v{c}kovi\'c) are legitimate; a possessive
    is the giveaway, so this looks for \' followed by s and a word boundary.
    """
    root = Path(__file__).resolve().parents[1]
    bad = []
    for name in ("body.tex", "si_body.tex", "main.tex", "si.tex"):
        path = root / "paper" / name
        if not path.exists():
            continue
        text = path.read_text()
        for m in re.finditer(r"\w\\'s\b", text):
            line = text.count("\n", 0, m.start()) + 1
            bad.append(f"{name}:{line}: {text[m.start() - 25:m.end() + 10]!r}")
    assert not bad, (
        "escaped apostrophe renders as an accented s:\n" + "\n".join(bad))


def test_both_documents_resolve_every_citation():
    """The Supporting Information is compiled separately and needs its own list.

    It cited four works and carried no bibliography, so each rendered as "[?]"
    in the released PDF. The build was green throughout: an undefined citation
    is a LaTeX warning, not an error, and the reference check only looked for
    undefined *references*.
    """
    root = Path(__file__).resolve().parents[1]
    for doc in ("main", "si"):
        log = root / "paper" / f"{doc}.log"
        if not log.exists():
            continue
        text = log.read_text(errors="replace")
        undefined = re.findall(r"Citation `([^']+)' .*undefined", text)
        assert not undefined, (
            f"{doc}.pdf has undefined citations, which render as [?]: "
            + ", ".join(sorted(set(undefined))))

    si = (root / "paper" / "si_body.tex").read_text()
    assert r"\begin{thebibliography}" in si, (
        "the Supporting Information has no bibliography of its own")


def test_the_rq1_figure_invents_no_acceptance_thresholds():
    r"""Panel (c) must report its readings, not grade them.

    It drew a pass/fail verdict per benchmark at a hard 0.5 on coverage,
    labelled fraction and model reliance. None of those cuts appears anywhere
    else in the paper, and the facing column says in as many words that
    thresholds drawn from this many benchmarks "would be invented rather than
    derived". Two benchmarks were shown passing all four checks while the
    caption said none did, which is how the invented cuts became visible.
    """
    root = Path(__file__).resolve().parents[1]
    src = (root / "paper" / "figs" / "make_rq_figures.py").read_text()

    i = src.index('ax = axes[2]')
    j = src.index('panel_label(ax, "c"', i)
    panel = src[i:j]

    for pattern, what in (
            (r"labelled_fraction.{0,40}<\s*0\.5", "a specificity cut"),
            (r"usable\s*/\s*seen\s*>=\s*0\.5", "a coverage cut"),
            (r"valid.{0,40}>=\s*0\.5", "a reliance cut")):
        assert re.search(pattern, panel) is None, (
            f"panel (c) applies {what} the analysis does not define")

    for word in ("passes", "fails", "not measurable"):
        assert f'label="{word}"' not in panel, (
            f"panel (c) still renders a {word!r} verdict")

    body = (root / "paper" / "body.tex").read_text()
    k = body.index("fig_rq1_suitability")
    caption = body[k:body.index(r"\label{fig:rq1}", k)]
    assert "No benchmark passes all" not in caption, (
        "the caption asserts a verdict the panel contradicts")


def test_the_toc_graphic_states_its_unit_and_its_intervention():
    """Both claims on the graphic were wrong in the submitted draft.

    53.7% is the share of molecule-model evaluations, not of molecules: one
    molecule is scored under several models. And the experiment zeroes the
    labelled atoms' features, leaving the graph intact; it does not delete
    atoms, which would change connectivity and mean something else.
    """
    root = Path(__file__).resolve().parents[1]
    src = (root / "paper" / "figs" / "make_toc_graphic.py").read_text()

    assert "% of molecules" not in src, (
        "the graphic reports the evaluation share as a share of molecules")
    assert "evaluations" in src, (
        "the graphic does not name the unit it counts")
    assert re.search(r'"Delete the', src) is None, (
        "the graphic says atoms are deleted; the experiment masks features")


def test_no_repository_filenames_in_the_capability_matrix():
    """A filename is not a capability.

    The related-work table carried "3 seeds, `SEED_VARIANCE.md`" through to
    page 6 of the submitted PDF: a reference to a file in the repository,
    printed in a table comparing this work with published frameworks.
    """
    root = Path(__file__).resolve().parents[1]
    src = (root / "paper" / "RELATED_WORK.md").read_text()
    table = [ln for ln in src.splitlines()
             if ln.startswith("|") and "Capability" not in ln]
    bad = [ln for ln in table
           if re.search(r"`[\w./-]+\.(md|py|json|ya?ml|tex|csv)`", ln)]
    assert not bad, (
        "the capability matrix cites repository filenames, which reach the "
        "rendered table:\n" + "\n".join(b[:100] for b in bad))


def test_the_mage_experiment_is_reported_not_just_licensed():
    """45 cells ran and the manuscript mentioned MAGE only in a licence note.

    Work that was done has to be reported. The table also has to carry the
    reading that matters: a model-blind rule tops that benchmark, so by this
    paper's own protocol no ordering on it is evidence about explanation
    quality.
    """
    root = Path(__file__).resolve().parents[1]
    import json as _json
    blob = _json.loads(
        (root / "results" / "mage_benchmark.json").read_text())
    cells = blob["cells"]
    assert any(c["attributor"] == "MAGE" for c in cells)

    si = (root / "paper" / "si_body.tex").read_text()
    assert r"\label{sec:modern}" in si, (
        "no Supporting Information section reports the modern-explainer work")
    assert r"\input{generated/tab_mage}" in si, (
        "the MAGE table is not included anywhere")

    sec = si[si.index(r"\label{sec:modern}"):]
    sec = sec[:sec.index(r"\section{")] if r"\section{" in sec else sec
    for macro in (r"\mageMean", r"\mageNCells", r"\mageBlindBestAuroc"):
        assert macro in sec, f"the section does not quote {macro}"
    assert "fails check four" in sec, (
        "the section does not say the benchmark fails the blind check, which "
        "is what makes the ordering uninterpretable")

    # And the methods that produced no score must be named.
    for method in ("GFlowExplainer", "GraphCFE"):
        assert method in sec, (
            f"{method} was attempted and is not accounted for")


def test_the_submission_folder_ships_the_supporting_information():
    """Every S-reference in the manuscript resolves into si.pdf.

    The submission folder carried the four supplementary data files and the
    LaTeX source zip, and not the Supporting Information document itself. A
    submission assembled from that folder would have shipped a manuscript
    whose cross-references point at a document the publisher never received.
    The manuscript's own Supporting Information list did not name it either.
    """
    root = Path(__file__).resolve().parents[1]
    src = (root / "paper" / "make_additional_files.py").read_text()
    assert "Supporting_Information.pdf" in src, (
        "the packaging script does not ship the Supporting Information")

    body = (root / "paper" / "body.tex").read_text()
    i = body.index(r"\label{sec:si}")
    listing = body[i:body.index(r"\end{itemize}", i)]
    assert "Supporting" in listing and "Information.pdf" in listing, (
        "the Supporting Information list does not name the document that the "
        "manuscript's S-references resolve into")

    # If it was built, it must match what the paper was built against.
    out = root / "paper" / "submission" / "Supporting_Information.pdf"
    si = root / "paper" / "si.pdf"
    if out.exists() and si.exists():
        assert out.read_bytes() == si.read_bytes(), (
            "the shipped Supporting Information differs from the built one")


def test_a_blind_benchmark_is_described_as_limiting_the_right_thing():
    r"""The consequence of a model-blind rule was stated backwards.

    Both the Figure 3 caption and the RQ1 text said such a benchmark "can
    still ask whether an attributor is faithful to a model, and it cannot rank
    attributors against each other". It is the other way round: agreement with
    the labels is still rankable -- that is just a number -- and what the
    ranking cannot do is establish faithfulness to the model, because the same
    agreement is reachable without consulting the model.
    """
    root = Path(__file__).resolve().parents[1]
    body = (root / "paper" / "body.tex").read_text()

    assert "the ranking is available without any of them" not in body, (
        "the inverted statement of the blind-rule consequence is back")
    for wrong in ("can still ask\nwhether an attributor is faithful",
                  "can still measure whether an attributor is\nfaithful"):
        assert wrong not in body, f"inverted phrasing present: {wrong!r}"

    n = body.count("can still rank attributors")
    assert n >= 2, (
        f"expected the corrected statement at both sites, found {n}")

    # And the protocol caption must not reassert that a partition is
    # recoverable from a filename hash.
    assert "recoverable from\nthe hash" not in body, (
        "the figure caption claims a partition is recoverable from a hash")


def test_mage_is_cited_where_it_is_introduced():
    """A method reported in a table needs its source."""
    root = Path(__file__).resolve().parents[1]
    si = (root / "paper" / "si_body.tex").read_text()
    body = (root / "paper" / "body.tex").read_text()

    sec = si[si.index(r"\label{sec:modern}"):]
    assert r"\cite{mage}" in sec, (
        "the section introduces MAGE without citing it")
    for doc, name in ((si, "si_body.tex"), (body, "body.tex")):
        assert r"\bibitem{mage}" in doc, (
            f"{name} has no bibliography entry for MAGE")
        assert "Bui" in doc and "4854" in doc, (
            f"{name}'s MAGE entry is missing its authors or pages")


def test_the_bundle_refuses_to_ship_without_the_supporting_information():
    """A warning scrolls past in a build log. This has to stop the build."""
    root = Path(__file__).resolve().parents[1]
    src = (root / "paper" / "make_additional_files.py").read_text()
    i = src.index("Supporting_Information.pdf")
    tail = src[i:i + 1200]
    assert "raise SystemExit" in tail, (
        "a missing si.pdf does not fail the packaging step")
    assert "WARNING" not in tail, (
        "a missing si.pdf is still only warned about")


def test_both_preprint_deposits_are_cited_with_resolving_dois():
    """Two preprints are public, and both need the version in the DOI path.

    ChemRxiv registers a DOI per version for this deposit: the bare
    10.26434/chemrxiv.15007184 returns 404 at doi.org, as do the dotted
    .v1/.v2 forms, while 10.26434/chemrxiv.15007184/v2 resolves. Research
    Square behaves the same way. A cover letter carrying a version-less DOI
    would hand an editor a dead link, and the version-less form is the one
    that looks canonical, so this is easy to get wrong.

    An earlier version of this test asserted the opposite -- that the ChemRxiv
    DOI did not resolve at all -- which was wrong: the slash form had not been
    tried.
    """
    root = Path(__file__).resolve().parents[1]
    sub = (root / "paper" / "SUBMISSION.md").read_text()

    letter = sub[sub.index("The cover letter's preprint paragraph, rewritten"):]
    letter = letter[:2000]
    for doi in ("10.26434/chemrxiv.15007184/v2",
                "10.21203/rs.3.rs-10621100/v1"):
        assert doi in letter, f"the letter does not cite {doi}"

    # No bare DOI standing on its own as the thing to send.
    import re as _re
    bare = _re.findall(r"10\.26434/chemrxiv\.15007184(?!/v)", letter)
    assert not bare, (
        "the letter carries a ChemRxiv DOI without its version path, which "
        "does not resolve")

    assert "«" not in sub, "a placeholder is still unfilled in SUBMISSION.md"

    # And neither document should carry the identifier at all.
    for name in ("body.tex", "si_body.tex"):
        assert "15007184" not in (root / "paper" / name).read_text(), (
            f"a preprint DOI appears in {name}")


def test_the_zenodo_record_declares_the_preprints_and_a_version():
    """The archive should point at the postings it accompanies.

    .zenodo.json cited the M-JEPA article and declared no relation to either
    preprint of this work, and carried no version string. A reader landing on
    any one of the three then has no route to the others.
    """
    import json
    root = Path(__file__).resolve().parents[1]
    z = json.loads((root / ".zenodo.json").read_text())

    assert z.get("version"), ".zenodo.json declares no version"

    ids = {r.get("identifier") for r in z.get("related_identifiers", [])}
    for doi in ("10.26434/chemrxiv.15007184/v2",
                "10.21203/rs.3.rs-10621100/v1"):
        assert doi in ids, f".zenodo.json does not relate to {doi}"

    # Every DOI it names must carry a resolving form, not a bare identifier.
    for r in z.get("related_identifiers", []):
        i = r.get("identifier", "")
        if i.startswith(("10.26434/chemrxiv.15007184",
                         "10.21203/rs.3.rs-10621100")):
            assert "/v" in i, f"{i} lacks the version path it needs to resolve"


def test_the_deposit_sequence_is_written_down():
    """The order is load-bearing: a deposited tag can never move again."""
    root = Path(__file__).resolve().parents[1]
    sub = (root / "paper" / "SUBMISSION.md").read_text()
    sec = sub[sub.index("## Archiving and the Zenodo deposit"):
              sub.index("## Open items before submitting")]
    for needed in ("verify_freeze", "concept DOI", "immutable"):
        assert needed in sec, f"the deposit sequence does not mention {needed}"


def test_the_preprint_update_sheets_match_the_current_abstract():
    """Updating a deposit means retyping fields into a web form.

    The ChemRxiv record still held the superseded abstract and a two-sentence
    AI disclosure, which is what a hand-copied field looks like after the
    paper moves on. The sheets are generated from SUBMISSION.md, whose
    abstract is itself checked against the manuscript, so this test only has
    to confirm the generated files are current.
    """
    root = Path(__file__).resolve().parents[1]
    sub = (root / "paper" / "SUBMISSION.md").read_text()

    # The first sentence of the current abstract, as the manuscript has it.
    opener = ("Graph neural networks are increasingly used to predict "
              "molecular properties")
    assert opener in sub, "SUBMISSION.md no longer holds the known abstract"

    for name in ("CHEMRXIV_UPDATE.md", "RESEARCHSQUARE_UPDATE.md"):
        f = root / "paper" / name
        assert f.exists(), f"paper/{name} has not been generated"
        txt = f.read_text()
        assert opener in txt, (
            f"paper/{name} carries an abstract that is not the current one; "
            f"rerun paper/make_preprint_update.py")
        assert "Generative AI disclosure" in txt, (
            f"paper/{name} omits the AI disclosure")
        assert "Supporting_Information.pdf" in txt, (
            f"paper/{name} does not list the Supporting Information")
        # Every preprint DOI it names must carry a version path, except where
        # the sheet names the bare form precisely to warn against it.
        import re as _re
        pat = (r"10\.(?:26434/chemrxiv\.15007184|21203/rs\.3\.rs-10621100)"
               r"(?:/v\d)?")
        for m in _re.finditer(pat, txt):
            if m.group().endswith(("/v1", "/v2", "/v3")):
                continue
            lead = txt[max(0, m.start() - 12):m.start()].lower()
            assert "bare" in lead, (
                f"paper/{name} names {m.group()} without a resolving version "
                f"path, and not as a warning about the bare form")


def test_the_contribution_statement_matches_what_each_author_did():
    r"""N.S.'s involvement was review of the finished manuscript.

    The statement claimed supervision of the work and advice on study design
    and interpretation. Settled by the author on 2026-12-28: it was review.
    Overstating a contribution is the kind of thing that surfaces badly later,
    so the claim is removed from the manuscript and from the paste-ready copy
    rather than softened.
    """
    root = Path(__file__).resolve().parents[1]
    for rel in ("paper/body.tex", "paper/SUBMISSION.md"):
        txt = (root / rel).read_text()
        for gone in ("supervised the work",
                     "advised on study design and interpretation"):
            assert gone not in txt, f"{rel} still claims N.S. {gone}"

    body = (root / "paper" / "body.tex").read_text()
    i = body.index(r"\section{Author Contributions}")
    sec = " ".join(body[i:i + 700].split())
    assert "N.S. critically reviewed the" in sec, (
        "the contributions section no longer describes N.S.'s actual role")


def test_the_ai_disclosure_credits_the_right_author_and_the_corrections():
    """The disclosure must name tasks, not reach for a rhetorical summary.

    It also has to say who did the intellectual work. The earlier version
    opened with "used extensively", which tells a reader nothing about what
    was actually done, and attributed the research questions vaguely.
    """
    root = Path(__file__).resolve().parents[1]
    body = (root / "paper" / "body.tex").read_text()
    i = body.index(r"\paragraph{Generative AI disclosure}")
    sec = " ".join(body[i:body.index(r"\section", i)].split())

    assert "K.I. conceived the study" in sec, (
        "the disclosure does not attribute the study to K.I.")
    assert "identified methodological and implementation errors" in sec, (
        "the disclosure does not say that author review changed the paper")
    assert "take responsibility for the scientific reasoning" in sec, (
        "the disclosure no longer asserts author responsibility")

    # No softening of what the assistant did.
    assert "code development, testing, experimental execution" in sec
    assert "drafting and revision" in sec

    # The correction history stays in the audit record, not the paper.
    assert "fabricated pass or fail thresholds" not in sec, (
        "the paper carries the correction history inline")

    # No rhetorical stand-in for a description of tasks.
    assert "used extensively" not in sec, (
        "'used extensively' is not a description of what was done")

def test_the_deposit_sheets_answer_the_validator_warnings():
    """ChemRxiv's validator raised seven warnings on the deposit.

    Keywords, Funder Information, and one "Missing Supplement Caption" per
    supplementary item: five of them, because every item needs both a caption
    title and caption text. The sheets have to carry all three, and the
    captions come from the packaging script's own FILES table so they cannot
    drift from the files they describe.
    """
    root = Path(__file__).resolve().parents[1]
    for name in ("CHEMRXIV_UPDATE.md", "RESEARCHSQUARE_UPDATE.md"):
        txt = (root / "paper" / name).read_text()

        assert "## 4. Keywords" in txt, f"paper/{name} has no keywords section"
        assert "explainable AI" in txt, f"paper/{name} lists no keywords"
        # The funder field is a registry lookup with no "none" entry, so the
        # warning cannot be cleared. The sheet must say to leave it, and must
        # not suggest naming an institution in place of a funder.
        assert "Funder Information" in txt, f"paper/{name} omits the funder"
        assert "leave the warning" in txt, (
            f"paper/{name} still implies the funder warning can be cleared")

        caps = txt[txt.index("### Supplement captions"):]
        assert caps.count("*Caption title:*") == 5, (
            f"paper/{name} does not caption all five supplementary items")
        assert caps.count("*Caption text:*") == 5, (
            f"paper/{name} is missing caption text for an item")
        for fn in ("Supporting_Information.pdf", "Additional_file_1.pdf",
                   "Additional_file_2.csv", "Additional_file_3.csv",
                   "Additional_file_4.csv"):
            assert fn in caps, f"paper/{name} does not caption {fn}"


def test_the_keyword_lists_agree():
    """Three copies existed and two of them disagreed."""
    import json
    root = Path(__file__).resolve().parents[1]
    sub = (root / "paper" / "SUBMISSION.md").read_text()
    i = sub.index("## Keywords")
    listed = sub[i + len("## Keywords"):].strip().split("\n\n")[0]
    listed = {k.strip() for k in listed.replace("\n", " ").split(";")}

    zen = set(json.loads((root / ".zenodo.json").read_text())["keywords"])
    assert listed == zen, (
        f"SUBMISSION.md and .zenodo.json disagree: "
        f"only in SUBMISSION.md {listed - zen}, only in .zenodo.json "
        f"{zen - listed}")


def test_the_deposit_sheets_carry_no_broken_compounds():
    r"""Hard-wrapped source becomes broken words in a web form.

    The abstract is wrapped at column 79, and three of its wraps fall just
    after a hyphen inside a compound: molecule-model, feature-masking,
    activity-cliff. Pasting the wrapped text into a form field turned each
    newline into a space, and the deposit went up reading "molecule- model".
    The generator now joins a hyphen-ending line with no space.
    """
    import re as _re
    root = Path(__file__).resolve().parents[1]
    for name in ("CHEMRXIV_UPDATE.md", "RESEARCHSQUARE_UPDATE.md"):
        txt = (root / "paper" / name).read_text()
        broken = _re.findall(r"\w+- \w+", txt)
        assert not broken, (
            f"paper/{name} has hyphen-space breaks that will paste as broken "
            f"words: {broken[:4]}")
        for whole in ("molecule-model", "feature-masking", "activity-cliff"):
            assert whole in txt, f"paper/{name} lost the compound {whole}"


def test_the_sheets_cover_the_graphical_abstract_and_its_alt_text():
    """The deposit form asks for a graphical abstract with accessibility text.

    A graphical abstract carries the paper's central claim, so alt text and a
    long description are not decoration: without them a screen reader conveys
    nothing of it. The artwork is the authors' own, committed as TIFF rather
    than generated, so the deposit and the manuscript show one picture.
    """
    root = Path(__file__).resolve().parents[1]
    art = root / "paper" / "figs" / "toc_graphic_author_300dpi.tif"
    assert art.exists(), "the authors' TOC artwork is missing"

    for name in ("CHEMRXIV_UPDATE.md", "RESEARCHSQUARE_UPDATE.md"):
        txt = (root / "paper" / name).read_text()
        assert "### Graphical abstract" in txt, f"paper/{name} omits it"
        # The picker refuses PNG, so the sheet must name the TIFF -- and the
        # authors' artwork, not the superseded generated graphic.
        assert "toc_graphic_author_300dpi.tif" in txt, (
            f"paper/{name} does not name the file to upload")
        assert "fig_toc_graphic.tif" not in txt, (
            f"paper/{name} still names the superseded generated graphic")
        assert "Not the PNG" in txt, (
            f"paper/{name} does not warn that the picker refuses PNG")
        for field in ("*Alt text:*", "*Long description:*", "*Caption:*"):
            assert field in txt, f"paper/{name} has no {field} for it"


def test_the_fingerprint_arm_is_not_denied_in_the_supporting_information():
    """The arm ran, so the SI must not say it did not.

    results/fingerprint_attribution.json holds 51 matched pairs. An earlier
    version of S13 said no audit cell had been run across the fingerprint
    split, which was simply false, and no macro read the artifact at all.
    """
    root = Path(__file__).resolve().parents[1]
    art = root / "results" / "fingerprint_attribution.json"
    if not art.exists():
        pytest.skip("fingerprint arm not present in this checkout")

    si = (root / "paper" / "si_body.tex").read_text()
    assert "No audit cell has yet been run" not in si, (
        "the SI denies an experiment whose artifact is committed")
    assert r"\fpAttrNPairs" in si, (
        "the SI does not report the matched-pair count")

    macros = (root / "paper" / "generated" / "macros.tex").read_text()
    for name in (r"\fpAttrNPairs", r"\fpAttrGtMedian", r"\fpAttrFidPlusMedian"):
        assert name in macros, f"{name} is not generated from the artifact"

    # The confound has to travel with the numbers.
    assert "confound" in si.lower() or "different test molecules" in si, (
        "the SI reports the arm without its recorded confound")


def test_the_reliance_counts_are_named_as_evaluations_not_molecules():
    """2703 and 2328 are molecule-model evaluations, and sum to 5031.

    Calling them molecules is the denominator error the manuscript fixed;
    the supplementary report reverted to it.
    """
    root = Path(__file__).resolve().parents[1]
    for rel in ("results/RATIONALE_USE.md",
                "paper/supplementary/RATIONALE_USE.md"):
        txt = (root / rel).read_text()
        assert "molecules where the model reads the ground truth" not in txt, (
            f"{rel} still calls evaluations molecules")
        assert "molecule-model evaluations where the model reads" in txt, (
            f"{rel} does not name the unit")
        assert "1,330" in txt, f"{rel} omits the distinct-molecule count"
        # The numbers themselves must not have moved.
        assert "2703" in txt and "2328" in txt, f"{rel} lost its counts"


def test_label_requiring_signals_are_not_called_inference_time():
    """rationale_reliance needs the reference mask, so it is not deployable."""
    root = Path(__file__).resolve().parents[1]
    from molsanity.audit.abstention import NEEDS_LABELS
    assert "rationale_reliance" in NEEDS_LABELS

    for rel in ("results/ABSTENTION.md", "paper/supplementary/ABSTENTION.md"):
        txt = (root / rel).read_text()
        assert "Each signal below is available at inference time" not in txt, (
            f"{rel} claims a label-requiring signal is available at inference")
        assert "(needs labels)" in txt, (
            f"{rel} does not mark the label-requiring signal")
        assert "&dagger;" not in txt, (
            f"{rel} carries an unrendered HTML entity")


def test_the_per_cell_matrix_is_not_called_the_source_of_everything():
    """Additional file 2 is the main sweep, not every experiment."""
    root = Path(__file__).resolve().parents[1]
    src = (root / "paper" / "make_additional_files.py").read_text()
    assert "every figure and every " not in src, (
        "Additional file 2 is still described as the source of every statistic")
    assert "not a complete inventory of every experiment" in src.replace(
        '"\n     "', ""), "the caption does not say what it leaves out"


def test_the_disputed_reliance_pairs_are_bounded_not_just_medianed():
    """Resolving a disputed evaluation at the median is not a justification.

    The 51 evaluations whose arms disagree about reliance cannot be shown to
    have been scored against the same predictor, so the shipped report states
    what dropping them all could be worth rather than leaving the median
    unexamined.
    """
    from molsanity.run_all import _disputed_bound
    txt = _disputed_bound({"n_uses_rationale": 2703, "n_ignores_rationale": 2328,
                           "n_disputed_reliance": 51})
    assert "53.7%" in txt and "53.3%" in txt and "54.3%" in txt, txt

    # Degenerate inputs must not produce a fabricated range.
    assert "not computable" in _disputed_bound(
        {"n_uses_rationale": 0, "n_ignores_rationale": 0,
         "n_disputed_reliance": 0})

    root = Path(__file__).resolve().parents[1]
    for rel in ("results/RATIONALE_USE.md",
                "paper/supplementary/RATIONALE_USE.md"):
        s = (root / rel).read_text()
        assert "a swing of at most" in s, f"{rel} omits the bound"


def test_the_abstention_rule_is_labelled_exploratory():
    """Transfer to real molecules is unconfirmed, so it is not a recommendation."""
    root = Path(__file__).resolve().parents[1]
    src = (root / "molsanity" / "audit" / "abstention.py").read_text()
    assert "## Recommended rule" not in src, "the generator still recommends"
    assert "not a validated recommendation" in src

    for rel in ("results/ABSTENTION.md", "paper/supplementary/ABSTENTION.md"):
        s = (root / rel).read_text()
        assert "## Recommended rule" not in s, f"{rel} still recommends"
        assert "Candidate rule (exploratory)" in s, f"{rel} is not labelled"
        assert "transfer to real molecular benchmarks is not confirmed" in s


def test_no_document_claims_a_partition_recoverable_from_a_filename_hash():
    """The main paper dropped this claim; the SI kept it."""
    root = Path(__file__).resolve().parents[1]
    for rel in ("paper/body.tex", "paper/si_body.tex"):
        s = " ".join((root / rel).read_text().split())
        assert "recoverable from the hash in the file name" not in s, (
            f"{rel} still claims the filename hash recovers the partition")
    si = " ".join((root / "paper" / "si_body.tex").read_text().split())
    assert "does not encode the training partition" in si


def test_reproduction_is_not_described_as_one_invocation():
    """The targeted arms ran as their own invocations."""
    root = Path(__file__).resolve().parents[1]
    s = " ".join((root / "paper" / "body.tex").read_text().split())
    assert "The sweep is a single unattended entry point" not in s
    assert "are their own invocations" in s
    # "What is pinned" carried the same claim in stronger form.
    assert "Every result in this paper comes from one invocation" not in s, (
        "the pinning paragraph still claims every result is one invocation")
    assert "It is not the whole paper" in s


def test_the_contributions_and_the_ai_disclosure_do_not_contradict():
    """Both statements describe the same work, so they must agree.

    The contributions statement said K.I. implemented the pipeline, produced
    all figures and tables and wrote the manuscript; the disclosure said the
    assistant wrote most of the code, generated the figures and tables and
    drafted text. Read literally the two cannot both hold. The contributions
    now name what K.I. did that the assistant did not: conception, the
    questions, specification, direction, verification and judgement.
    """
    root = Path(__file__).resolve().parents[1]
    s = " ".join((root / "paper" / "body.tex").read_text().split())

    for gone in ("produced all figures and tables",
                 "designed and implemented the MolSanity framework"):
        assert gone not in s, f"the contributions still claim: {gone}"

    for need in ("specified and verified every figure and table",
                 "decided which analyses entered the paper",
                 "this statement should be read with it"):
        assert need in s, f"the contributions omit: {need}"

    # The disclosure must not have been quietly narrowed to fit.
    for kept in ("assisted with code development",
                 "proposals for analyses and interpretations",
                 "drafting and revision"):
        assert kept in s, f"the disclosure was softened: {kept}"

    # The disclosure must name what the authors did, name the second tool,
    # and say which AI-proposed material is retained and needs ownership.
    for need in ("K.I. conceived the study",
                 "ChatGPT (OpenAI)",
                 "created the Table of Contents graphic",
                 "dependence-aware uncertainty estimation",
                 "take responsibility for the scientific reasoning"):
        assert need in s, f"the disclosure omits: {need}"

    # "used extensively" is a rhetorical phrase, not a description of tasks.
    assert "used extensively" not in s, (
        "the disclosure still says 'used extensively' instead of naming tasks")


def test_the_toc_graphic_is_recorded_as_an_author_item():
    """ACS prohibits AI-generated TOC artwork, so this one cannot ship."""
    root = Path(__file__).resolve().parents[1]
    s = (root / "paper" / "SUBMISSION.md").read_text()
    assert "BLOCKING: the TOC graphic must be redrawn by an author" in s
    for need in ("prohibit", "5.4 pt", "largest gap", "no attribution method"):
        assert need in s, f"the blocking item omits: {need}"


def test_the_correction_history_lives_in_the_audit_record():
    """The paper states limitations; the audit record carries the history.

    The disclosure used to list each coding and experimental error inline,
    which read as an incident log rather than a disclosure. The list moved to
    RESULTS.md, so the disclosure's pointer has to resolve to something.
    """
    root = Path(__file__).resolve().parents[1]
    res = (root / "RESULTS.md").read_text()
    assert "## Errors found in author review, and their corrections" in res
    for item in ("double-counted", "label to the upstream policy",
                 "pass and fail thresholds", "1/25"):
        assert item in res, f"the audit record omits: {item}"


def test_the_corresponding_address_is_the_one_the_author_gave():
    """The hotmail address was superseded on 2026-12-29."""
    root = Path(__file__).resolve().parents[1]
    # main.tex carries the title-page footnote, body.tex the Corresponding
    # Authors section. Changing only one leaves the old address in the PDF.
    for rel in ("paper/body.tex", "paper/main.tex", "paper/SUBMISSION.md"):
        s = (root / rel).read_text()
        assert "karthik.iyer@hotmail.com" not in s, (
            f"{rel} still carries the superseded address")
        assert "karthik.iyer.au@gmail.com" in s, (
            f"{rel} does not carry the address the author gave")


def test_the_narrative_sections_carry_no_rhetorical_framing():
    """Introduction and Discussion state findings, not their own importance.

    These phrases were editorial scaffolding rather than content: they told
    the reader how to feel about a result instead of reporting it, or they
    recounted the project's own history. The findings they wrapped are
    unchanged.
    """
    root = Path(__file__).resolve().parents[1]
    s = " ".join((root / "paper" / "body.tex").read_text().split())
    for phrase in (
            "easier to accept in the abstract than to act on",
            "the one that does more damage",
            "The order is the argument",
            "we answer it rather than defer it",
            "what survives it is still unambiguous",
            "The lesson of that test outlasts",
            "this paper's most transferable finding",
            "established in the section named, not here",
            "at the same length as the ones where it did",
            "this is the part that cost us most",
            "discovered only after it",
            "``Coincides with'' is deliberate",
    ):
        assert phrase not in s, f"rhetorical framing is back: {phrase!r}"


def test_the_paired_comparisons_name_their_experiment():
    """Every paired comparison in Additional file 4 is traceable.

    The 334 comparison rows carried blank dataset, backbone and split fields:
    the generator read the pipe tables but dropped the bold sub-heading above
    each one, which is where BENCHMARK records the context. A comparison that
    cannot be tied to a cell cannot be checked by a reader.
    """
    import csv
    root = Path(__file__).resolve().parents[1]
    f = root / "paper" / "submission" / "Additional_file_4.csv"
    if not f.exists():
        return
    with f.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    paired = [r for r in rows if (r.get("section") or "").startswith("Paired")]
    assert paired, "no paired comparisons in Additional file 4"
    for r in paired:
        for key in ("dataset", "backbone", "split"):
            assert (r.get(key) or "").strip(), (
                f"a paired comparison has no {key}: {r.get('method A')} vs "
                f"{r.get('method B')}")
    # And each one must name a cell the matrix actually contains.
    cells = {(r["dataset"], r["backbone"], r["split"]) for r in rows
             if (r.get("section") or "") == "Matrix"}
    for r in paired:
        assert (r["dataset"], r["backbone"], r["split"]) in cells, (
            f"paired comparison names no audited cell: {r['dataset']}")


def test_the_split_effect_is_not_called_a_coin_flip():
    """36 of 93 is not half, and the median change is a rise, not a fall."""
    root = Path(__file__).resolve().parents[1]
    s = " ".join((root / "paper" / "body.tex").read_text().split())
    assert "coin flip, on the complete grid" not in s
    assert "roughly half, with" not in s, "36/93 is still described as half"
    assert "\\pctSplitOccDrop{}" in s, "the actual rate is not quoted"


def test_no_document_asserts_the_split_test_sets_are_disjoint():
    """Different test populations are not the same as zero overlap.

    Measured directly from the split rules, the fingerprint and reference
    test sets share up to 13 molecules, so the earlier claim that no molecule
    appears on both sides of a pair was wrong.
    """
    root = Path(__file__).resolve().parents[1]
    s = " ".join((root / "paper" / "si_body.tex").read_text().split())
    assert "no molecule appears on both sides of a pair" not in s


def test_the_supporting_information_carries_no_version_history():
    """What an earlier draft said belongs in the audit record, not the SI."""
    root = Path(__file__).resolve().parents[1]
    s = " ".join((root / "paper" / "si_body.tex").read_text().split())
    for phrase in ("Earlier versions of this section",
                   "An earlier version of this section",
                   "which was false"):
        assert phrase not in s, f"version history is back: {phrase!r}"


def test_the_abstention_report_does_not_claim_transfer_fails():
    """Not confirmed is not the same as shown to fail."""
    root = Path(__file__).resolve().parents[1]
    for rel in ("results/ABSTENTION.md", "paper/supplementary/ABSTENTION.md",
                "molsanity/audit/abstention.py"):
        s = " ".join((root / rel).read_text().split())
        assert "central finding is that such transfer fails" not in s, (
            f"{rel} still states transfer fails")
        assert "not confirmed" in s, f"{rel} does not say transfer is unconfirmed"


def test_the_exported_submission_files_match_the_recorded_digests():
    """A stale export must be detectable.

    paper/submission/ is gitignored, so the files an author actually uploads
    are not versioned: a stale copy looks exactly like a current one. The
    digests are recorded in the repository, where they are versioned, and
    this checks the export on disk against them.
    """
    import hashlib
    root = Path(__file__).resolve().parents[1]
    manifest = root / "results" / "submission_checksums.txt"
    out = root / "paper" / "submission"
    if not manifest.exists() or not out.exists():
        return
    want = {}
    for line in manifest.read_text().splitlines():
        if line.startswith("#") or not line.strip():
            continue
        digest, name = line.split(None, 1)
        want[name.strip()] = digest
    assert want, "the checksum manifest records nothing"
    for name, digest in want.items():
        f = out / name
        if not f.exists():          # not every build stages every file
            continue
        got = hashlib.sha256(f.read_bytes()).hexdigest()
        assert got == digest, (
            f"{name} on disk does not match the recorded digest: the export "
            f"is stale, or the manifest was not regenerated")


def test_the_sweep_completion_claim_excludes_the_targeted_arms():
    """The matrix is one sweep; the later arms are separate invocations."""
    root = Path(__file__).resolve().parents[1]
    s = " ".join((root / "paper" / "body.tex").read_text().split())
    assert "every number in this paper comes from the single run" not in s
    assert "every number drawn from the matrix comes from this sweep" in s


def test_the_audit_does_not_claim_to_license_an_abstention():
    """Saying when to decline needs a rule that transferred. It did not."""
    root = Path(__file__).resolve().parents[1]
    for rel in ("results/ABSTENTION.md", "paper/supplementary/ABSTENTION.md",
                "molsanity/audit/abstention.py"):
        s = " ".join((root / rel).read_text().split())
        assert "It can tell them when to decline to trust one" not in s, (
            f"{rel} still claims the audit licenses an abstention")
        assert "not a usable decision rule" in s, (
            f"{rel} does not say the signal is not a decision rule")


def test_occlusion_dependence_is_not_called_proof():
    """Masking a substructure's features shows dependence, not use."""
    root = Path(__file__).resolve().parents[1]
    for rel in ("results/RATIONALE_USE.md",
                "paper/supplementary/RATIONALE_USE.md",
                "molsanity/audit/rationale.py"):
        s = " ".join((root / rel).read_text().split())
        assert "provably using the substructure" not in s, (
            f"{rel} still calls occlusion dependence proof")


def _macros() -> dict:
    """Every generated macro, as name -> value."""
    import re
    root = Path(__file__).resolve().parents[1]
    txt = (root / "paper" / "generated" / "macros.tex").read_text()
    return {m.group(1): m.group(2) for m in
            re.finditer(r"\\newcommand\{\\(\w+)\}\{([^}]*)\}", txt)}


def test_the_cover_letter_quotes_the_current_numbers():
    """The cover letter is hand-typed, so its figures need policing.

    The previous one still quoted a 30-test, 26-mismatch selection result as
    though it were the headline, and carried three paragraphs of superseded
    analyses. Numbers in a letter to an editor have to match the manuscript.
    """
    root = Path(__file__).resolve().parents[1]
    # Strip the blockquote markers first: without that, every phrase that
    # spans a line break has a stray ">" in the middle of it.
    raw = (root / "paper" / "SUBMISSION.md").read_text().splitlines()
    s = " ".join(" ".join(
        ln.lstrip().removeprefix(">").strip() for ln in raw).split())
    start = s.index("## Cover letter *(JCIM)*")
    letter = s[start:s.index("## Acknowledgements", start)]
    M = _macros()
    for want in (f"{M['pctGateValid']}% of {M['nGateMolecules']} "
                 f"molecule-model evaluations",
                 f"{M['nSelPooledMismatch']} of {M['nSelPooledSelections']} "
                 f"selections"):
        assert want in letter, f"the cover letter does not quote: {want!r}"
    # And it must not have drifted back into a development narrative.
    for banned in ("between drafts", "superseded one alongside",
                   "We then ran a third seed", "record schema gained"):
        assert banned not in letter, (
            f"the cover letter is recounting development history: {banned!r}")
    # The preprint disclosure is required by policy, not optional.
    assert "10.21203/rs.3.rs-10621100" in letter, "no Research Square DOI"
    assert "not under consideration elsewhere" in letter


def test_the_submission_sheet_disclosure_matches_the_manuscript():
    """The sheet claims to match the manuscript word for word; check it."""
    import re
    root = Path(__file__).resolve().parents[1]
    body = (root / "paper" / "body.tex").read_text()
    m = re.search(r"\\paragraph\{Generative AI disclosure\}(.*?)"
                  r"(?=\n\\paragraph|\n\\section)", body, re.S)
    assert m, "no disclosure in the manuscript"
    # The sheet quotes the disclosure as a markdown blockquote, so the "> "
    # markers sit inside sentences once the text is rewrapped. Strip them
    # before matching, or every phrase that spans a line break fails.
    raw = (root / "paper" / "SUBMISSION.md").read_text()
    sheet = " ".join(
        ln.lstrip().removeprefix(">").strip() for ln in raw.splitlines())
    sheet = " ".join(sheet.split())
    for phrase in ("K.I. conceived the study",
                   "ChatGPT (OpenAI) assisted with manuscript critique",
                   "take responsibility for the scientific reasoning"):
        assert phrase in sheet, f"the sheet's disclosure is stale: {phrase!r}"
    assert "used extensively" not in sheet, (
        "the sheet still carries the superseded disclosure")


def test_the_cover_letter_preprint_dois_carry_a_version_path():
    """Both registrars mint a DOI per version; the bare form 404s.

    Research Square and ChemRxiv both resolve only the slash form. A letter
    quoting the bare identifier sends an editor to a dead page.
    """
    import re
    root = Path(__file__).resolve().parents[1]
    lines = (root / "paper" / "SUBMISSION.md").read_text().splitlines()
    start = next(i for i, l in enumerate(lines)
                 if l.startswith("## Cover letter *(JCIM)*"))
    end = next(i for i, l in enumerate(lines[start + 1:], start + 1)
               if l.startswith("## Acknowledgements"))
    # Only the blockquote: the surrounding notes quote the bare identifiers on
    # purpose, as examples of the form that does not resolve.
    letter = " ".join(l.lstrip().removeprefix(">").strip()
                      for l in lines[start:end] if l.lstrip().startswith(">"))
    for stem in ("10.21203/rs.3.rs-10621100", "10.26434/chemrxiv.15007184"):
        for m in re.finditer(re.escape(stem) + r"(\S*)", letter):
            tail = m.group(1).rstrip(").,;")
            assert re.fullmatch(r"/v\d+", tail), (
                f"the cover letter quotes {stem}{tail!r}, which does not "
                f"resolve: it needs a /vN version path")
