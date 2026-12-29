"""Generate every LaTeX table and every inline number used in the manuscript.

    python paper/figs/make_tables.py

Writes into paper/generated/:
  macros.tex        \\newcommand for every number quoted in the prose
  tab_*.tex         booktabs tables

Nothing is hand-typed: values come from the committed ``results/`` folder via
``msdata`` — the audit matrices, the run ledger, and the per-molecule records
under ``results/artifacts/audit/``. Re-run after a new run lands.
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import msdata as D  # noqa: E402

OUT = HERE.parent / "generated"
OUT.mkdir(exist_ok=True)

CLS, REG = D.load_results()
BENCH = D.load_benchmark()
RECS = D.load_records()
COV = D.coverage()
MAN = D.load_manifest()

SHORT = {"IntegratedGradients": "IG", "Saliency": "Saliency",
         "InputXGradient": "Input$\\times$Grad", "GuidedBackprop": "GuidedBP",
         "GNNExplainer": "GNNExpl.", "PGExplainer": "PGExpl.",
         "SubgraphX": "SubgraphX"}
ESC = {"&": "\\&", "%": "\\%", "_": "\\_", "#": "\\#"}
ATTR_ORDER = ["IntegratedGradients", "Saliency", "InputXGradient",
              "GuidedBackprop", "GNNExplainer", "PGExplainer", "SubgraphX"]
# Cell families with a node-level ground truth, the full attributor set, and
# BOTH splits — within-dataset in-distribution vs. scaffold-shift contrasts,
# where only the split changes.
#
# MUTAG leads and is the ONLY arm that can carry a shift claim: it is the only
# ground-truth family that is both molecular and unsaturated. SynthMotifs was
# the second arm until 2026-08-03; it is not molecular, so it has no
# Bemis-Murcko scaffold and its "scaffold" split comes back
# frac_grouped = 0.000, degenerate = True — an arbitrary deterministic
# partition, not a chemical shift. Same for BA-2Motifs and ShapeGGen.
# MolMotif is the molecular exactly-labelled arm, but it saturates at
# GT AUROC ~0.99, where ranking attributors is noise around a ceiling; it is
# reported as a probe that the audit works, not as a second shift contrast.
ARMS = [("MUTAG", "GINE", "mut"), ("MolMotifHard", "GINE", "hard"),
        ("MolMotif", "GINE", "mol"), ("Benzene", "GINE", "benz"),
        ("FluorideCarbonyl", "GINE", "fluor")]

# The arms the pooled estimate is computed over, and the subset an earlier
# version of this analysis had. Defined in msdata so make_figures reads the
# same tuple; re-exported here so a test can assert MOLECULAR_GT is a superset
# of ARMS -- an arm the selection table argues from must also be one the pool
# is computed over.
MOLECULAR_GT = D.MOLECULAR_GT
PRIOR_GT = D.PRIOR_GT
ARM = ARMS[0][:2]


def tex(s: str) -> str:
    for k, v in ESC.items():
        s = s.replace(k, v)
    return s


def n(v, nd=3, dash="--"):
    """Table number; negatives get a real minus sign."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return dash
    s = f"{v:.{nd}f}"
    return "$-$" + s[1:] if s.startswith("-") else s


def nm(v, nd=3, dash="--"):
    """Table number for use INSIDE math mode.

    ``n`` returns ``$-$0.400``, which is correct in a text cell and wrong the
    moment a caller wraps it in ``$...$``: that yields ``$$-$0.400$``, where
    the leading ``$$`` opens display math inside a table cell. Four
    $\\rho_{\\mathrm{rank}}$ rows shipped that way. Inside math a plain
    hyphen already sets as a minus, so nothing needs escaping here.
    """
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return dash
    return f"{v:.{nd}f}"


def _andlist(items: list[str]) -> str:
    """``a``, ``a and b``, ``a, b and c`` -- an Oxford-comma-free list.

    Exists so prose can report every seed of an arm without a sentence that
    hard-codes how many there are. The hand-written "at seed X ... and at seed
    Y ..." construction does not merely go stale when a seed is added: it keeps
    typesetting cleanly while leaving the new seed out.
    """
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def pfmt(p, dash="--"):
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return dash
    return "$<$0.001" if p < 0.001 else f"{p:.3f}"


def bold(s, on=True):
    return f"\\textbf{{{s}}}" if on else s


BIDX = {D.cell_key(r): r for r in BENCH}


def bench_of(r):
    return BIDX.get(D.cell_key(r), {})


def prov_mark(r):
    return "" if r["provenance"] == "current" else "\\,\\textsuperscript{c}"


def write(name, body):
    (OUT / name).write_text(body)
    print(f"  wrote {OUT / name}")


def cell_row(ds, bb, at, sp):
    for r in CLS:
        if D.cell_key(r) == (ds, bb, at, sp):
            return r
    return None


# ------------------------------------------------------------------ macros
def macros():
    m = []

    def num(v, nd=3):
        """Macro-safe number (negatives typeset correctly in text or math)."""
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return "--"
        s = f"{v:.{nd}f}"
        return "\\ensuremath{" + s + "}" if s.startswith("-") else s

    def snum(v, nd=3):
        """``num`` with the sign always shown, for coefficients we contrast.

        The cross-backbone transport coefficients are quoted side by side with
        each other and the whole point is that one arm's are negative and
        another's positive. With a bare ``num`` the positives printed without a
        sign and the contrast was carried by prose ("preserves the ranking
        instead") rather than by the number, which is the kind of thing that
        survives a data change the prose does not. Emitting the sign puts the
        contrast back in the macro.
        """
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return "--"
        return "\\ensuremath{" + f"{v:+.{nd}f}" + "}"

    def _check_name(cmd: str) -> str:
        """A LaTeX control word is letters only.

        ``\\newcommand{\\fooTop1Pct}{...}`` does not define ``\\fooTop1Pct``:
        TeX stops the name at the digit, so the definition is of ``\\fooTop``
        and the build fails somewhere else entirely, with a message that names
        neither the macro nor this file. Eight such names were emitted here
        before anyone noticed, so the generator refuses them rather than
        leaving the next one to be found by a confusing build error.
        """
        if not cmd.isascii() or not cmd.isalpha():
            raise ValueError(
                f"macro name {cmd!r} is not letters-only; TeX would stop the "
                f"control word at the first non-letter (spell digits out: "
                f"TopOne, not Top1)")
        return cmd

    def add(cmd, val):
        m.append(f"\\newcommand{{\\{_check_name(cmd)}}}{{{val}}}")

    def add_flag(name: str, on: bool):
        """A LaTeX conditional the prose can branch on.

        Some findings exist in one run and not the next. A macro that is only
        emitted when the finding exists breaks the build the moment it stops
        existing, and -- worse -- prose written around it would silently become
        a false claim if the macro were merely given a default. Emitting a
        boolean instead lets the manuscript drop the whole passage.
        """
        _check_name(name)
        m.append(f"\\newif\\if{name}")
        m.append(f"\\{name}{'true' if on else 'false'}")

    # --- run provenance ----------------------------------------------------
    add("runConfig", tex(MAN["config_name"]))
    add("runStamp", MAN["timestamp"].replace("_", "-"))
    add("runSeed", MAN["seed"])
    add("runTorch", MAN["versions"]["torch"])
    add("runPyG", MAN["versions"]["torch_geometric"])
    add("runRDKit", MAN["versions"]["rdkit"])
    add("runCaptum", MAN["versions"]["captum"])
    add("runGitRev", MAN["git_rev"][:7])
    add("runPython", MAN["python"].split()[0])
    add("runNumpy", MAN["versions"]["numpy"])
    add("runScipy", MAN["versions"]["scipy"])
    add("runSklearn", MAN["versions"]["sklearn"])
    # The manifest records CUDA availability and device count, not the GPU
    # model, so the paper says only what was actually logged.
    add("runCuda", "yes" if MAN.get("cuda", {}).get("available") else "no")
    add("runDevices", MAN.get("cuda", {}).get("device_count", 0))
    _ns = max([r.get("n_seeds", 1) or 1 for r in list(CLS) + list(REG)] or [1])
    add("nRunSeeds", _ns)
    add("runSeedList", ", ".join(str(i) for i in range(_ns)))

    # --- what the archived tag actually holds ------------------------------
    # The availability section used to say the release tag was "the state
    # corresponding to this manuscript". It is not: the tag was cut for the
    # Journal of Cheminformatics submission and the arms added since -- the
    # crossed design, the Crippen direction arm, the GraphMask revalidation --
    # are not in its tree, so a reader who fetched it could not reproduce the
    # second half of the abstract. Measure the gap instead of asserting there
    # is none, and let the prose branch on it.
    try:
        import subprocess as _sp

        _tag = "v1.0.0-jcheminf"
        _out = _sp.run(
            ["git", "ls-tree", "-r", "--name-only", _tag, "--",
             "results/artifacts"],
            cwd=D.REPO, capture_output=True, text=True, timeout=60)
        if _out.returncode != 0:
            raise RuntimeError(_out.stderr.strip()[:200] or "git ls-tree failed")
        _in_tag = {p.split("/")[2] for p in _out.stdout.split()
                   if p.count("/") >= 3}
        _on_disk = {p.name for p in (D.REPO / "results" / "artifacts").iterdir()
                    if p.is_dir() and p.name != "checkpoints"}
        _missing = sorted(_on_disk - _in_tag)
        _rev = _sp.run(["git", "rev-list", "--count", f"{_tag}..HEAD"],
                       cwd=D.REPO, capture_output=True, text=True, timeout=60)
        add("archiveTag", r"\texttt{" + tex(_tag) + "}")
        add("archiveNArms", len(_on_disk))
        add("archiveNArmsInTag", len(_on_disk & _in_tag))
        add("archiveNArmsNotInTag", len(_missing))
        add("archiveArmsNotInTag",
            _andlist([r"\texttt{" + tex(a) + "}" for a in _missing]))
        if _rev.returncode == 0 and _rev.stdout.strip().isdigit():
            add("archiveNCommitsSinceTag", int(_rev.stdout.strip()))
            add_flag("HasArchiveCommitsSinceTag", True)
        else:
            add_flag("HasArchiveCommitsSinceTag", False)
        add_flag("HasArchiveTagGap", bool(_missing))
        add_flag("HasArchiveTagMeasurement", True)
        # Record it, so a checkout that cannot see this tag still prints the
        # same paragraph. A shallow clone of the revision tag does not carry
        # v1.0.0-jcheminf, and without this the reviewer's PDF and the authors'
        # differ in the availability section.
        import json as _json
        (D.REPO / "results" / "archive_tag_coverage.json").write_text(
            _json.dumps({
                "tag": _tag,
                "n_arms_on_disk": len(_on_disk),
                "n_arms_in_tag": len(_on_disk & _in_tag),
                "arms_not_in_tag": _missing,
                "_why": ("Measured from git when the tag is reachable, read "
                         "from here when it is not, so the manuscript prints "
                         "the same text in a shallow clone as in a full one. "
                         "The commits-since-tag count is deliberately NOT "
                         "recorded here: it changes with every commit, so "
                         "writing it would dirty results/ on every build and "
                         "the freeze check would never settle."),
            }, indent=2) + "\n", encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        # No git, a shallow clone, or the tag not fetched. Fall back to the
        # recorded measurement; say nothing only when there is nothing to say.
        _rec = D.REPO / "results" / "archive_tag_coverage.json"
        if _rec.exists():
            import json as _json
            _R = _json.loads(_rec.read_text())
            print(f"  release-tag macros read from {_rec.name} "
                  f"({type(exc).__name__})")
            add("archiveTag", r"\texttt{" + tex(_R["tag"]) + "}")
            add("archiveNArms", _R["n_arms_on_disk"])
            add("archiveNArmsInTag", _R["n_arms_in_tag"])
            add("archiveNArmsNotInTag", len(_R["arms_not_in_tag"]))
            add("archiveArmsNotInTag",
                _andlist([r"\texttt{" + tex(a) + "}"
                          for a in _R["arms_not_in_tag"]]))
            if _R.get("n_commits_since_tag") is not None:
                add("archiveNCommitsSinceTag", _R["n_commits_since_tag"])
                add_flag("HasArchiveCommitsSinceTag", True)
            else:
                add_flag("HasArchiveCommitsSinceTag", False)
            add_flag("HasArchiveTagGap", bool(_R["arms_not_in_tag"]))
            add_flag("HasArchiveTagMeasurement", True)
        else:
            print(f"  release-tag macros unavailable "
                  f"({type(exc).__name__}: {exc})")
            add_flag("HasArchiveTagGap", False)
            add_flag("HasArchiveCommitsSinceTag", False)
            add_flag("HasArchiveTagMeasurement", False)

    # The tag above is keyed to the Zenodo deposit of the earlier submission and
    # must not be moved. A reviewer who wants to reproduce THIS revision needs an
    # immutable revision to check out, and "the head of the branch" is not one:
    # it moves. A second tag is cut for this revision, and the same measurement
    # runs against it so the manuscript cannot claim a coverage it does not have.
    try:
        import subprocess as _sp2

        _rtag = "v2.0.0-jcim-revision"
        _rl = _sp2.run(["git", "ls-tree", "-r", "--name-only", _rtag, "--",
                        "results/artifacts"],
                       cwd=D.REPO, capture_output=True, text=True, timeout=60)
        if _rl.returncode != 0:
            raise RuntimeError(_rl.stderr.strip()[:200] or "tag not present")
        _rin = {q.split("/")[2] for q in _rl.stdout.split() if q.count("/") >= 3}
        _rdisk = {q.name for q in (D.REPO / "results" / "artifacts").iterdir()
                  if q.is_dir() and q.name != "checkpoints"}
        _rmiss = sorted(_rdisk - _rin)
        add("revisionTag", r"\texttt{" + tex(_rtag) + "}")
        # Its own count of the arms on disk. The prose used \archiveNArms,
        # which only the OTHER tag's block emits, so a shallow clone that does
        # not carry v1.0.0-jcheminf built the Supporting Information fine and
        # then stopped on an undefined control sequence in the main document.
        add("revisionNArmsOnDisk", str(len(_rdisk)))
        add("revisionNArmsInTag", len(_rdisk & _rin))
        add("revisionNArmsNotInTag", len(_rmiss))
        add("revisionArmsNotInTag",
            _andlist([r"\texttt{" + tex(a) + "}" for a in _rmiss]))
        _rc = _sp2.run(["git", "rev-list", "--count", f"{_rtag}..HEAD"],
                       cwd=D.REPO, capture_output=True, text=True, timeout=60)
        _n = int(_rc.stdout.strip()) if _rc.returncode == 0 and \
            _rc.stdout.strip().isdigit() else None
        add_flag("HasRevisionCommitsSinceTag", _n is not None and _n > 0)
        if _n:
            add("revisionNCommitsSinceTag", _n)
        # Counting artifact ARM DIRECTORIES is not enough, and claiming it was
        # is how this check first passed while the tag was already stale. The
        # AlkaneCarbonyl measurement changed results/baseline_floor.json and
        # results/key_taxonomy.json without creating a new arm directory, so
        # the arm count stayed at 16 of 16 and the manuscript went on saying
        # the tag held the state behind its numbers. Diff the paths that
        # actually feed results instead: anything under results/, configs/,
        # molsanity/ or scripts/ that differs between the tag and the working
        # tree means the tag is not what these pages were computed from.
        # Changes under paper/ are typesetting and are excluded deliberately.
        _sub = _sp2.run(
            ["git", "diff", "--name-only", _rtag, "--",
             "results/", "configs/", "molsanity/", "scripts/"],
            cwd=D.REPO, capture_output=True, text=True, timeout=120)
        _stale = sorted(q for q in _sub.stdout.split() if q.strip()) \
            if _sub.returncode == 0 else ["<git diff failed>"]
        add_flag("HasRevisionTagStale", bool(_stale))
        add("revisionNStalePaths", str(len(_stale)))
        add("revisionStalePaths",
            _andlist([r"\texttt{" + tex(q) + "}" for q in _stale[:6]]))
        add_flag("HasRevisionTagGap", bool(_rmiss))
        add_flag("HasRevisionTag", True)
    except Exception as exc:  # noqa: BLE001
        print(f"  revision-tag macros unavailable "
              f"({type(exc).__name__}: {exc})")
        add_flag("HasRevisionTag", False)
        add_flag("HasRevisionTagGap", False)
        add_flag("HasRevisionCommitsSinceTag", False)

    led = COV["ledger"]
    # How much of the checkpoint provenance can be recovered from what is
    # stored. The files record no split or seed, so the paper should say how
    # many of the released weights can actually be keyed rather than implying
    # all of them are usable as they stand.
    # Verified training identities for the checkpoints the main conclusions
    # rest on: a configuration rebuilt and shown to reproduce the checkpoint's
    # own filename hash, which is a stronger statement than an accuracy join.
    # The matched-gap interval at three resampling units. The unit decides
    # the width, and a trained model appears in several comparisons, so
    # neither comparisons nor model pairs are exchangeable.
    _mdep = D.REPO / "results" / "matched_dependence.json"
    add_flag("HasMatchedDependence", _mdep.exists())
    if _mdep.exists():
        import json as _json
        _MD = _json.loads(_mdep.read_text())
        _by_unit = {r["unit"]: r for r in _MD["units"]}
        add("mdepNComparisons", str(_MD["n_comparisons"]))
        add("mdepNModelPairs", str(_MD["n_model_pairs"]))
        add("mdepNModels", str(_MD["n_models"]))
        add("mdepMedianPerModel", str(_MD["median_comparisons_per_model"]))
        add("mdepMaxPerModel", str(_MD["max_comparisons_per_model"]))
        add("mdepMedian", f"{_MD['median_abs_gt_gap']:.3f}")
        for _key, _tag in (("comparisons", "Comp"), ("model pairs", "Pair"),
                           ("models", "Model")):
            _r = _by_unit.get(_key)
            if _r and _r["ci_lo"] is not None:
                add(f"mdep{_tag}CiLo", f"{_r['ci_lo']:.3f}")
                add(f"mdep{_tag}CiHi", f"{_r['ci_hi']:.3f}")
                add(f"mdep{_tag}Width", f"{_r['width']:.3f}")
        _pw = _by_unit.get("model pairs", {}).get("width")
        _mw = _by_unit.get("models", {}).get("width")
        if _pw and _mw:
            add("mdepWidthRatio", f"{_mw / _pw:.1f}")
        # Whether the finding survives the widest honest interval is the
        # question the unit choice was hiding, so it is a flag.
        _ml = _by_unit.get("models", {}).get("ci_lo")
        add_flag("MdepModelCiExcludesZero", bool(_ml and _ml > 0))

    _ckid = D.REPO / "results" / "checkpoint_identity.json"
    add_flag("HasCheckpointIdentity", _ckid.exists())
    if _ckid.exists():
        import json as _json
        _I = _json.loads(_ckid.read_text())
        add("ckIdNTargets", str(_I["n_targets"]))
        add("ckIdNVerified", str(_I["n_verified"]))
        add("ckIdNUnverified", str(_I["n_unverified"]))
        add("ckIdNConfigs", str(len(_I["configs_searched"])))
        add_flag("CkIdAllVerified",
                 _I["n_verified"] == _I["n_targets"] and _I["n_targets"] > 0)
        add_flag("CkIdHashIdentifiesDataset",
                 bool(_I.get("hash_identifies_dataset")))
        add("ckIdNCollisions", str(_I.get("n_cross_dataset_collisions", 0)))
        # Which benchmarks the verified set actually covers. Without this the
        # text said "the checkpoints the conclusions rest on", which reads as
        # all of them; the verified set is the generated benchmarks behind the
        # RQ1 illustrations and the bond study, not the trained models behind
        # the matched RQ2 comparison.
        _vds = sorted({_v["dataset"] for _v in (_I.get("verified") or [])})
        if _vds:
            add("ckIdVerifiedDatasets", _andlist([tex(_d) for _d in _vds]))
            add("ckIdNVerifiedDatasets", str(len(_vds)))
        _coll = _I.get("cross_dataset_collisions") or []
        if _coll:
            add("ckIdCollisionDatasets",
                _andlist([tex(d) for d in _coll[0]["datasets"]]))

    _ckkeys = D.REPO / "results" / "checkpoint_keys.json"
    add_flag("HasCheckpointKeys", _ckkeys.exists())
    if _ckkeys.exists():
        import json as _json
        _K = _json.loads(_ckkeys.read_text())
        add("ckKeyNTotal", str(_K["n_manifest_entries"]))
        add("ckKeyNRecovered", str(_K["n_recovered"]))
        add("ckKeyNAmbiguous", str(_K["n_ambiguous"]))
        add("ckKeyNUnmatched", str(_K["n_unmatched"]))
        _nocell = sum(1 for u in _K["unmatched"]
                      if "ran no cell" in u.get("reason", ""))
        add("ckKeyNNoCell", str(_nocell))
        add("ckKeyNNoAcc", str(_K["n_unmatched"] - _nocell))

    add("nDone", led["done"])
    add("nFailed", led["failed"])
    add("nSkipped", led["skipped"])
    add("nAttempted", sum(led.values()))
    # "Every planned combination completed" was hand-typed prose for several
    # drafts, sitting next to the two macros that could have falsified it. A
    # future sweep with one failed cell would have left the sentence reading
    # the same. The flag makes the claim follow the ledger instead.
    add_flag("SweepComplete", not led["failed"] and not led["skipped"])
    add("nPlanned", COV["n_planned"])
    add("nCurrentInPlan", COV["n_current_in_plan"])
    add("nCarried", COV["n_carried"])
    add("nRecordCells", len(RECS))
    add("nRecords", sum(len(v) for v in RECS.values()))
    add("nClsRows", len(CLS))
    add("nRegRows", len(REG))
    add("nRowsTotal", len(CLS) + len(REG))
    add("nDatasetsCurrent", len(COV["datasets_current"]))
    add("nBackbonesCurrent", len(COV["backbones_current"]))
    add("nAttributorsCurrent", len(COV["attributors_current"]))
    add("nDatasetsAll", len({r["dataset"] for r in list(CLS) + list(REG)}))
    add("nAttributorsAll", len({r["attributor"] for r in list(CLS) + list(REG)}))

    fails = D.failure_reasons()
    for msg, cells in fails.items():
        if "numpy" in msg:
            add("nFailCudaNumpy", len(cells))
        elif "same device" in msg:
            add("nFailDeviceMismatch", len(cells))
        elif "more than 1 value per channel" in msg:
            add("nFailBatchNorm", len(cells))
        elif "NoneType" in msg:
            add("nFailNoneType", len(cells))
    add("nFailReasons", len(fails))
    mutag_failed = sum(1 for e in D.load_ledger()
                       if e["dataset"] == "MUTAG" and e["status"] == "failed")
    add("nMutagFailed", mutag_failed)

    # --- ground-truth cells -------------------------------------------------
    gt_cells = [r for r in CLS if r["gt_auroc"] is not None
                and r["occ_spearman"] is not None]
    add("nGtCells", len(gt_cells))
    add("nGtCurrent", sum(1 for r in gt_cells if r["provenance"] == "current"))
    # "Faithful but wrong" reads a *sign* off occ_spearman, so cells where the
    # occlusion operator does not move the prediction cannot qualify: a small
    # positive rho there is noise, not faithfulness. GT AUROC does not depend on
    # occlusion, so nAntiAligned below is unaffected and stays over all cells.
    _inert_ds = D.inert_datasets(RECS)
    fbw = [r for r in gt_cells if r["dataset"] not in _inert_ds
           and r["occ_spearman"] > 0 and r["gt_auroc"] < 0.5]
    add("nFaithfulButWrong", len(fbw))
    add("nGtCellsResponsive",
        sum(1 for r in gt_cells if r["dataset"] not in _inert_ds))
    add("nAntiAligned", sum(1 for r in gt_cells if r["gt_auroc"] < 0.5))
    # The denominator the faithful-but-wrong count is actually taken over.
    # nAntiAligned spans every GT cell, inert datasets included, but a cell
    # whose occlusion operator does not move the prediction cannot qualify as
    # faithful-but-wrong, so dividing by nAntiAligned understates the rate.
    add("nAntiAlignedResponsive",
        sum(1 for r in gt_cells if r["gt_auroc"] < 0.5
            and r["dataset"] not in _inert_ds))
    add("nNoGtCells", sum(1 for r in list(CLS) + list(REG)
                          if r.get("gt_auroc") is None))

    # --- the Faber partition: does the model actually read the rationale? ----
    # Faber et al. object that a low GT AUROC may be a fact about the model, not
    # the attribution, when the model does not use the labelled substructure.
    # That is testable per molecule: occlude the ground truth and see whether
    # the prediction collapses. Same rule as molsanity.audit.rationale, applied
    # to the committed records so the paper and the report cannot drift.
    #
    # Two things the first version of this got wrong, both corrected here.
    # (1) Reliance is a property of (molecule, model, split): it does not depend
    #     on the attributor, so pooling over attributor arms counts one molecule
    #     once per arm and inflates every count by the arm multiplicity. The
    #     prose says "molecules", so the partition is taken over molecules.
    # (2) Reliance is a ratio of occlusion movements, so on a dataset where
    #     occlusion does not move the prediction it is noise over noise. Those
    #     datasets are excluded, by measurement rather than by name.
    # (3) Reliance is computed from the model and the ground-truth mask alone,
    #     so sibling arms must agree on it. Two of them do not, because they
    #     were scored against a different predictor (see odd_sample_arms /
    #     prediction_consensus), so the molecule's reliance is the median over
    #     its arms: one divergent arm cannot flip the verdict, and the number
    #     of molecules whose arms disagreed at all is reported.
    inert = D.inert_datasets(RECS)
    per_mol: dict[tuple, list] = {}
    gt_of: dict[tuple, list] = {}
    n_records = 0
    for key, recs in RECS.items():
        if key[0] in inert:
            continue
        for r in recs:
            rel, gt = r.get("rationale_reliance"), r.get("gt_auroc")
            if rel is None or gt is None:
                continue
            try:
                rel, gt = float(rel), float(gt)
            except (TypeError, ValueError):
                continue
            if rel != rel or gt != gt:
                continue
            n_records += 1
            molecule = (key[0], key[1], key[3], r.get("graph_id"))
            per_mol.setdefault(molecule, []).append(rel)
            gt_of.setdefault(molecule, []).append(gt)
    n_disputed = sum(1 for v in per_mol.values()
                     if len(v) > 1 and max(v) - min(v) > 1e-6)
    # Each quantity in its own unit: the partition is over molecules, because
    # reliance is a property of the molecule and the model; the GT AUROCs and
    # the anti-aligned count are over attribution records, because an
    # attribution is what is being judged correct or not.
    n_uses_mol = n_ignores_mol = 0
    uses, ignores = [], []
    for molecule, rels in per_mol.items():
        if st.median(rels) > D.RELIANCE_USES:
            n_uses_mol += 1
            uses.extend(gt_of[molecule])
        else:
            n_ignores_mol += 1
            ignores.extend(gt_of[molecule])
    add_flag("HasFaberPartition", bool(uses) and bool(ignores))
    if uses and ignores:
        anti = [g for g in uses if g < 0.5]
        add("nFaberUses", f"{n_uses_mol:,}")
        add("nFaberIgnores", f"{n_ignores_mol:,}")
        add("faberGtUses", num(st.mean(uses)))
        add("faberGtIgnores", num(st.mean(ignores)))
        add("nFaberAntiDespiteUse", f"{len(anti):,}")
        add("faberFracAntiDespiteUse", num(len(anti) / len(uses)))
        # Traceability for the correction: the units of each number above, how
        # many attribution records they rest on, and what was excluded.
        add("nFaberRecords", f"{n_records:,}")
        add("nFaberUsesRecords", f"{len(uses):,}")
        add("nFaberMolecules", f"{n_uses_mol + n_ignores_mol:,}")
        add("nFaberInertExcluded", str(len(inert)))
        add("nFaberDisputedMolecules", f"{n_disputed:,}")

    # --- abstention: what a practitioner can do with no ground truth ---------
    # Reuses the package implementation rather than reimplementing the curves,
    # so the paper and ABSTENTION.md cannot disagree. Every signal ranked here
    # is computable at inference time, without any rationale labels.
    ranked = []
    try:
        import sys
        root = str(Path(__file__).resolve().parents[2])
        if root not in sys.path:
            sys.path.insert(0, root)
        from molsanity.audit.abstention import rank_signals, risk_operating_point

        ranked = rank_signals([r for recs in RECS.values() for r in recs])
    except Exception as exc:  # noqa: BLE001
        print(f"  abstention macros unavailable ({type(exc).__name__}: {exc})")
    add_flag("HasAbstention", bool(ranked))
    if ranked:
        best, worst = ranked[0], ranked[-1]
        SIGNAL_LABEL = {"confidence": "predicted confidence",
                        "rationale_reliance": "rationale reliance",
                        "occ_spearman": "occlusion faithfulness",
                        "stability": "cross-checkpoint stability",
                        "motif_top1_share": "motif top-1 share"}
        add("nAbstainSignals", len(ranked))
        add("abstainBest", SIGNAL_LABEL.get(best["signal"], best["signal"]))
        add("abstainBestLift", num(best["lift"]))
        add("abstainWorst", SIGNAL_LABEL.get(worst["signal"], worst["signal"]))
        add("abstainWorstLift", num(worst["lift"]))
        add("nAbstainNeg", sum(1 for r in ranked if r["lift"] <= 0))
        add("abstainFullBelow", num(best["frac_below_chance_full"]))
        add("nAbstainRecords", f"{best['n']:,}")
        TARGET = 0.10
        add("abstainTarget", f"{100 * TARGET:.0f}\\%")
        op = risk_operating_point(best["curve"], max_below_chance=TARGET)
        add_flag("HasAbstainOp", op is not None)
        if op is not None:
            add("abstainCoverage", f"{100 * op['coverage']:.0f}\\%")
            add("abstainBelow", num(op["frac_below_chance"]))
            add("abstainKeptGt", num(op["mean_target"]))
            add("nAbstainKept", f"{op['n_kept']:,}")
        # The target is not always reachable, and on this run it is not: the
        # below-chance share bottoms out above it at every coverage. That is a
        # result, so report the floor rather than let a conditional branch
        # vanish and leave the paragraph without an operating point at all --
        # which is exactly what happened, in a shipped preprint.
        _floor = min(best["curve"], key=lambda c: (c["frac_below_chance"],
                                                   -c["coverage"]))
        add_flag("HasAbstainFloor", bool(best["curve"]))
        add("abstainFloorBelow", num(_floor["frac_below_chance"]))
        add("abstainFloorCoverage", f"{100 * _floor['coverage']:.0f}\\%")
        add("abstainFloorGt", num(_floor["mean_target"]))
        add("nAbstainFloorKept", f"{_floor['n_kept']:,}")
        add("abstainFullGt", num(best["curve"][0]["mean_target"]))

    # --- the within-dataset shift contrasts (only the split changes) --------
    tags = {"IntegratedGradients": "IG", "Saliency": "Sal",
            "InputXGradient": "IxG", "GuidedBackprop": "GBP",
            "GNNExplainer": "GNNE", "PGExplainer": "PGE",
            "SubgraphX": "SGX"}
    add("nArms", len(ARMS))

    # --- the pooled molecular result -----------------------------------------
    # Per arm the 7-point rank correlation is a weak instrument; pooled over
    # every molecular ground-truth cell it is the paper's central claim. Only
    # datasets with a real Bemis-Murcko scaffold: the non-molecular arms have a
    # degenerate scaffold split and cannot enter a shift contrast.
    #
    # Built from CLS, whose rows load_results() has already collapsed to the
    # across-seed mean per cell. Computing it instead from the per-molecule
    # records under artifacts/audit -- which carry a single seed per cell --
    # silently reports rho = -0.255 (p = 0.152) in place of the seed-averaged
    # -0.353 (p = 0.044). With the median across-seed sd on occlusion rho at
    # 0.146, one seed is not the quantity to correlate, and the two answers sit
    # on opposite sides of every conventional threshold.
    # Benzene and FluorideCarbonyl sat out one reported sweep. In the
    # 2026-08-05 run their loader dropped the archive's SMILES, so Bemis-Murcko
    # had nothing to work with and all six of their scaffold splits came back
    # DEGENERATE at 0.0% grouped; pooling them then would have put a
    # deterministic partition into the shift contrast. SCAFFOLD_SPLIT_VERSION 3
    # carries the SMILES and the 2026-08-06 run gives them real partitions, so
    # they are in. They are in whatever they do to the pooled estimate: the
    # exclusion was justified by the degenerate split and by nothing else, and
    # leaving them out once that reason expired would be selecting arms on
    # their result.
    def _paired_cells(arms):
        """(dataset, backbone, attributor) -> {split: (gt, occ)} over `arms`."""
        by = {}
        for r in CLS:
            if r["dataset"] not in arms:
                continue
            g, o = r.get("gt_auroc"), r.get("occ_spearman")
            if g is None or o is None:
                continue
            by.setdefault((r["dataset"], r["backbone"], r["attributor"],
                           r["split"]), []).append((g, o))
        out = {}
        for (ds, bb, at, sp), vals in by.items():
            out.setdefault((ds, bb, at), {})[sp] = (
                st.mean(v[0] for v in vals), st.mean(v[1] for v in vals))
        return {k: v for k, v in out.items() if {"random", "scaffold"} <= set(v)}

    per_cell = _paired_cells(MOLECULAR_GT)
    seeds = [r.get("n_seeds", 1) for r in CLS
             if r["dataset"] in MOLECULAR_GT and r.get("gt_auroc") is not None]
    add("nPooledSeeds", min(seeds) if seeds else 1)

    # Whether the committed per-molecule records say which seed wrote them.
    # The old layout put no seed in the path, so each seed of a cell
    # overwrote the last; the layout is fixed (molsanity/audit/paths.py) but
    # the records these tests are computed from predate the fix and carry
    # seed=None. The limitation paragraph said the selection tests are
    # computed "within a single seed's records", which reads as though the
    # seed were known. It is not recorded and cannot be recovered without a
    # re-run, and that is a different and worse fact, so it is counted here
    # rather than left to the wording.
    try:
        from molsanity.audit.paths import iter_record_files
        _rf = list(iter_record_files(D.RES / "artifacts" / "audit"))
    except Exception:                                      # noqa: BLE001
        _rf = []
    if _rf:
        _flat = [r for r in _rf if r.seed is None]
        add("nAuditRecordFiles", str(len(_rf)))
        add("nAuditRecordFilesSeedless", str(len(_flat)))
        add_flag("HasSeedlessAuditRecords", bool(_flat))
        add_flag("AllAuditRecordsSeedless", len(_flat) == len(_rf))

    # The same pooled statistic restricted to the three arms this work reported
    # before Benzene and FluorideCarbonyl were loadable. Recomputed here, from
    # this run's artefacts, rather than quoted from the earlier preprint: the
    # prose compares the two and neither number should be typed by hand.
    _prior = _paired_cells(PRIOR_GT)
    add_flag("HasPriorPool", len(_prior) >= 8 and len(_prior) < len(per_cell))
    if _prior:
        _pk = sorted(_prior)
        add("nPooledPriorCells", len(_pk))
        add("nPooledPriorArms", len({k[0] for k in _pk}))
        for sp, tag in (("random", "Ind"), ("scaffold", "Shift")):
            r, pv = D.spearman([_prior[k][sp][1] for k in _pk],
                               [_prior[k][sp][0] for k in _pk])
            add(f"pooledPrior{tag}Rho", num(r))
            add(f"pooledPrior{tag}P",
                "\\ensuremath{<}0.001" if pv < 0.001 else f"{pv:.3f}")

    # --- compute cost, parsed from the run log, never typed --------------------
    # JCIM asks for reproduction cost. Timings are derived from the committed
    # log's timestamps so they cannot drift from the run they describe.
    import datetime as _dt
    import glob as _glob
    import re as _re
    logs = sorted(_glob.glob(str(D.REPO / "results" / "logs" / "run_*.log")))
    add_flag("HasCompute", bool(logs))
    if logs:
        lines = Path(logs[-1]).read_text().splitlines()
        stamp = lambda l: _dt.datetime.strptime(l[:19], "%Y-%m-%d %H:%M:%S")
        _t0, _t1 = stamp(lines[0]), stamp(lines[-1])
        _wall = (_t1 - _t0).total_seconds()
        add("computeWall", f"{_wall / 60:.0f}")
        add("computeWallH", f"{_wall / 3600:.1f}")
        add("computeStart", _t0.strftime("%Y-%m-%d %H:%M"))
        add("computeEnd", _t1.strftime("%Y-%m-%d %H:%M"))
        add("nComputeLogs", len(logs))
        n_done = sum(1 for l in lines if "] DONE" in l)
        n_cached = sum(1 for l in lines if "[cached]" in l)
        add("nComputeCached", n_cached)
        add("nComputeFresh", n_done - n_cached)
        add("nComputeCellRuns", n_done)
        # The sweep log above is ONE invocation and covers the main sweep only.
        # Every arm added during revision (the matched-pair test, the attention
        # arm, the endpoint probes, the reproductions) ran as its own
        # invocation and its log is committed, filtered to timestamped lines,
        # under results/logs/arms/. Reporting only the first understates the
        # cost of reproducing this paper several-fold, and JCIM asks for that
        # cost, so both are emitted and the prose gives both.
        import gzip as _gz
        _arms = sorted((D.REPO / "results" / "logs" / "arms").glob("*.log.gz"))
        if _arms:
            _arm_runs, _arm_secs, _arm_names = 0, 0.0, []
            for _a in _arms:
                _ls = _gz.open(_a, "rt", errors="ignore").read().splitlines()
                _ts = [l for l in _ls if _re.match(r"^\d{4}-\d\d-\d\d \d\d:", l)]
                if not _ts:
                    continue
                _arm_names.append(_a.name.replace(".log.gz", ""))
                _arm_runs += sum(1 for l in _ls if "] DONE" in l)
                _arm_secs += (stamp(_ts[-1]) - stamp(_ts[0])).total_seconds()
            add("nArmLogs", str(len(_arm_names)))
            add("nArmCellRuns", str(_arm_runs))
            add("armWallH", f"{_arm_secs / 3600:.0f}")
            add("nTotalCellRuns", str(n_done + _arm_runs))
            add("totalWallH", f"{(_wall + _arm_secs) / 3600:.0f}")
            add_flag("HasArmLogs", True)
        else:
            add_flag("HasArmLogs", False)
        # NB: never bind `m` here -- add() closes over the accumulator list of
        # that name, and a loop variable called `m` silently replaces it with a
        # regex match, so every later add() raises on a NoneType.
        durs, last = [], None
        for l in lines:
            hit = _re.search(r"\[cell (\S+?)\] DONE", l)
            if not hit:
                continue
            ts = stamp(l)
            if last and "[cached]" not in l:
                durs.append((hit.group(1).split("__")[2], (ts - last).total_seconds()))
            last = ts
        by = {}
        for a, d in durs:
            by.setdefault(a, []).append(d)
        for attr, tag in (("SubgraphX", "Sgx"), ("IntegratedGradients", "Ig")):
            v = sorted(by.get(attr, []))
            if v:
                add(f"cell{tag}Min", f"{v[len(v) // 2] / 60:.0f}")
                add(f"nCell{tag}", len(v))
        # A resumed sweep's final invocation may re-execute only a handful of
        # cells, so the log it leaves behind need not contain both attributors
        # or any training at all. The cost comparison then cannot be made and
        # the prose that quotes it has to disappear rather than default.
        add_flag("HasCostRatio",
                 bool(by.get("SubgraphX") and by.get("IntegratedGradients")))
        if by.get("SubgraphX") and by.get("IntegratedGradients"):
            a = sorted(by["SubgraphX"])[len(by["SubgraphX"]) // 2]
            b = sorted(by["IntegratedGradients"])[len(by["IntegratedGradients"]) // 2]
            add("cellCostRatio", f"{a / b:.0f}")
        # What a reader who starts from an empty cache should budget. The
        # committed invocation reused part of its matrix, so its wall clock is
        # not that number; this prices every planned cell-run at the median
        # observed for its own attributor in this same log. Reported as an
        # estimate, and labelled as one -- a cold total is not something this
        # run ever paid, and quoting a measured-looking figure for it would be
        # inventing a measurement.
        _med = {a: sorted(v)[len(v) // 2] for a, v in by.items() if v}
        _planned = {}
        for l in lines:
            hit = _re.search(r"\[cell (\S+?)\] DONE", l)
            if hit:
                a = hit.group(1).split("__")[2]
                _planned[a] = _planned.get(a, 0) + 1
        add_flag("HasColdEstimate", bool(_med) and set(_planned) <= set(_med))
        if _med and set(_planned) <= set(_med):
            add("computeColdEstH",
                f"{sum(n * _med[a] for a, n in _planned.items()) / 3600:.0f}")
        # Total fresh compute in the log, and how much of it one attributor
        # took, which is the cost-as-selection-pressure argument in one number.
        _fresh_s = sum(sum(v) for v in by.values())
        if _fresh_s:
            add("computeFreshH", f"{_fresh_s / 3600:.1f}")
            if by.get("SubgraphX"):
                add("sgxComputeShare", f"{100 * sum(by['SubgraphX']) / _fresh_s:.0f}")
        trains, last = [], None
        for l in lines:
            dated = _re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", l)
            if dated and _re.search(r"\[(cell|stage cell_)", l):
                last = stamp(l)
            if "Saved checkpoint" in l and "_early" not in l and dated and last:
                trains.append((stamp(l) - last).total_seconds())
        add_flag("HasTrainMedian", bool(trains))
        if trains:
            trains.sort()
            add("trainMedian", f"{trains[len(trains) // 2]:.0f}")
    # --- the model-blind floor on the planted key (R1.2) -------------------
    # A rule that reads no model at all, scored on the same molecules as the
    # explainers. The abstract quotes it, so it has to come from the artifact.
    _mb_path = HERE.parents[1] / "results" / "mage_benchmark.json"
    add_flag("HasModelBlindFloor", _mb_path.exists())
    if _mb_path.exists():
        import json as _json
        _MB = _json.loads(_mb_path.read_text(encoding="utf-8"))
        _blind = {}
        for _c in _MB.get("cells", []):
            if _c.get("gt_auroc_mean") is None:
                continue
            _blind.setdefault(_c["attributor"], []).append(_c["gt_auroc_mean"])
        # A model-blind rule returns the same score on every backbone.
        _const = {k: v for k, v in _blind.items()
                  if len(set(round(x, 6) for x in v)) == 1 and len(v) > 1}
        if _const:
            _best = max(_const.items(), key=lambda kv: kv[1][0])
            add("blindBestRule", tex(_best[0]))
            add("blindBestAuroc", f"{_best[1][0]:.3f}")
            add("blindBestBackbones", str(len(_best[1])))
            add("blindNRules", str(len(_const)))
        _learned = [c["gt_auroc_mean"] for c in _MB.get("cells", [])
                    if c.get("gt_auroc_mean") is not None
                    and c["attributor"] not in _const]
        if _learned:
            add("blindBeatenMax", f"{max(_learned):.3f}")
            add("blindNLearnedCells", str(len(_learned)))

    # --- the worked example in the protocol figure ------------------------
    # Figure 1 applies the four checks to one molecule. The caption quotes the
    # same values the figure prints, from the file the figure wrote, so the two
    # cannot disagree.
    _pex = HERE.parent / "generated" / "protocol_example.json"
    add_flag("HasProtocolExample", _pex.exists())
    if _pex.exists():
        import json as _json
        _PE = _json.loads(_pex.read_text(encoding="utf-8"))
        add("pexDataset", tex(_PE["dataset"]))
        add("pexBackbone", tex(_PE["backbone"]))
        add("pexAtoms", str(_PE["n_atoms"]))
        add("pexLabelled", str(_PE["n_labelled"]))
        add("pexLabelledPct", f"{100 * _PE['labelled_fraction']:.0f}")
        add("pexMedianPct",
            f"{100 * _PE['benchmark_median_fraction']:.0f}")
        add("pexNMasked", f"{_PE['n_molecules_with_a_usable_mask']:,}")
        add("pexConfidence", f"{_PE['confidence']:.3f}")
        # The audit's own quantities, not a local recomputation. key_drop and
        # rest_drop came from an occlusion written inside the figure script and
        # compared directly; the gate passes a molecule on
        # reliance = delta_gt / (|delta_gt| + |delta_complement|) against its
        # own threshold, so those are what the caption now quotes.
        add("pexDeltaGt", f"{_PE['delta_gt']:+.2f}")
        add("pexDeltaRest",
            "0.00" if abs(_PE["delta_complement"]) < 0.005
            else f"{_PE['delta_complement']:+.2f}")
        add("pexReliance", f"{_PE['reliance']:+.2f}")
        add("pexRelianceThreshold", f"{_PE['reliance_threshold']:+.2f}")
        add_flag("PexUsesRationale", bool(_PE["uses_rationale"]))
        if _PE.get("blind_best_auroc") is not None:
            add("pexBlindAuroc", f"{_PE['blind_best_auroc']:.3f}")
            add("pexBlindThreshold", f"{_PE['blind_answered_threshold']:.2f}")
            add_flag("PexBlindAnswers",
                     _PE["blind_best_auroc"] > _PE["blind_answered_threshold"])
        else:
            add_flag("PexBlindAnswers", False)
        add("pexRingAtoms", str(_PE["n_ring_atoms"]))
        add_flag("PexRingMatchesKey", bool(_PE["ring_matches_key"]))
        if _PE.get("jaccard_blind_key") is not None:
            add("pexBlindOverlap", f"{_PE['jaccard_blind_key']:.2f}")

    # --- the model-blind floor on a real-molecule key (R1.2) --------------
    # The same head-to-head as above, on Benzene rather than on this project's
    # own synthetic dataset: the blind rules and the attributors score the same
    # molecules, through the same pipeline, on checkpoints whose training
    # identity is verified in results/checkpoint_identity.json, by
    # reproducing the filename hash from a rebuilt configuration.
    _mbz = HERE.parents[1] / "results" / "mage_benchmark_benzene.json"
    add_flag("HasBlindMatchedReal", _mbz.exists())
    if _mbz.exists():
        import json as _json
        _BZ = _json.loads(_mbz.read_text(encoding="utf-8"))
        _by = {}
        for _c in _BZ.get("cells", []):
            if _c.get("gt_auroc_mean") is None:
                continue
            _by.setdefault(_c["attributor"], {})[_c["backbone"]] = \
                _c["gt_auroc_mean"]
        # A rule that reads no model returns the same score on every backbone.
        _const = {a: v for a, v in _by.items()
                  if len(v) > 1 and len({round(x, 6) for x in v.values()}) == 1}
        _learned = {a: v for a, v in _by.items() if a not in _const}
        if _const and _learned:
            _bname, _bvals = max(_const.items(),
                                 key=lambda kv: list(kv[1].values())[0])
            _bv = list(_bvals.values())[0]
            _cells = [(a, b, s) for a, v in _learned.items()
                      for b, s in v.items()]
            _below = [c for c in _cells if c[2] < _bv]
            add("bzDataset", tex(_BZ["dataset"]))
            add("bzEligible", f"{_BZ['n_eligible']:,}")
            add("bzBlindRule", tex(_bname))
            add("bzBlindAuroc", f"{_bv:.3f}")
            add("bzBlindBackbones", str(len(_bvals)))
            add("bzNLearnedCells", str(len(_cells)))
            add("bzNBelowBlind", str(len(_below)))
            add("bzNAttrBelowSomewhere", str(len({c[0] for c in _below})))
            add("bzNAttributors", str(len(_learned)))
            _bestattr = max(_learned.items(),
                            key=lambda kv: max(kv[1].values()))
            add("bzBestAttr",
                "\\mbox{" + tex(SHORT.get(_bestattr[0], _bestattr[0])) + "}")
            add("bzBestAuroc", f"{max(_bestattr[1].values()):.3f}")
            add("bzBestAttrMin", f"{min(_bestattr[1].values()):.3f}")
            _worst = min(_cells, key=lambda c: c[2])
            add("bzWorstAuroc", f"{_worst[2]:.3f}")
            add("bzWorstAttr",
                "\\mbox{" + tex(SHORT.get(_worst[0], _worst[0])) + "}")
            add_flag("BzEveryAttrBelowSomewhere",
                     len({c[0] for c in _below}) == len(_learned))

    # --- the model-blind survey across every answer key (R1.2) ------------
    # baseline_floor.json scores three rules that never consult a model on each
    # benchmark's own labels. It is the fourth suitability check applied as a
    # survey, where mage_benchmark.json above is the matched head-to-head on
    # one benchmark. Both are reported: the survey says which keys a trivial
    # rule reproduces, the head-to-head says whether an attributor beats it on
    # the same molecules.
    _bf_path = HERE.parents[1] / "results" / "baseline_floor.json"
    add_flag("HasBaselineSurvey", _bf_path.exists())
    if _bf_path.exists():
        import json as _json
        _BF = _json.loads(_bf_path.read_text(encoding="utf-8"))
        _thr = _BF["answered_by_baseline_threshold"]
        _scored = [d for d in _BF["datasets"] if "baselines" in d
                   and d.get("best_baseline_auroc") is not None]
        _ans = [d for d in _scored if d.get("key_answered_by_baseline")]
        add("blindSurveyThreshold", f"{_thr:.2f}")
        add("blindSurveyNScored", str(len(_scored)))
        add("blindSurveyNAnswered", str(len(_ans)))
        # The count alone produced "1 benchmarks" in a caption once the
        # AlkaneCarbonyl spec landed and the blocked set fell from two to one.
        # Emit the whole phrase, named, so it agrees with itself whatever the
        # count becomes.
        _blocked = [d["dataset"] for d in _BF["datasets"]
                    if "baselines" not in d]
        add("blindSurveyNBlocked", str(len(_blocked)))
        add("blindSurveyBlockedPhrase",
            "no benchmark in the baseline sweep is unloadable" if not _blocked
            else (tex(_blocked[0]) + " is named in the baseline sweep but is "
                  "not loadable as a dataset" if len(_blocked) == 1
                  else (_andlist([tex(b) for b in _blocked]) +
                        " are named in the baseline sweep but are not loadable "
                        "as datasets")))
        # Named individually, because which benchmark fails matters more than
        # how many do: a planted synthetic key failing is expected, a real
        # molecular benchmark failing is the finding.
        for _d in _scored:
            _slug = _re.sub(r"[^A-Za-z]", "", _d["dataset"])
            add(f"blindBest{_slug}", f"{_d['best_baseline_auroc']:.3f}")
            _bn = max((b for b in _d["baselines"].items()
                       if b[0] != "Random" and b[1].get("auroc") is not None),
                      key=lambda kv: kv[1]["auroc"], default=None)
            if _bn:
                add(f"blindRule{_slug}", tex(_bn[0]))
            add(f"blindKeyed{_slug}",
                f"{_d['graphs_with_a_usable_key']:,}")
        if _ans:
            _worst = max(_ans, key=lambda d: d["best_baseline_auroc"])
            add("blindSurveyWorstKey", tex(_worst["dataset"]))
            add("blindSurveyWorstAuroc",
                f"{_worst['best_baseline_auroc']:.3f}")
            # The real-molecule case, which is the one a reviewer will press on.
            _real = [d for d in _ans if d["dataset"] != "SynthMotifs"]
            add_flag("HasBlindRealKey", bool(_real))
            if _real:
                _r = max(_real, key=lambda d: d["best_baseline_auroc"])
                add("blindRealKey", tex(_r["dataset"]))
                add("blindRealAuroc", f"{_r['best_baseline_auroc']:.3f}")
                add("blindRealKeyed", f"{_r['graphs_with_a_usable_key']:,}")
                _rb = max((b for b in _r["baselines"].items()
                           if b[0] != "Random"
                           and b[1].get("auroc") is not None),
                          key=lambda kv: kv[1]["auroc"], default=None)
                if _rb:
                    add("blindRealRule", tex(_rb[0]))

    # --- the clustered re-analysis of the transfer test (R1.5) -------------
    # The registered test treats 120 arms as independent. They are 4 datasets x
    # 5 backbones x 6 attributors, so the prose has to be able to quote what
    # respecting that design does to the uncertainty.
    # ------------------------------------------------------------------ #
    # RQ2: how far do explanation scores move between models that predict
    # equally well and are equally well calibrated?
    #
    # results/backbone_matched_v2.json holds every ordered backbone pair on a
    # shared molecule set with the same attributor, seed and split, together
    # with each model's held-out accuracy and expected calibration error. The
    # strata differ only in how tightly the two models are required to match,
    # which is what makes the comparison a control rather than an observation:
    # if the explanation gap were an accuracy artefact it would shrink as the
    # matching tightens.
    #
    # The sampling unit is the model pair, not the row. Six attributors run on
    # the same two checkpoints, so the 396 rows are 66 model pairs seen six
    # times each, and an interval computed over the rows would be too narrow by
    # construction. The interval below resamples whole model pairs.
    _bm_path = HERE.parents[1] / "results" / "backbone_matched_v2.json"
    add_flag("HasBackboneMatched", _bm_path.exists())
    if _bm_path.exists():
        import json as _jbm
        import random as _rbm
        import statistics as _sbm

        _BM = _jbm.loads(_bm_path.read_text(encoding="utf-8"))
        _bm_pairs = _BM["pairs"]
        _acc_tol, _ece_tol = _BM["acc_tol"], _BM["ece_tol"]
        _matched = [_q for _q in _bm_pairs
                    if _q["abs_acc_gap"] <= _acc_tol
                    and _q["abs_ece_gap"] <= _ece_tol]
        _gaps = [_q["abs_gt_gap"] for _q in _matched]
        _units = {}
        for _q in _matched:
            _units.setdefault((_q["dataset"], _q["split"], _q["seed"],
                               _q["backbone_a"], _q["backbone_b"]), []).append(
                _q["abs_gt_gap"])

        add("bbmAccTol", f"{_acc_tol:.2f}")
        add("bbmLooseTol", f"{_BM.get('loose_acc_tol', 0.05):.2f}")
        add("bbmEceTol", f"{_ece_tol:.2f}")
        add("bbmNPairs", f"{len(_matched):,}")
        add("bbmNModelPairs", str(len(_units)))
        add("bbmNAttributors",
            str(_BM["matched_on_accuracy_and_calibration"]["n_attributors"]))
        add("bbmNDatasets",
            str(len(_BM["matched_on_accuracy_and_calibration"]["datasets"])))
        add("bbmMedianGap", f"{_sbm.median(_gaps):.3f}")
        add("bbmMaxGap", f"{max(_gaps):.3f}")
        # The threshold is emitted beside the count it produces, so the prose
        # cannot quote one and compute the other.
        _bbm_thr = 0.10
        add("bbmGapThreshold", f"{_bbm_thr:.2f}")
        add("bbmPctOverTenth",
            f"{100 * sum(1 for _g in _gaps if _g > _bbm_thr) / len(_gaps):.0f}")
        add("bbmMedianAccGap",
            f"{_sbm.median([_q['abs_acc_gap'] for _q in _matched]):.3f}")
        add("bbmMedianEceGap",
            f"{_sbm.median([_q['abs_ece_gap'] for _q in _matched]):.3f}")

        # Cluster bootstrap over model pairs. Seeded, so the interval is the
        # same on every build.
        _keys = list(_units)
        _rng = _rbm.Random(20261227)
        _boot = []
        for _ in range(2000):
            _draw = [_units[_keys[_rng.randrange(len(_keys))]]
                     for _ in range(len(_keys))]
            _flat = [_g for _grp in _draw for _g in _grp]
            _boot.append(_sbm.median(_flat))
        _boot.sort()
        add("bbmMedianCiLo", f"{_boot[int(0.025 * len(_boot))]:.3f}")
        add("bbmMedianCiHi", f"{_boot[int(0.975 * len(_boot))]:.3f}")
        add("bbmBootN", str(len(_boot)))

        # The gradient across strata: does matching the models more tightly
        # close the explanation gap?
        # Four strata, not three. The figure plots all four and the prose used
        # to name only three, so a reader comparing them would find a step the
        # text did not mention. It is also the one step where the gap does not
        # fall, which is worth saying rather than omitting.
        # "SamePred" was a bad name for this stratum and the prose read the
        # name rather than the definition. Every stratum here, the unmatched
        # one included, scores only molecules on which the two models agree;
        # what distinguishes matched_same_prediction is the tighter accuracy
        # tolerance. The stratum that actually relaxes the same-prediction
        # requirement is matched_all_shared_molecules, emitted below.
        for _tag, _key in (("Unmatched", "unmatched"),
                           ("Loose", "matched_loose"),
                           ("AccTight", "matched_same_prediction"),
                           ("AllShared", "matched_all_shared_molecules"),
                           ("Strict", "matched_on_accuracy_and_calibration")):
            _s = _BM.get(_key)
            if _s:
                add(f"bbm{_tag}MedianGap", f"{_s['median_abs_gt_gap']:.3f}")
                add(f"bbm{_tag}NPairs", f"{_s['n_pairs']:,}")
                add(f"bbm{_tag}MedianAccGap", f"{_s['median_abs_acc_gap']:.3f}")
        # Does tightening the match reduce the gap at all? Stated as a flag so
        # the prose cannot assert the direction the data does not show.
        _u = _BM["unmatched"]["median_abs_gt_gap"]
        _m = _BM["matched_on_accuracy_and_calibration"]["median_abs_gt_gap"]
        add_flag("BbmMatchingNarrowsGap", _m < _u)
        add("bbmGapNarrowing", f"{_u - _m:.3f}")
        add("bbmGapNarrowingPct", f"{100 * (_u - _m) / _u:.0f}")

    # Run-to-run spread, which replaced a hand-typed GPU/CPU range that no
    # artifact produced. The flag is false until the probe has been run, so the
    # paragraph says the spread is unmeasured rather than asserting one.
    # Native bond attributions, and the per-molecule form of the statistic that
    # the earlier draft reported only pooled. The pooled number ranks edges of
    # different molecules against each other, which is not the comparison the
    # audit is about and makes the edge look like the sampling unit.
    _edge_path = HERE.parents[1] / "results" / "edge_attribution.json"
    if _edge_path.exists():
        import json as _json
        _ED = _json.loads(_edge_path.read_text())
        _ec = [c for c in _ED.get("cells", []) if c.get("edge_scores")]
        _with_pm = [c for c in _ec
                    if (c.get("node_per_molecule_native") or {}).get("median")
                    is not None
                    and (c.get("node_per_molecule_projected") or {}).get("median")
                    is not None]
        add_flag("HasEdgePerMolecule", bool(_with_pm))
        if _with_pm:
            add("edgeDataset", tex(str(_ED.get("dataset", ""))))
            add("edgeNGraphs", str(_ED.get("n_graphs_scored", 0)))
            add("edgeNCells", str(len(_ec)))
            # Two different comparisons live here and they were conflated.
            #
            # The BOND-TO-ATOM comparison is edge_auroc against
            # node_auroc_projected: does a result that is above chance when
            # read on bonds fall below chance once those bond scores are
            # projected onto atoms. That is the claim the section makes.
            #
            # The NATIVE-AGAINST-PROJECTED comparison is node_auroc_native
            # against node_auroc_projected: two ways of getting an atom score,
            # one scoring atoms directly and one projecting from bonds. It is a
            # real finding about the projection, but it says nothing about
            # bonds against atoms, because both sides are atom scores.
            #
            # The published counts (6 pooled, 7 per molecule) were the second
            # comparison presented as the first. The first is 1 either way.
            _bond_pool = [c for c in _with_pm
                          if c.get("edge_auroc") is not None
                          and c.get("node_auroc_projected") is not None
                          and c["edge_auroc"] > 0.5 >= c["node_auroc_projected"]]
            _bond_perm = [c for c in _with_pm
                          if (c.get("edge_per_molecule") or {}).get("median")
                          is not None
                          and c["edge_per_molecule"]["median"] > 0.5
                          >= c["node_per_molecule_projected"]["median"]]
            add("edgeNBondToAtomPooled", str(len(_bond_pool)))
            add("edgeNBondToAtomPerMolecule", str(len(_bond_perm)))
            add_flag("HasEdgeBondToAtom", bool(_bond_pool or _bond_perm))
            _bt = (_bond_perm or _bond_pool)
            if _bt:
                _b = _bt[0]
                _bp = _b["node_per_molecule_projected"]
                add("edgeBondToAtomCell",
                    tex(_b["backbone"]) + " with "
                    + tex(SHORT.get(_b["attributor"], _b["attributor"])))
                add("edgeBondToAtomBond", f"{_b['edge_auroc']:.3f}")
                add("edgeBondToAtomProj", f"{_b['node_auroc_projected']:.3f}")
                add("edgeBondToAtomBondPerMol",
                    f"{_b['edge_per_molecule']['median']:.3f}")
                add("edgeBondToAtomProjPerMol", f"{_bp['median']:.3f}")
                add("edgeBondToAtomProjCiLo", f"{_bp['ci_lo']:.3f}")
                add("edgeBondToAtomProjCiHi", f"{_bp['ci_hi']:.3f}")
                # Whether that single crossing survives its own interval is the
                # whole weight of the claim, so it is tested rather than shown.
                add_flag("EdgeBondToAtomSpansChance",
                         _bp["ci_lo"] <= 0.5 <= _bp["ci_hi"])
            _cross_pool = sum(
                1 for c in _with_pm
                if c.get("node_auroc_native") is not None
                and c.get("node_auroc_projected") is not None
                and c["node_auroc_native"] > 0.5 >= c["node_auroc_projected"])
            _cross_perm = sum(
                1 for c in _with_pm
                if c["node_per_molecule_native"]["median"] > 0.5
                >= c["node_per_molecule_projected"]["median"])
            add("edgeNNativeOverProjPooled", str(_cross_pool))
            add("edgeNNativeOverProjPerMolecule", str(_cross_perm))
            _cross_attrs = sorted({
                c["attributor"] for c in _with_pm
                if c["node_per_molecule_native"]["median"] > 0.5
                >= c["node_per_molecule_projected"]["median"]})
            add("edgeNativeOverProjAttributors",
                _andlist([tex(SHORT.get(a, a)) for a in _cross_attrs]))
            # The cell whose sign changes between the two readings is the point
            # of the exercise, so it is named rather than counted.
            _flip = [c for c in _with_pm
                     if c.get("edge_auroc") is not None
                     and (c["edge_auroc"] - 0.5)
                     * (c["edge_per_molecule"]["median"] - 0.5) < 0]
            add_flag("HasEdgeSignFlip", bool(_flip))
            if _flip:
                _f = max(_flip, key=lambda c: abs(c["edge_auroc"] - 0.5))
                add("edgeFlipCell",
                    tex(_f["backbone"]) + " with "
                    + tex(SHORT.get(_f["attributor"], _f["attributor"])))
                add("edgeFlipPooled", f"{_f['edge_auroc']:.3f}")
                add("edgeFlipPerMol",
                    f"{_f['edge_per_molecule']['median']:.3f}")
                add("edgeFlipCiLo", f"{_f['edge_per_molecule']['ci_lo']:.3f}")
                add("edgeFlipCiHi", f"{_f['edge_per_molecule']['ci_hi']:.3f}")
    else:
        add_flag("HasEdgePerMolecule", False)
        add_flag("HasEdgeSignFlip", False)

    _det_path = HERE.parents[1] / "results" / "determinism_probe.json"
    if _det_path.exists():
        import json as _json
        _DET = _json.loads(_det_path.read_text())
        _ds = _DET.get("summary", {})
        _n = _ds.get("n_cells") or 0
        add_flag("HasDeterminismProbe", bool(_n))
        if _n:
            add("detDataset", tex(str(_DET.get("dataset", ""))))
            add("detNGraphs", str(_DET.get("n_graphs_scored", 0)))
            add("detNCells", str(_n))
            add("detNSameSeed", str(_ds.get("n_identical_same_seed", 0)))
            add("detNAcrossSeed", str(_ds.get("n_identical_across_seed", 0)))
            add("detNMoves", str(_ds.get("n_moves_across_seed", 0)))
            # The claim the paper may make is "all of them" only when the
            # measurement says all of them.
            add_flag("DetAllReproduce",
                     _ds.get("n_identical_across_seed") == _n
                     and _ds.get("n_identical_same_seed") == _n)
            _mv = _ds.get("max_abs_auroc_delta_across_seed")
            add_flag("HasDetMoves", _mv is not None)
            if _mv is not None:
                add("detMaxDelta", f"{_mv:.3f}")
                add("detMinDelta",
                    f"{_ds.get('min_abs_auroc_delta_across_seed', 0.0):.3f}")
    else:
        add_flag("HasDeterminismProbe", False)

    _cl_path = HERE.parents[1] / "results" / "transfer_clustering.json"
    add_flag("HasTransferClustering", _cl_path.exists())
    if _cl_path.exists():
        import json as _json
        _CL = _json.loads(_cl_path.read_text(encoding="utf-8"))
        add("clusterPooledRho", f"{_CL['pooled_rho_recomputed']:+.3f}")
        for _k, _tag in (("dataset", "Dataset"), ("backbone", "Backbone")):
            _b = _CL["cluster_bootstrap_95ci"].get(_k)
            if _b:
                add(f"cluster{_tag}CiLo", f"{_b['ci_lo']:+.3f}")
                add(f"cluster{_tag}CiHi", f"{_b['ci_hi']:+.3f}")
            _p = _CL["cluster_permutation"].get(_k)
            if _p:
                add(f"cluster{_tag}PermP", f"{_p['p_one_tailed']:.4f}")
                add(f"cluster{_tag}PermN", str(_p["n_permutations"]))
                add(f"cluster{_tag}PermFloor",
                    f"{1.0 / _p['n_permutations']:.4f}")
        _nb = _CL["naive_bootstrap_95ci"]
        add("clusterNaiveCiLo", f"{_nb['ci_lo']:+.3f}")
        add("clusterNaiveCiHi", f"{_nb['ci_hi']:+.3f}")
        for _k, _tag in (("dataset", "Dataset"), ("backbone", "Backbone"),
                         ("attributor", "Attributor")):
            _w = _CL["within_cluster"][_k]
            add(f"within{_tag}MedianRho", f"{_w['median_rho']:+.3f}")
            add(f"within{_tag}NPos", str(_w["n_positive"]))
            add(f"within{_tag}NGroups", str(_w["n_groups"]))
        _loo = _CL["leave_one_dataset_out"]
        _vals = [v["rho_without"] for v in _loo.values()
                 if v["rho_without"] is not None]
        add("clusterLooMin", f"{min(_vals):+.3f}")
        add("clusterLooMax", f"{max(_vals):+.3f}")
        _ds = _CL["within_cluster"]["dataset"]["groups"]
        _flat = sorted(_ds.items(), key=lambda kv: abs(kv[1]["rho"] or 0))[0]
        add("withinDatasetFlattest", tex(_flat[0]))
        add("withinDatasetFlattestRho", f"{_flat[1]['rho']:+.3f}")

    paired = per_cell          # _paired_cells already keeps only paired cells
    add_flag("HasPooledMolecular", len(paired) >= 8)
    if len(paired) >= 8:
        ks = sorted(paired)
        add("nPooledCells", len(ks))
        add("nPooledArms", len({k[0] for k in ks}))
        for sp, tag in (("random", "Ind"), ("scaffold", "Shift")):
            rho, pv = D.spearman([paired[k][sp][1] for k in ks],
                                 [paired[k][sp][0] for k in ks])
            add(f"pooled{tag}Rho", num(rho))
            add(f"pooled{tag}P", "\\ensuremath{<}0.001" if pv < 0.001 else f"{pv:.3f}")
            add(f"pooled{tag}Faith", num(st.mean(paired[k][sp][1] for k in ks)))
            add(f"pooled{tag}Gt", num(st.mean(paired[k][sp][0] for k in ks)))
        # Does faithfulness itself move, and does correctness?
        for metric, idx, tag in (("faith", 1, "Faith"), ("gt", 0, "Gt")):
            a = [paired[k]["random"][idx] for k in ks]
            b = [paired[k]["scaffold"][idx] for k in ks]
            pv = D.paired_wilcoxon(a, b)["p"]
            add(f"pooledShift{tag}P", "\\ensuremath{<}0.001" if pv < 0.001 else f"{pv:.3f}")
        # Per-arm direction, so a contradicting arm cannot hide in the pool.
        # With five arms the spread of the per-arm shift correlation is the
        # result, not noise around a pooled mean, so the endpoints and the arms
        # holding them are emitted for the prose to quote.
        agree, per_arm_shift, per_arm_n = 0, {}, {}
        for ds in sorted({k[0] for k in ks}):
            sub = [k for k in ks if k[0] == ds]
            if len(sub) < 4:
                continue
            r0, _ = D.spearman([paired[k]["random"][1] for k in sub],
                               [paired[k]["random"][0] for k in sub])
            r1, _ = D.spearman([paired[k]["scaffold"][1] for k in sub],
                               [paired[k]["scaffold"][0] for k in sub])
            per_arm_shift[ds] = r1
            per_arm_n[ds] = len(sub)
            if r1 < r0:
                agree += 1
        add("nArmsAgree", agree)
        add("nArmsTotal", len({k[0] for k in ks}))
        # Why do the arms disagree? A reviewer will ask, so we ask first, and
        # report that five arms cannot answer it. Each candidate is a property
        # of the arm that could plausibly drive the sign, correlated across
        # arms with the per-arm shift coefficient. n = 5: this is a screen for
        # an obvious explanation, not a test, and it is labelled as one.
        _arm_prop = {}
        for ds in per_arm_shift:
            sub = [k for k in ks if k[0] == ds]
            g = [paired[k]["scaffold"][0] for k in sub]
            o = [paired[k]["scaffold"][1] for k in sub]
            _arm_prop[ds] = {"span": max(g) - min(g),
                             "gt": st.median(g), "occ": st.median(o)}
        _cands = [("GtSpan", "span"), ("GtLevel", "gt"), ("FaithLevel", "occ")]
        add_flag("HasHeterogeneityScreen", len(per_arm_shift) >= 4)
        if len(per_arm_shift) >= 4:
            _order = sorted(per_arm_shift)
            _best = None
            for tag, key in _cands:
                r, pv = D.spearman([_arm_prop[d][key] for d in _order],
                                   [per_arm_shift[d] for d in _order])
                add(f"het{tag}Rho", num(r))
                add(f"het{tag}P", f"{pv:.3f}")
                if _best is None or pv < _best[1]:
                    _best = (tag, pv)
            add("nHetCandidates", len(_cands))
            add("hetMinP", f"{_best[1]:.3f}")
        if per_arm_shift:
            lo = min(per_arm_shift, key=per_arm_shift.get)
            hi = max(per_arm_shift, key=per_arm_shift.get)
            add("armShiftRhoMin", num(per_arm_shift[lo]))
            add("armShiftRhoMax", num(per_arm_shift[hi]))
            add("armShiftRhoMinDataset", lo)
            add("armShiftRhoMaxDataset", hi)
            add("nArmsShiftNeg", sum(1 for v in per_arm_shift.values() if v < 0))

        # Is the per-arm spread larger than sampling noise? The spread itself
        # is the paper's most quotable claim, and quoting a range is not the
        # same as showing the arms differ: with 7-11 cells each, coefficients
        # this far apart can arise from one underlying value. Cochran's Q on
        # the Fisher-z-transformed coefficients is the standard homogeneity
        # test, and running it ourselves is cheaper than a reviewer running it
        # and finding it unreported. It is emitted whatever it says; the prose
        # branches on the flag rather than assuming an outcome.
        _hz = {d: r for d, r in per_arm_shift.items()
               if per_arm_n.get(d, 0) > 3 and abs(r) < 1.0}
        add_flag("HasArmHomogeneity", len(_hz) >= 3)
        if len(_hz) >= 3:
            from scipy.stats import chi2
            _w = {d: per_arm_n[d] - 3 for d in _hz}
            _z = {d: math.atanh(r) for d, r in _hz.items()}
            _zbar = sum(_w[d] * _z[d] for d in _hz) / sum(_w.values())
            _Q = sum(_w[d] * (_z[d] - _zbar) ** 2 for d in _hz)
            _df = len(_hz) - 1
            _qp = float(chi2.sf(_Q, _df))
            add("nArmsHomog", len(_hz))
            add("nArmCellsMin", min(per_arm_n[d] for d in _hz))
            add("nArmCellsMax", max(per_arm_n[d] for d in _hz))
            add("armHomogQ", num(_Q, 2))
            add("armHomogDf", _df)
            add("armHomogP", "\\ensuremath{<}0.001" if _qp < 0.001 else f"{_qp:.3f}")
            # I^2: the share of the observed spread not attributable to noise.
            # Negative values mean less spread than noise predicts and are
            # reported as zero, which is the convention.
            add("armHomogISq", f"{max(0.0, (_Q - _df) / _Q) * 100:.0f}")
            add_flag("HasArmHomogSig", _qp < 0.05)

        # Leave-one-arm-out. The pooled p is the number a reader will quote, so
        # the paper must say how much of it any single arm carries -- the first
        # check a sceptical reviewer runs, and running it ourselves is cheaper
        # than being told. On the 2026-08-04 run it is unflattering: drop MUTAG
        # and the effect is gone (rho -0.027, p 0.907). The pooled result is
        # MUTAG plus corroboration, not three arms independently agreeing.
        loo = {}
        for drop in sorted({k[0] for k in ks}):
            keep = [k for k in ks if k[0] != drop]
            if len(keep) < 8:
                continue
            r, pv = D.spearman([paired[k]["scaffold"][1] for k in keep],
                               [paired[k]["scaffold"][0] for k in keep])
            loo[drop] = (r, pv, len(keep))
        add_flag("HasLeaveOneOut", bool(loo))
        for ds, (r, pv, n) in loo.items():
            tag = {"MUTAG": "Mut", "MolMotif": "Mol", "MolMotifHard": "Hard"}.get(ds, ds)
            add(f"loo{tag}Rho", num(r))
            add(f"loo{tag}P", "\\ensuremath{<}0.001" if pv < 0.001 else f"{pv:.3f}")
            add(f"nLoo{tag}", n)
        add("nLooSurvive", sum(1 for _, pv, _ in loo.values() if pv < 0.05))
        add("nLooTotal", len(loo))
        # Cells contributed by a single arm -- the n a per-arm correlation
        # would actually be computed on, quoted when we say no arm is
        # significant on its own.
        per_arm = sorted({sum(1 for k in ks if k[0] == d)
                          for d in {k[0] for k in ks}})
        add("nArmCells", per_arm[0] if len(per_arm) == 1
            else f"{per_arm[0]}--{per_arm[-1]}")

    # Benjamini-Hochberg over the whole family of selection tests, so the prose
    # can quote an FDR-controlled value rather than a raw one. Built here in the
    # same order tab_selection walks so the macro and the table agree.
    _sel_cache, _pvals, _p1vals = {}, [], []
    for ds, bb, arm in ARMS:
        for sp, half in (("random", "Ind"), ("scaffold", "Shift")):
            sel = D.selection_test(ds, bb, sp)
            _sel_cache[(ds, bb, sp)] = sel
            if sel is not None:
                _pvals += [x["paired_gt_pvalue"] for x in sel["selections"]]
                _p1vals += [x.get("paired_gt_pvalue_onesided")
                            for x in sel["selections"]]
    _qvals = iter(D.benjamini_hochberg(_pvals))
    # The same family, corrected the same way, under the one-sided test. R2
    # asked for one-sided; the correction has to follow the test rather than be
    # carried over from the two-sided family.
    _q1vals = iter(D.benjamini_hochberg(_p1vals))
    _qmap, _q1map = {}, {}
    for ds, bb, arm in ARMS:
        for sp, half in (("random", "Ind"), ("scaffold", "Shift")):
            sel = _sel_cache[(ds, bb, sp)]
            if sel is None:
                continue
            for x in sel["selections"]:
                _qmap[(ds, bb, sp, x["faithfulness_metric"])] = next(_qvals)
                _q1map[(ds, bb, sp, x["faithfulness_metric"])] = next(_q1vals)
    add("nSelectionTests", len(_pvals))
    # The FDR family is smaller than the table. benjamini_hochberg drops a
    # selection with no p-value -- one whose chosen attributor already is the
    # ground-truth-best, so there is nothing to compare -- on the stated
    # grounds that a test which could not be computed is not a test that was
    # performed. Prose that described the family as every selection therefore
    # overstated it and did not match the arithmetic behind its own q-values.
    add("nSelFamily", sum(1 for p in _pvals
                          if p is not None and p == p))

    # --- what the sidedness of the test actually changes ----------------------
    # The manuscript used to tell the reader to halve every p and assert that
    # no conclusion turned on it. Both halves of that are now computed. The
    # first is a property of the test: halving gives the one-sided value only
    # where the observed effect runs in the hypothesised direction. The second
    # is a property of these data: it is a count of verdicts that move.
    _sided = [(p2, p1, q2, q1) for p2, p1, q2, q1 in zip(
        _pvals, _p1vals, D.benjamini_hochberg(_pvals), D.benjamini_hochberg(_p1vals))
        if p2 is not None and p2 == p2 and p1 is not None and p1 == p1]
    add("nSidedTests", len(_sided))
    _halves = sum(1 for p2, p1, _, _ in _sided
                  if math.isclose(p1, p2 / 2, rel_tol=1e-6, abs_tol=1e-12))
    add("nSidedHalves", _halves)
    add_flag("SidedAllHalve", _halves == len(_sided))
    _raw_moves = [(p2, p1) for p2, p1, _, _ in _sided if (p2 <= 0.05) != (p1 <= 0.05)]
    _fdr_moves = [(q2, q1) for _, _, q2, q1 in _sided if (q2 <= 0.05) != (q1 <= 0.05)]
    add("nSidedRawMoves", len(_raw_moves))
    add("nSidedFdrMoves", len(_fdr_moves))
    add_flag("SidedChangesSomething", bool(_fdr_moves))
    add("nSidedFdrSigTwo", sum(1 for _, _, q2, _ in _sided if q2 <= 0.05))
    add("nSidedFdrSigOne", sum(1 for _, _, _, q1 in _sided if q1 <= 0.05))
    if len(_fdr_moves) == 1:
        (q2, q1), = _fdr_moves
        add("sidedMoveQTwo", f"{q2:.3f}")
        add("sidedMoveQOne", f"{q1:.3f}")

    # --- how often the selection is wrong, and how much it costs ---------------
    # Counted over the same tests the table prints, per regime, because the
    # regime asymmetry is the claim. The cost of a wrong pick is the gap in
    # ground-truth localisation between the ground-truth-best attributor and
    # the one the faithfulness metric chose: a mismatch that gives up 0.002
    # AUROC and one that gives up 0.821 are the same row in the "mismatch"
    # column and are not the same result, so the gap is reported alongside.
    _sel_rows = []
    for ds, bb, arm in ARMS:
        for sp in ("random", "scaffold"):
            sel = _sel_cache[(ds, bb, sp)]
            if sel is None:
                continue
            for x in sel["selections"]:
                _sel_rows.append((ds, sp, x["faithfulness_metric"], x["mismatch"],
                                  x["gt_best_gt_auroc"] - x["faithfulness_pick_gt_auroc"],
                                  x["faithfulness_pick_gt_auroc"], x["gt_best_gt_auroc"]))
    if _sel_rows:
        add("nSelMismatch", sum(1 for r in _sel_rows if r[3]))
        add("nSelMatch", sum(1 for r in _sel_rows if not r[3]))
        # What uniform-random selection among the audited attributors would
        # have produced, so the handful of agreements is read against a
        # baseline rather than as a success.
        _n_attr = {len(_sel_cache[(ds, bb, sp)]["attributors"])
                   for ds, bb, _ in ARMS for sp in ("random", "scaffold")
                   if _sel_cache[(ds, bb, sp)] is not None}
        add_flag("HasSelChance", len(_n_attr) == 1)
        if len(_n_attr) == 1:
            add("selMatchChance", f"{len(_sel_rows) / _n_attr.pop():.1f}")
        for sp, tag in (("random", "Ind"), ("scaffold", "Shift")):
            sub = [r for r in _sel_rows if r[1] == sp]
            add(f"nSelMismatch{tag}", sum(1 for r in sub if r[3]))
            add(f"nSelTests{tag}", len(sub))
            add(f"selGapMean{tag}", num(st.mean(r[4] for r in sub)))
            # Which side of the gap moves between regimes: the attributor the
            # metric picks, or the one the ground truth ranks best.
            add(f"selPickGtMean{tag}", num(st.mean(r[5] for r in sub)))
            add(f"selBestGtMean{tag}", num(st.mean(r[6] for r in sub)))
        gaps = sorted(r[4] for r in _sel_rows if r[3])
        if gaps:
            add("selGapMin", num(gaps[0]))
            add("selGapMed", num(gaps[len(gaps) // 2]))
            add("selGapMax", num(gaps[-1]))
        # Paired by (arm, metric) so the two regimes are compared on the same
        # 15 selections rather than as two independent samples.
        _ind = {(r[0], r[2]): r[4] for r in _sel_rows if r[1] == "random"}
        _sh = {(r[0], r[2]): r[4] for r in _sel_rows if r[1] == "scaffold"}
        _k = sorted(set(_ind) & set(_sh))
        add_flag("HasSelGapTest", len(_k) >= 6)
        if len(_k) >= 6:
            _p = D.paired_wilcoxon([_ind[k] for k in _k], [_sh[k] for k in _k])["p"]
            add("selGapP", "\\ensuremath{<}0.001" if _p < 0.001 else f"{_p:.3f}")
            add("nSelGapPaired", len(_k))

    for ds, bb, arm in ARMS:
        add(f"{arm}Dataset", ds)
        add(f"{arm}Backbone", bb)
        for sp, half in (("random", "Ind"), ("scaffold", "Shift")):
            sel = D.selection_test(ds, bb, sp)
            if sel is None:
                continue
            pre = arm + half
            pa = sel["per_attributor"]
            add(f"{pre}NAttr", len(sel["attributors"]))
            add(f"{pre}NMol", max(v["n_mol"] for v in pa.values()))
            add(f"{pre}GtBest", SHORT.get(sel["gt_best"], sel["gt_best"]))
            add(f"{pre}GtBestVal", num(pa[sel["gt_best"]]["gt_auroc_mean"]))
            add(f"{pre}GtWorstVal", num(min(v["gt_auroc_mean"] for v in pa.values())))
            add(f"{pre}NMismatch", sum(1 for x in sel["selections"] if x["mismatch"]))
            add(f"{pre}NMetrics", len(sel["selections"]))
            # Where each metric's pick sits in the ground-truth ordering, as an
            # ordinal. Typing "the worst of the seven" for an attributor that
            # is sixth is the kind of slip a macro cannot make.
            _rank = {a: i + 1 for i, a in enumerate(
                sorted(pa, key=lambda a: -pa[a]["gt_auroc_mean"]))}
            _ord = {1: "best", 2: "second", 3: "third", 4: "fourth",
                    5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth"}
            for x in sel["selections"]:
                mtag = x["faithfulness_metric"].replace("_", "").capitalize()
                add(f"{pre}Rank{mtag}",
                    _ord.get(_rank[x["faithfulness_pick"]],
                             str(_rank[x["faithfulness_pick"]])))
            # Whether the faithfulness-truth rank correlation is negative for
            # every metric on this cell, so the prose branches instead of
            # asserting it.
            add_flag(f"Has{pre}AllRhoNeg",
                     all(v["rho"] < 0 for v in sel["rank_correlation"].values()))
            for a, v in pa.items():
                add(f"{pre}{tags[a]}Gt", num(v["gt_auroc_mean"]))
                add(f"{pre}{tags[a]}Occ", num(v["occ_spearman"]))
            for x in sel["selections"]:
                t = x["faithfulness_metric"].replace("_", "").capitalize()
                add(f"{pre}Pick{t}", SHORT.get(x["faithfulness_pick"],
                                               x["faithfulness_pick"]))
                add(f"{pre}PickGt{t}", num(x["faithfulness_pick_gt_auroc"]))
                # A selection with too few paired molecules carries no p-value,
                # so the passage quoting one has to be able to disappear.
                add_flag(f"Has{pre}P{t}", x["paired_gt_pvalue"] is not None)
                if x["paired_gt_pvalue"] is not None:
                    pv = x["paired_gt_pvalue"]
                    add(f"{pre}P{t}",
                        "\\ensuremath{<}0.001" if pv < 0.001 else f"{pv:.3f}")
                    qv = _qmap.get((ds, bb, sp, x["faithfulness_metric"]))
                    if qv is not None and qv == qv:
                        add(f"{pre}Q{t}",
                            "\\ensuremath{<}0.001" if qv < 0.001 else f"{qv:.3f}")
                    # The one-sided value in the hypothesised direction,
                    # computed rather than obtained by halving the two-sided
                    # one. R2 asked for a one-sided test; both are published
                    # so the reader does not have to transform either.
                    p1 = x.get("paired_gt_pvalue_onesided")
                    if p1 is not None and p1 == p1:
                        add(f"{pre}POne{t}",
                            "\\ensuremath{<}0.001" if p1 < 0.001 else f"{p1:.3f}")
                        q1 = _q1map.get((ds, bb, sp, x["faithfulness_metric"]))
                        if q1 is not None and q1 == q1:
                            add(f"{pre}QOne{t}",
                                "\\ensuremath{<}0.001" if q1 < 0.001 else f"{q1:.3f}")
                    add(f"{pre}Gap{t}", num(x["paired_gt_gap_median"]))
                    add(f"{pre}NPaired{t}", x["n_paired"])
            for k, v in sel["rank_correlation"].items():
                add(f"{pre}Rho{k.replace('_', '').capitalize()}", num(v["rho"]))
            # The bunching argument: an arm whose attributors are spread over
            # the AUROC range gives Spearman something to rank; one where most
            # of them sit within a few hundredths of 1.0 does not. Both the
            # range and the count above 0.9 used to be typed into the prose.
            gts = sorted(v["gt_auroc_mean"] for v in pa.values())
            add(f"{pre}GtSpan", f"{num(gts[0])}--{num(gts[-1])}")
            add(f"{pre}NAboveNine", sum(1 for g in gts if g > 0.9))
            # The selection test is computed from ONE seed's per-molecule
            # records -- it has to be, since the split is a function of the
            # seed and a paired test needs the same molecules on both sides.
            # The point estimate it reports is therefore not the across-seed
            # mean that every table row is, so the across-seed mean and sd of
            # the same cell are published next to it. For MUTAG-GINE-GNNExpl.
            # under shift the difference is 0.826 single-seed against
            # 0.774 +/- 0.086 across three: the same ordering, a materially
            # different number, and a reviewer will find it in SEED_VARIANCE.md.
            for r in CLS:
                if (r["dataset"], r["backbone"], r["attributor"], r["split"]) \
                        == (ds, bb, sel["gt_best"], sp):
                    if r.get("gt_auroc") is not None:
                        add(f"{pre}GtBestSeedMean", num(r["gt_auroc"]))
                    if r.get("gt_auroc_sd") is not None:
                        add(f"{pre}GtBestSeedSd", num(r["gt_auroc_sd"]))
                    break
        # does the attributor GT ordering survive the change of split?
        A = {a: D.cell_mean(RECS[(ds, bb, a, "random")], "gt_auroc")
             for a in ATTR_ORDER if (ds, bb, a, "random") in RECS}
        B = {a: D.cell_mean(RECS[(ds, bb, a, "scaffold")], "gt_auroc")
             for a in ATTR_ORDER if (ds, bb, a, "scaffold") in RECS}
        shared = [a for a in sorted(set(A) & set(B))
                  if not math.isnan(A[a]) and not math.isnan(B[a])]
        rho, _ = D.spearman([A[a] for a in shared], [B[a] for a in shared])
        add(f"{arm}AttrRankRho", num(rho))
        add(f"{arm}AttrRankN", len(shared))

    # --- degenerate cells among the ground-truth arms ----------------------
    degen = []
    for (dsx, bbx, atx, spx), recs in RECS.items():
        vals = [r["gt_auroc"] for r in recs
                if r.get("gt_auroc") is not None and not math.isnan(r["gt_auroc"])]
        if len(vals) >= 10 and len(set(round(v, 6) for v in vals)) == 1:
            degen.append(((dsx, bbx, atx, spx), vals[0], len(vals)))
    add("nDegenerateGtCells", len(degen))
    # Degenerate cells were present in the first single-seed run and absent
    # afterwards. The macros below must therefore always be defined, and the
    # prose that quotes them must disappear when there are none, rather than
    # describing a cell that no longer exists.
    add_flag("HasDegenerateCells", bool(degen))
    if degen:
        (k, v, nmol) = degen[0]
        add("degenCell", tex(k[0]) + "$\\cdot$" + k[1] + "$\\cdot$"
            + SHORT.get(k[2], k[2]) + ", " + k[3])
        add("degenVal", num(v))
        add("degenN", nmol)
    else:
        add("degenCell", "--")
        add("degenVal", "--")
        add("degenN", "0")

    # attributor GT ordering: does it survive the change of split?
    def gt_by_attr(sp):
        out = {}
        for a in ATTR_ORDER:
            recs = RECS.get((ds, bb, a, sp))
            if recs:
                v = D.cell_mean(recs, "gt_auroc")
                if not math.isnan(v):
                    out[a] = v
        return out
    A, B = gt_by_attr("random"), gt_by_attr("scaffold")
    shared = sorted(set(A) & set(B))
    rho, _ = D.spearman([A[k] for k in shared], [B[k] for k in shared])
    add("armAttrRankRho", num(rho))
    add("armAttrRankN", len(shared))

    # The same correlation computed on the non-molecular arm, which the prose
    # quotes to show that the choice of arm decides the result. It was typed by
    # hand, which is exactly the thing this file exists to prevent: if the
    # SynthMotifs cells ever move, a hand-typed 0.100 keeps saying 0.100.
    def _gt_by_attr_on(dataset, backbone, sp):
        out = {}
        for a in ATTR_ORDER:
            recs = RECS.get((dataset, backbone, a, sp))
            if recs:
                v = D.cell_mean(recs, "gt_auroc")
                if not math.isnan(v):
                    out[a] = v
        return out

    _sa, _sb = (_gt_by_attr_on("SynthMotifs", bb, "random"),
                _gt_by_attr_on("SynthMotifs", bb, "scaffold"))
    _ssh = sorted(set(_sa) & set(_sb))
    if len(_ssh) > 2:
        _srho, _ = D.spearman([_sa[k] for k in _ssh], [_sb[k] for k in _ssh])
        add("synthAttrRankRho", num(_srho))
        add("synthAttrRankN", len(_ssh))
        add_flag("HasSynthAttrRank", True)
    else:
        add_flag("HasSynthAttrRank", False)

    # --- MUTAG (carried from the earlier reduced-budget run) ---------------
    for at, tag in [("Saliency", "Sal"), ("InputXGradient", "IxG"),
                    ("IntegratedGradients", "IG"), ("GNNExplainer", "GNNE"),
                    ("GuidedBackprop", "GBP"), ("PGExplainer", "PGE")]:
        r = cell_row("MUTAG", "GINE", at, "scaffold")
        if r:
            add(f"mutag{tag}Gt", num(r["gt_auroc"]))
            add(f"mutag{tag}Occ", num(r["occ_spearman"]))
    grad = [cell_row("MUTAG", "GINE", a, "scaffold")["occ_spearman"]
            for a in ("Saliency", "InputXGradient", "IntegratedGradients")
            if cell_row("MUTAG", "GINE", a, "scaffold")]
    if len(grad) > 1:
        add("mutagGradOccSpread", num(max(grad) - min(grad)))

    # --- backbone sweeps at IG, both splits, on a MOLECULAR ground-truth arm
    # Read on SynthMotifs until now, which made the conclusion unsupportable:
    # SynthMotifs is not molecular, so its "scaffold" split is an arbitrary
    # deterministic partition -- the paper says so itself -- and a rank
    # correlation across it says nothing about chemical shift. It gave
    # rho = +0.100 and the prose called the ordering unstable. On the three
    # molecular arms that carry all five backbones the same computation gives
    # +0.70 to +0.90: the ordering is largely PRESERVED. The claim reversed
    # because the arm was wrong, so the arm is now required to be molecular.
    _bb_cands = D.backbone_sweep_arms(CLS)
    bb_ds = D.backbone_sweep_dataset(CLS) or "MolMotifHard"
    assert bb_ds not in D.SYNTHETIC, (
        f"the backbone sweep must be read on a molecular arm, not {bb_ds}: a "
        "non-molecular scaffold split is a deterministic partition and cannot "
        "support a claim about shift")
    add("bbDataset", bb_ds)
    bb_sweep_ok = True
    for sp, pre in (("scaffold", "bbShift"), ("random", "bbInd")):
        rows = [r for r in CLS if r["dataset"] == bb_ds and r["split"] == sp
                and r["attributor"] == "IntegratedGradients"
                and r["gt_auroc"] is not None]
        for r in rows:
            add(f"{pre}{r['backbone']}", num(r["gt_auroc"]))
        bb_sweep_ok = bb_sweep_ok and bool(rows)
        if rows:
            best = max(rows, key=lambda r: r["gt_auroc"])
            worst = min(rows, key=lambda r: r["gt_auroc"])
            add(f"{pre}Best", best["backbone"])
            add(f"{pre}BestVal", num(best["gt_auroc"]))
            add(f"{pre}Worst", worst["backbone"])
            add(f"{pre}WorstVal", num(worst["gt_auroc"]))
            add(f"{pre}Spread", num(best["gt_auroc"] - worst["gt_auroc"]))
            add(f"{pre}N", len(rows))
    # The backbone sweep is read at Integrated Gradients on both splits, so it
    # empties completely whenever IG fails -- which is exactly what a Captum
    # downgrade does. The passage quoting it must drop out rather than quote
    # macros that were never written.
    add_flag("HasBackboneSweep", bb_sweep_ok)
    Ab = {r["backbone"]: r["gt_auroc"] for r in CLS
          if r["dataset"] == bb_ds and r["split"] == "random"
          and r["attributor"] == "IntegratedGradients" and r["gt_auroc"] is not None}
    Bb = {r["backbone"]: r["gt_auroc"] for r in CLS
          if r["dataset"] == bb_ds and r["split"] == "scaffold"
          and r["attributor"] == "IntegratedGradients" and r["gt_auroc"] is not None}
    sh = sorted(set(Ab) & set(Bb))
    rho, _ = D.spearman([Ab[k] for k in sh], [Bb[k] for k in sh])
    add("bbRankRho", num(rho))
    add("bbRankN", len(sh))

    # The same correlation on every molecular arm carrying the full backbone
    # sweep, so the claim rests on all of them rather than on whichever one the
    # figure happens to draw.
    _bb_rhos = {}
    for ds in _bb_cands:
        A = {r["backbone"]: r["gt_auroc"] for r in CLS
             if r["dataset"] == ds and r["split"] == "random"
             and r["attributor"] == "IntegratedGradients"
             and r["gt_auroc"] is not None}
        B = {r["backbone"]: r["gt_auroc"] for r in CLS
             if r["dataset"] == ds and r["split"] == "scaffold"
             and r["attributor"] == "IntegratedGradients"
             and r["gt_auroc"] is not None}
        k = sorted(set(A) & set(B))
        if len(k) >= 4:
            _bb_rhos[ds] = D.spearman([A[x] for x in k], [B[x] for x in k])[0]
    add_flag("HasBackboneArms", len(_bb_rhos) >= 2)
    if _bb_rhos:
        _v = sorted(_bb_rhos.values())
        add("nBbArms", len(_bb_rhos))
        add("bbRankRhoMin", num(_v[0]))
        add("bbRankRhoMax", num(_v[-1]))
        add("bbRankRhoMed", num(_v[len(_v) // 2]))
        add("nBbArmsPositive", sum(1 for x in _v if x > 0))
        # Spread of localisation across backbones, which is the reportable
        # backbone effect now that the ordering turns out to be stable.
        _spreads = []
        for ds in _bb_rhos:
            for sp in ("random", "scaffold"):
                g = [r["gt_auroc"] for r in CLS if r["dataset"] == ds
                     and r["split"] == sp
                     and r["attributor"] == "IntegratedGradients"
                     and r["gt_auroc"] is not None]
                if len(g) >= 4:
                    _spreads.append(max(g) - min(g))
        if _spreads:
            _spreads.sort()
            add("bbSpreadMin", num(_spreads[0]))
            add("bbSpreadMax", num(_spreads[-1]))

    # --- regression --------------------------------------------------------
    rvals = [r for r in REG if r["occ_spearman"] is not None]
    neg = [r for r in rvals if r["occ_spearman"] < 0]
    pos = [r for r in rvals if r["occ_spearman"] >= 0]
    add("nRegCells", len(rvals))
    add("nRegNeg", len(neg))
    add("nRegPos", len(pos))
    add("medRegOcc", num(st.median([r["occ_spearman"] for r in rvals])))
    add("regPosCells", ", ".join(sorted({f"{tex(r['dataset'])}$\\cdot${r['backbone']}"
                                         for r in pos})))
    fidmax = max((r["fid+"] for r in REG if r["fid+"] is not None), default=None)
    add("maxRegFidPlus", num(fidmax, 2))

    # --- regimes (pooled over all cells with records) ----------------------
    pooled: dict[str, list] = {}
    for recs in RECS.values():
        for r in recs:
            pooled.setdefault(r.get("regime", "?"), []).append(r)
    for reg, tag in (("confident_correct", "CC"), ("confident_error", "CE"),
                     ("borderline", "BL")):
        sub = pooled.get(reg, [])
        add(f"nReg{tag}", len(sub))
        for f, ftag in (("occ_spearman", "Occ"), ("gt_auroc", "Gt"),
                        ("stability", "Stab")):
            vals = [r[f] for r in sub
                    if r.get(f) is not None and not math.isnan(r[f])]
            add(f"reg{tag}{ftag}", num(st.mean(vals)) if vals else "---")
            add(f"nReg{tag}{ftag}", len(vals))
    add("nRegimeMol", sum(len(v) for v in pooled.values()))

    # --- calibration linkage, per cell (pooling is a Simpson trap) ---------
    links = []
    for k, recs in RECS.items():
        if D.regime_of(k[0]) == "regression":
            continue
        cl = D.calibration_linkage(recs)
        if not math.isnan(cl["spearman"]):
            links.append(cl)
    add("nCalibCells", len(links))
    add("medCalibRho", num(st.median([c["spearman"] for c in links])))
    add("nCalibSigPos", sum(1 for c in links if c["spearman"] > 0 and c["pvalue"] < 0.05))
    add("nCalibSigNeg", sum(1 for c in links if c["spearman"] < 0 and c["pvalue"] < 0.05))
    add("nCalibPos", sum(1 for c in links if c["spearman"] > 0))
    allrec = [r for k, v in RECS.items() if D.regime_of(k[0]) != "regression"
              for r in v]
    add("pooledCalibRho", num(D.calibration_linkage(allrec)["spearman"]))

    # --- stability ---------------------------------------------------------
    stab = [r["stability"] for r in BENCH if r["stability"] is not None]
    add("medStability", num(st.median(stab)))
    add("minStability", num(min(stab)))
    add("nStabilityCells", len(stab))
    for at, tag in [("IntegratedGradients", "IG"), ("Saliency", "Sal"),
                    ("InputXGradient", "IxG"), ("GuidedBackprop", "GBP"),
                    ("GNNExplainer", "GNNE"), ("PGExplainer", "PGE")]:
        vals = [r["stability"] for r in BENCH
                if r["attributor"] == at and r["stability"] is not None]
        if vals:
            add(f"stab{tag}", num(st.median(vals)))
            add(f"nStab{tag}", len(vals))

    # --- coherence + fit quoted in the prose -------------------------------
    mol = [r for r in list(CLS) + list(REG)
           if r["dataset"] not in D.SYNTHETIC and r["motif_top1"] is not None]
    vals = [r["motif_top1"] for r in mol]
    add("motifTopMin", num(min(vals)))
    add("motifTopMax", num(max(vals)))
    add("nMolecularCells", len(vals))
    add("nMotifInBand", sum(1 for v in vals if 0.6 <= v <= 0.9))
    esol = [r for r in REG if r["dataset"] == "ESOL" and r["r2"] is not None]
    if esol:
        add("esolRtwoMin", num(min(r["r2"] for r in esol)))
        add("esolRtwoMax", num(max(r["r2"] for r in esol)))

    # --- honest negatives: exemplar cells, chosen by the data --------------
    mol_cur = [r for r in CLS if r["provenance"] == "current"
               and r["dataset"] not in D.SYNTHETIC
               and r["auc"] is not None and r["occ_spearman"] is not None]

    def exemplar(pre, r):
        add(pre + "Dataset", tex(r["dataset"]))
        add(pre + "Backbone", r["backbone"])
        add(pre + "Split", r["split"])
        add(pre + "Acc", num(r["acc"]))
        add(pre + "Auc", num(r["auc"]))
        add(pre + "Occ", num(r["occ_spearman"]))
        add(pre + "Ece", num(r["ece"]))

    # "A strong model can have anti-faithful attributions" needs the strongest
    # model that HAS anti-faithful attributions, not the strongest model
    # outright. Selecting on AUC alone silently made the paragraph false the
    # moment the best-AUC molecular cell turned out to be positively faithful
    # (Benzene GNNExplainer, AUC 1.000, occ +0.270) -- the prose still called it
    # the most anti-faithful cell in the matrix. Select on the condition the
    # sentence asserts, and the sentence cannot come apart from it.
    _anti = [r for r in mol_cur if r["occ_spearman"] < 0]
    add_flag("HasStrongAnti", bool(_anti))
    if _anti:
        exemplar("bestAuc", max(_anti, key=lambda r: r["auc"]))
    exemplar("mostFaithful", max(mol_cur, key=lambda r: r["occ_spearman"]))
    # And the converse claim needs a model that is genuinely weak. Reported
    # with its AUC so the prose quotes the number rather than an adjective.
    _weak = [r for r in mol_cur if r["auc"] < 0.65]
    add_flag("HasWeakFaithful", bool(_weak))
    if _weak:
        exemplar("weakFaithful", max(_weak, key=lambda r: r["occ_spearman"]))
    exemplar("mostAnti", min(mol_cur, key=lambda r: r["occ_spearman"]))
    worst = min(mol_cur, key=lambda r: r["auc"])
    exemplar("worstAuc", worst)
    hi = [r for r in CLS if r["acc"] is not None and r["acc"] >= 0.95
          and r["auc"] is not None]
    add("nHighAccRows", len(hi))
    # Audited molecules per cell. Typed as "20--120" for several sweeps after
    # the test fold grew and the caps changed; it is now 50--200.
    _n = sorted({r["n_mol"] for r in list(CLS) + list(REG) if r.get("n_mol")})
    if _n:
        add("nMolMin", f"{_n[0]:.0f}")
        add("nMolMax", f"{_n[-1]:.0f}")
    add("minHighAccAuc", num(min(r["auc"] for r in hi)))
    tox = [r for r in CLS if r["dataset"] == "Tox21" and r["auc"] is not None]
    add_flag("HasTox", bool(tox))
    if tox:
        add("nToxRows", len(tox))
        add("toxAccMin", num(min(r["acc"] for r in tox)))
        add("toxAccMax", num(max(r["acc"] for r in tox)))
        add("toxAucMin", num(min(r["auc"] for r in tox)))
        add("toxAucMax", num(max(r["auc"] for r in tox)))
    eces = [r["ece"] for r in CLS if r["ece"] is not None]
    add("maxEce", num(max(eces)))
    add("medEce", num(st.median(eces)))

    # --- split effect on faithfulness, paired within cell family ----------
    pairs = []
    for (dsx, bbx, atx, spx) in RECS:
        if spx != "scaffold":
            continue
        other = (dsx, bbx, atx, "random")
        if other in RECS:
            a = D.cell_mean(RECS[(dsx, bbx, atx, spx)], "occ_spearman")
            b = D.cell_mean(RECS[other], "occ_spearman")
            if not math.isnan(a) and not math.isnan(b):
                pairs.append((dsx, bbx, atx, a, b))
    add("nSplitPairs", len(pairs))
    _drop = sum(1 for p in pairs if p[3] < p[4])
    add("nSplitOccDrop", _drop)
    add("medSplitOccDelta", num(st.median([p[3] - p[4] for p in pairs])))
    # The rate, so the text does not have to call 36/93 "roughly half". The
    # delta is scaffold minus random, so a positive median is a rise under
    # shift and the majority of pairs do not fall at all.
    add("pctSplitOccDrop", f"{100.0 * _drop / len(pairs):.1f}" if pairs else "0.0")
    # How many of these paired cells carry a node-level reference label. The
    # rest are the real molecular datasets with no atom labels at all, where
    # only the faithfulness side of the comparison exists.
    _gt = 0
    for (dsx, bbx, atx, _s, _r) in [(a, b, c, d, e) for a, b, c, d, e in pairs]:
        g = D.cell_mean(RECS[(dsx, bbx, atx, "scaffold")], "gt_auroc")
        if not math.isnan(g):
            _gt += 1
    add("nSplitPairsGt", _gt)

    # --- what the sweep actually covers, against the factorial ------------
    # The ledger says every planned cell completed; it does not say which
    # cells were planned. These measure the audited set against the full
    # product, the quantity that decides whether an attributor effect and a
    # backbone effect are separable at all.
    cov, cov_gt = _cov_objects()
    add("covAudited", cov.n_audited)
    add("covProduct", cov.n_product)
    add("covMissing", cov.n_product - cov.n_audited)
    add("covGtAudited", cov_gt.n_audited)
    add("covGtProduct", cov_gt.n_product)
    add("covNBackbones", len(cov.backbones))
    add("covNAttributors", len(cov.attributors))
    add("covNDatasets", len(cov.datasets))
    add("covFullBackbones",
        ", ".join(cov.backbones_with_all_attributors) or "none")
    add("covFullAttributors",
        ", ".join(SHORT.get(a, a) for a in cov.attributors_with_all_backbones)
        or "none")
    add("covConfounded", "yes" if cov.confounded() else "no")
    # Arms carrying one backbone only: the claim "across backbones" cannot be
    # read on these at all.
    one_bb = sorted(d for d, b in cov.backbones_by_dataset.items()
                    if len(b) == 1)
    add("covOneBackboneArms", str(len(one_bb)))
    add("covOneBackboneArmList", ", ".join(tex(d) for d in one_bb) or "none")

    # --- which attributors report a direction at all --------------------
    # Asked of the code rather than listed by hand: an attributor added later
    # would otherwise silently fall out of the manuscript's own description.
    # The set was established empirically (an attributor is counted only if it
    # was observed to emit a negative score), not assumed from its family.
    try:
        from molsanity.attributors._arrays import SIGNED_METHODS
        signed = sorted(SIGNED_METHODS)
        add("nSignedMethods", len(signed))
        add("signedMethodList",
            ", ".join(SHORT.get(s, tex(s)) for s in signed))
        unsigned = sorted(set(ATTR_ORDER) - set(signed))
        add("nUnsignedMethods", len(unsigned))
        add("unsignedMethodList",
            ", ".join(SHORT.get(s, tex(s)) for s in unsigned))
    except Exception as exc:  # noqa: BLE001
        print(f"  signed-method macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- can the pooled estimate predict a NEW arm, and can Q see a
    # --- difference if there is one? --------------------------------------
    # A non-significant homogeneity test is read as agreement far too often.
    # On five arms it has little power to be read either way, and the
    # quantity a practitioner actually needs is the interval for an arm the
    # study has not seen -- which is much wider than the interval for the mean.
    try:
        from molsanity.benchmark import meta as _M
        from molsanity.benchmark import sensitivity as _S
        _paired = _S.paired_cells(list(CLS) + list(REG), "occ_spearman",
                                  list(D.MOLECULAR_GT))
        _arms, _rhos, _ns = _M.per_arm(_paired, "scaffold")
        if len(_arms) >= 3:
            _re = _M.random_effects(_rhos, _ns)
            add("metaPooledRho", num(_re.pooled_rho))
            add("metaCiLo", num(_re.ci[0]))
            add("metaCiHi", num(_re.ci[1]))
            add("metaPredLo", num(_re.prediction[0]))
            add("metaPredHi", num(_re.prediction[1]))
            add("metaTauSq", num(_re.tau2))
            add_flag("HasMetaPredSpansZero", _re.prediction_spans_zero)
            _npa = st.mean(_ns)
            add("metaNPerArm", num(_npa, 1))
            add("metaQPowerObserved", num(_M.q_power(_re.k, _npa, _re.tau2), 2))
            add("metaQPowerModest", num(_M.q_power(_re.k, _npa, 0.05), 2))
            add("metaQPowerMid", num(_M.q_power(_re.k, _npa, 0.10), 2))
            _groups = {a: [(_paired[k]["scaffold"][1], _paired[k]["scaffold"][0])
                           for k in _paired if k[0] == a] for a in _arms}
            _br, _bci, _bp = _M.cluster_bootstrap_spearman(_groups)
            add("metaBootRho", num(_br))
            add("metaBootCiLo", num(_bci[0]))
            add("metaBootCiHi", num(_bci[1]))
            add("metaBootP", pfmt(_bp))
    except Exception as exc:  # noqa: BLE001
        print(f"  meta-analysis macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- magnitude versus signed ranking of the same attribution ----------
    try:
        pairs = _signed_pairs()
        if pairs:
            deltas = [g - m for _a, m, g in pairs]
            add("nSignedCells", len(pairs))
            # The attributors and seeds this table actually covers, which is
            # NOT \nSignedMethods: that counts every attributor in the code
            # that can report a direction, and one of them (Deconvolution)
            # never ran on the crossed arm. The prose multiplied
            # \nSignedMethods x 2 backbones x "both seeds" and got 16 against
            # a stated 18, so the sentence contradicted its own macro twice
            # over -- once on the methods and once on the seeds.
            add("nSignedTableMethods", len({a.attributor for a, _m, _g in pairs}))
            add("nSignedTableBackbones", len({a.backbone for a, _m, _g in pairs}))
            add("nSignedTableSeeds", len({a.seed for a, _m, _g in pairs}))
            add("signedMedianDelta", num(st.median(deltas)))
            add("nSignedBetter", sum(1 for d in deltas if d > 0))
            add("signedDeltaMin", num(min(deltas)))
            add("signedDeltaMax", num(max(deltas)))
            add("signedMeanMag", num(st.mean(m for _a, m, _g in pairs)))
            add("signedMeanSigned", num(st.mean(g for _a, _m, g in pairs)))
            from scipy.stats import wilcoxon
            add("signedP", pfmt(float(wilcoxon(deltas).pvalue)))
            big = max(pairs, key=lambda t: abs(t[2] - t[1]))
            add("signedBiggestCell",
                f"{tex(big[0].backbone)}/"
                f"{SHORT.get(big[0].attributor, big[0].attributor)}")
            add("signedBiggestMag", num(big[1]))
            add("signedBiggestSigned", num(big[2]))
    except Exception as exc:  # noqa: BLE001
        print(f"  signed-channel macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- the crossed design: does an attributor ranking transport? --------
    try:
        from molsanity.benchmark.crossed import (transport,
                                                 within_backbone_coupling)
        carms = _crossed()
        if carms:
            add("crossNCells", len(carms))
            add("crossNSeeds", len({a.seed for a in carms}))
            # \crossNSeeds is the PRIMARY arm's seed count and was being used
            # as though it described all of them. It did until a third seed
            # landed on one arm only; the sentence "2 backbones, 3 datasets,
            # one split and 3 seeds per arm" then became false for two arms.
            # This says what each arm actually has, and whether they agree.
            _per_arm = {}
            for _d in [CROSSED_PRIMARY] + _crossed_replications():
                _per_arm[_d] = len({a.seed for a in _crossed(_d)})
            _counts = sorted(set(_per_arm.values()))
            add_flag("CrossSeedsUniform", len(_counts) == 1)
            add("crossNSeedsMin", str(min(_counts)) if _counts else "0")
            add("crossNSeedsMax", str(max(_counts)) if _counts else "0")
            add("crossSeedsPerArm",
                _andlist([f"{n} on {tex(d)}" for d, n in _per_arm.items()]))
            add("crossNAttr", len({a.attributor for a in carms}))
            add("crossBackbones",
                " and ".join(sorted({a.backbone for a in carms})))
            ts = transport(carms, "gt_auroc")
            for i, t in enumerate(ts):
                tag = f"cross{'ABCDEFGH'[i]}"
                add(tag + "Seed", str(t.seed))
                add(tag + "Rho", snum(t.rho))
                add(tag + "P", pfmt(t.p))
                add(tag + "N", t.n_attributors)
                add(tag + "BestA", SHORT.get(t.best_a, t.best_a))
                add(tag + "BestB", SHORT.get(t.best_b, t.best_b))
            from molsanity.benchmark.crossed import predictive_quality
            # LaTeX control sequences are letters only, so the seed index is
            # spelled out. A macro named ...S0 defines nothing and silently
            # leaves the number out of the PDF.
            words = {0: "Szero", 1: "Sone", 2: "Stwo", 3: "Sthree"}
            _pq = predictive_quality(D.RES / "artifacts" / "crossed")
            for (bb, sd), auc in sorted(_pq.items()):
                if sd in words:
                    add(f"crossAuc{bb}{words[sd]}", num(auc))
            # Every seed's fit as one list per backbone, for the same reason
            # the coefficients are listed: a sentence naming seed zero and
            # seed one keeps typesetting after a third seed lands and quietly
            # describes two thirds of the arm.
            for bb in sorted({b for b, _ in _pq}):
                add(f"crossAuc{bb}List",
                    _andlist([num(_pq[(b, s)]) for b, s in sorted(_pq)
                              if b == bb]))
            # How close the primary arm's two backbones are in fit, so the
            # prose can contrast it with the replication arm rather than
            # asserting "of similar accuracy" about both.
            _aucs = list(predictive_quality(
                D.RES / "artifacts" / "crossed").values())
            if len(_aucs) > 1:
                add("crossAucSpread", num(max(_aucs) - min(_aucs)))
            # Named cells the prose quotes, looked up rather than typed.
            cl = {(a.backbone, a.attributor, a.seed): a for a in carms}
            for sd, word in sorted(words.items()):
                gm = cl.get(("GINE", "GraphMask", sd))
                if gm:
                    if gm.metrics.get("occ_spearman") is not None:
                        add(f"crossGmOcc{word}", num(gm.metrics["occ_spearman"]))
                    if gm.metrics.get("gt_auroc") is not None:
                        add(f"crossGmGt{word}", num(gm.metrics["gt_auroc"]))
            # Which of this arm's seeds predate the frozen-predictor guard and
            # which were run under it from the start. The paragraph below is
            # about the pre-guard cells only, and it said "at both seeds" when
            # the arm had two; a seed added afterwards ran under the guard, so
            # the sentence would have silently absorbed a cell it is not about.
            # Derived from what the revalidation actually covers, not asserted.
            from molsanity.benchmark.crossed import _rank_of, revalidation
            try:
                _rv = revalidation()
            except Exception:                              # noqa: BLE001
                _rv = {"arms": {}}
            _pre = sorted({sd for _an, _a in _rv.get("arms", {}).items()
                           if _an == CROSSED_PRIMARY_ARM
                           for (_bb, sd), _c in _a["cells"].items()
                           if _c["recomputed"]})
            _native = sorted({a.seed for a in carms
                              if a.attributor == "GraphMask"}
                             - set(_pre))
            add_flag("HasCrossGmNativeSeed", bool(_pre) and bool(_native))
            if _pre:
                add("crossGmNPreGuard", str(len(_pre)))
                add("crossGmPreGuardSeeds", _andlist([str(s) for s in _pre]))
            if _native:
                add("crossGmNNative", str(len(_native)))
                add("crossGmNativeSeeds", _andlist([str(s) for s in _native]))
                # Where GraphMask lands on faithfulness in a cell that never
                # needed recomputing, which is the cleanest available reading
                # of what the guard was worth on this arm.
                for _bb in sorted({a.backbone for a in carms}):
                    _sub = [a for a in carms
                            if a.seed == _native[0] and a.backbone == _bb]
                    _rk = _rank_of(_sub, "GraphMask", "occ_spearman")
                    if _rk is not None:
                        add(f"crossGmNativeOccRank{_bb}", str(_rk))
                        add(f"crossGmNativeOccOf{_bb}", str(len(_sub)))
            for bb in ("GINE", "GPS"):
                ig = cl.get((bb, "IntegratedGradients", 0))
                if ig and ig.metrics.get("gt_auroc") is not None:
                    add(f"crossIgGt{bb}", num(ig.metrics["gt_auroc"]))
            # The arm's own dataset name, so prose never has to reach for a
            # dataset macro defined elsewhere. It did once: the conclusion
            # named \molDataset (MolMotif), which took no part in the crossed
            # design at all, and so credited the inversion to the wrong arm.
            _cds = {a.dataset for a in carms}
            if len(_cds) == 1:
                add("crossDataset", tex(next(iter(_cds))))
            add("crossNInverting", sum(1 for t in ts if t.inverts))
            add("crossNSameBest", sum(1 for t in ts if t.same_best))
            # Every seed's six-attributor coefficient as one list. The
            # five-attributor families got this treatment when a third seed
            # landed; these did not, and the sentence that compares the two
            # readings went on printing seeds A and B only -- so the reader
            # was shown two negative coefficients and told they were "the same
            # qualitative contrast" as the replication's two positive ones,
            # while the third, +0.371, sat in macros.tex unquoted.
            if ts:
                add("crossRhoList", _andlist([f"${snum(t.rho)}$" for t in ts]))
                add("crossPList", _andlist([f"${pfmt(t.p)}$" for t in ts]))
                add("crossNSeedsSix", str(len(ts)))
            # The complement of same_best, so prose can say "differs in N"
            # without negating a counter whose name reads the other way --
            # which is exactly the slip that produced "differs in 0 of 2
            # comparisons, that is, in all of them".
            add("crossNDiffBest", sum(1 for t in ts if not t.same_best))
            add("crossNTransport", len(ts))
            # What this comparison could ever detect. With six attributors no
            # coefficient weaker than this reaches p<0.05 under an exact test,
            # so a null here is a statement about resolution, not effect.
            from molsanity.benchmark.crossed import (_EXACT_MAX_N,
                                                    exact_spearman_critical)
            _ns = {t.n_attributors for t in ts}
            if len(_ns) == 1:
                _crit = exact_spearman_critical(next(iter(_ns)))
                if _crit is not None:
                    add("crossCritRho", num(_crit))
                    add("crossCritN", str(next(iter(_ns))))
            for bb, (r, pv, k, ex) in within_backbone_coupling(carms).items():
                add(f"crossCup{bb}Rho", snum(r))
                add(f"crossCup{bb}P", pfmt(pv))
                add(f"crossCup{bb}N", k)
                add_flag(f"CrossCup{bb}PExact", ex)
            # The same coupling with the affected attributor dropped. The
            # six-attributor version includes GraphMask, which is the extreme
            # faithfulness point on GINE and exactly the kind of point that
            # drives a faithfulness-correctness coefficient, so the prose
            # cannot claim the coupling holds without it unless it is shown.
            _five = [a for a in carms if a.attributor != "GraphMask"]
            for bb, (r, pv, k, ex) in within_backbone_coupling(_five).items():
                add(f"crossCupFive{bb}Rho", snum(r))
                add(f"crossCupFive{bb}P", pfmt(pv))
                add(f"crossCupFive{bb}N", k)
                add_flag(f"CrossCupFive{bb}PExact", ex)
                # What a coupling at this n could certify at all, so the
                # non-significance is a statement about resolution and not
                # about the effect. Unlike n=5 this threshold is reachable --
                # but only while n stays inside the enumerable range. A third
                # seed takes the primary arm's coupling to n=15, where there is
                # no exact null at all, so the prose has to branch rather than
                # quote a threshold that was not computed.
                _ccrit = exact_spearman_critical(k)
                add_flag(f"HasCrossCupFive{bb}Crit", _ccrit is not None)
                if _ccrit is not None:
                    add(f"crossCupFive{bb}CritRho", num(_ccrit))
                else:
                    # How many seeds this coupling could have carried and
                    # still had an exact null, so the paragraph can say what
                    # the extra seed cost rather than only that it cost
                    # something. k = n_attributors * n_seeds.
                    # Emitted once: the loop runs per backbone and the answer
                    # depends only on n, so a second \newcommand would make
                    # LaTeX refuse the file outright.
                    _per = k // max(1, len({a.seed for a in _five}))
                    _ns_exact = str(max(1, _EXACT_MAX_N // max(1, _per)))
                    if not any(x.startswith("\\newcommand{\\crossNSeedsExact}")
                               for x in m):
                        add("crossNSeedsExact", _ns_exact)
            # The same coupling on every OTHER arm. It was computed on the
            # primary arm alone while the prose read as a statement about the
            # design, and the opposite-sign observation that carries the
            # "property of the cell" argument holds on the primary arm only:
            # on the replication both backbones are positive.
            for _rd in _crossed_replications():
                _r5 = [a for a in _crossed(_rd) if a.attributor != "GraphMask"]
                _tag = ("crossRepCupFive" if _rd == CROSSED_REPLICATION
                        else "crossThirdCupFive")
                _signs = set()
                for bb, (r, pv, k, ex) in \
                        within_backbone_coupling(_r5).items():
                    add(f"{_tag}{bb}Rho", snum(r))
                    add(f"{_tag}{bb}P", pfmt(pv))
                    add(f"{_tag}{bb}N", k)
                    _signs.add(r > 0)
                # Whether this arm's two backbones disagree in sign, which is
                # the thing the primary arm's paragraph leans on.
                add_flag(_tag[0].upper() + _tag[1:] + "OppositeSign",
                         len(_signs) > 1)
            # How each coupling's p-value was obtained, over every arm. The
            # paragraph explaining the loss of enumerability was written when
            # it affected the primary arm alone; the third seeds took them
            # all to n=15. None is enumerated now, and none is asymptotic
            # either: the fallback is a Monte Carlo permutation test, so the
            # prose quotes a resolution rather than a disclaimer.
            from molsanity.benchmark.crossed import coupling_p_detail
            _cup_ex, _cup_tot, _cup_mc = 0, 0, 0
            _mc_se, _mc_B, _cup_n = [], set(), set()
            for _ad in [CROSSED_PRIMARY] + _crossed_replications():
                _a5 = [a for a in _crossed(_ad) if a.attributor != "GraphMask"]
                for _bb, _det in coupling_p_detail(_a5).items():
                    _cup_tot += 1
                    _cup_n.add(_det["n"])
                    if _det["method"] == "enumerated":
                        _cup_ex += 1
                    else:
                        _cup_mc += 1
                        _mc_se.append(_det["mc_se"])
                        _mc_B.add(_det["n_resamples"])
            if _cup_tot:
                add("crossNCouplings", str(_cup_tot))
                add("crossNCouplingsExact", str(_cup_ex))
                add("crossNCouplingsMC", str(_cup_mc))
                add_flag("HasAnyExactCoupling", _cup_ex > 0)
                add_flag("HasMonteCarloCoupling", _cup_mc > 0)
                if len(_cup_n) == 1:
                    add("crossCouplingN", str(next(iter(_cup_n))))
                if _mc_se:
                    # Worst resolution over the Monte Carlo couplings, so the
                    # sentence states the weakest one rather than an average
                    # that flatters it.
                    add("crossCouplingMCSeMax", num(max(_mc_se)))
                if len(_mc_B) == 1:
                    add("crossCouplingMCResamples",
                        f"{next(iter(_mc_B)):,}".replace(",", "{,}"))
            # How far the affected attributor's recorded predictions actually
            # diverged. Measured per (dataset, backbone, split, seed) across
            # every crossed arm on disk, not asserted.
            from molsanity.benchmark.crossed import (discover_crossed_roots,
                                                     prediction_consensus,
                                                     suspect_disagreement)
            _gm_d = _gm_n = 0
            _consensus_sizes = set()
            for _root in discover_crossed_roots():
                _c = prediction_consensus(_root)
                _d, _n = suspect_disagreement(_c)
                _gm_d += _d
                _gm_n += _n
                _consensus_sizes |= {v["n_consensus"] for v in _c.values()}
            if _gm_n:
                add("crossGmDisagreeN", _gm_d)
                add("crossGmComparableN", _gm_n)
                # 1 means the unaffected attributors agree among themselves in
                # every cell, which is the premise the comparison rests on.
                add("crossGmConsensusMax", max(_consensus_sizes))

            # What recomputing those cells against the frozen predictor did.
            # The manuscript stated the adversarial case conditionally, on
            # these cells surviving recomputation; this is the answer, and it
            # is a measurement rather than a verdict we chose.
            from molsanity.benchmark.crossed import revalidation
            _rv = revalidation()
            add_flag("GmRevalDone", bool(_rv["arms"]))
            if _rv["arms"]:
                # Arms are named by DATASET in the prose, as everywhere else
                # in the paper; the directory name is an implementation
                # detail and read as one ("the crossed and crossed\_hard
                # arm").
                def _armname(k):
                    _d = _rv["arms"].get(k, {}).get("datasets") or []
                    return tex(_d[0]) if len(_d) == 1 else tex(k)

                add("gmRevalNArms", len(_rv["arms"]))
                add("gmRevalArms", " and ".join(_armname(k)
                                                for k in sorted(_rv["arms"])))
                # Scoped to the cells an overlay actually replaced, because
                # the sentence that quotes these says "over the N recomputed
                # cells". The arm-wide counts are kept beside them for the
                # separate question of how far the defect reached.
                add("gmRevalDisagreeBefore", _rv["before_recomputed"][0])
                add("gmRevalDisagreeAfter", _rv["after_recomputed"][0])
                add("gmRevalComparableN", _rv["after_recomputed"][1])
                add("gmRevalDisagreeBeforeArm", _rv["before"][0])
                add("gmRevalDisagreeAfterArm", _rv["after"][0])
                add("gmRevalComparableArmN", _rv["after"][1])
                # Does the revalidation cover every cell the defect touched?
                # It does, because the arm that was not recomputed ran under
                # the guard from the start -- but the prose must not assert
                # that, so the two counts are compared here.
                add_flag("GmRevalCoversAllDisagreements",
                         _gm_d == _rv["before_recomputed"][0])

                def _reval_cell_macros(cells, pre):
                    """Before/after statistics over one set of revalidated cells.

                    Emitted twice: pooled over every revalidated arm, and over
                    the primary arm alone. The adversarial case is a statement
                    about one arm's motif, so its prose must quote that arm --
                    and the repair is a statement about the defect, so that
                    prose must quote all of them. One family would have had to
                    serve both, and whichever it served the other claim would
                    be wrong.
                    """
                    add(pre + "NCells", len(cells))
                    # Faithfulness: the quantity the adversarial case rested on.
                    add(pre + "NLedBefore",
                        sum(1 for c in cells if c["rank_before"] == 1))
                    add(pre + "NLedAfter",
                        sum(1 for c in cells if c["rank_after"] == 1))
                    add(pre + "RankAfterBest",
                        min(c["rank_after"] for c in cells))
                    add(pre + "RankAfterWorst",
                        max(c["rank_after"] for c in cells))
                    add(pre + "NPeers", max(c["n_peers"] for c in cells))
                    occ = [(c["before"]["occ_spearman"],
                            c["after"]["occ_spearman"]) for c in cells
                           if c["before"]["occ_spearman"] is not None
                           and c["after"]["occ_spearman"] is not None]
                    if occ:
                        drops = sorted(b - a for b, a in occ)
                        add(pre + "OccDropMin", num(drops[0]))
                        add(pre + "OccDropMax", num(drops[-1]))
                        add(pre + "OccBeforeMax", num(max(b for b, _a in occ)))
                        add(pre + "OccAfterMax", num(max(a for _b, a in occ)))
                        # Did any cell's faithfulness score rise under the fix?
                        add(pre + "NOccRose", sum(1 for b, a in occ if a > b))
                        add(pre + "NOccFell", sum(1 for b, a in occ if a < b))
                    # Correctness: did the other half of the case move with it?
                    gt = [(c["before"]["gt_auroc"], c["after"]["gt_auroc"])
                          for c in cells
                          if c["before"]["gt_auroc"] is not None
                          and c["after"]["gt_auroc"] is not None]
                    if gt:
                        add(pre + "GtDeltaMax",
                            num(max(abs(b - a) for b, a in gt)))
                        add(pre + "NGtBelowBefore",
                            sum(1 for b, _a in gt if b < 0.5))
                        add(pre + "NGtBelowAfter",
                            sum(1 for _b, a in gt if a < 0.5))
                        add(pre + "GtAfterMax", num(max(a for _b, a in gt)))
                    # What actually moved, per molecule. The cell means say the
                    # numbers changed; these say whether the *explanation*
                    # changed or only the measurement of it.
                    dfs = [c["diff"] for c in cells if c.get("diff")]
                    if not dfs:
                        return
                    f = [d["faithfulness_changed"] for d in dfs
                         if d["faithfulness_changed"] is not None]
                    at = [d["attribution_changed"] for d in dfs
                          if d["attribution_changed"] is not None]
                    pr = [d["pred_changed"] for d in dfs
                          if d["pred_changed"] is not None]
                    add(pre + "NMolecules", max(d["n_molecules"] for d in dfs))
                    if f:
                        add(pre + "NFaithChangedMin", min(f))
                        add(pre + "NFaithChangedMax", max(f))
                    if at:
                        add(pre + "NAttrChangedMin", min(at))
                        add(pre + "NAttrChangedMax", max(at))
                        # Cells where the explanation is bit-identical and only
                        # its faithfulness score moved.
                        add(pre + "NAttrIdenticalCells",
                            sum(1 for d in dfs
                                if d["attribution_changed"] == 0
                                and (d["faithfulness_changed"] or 0) > 0))
                    if pr:
                        add(pre + "NPredChangedMin", min(pr))
                        add(pre + "NPredChangedMax", max(pr))
                        # The smallest NON-ZERO disagreement. "6 of 8 cells
                        # disagree" weighs a two-molecule discrepancy the same
                        # as a nineteen-molecule one; this is the span the
                        # count hides.
                        _nz = [p for p in pr if p > 0]
                        if _nz:
                            add(pre + "NPredChangedMinNonzero", min(_nz))
                    # The explanation moved exactly where the explained class
                    # did -- the mechanism, where it holds. It does not hold
                    # on every arm, so this is a flag and not a sentence.
                    add_flag(pre[0].upper() + pre[1:] + "AttrTracksPred",
                             all(d["attribution_changed"] == d["pred_changed"]
                                 for d in dfs
                                 if d["attribution_changed"] is not None
                                 and d["pred_changed"] is not None))
                    # The consensus test compares predicted classes, so it is
                    # blind to a cell whose class never moved. How many such
                    # cells had a wrong faithfulness score anyway:
                    add(pre + "NQuietlyAffected",
                        sum(1 for d in dfs if (d["pred_changed"] or 0) == 0
                            and (d["faithfulness_changed"] or 0) > 0))

                # Only the cells an overlay actually replaced. `cells` holds
                # every cell of the arm so the unchanged ones stay visible in
                # the artifact, but a cell that was already run under the
                # guard was not recomputed, and counting it here made
                # \gmRevalNCells say 10 under a sentence reading "we have now
                # recomputed all N of GraphMask's cells" -- which was false
                # from the moment a third seed landed, and would have shipped.
                def _recomputed(cells):
                    return [c for c in cells if c["recomputed"]]

                _reval_cell_macros(_recomputed(
                    [c for a in _rv["arms"].values()
                     for c in a["cells"].values()]), "gmReval")
                if CROSSED_PRIMARY_ARM in _rv["arms"]:
                    _reval_cell_macros(_recomputed(
                        _rv["arms"][CROSSED_PRIMARY_ARM]["cells"].values()),
                        "gmRevalPri")
                add_flag("GmRevalPrimaryDone",
                         CROSSED_PRIMARY_ARM in _rv["arms"])
                # Where the repair went the OTHER way. On the primary arm the
                # suspect's faithfulness score fell in every cell; pooled it
                # rose in some, and in one it rose to the top of the ordering.
                # Reporting only the arm where it fell would be selecting the
                # cells that support the withdrawal.
                _rose = [(nm_, bb_, sd_, c)
                         for nm_, a_ in sorted(_rv["arms"].items())
                         for (bb_, sd_), c in sorted(a_["cells"].items())
                         if c["before"]["occ_spearman"] is not None
                         and c["after"]["occ_spearman"] is not None
                         and c["after"]["occ_spearman"]
                         > c["before"]["occ_spearman"]]
                add_flag("HasGmRevalRose", bool(_rose))
                if _rose:
                    _top = max(_rose, key=lambda r: (r[3]["after"]
                                                     ["occ_spearman"]
                                                     - r[3]["before"]
                                                     ["occ_spearman"]))
                    add("gmRevalRoseArm", _armname(_top[0]))
                    add("gmRevalRoseBackbone", tex(_top[1]))
                    add("gmRevalRoseSeed", str(_top[2]))
                    add("gmRevalRoseBefore", num(_top[3]["before"]
                                                 ["occ_spearman"]))
                    add("gmRevalRoseAfter", num(_top[3]["after"]
                                                ["occ_spearman"]))
                    add("gmRevalRoseRankBefore", _top[3]["rank_before"])
                    add("gmRevalRoseRankAfter", _top[3]["rank_after"])
                # Whether the design-level coefficients moved at all.
                _tr_same = all(
                    [num(t.rho) for t in a["transport_before"]]
                    == [num(t.rho) for t in a["transport_after"]]
                    for a in _rv["arms"].values())
                add_flag("GmRevalTransportUnchanged", _tr_same)
                # The six-attributor coupling, for EVERY revalidated arm. It
                # was emitted for the primary arm alone, and the replication
                # arm's GINE coupling moves further than either primary figure
                # (and crosses the same approximate threshold) -- so reporting
                # only the primary was the one-arm selective reporting this
                # section claims to have stopped doing.
                # How many of them cross 0.05, counted. The prose said "two of
                # these recomputed coefficients cross p<0.05" and named the
                # two; one of them had never crossed it and the other stopped
                # when the third seeds moved it from 0.026 to 0.163. A
                # sentence that names its own instances goes stale silently.
                _rv_cross = sorted(
                    (_armname(_nm), _bb, _v[1])
                    for _nm, _a in _rv["arms"].items()
                    for _bb, _v in _a["coupling_after"].items()
                    if _v[1] is not None and _v[1] < 0.05)
                _rv_tot = sum(len(_a["coupling_after"])
                              for _a in _rv["arms"].values())
                add("gmRevalNCupCrossing", str(len(_rv_cross)))
                add("gmRevalNCup", str(_rv_tot))
                add_flag("HasGmRevalCupCrossing", bool(_rv_cross))
                if _rv_cross:
                    add("gmRevalCupCrossingList", _andlist(
                        [f"{a}/{b} at $p={pfmt(p)}$" for a, b, p in _rv_cross]))
                for _nm, _a in sorted(_rv["arms"].items()):
                    _pre = ("gmRevalCup" if _nm == CROSSED_PRIMARY_ARM
                            else "gmRevalRepCup")
                    for _bb, _v in sorted(_a["coupling_after"].items()):
                        add(f"{_pre}{_bb}Rho", snum(_v[0]))
                        add(f"{_pre}{_bb}P", pfmt(_v[1]))
                        add(f"{_pre}{_bb}N", _v[2])
                    for _bb, _v in sorted(_a["coupling_before"].items()):
                        add(f"{_pre}{_bb}RhoBefore", snum(_v[0]))
                    if _nm != CROSSED_PRIMARY_ARM:
                        add_flag("HasGmRevalRepCoupling", True)
                        add("gmRevalRepCupArm", _armname(_nm))
                        # The largest absolute move of any coupling
                        # coefficient under the fix, across every arm, so the
                        # prose cannot quote the smallest one as the effect.
                        _moves = {(n2, b2): abs(v2[0] - a2["coupling_before"]
                                                [b2][0])
                                  for n2, a2 in _rv["arms"].items()
                                  for b2, v2 in a2["coupling_after"].items()
                                  if b2 in a2["coupling_before"]}
                        if _moves:
                            _mk = max(_moves, key=_moves.get)
                            add("gmRevalCupMoveMax", num(_moves[_mk]))
                            add("gmRevalCupMoveArm", _armname(_mk[0]))
                            add("gmRevalCupMoveBackbone", tex(_mk[1]))
        # Replication arms. Counted and named from what is on disk, so the
        # prose cannot describe one arm as the whole design.
        reps = _crossed_replications()
        add("crossNArms", 1 + len(reps))
        add_flag("HasCrossedReplication", bool(reps))
        if reps:
            add("crossRepDataset", tex(reps[0]))
            add("crossRepNames", " and ".join(tex(r) for r in reps))
            rarms = _crossed(reps[0])
            add("crossRepNCells", len(rarms))
            add("crossRepNAttr", len({a.attributor for a in rarms}))
            rts = transport(rarms, "gt_auroc")
            for i, t in enumerate(rts):
                tag = f"crossRep{'ABCDEFGH'[i]}"
                add(tag + "Seed", str(t.seed))
                add(tag + "Rho", snum(t.rho))
                add(tag + "P", pfmt(t.p))
                add(tag + "N", t.n_attributors)
                add(tag + "BestA", SHORT.get(t.best_a, t.best_a))
                add(tag + "BestB", SHORT.get(t.best_b, t.best_b))
            add("crossRepNInverting", sum(1 for t in rts if t.inverts))
            add("crossRepNSameBest", sum(1 for t in rts if t.same_best))
            if rts:
                add("crossRepRhoList",
                    _andlist([f"${snum(t.rho)}$" for t in rts]))
                add("crossRepPList",
                    _andlist([f"${pfmt(t.p)}$" for t in rts]))
            # The replication arm's predictive quality, so the prose can say
            # that its two backbones are NOT as comparable as the primary
            # arm's. "A graph transformer of similar accuracy" is true of the
            # primary arm and was reading as if it covered both.
            _rpq = predictive_quality(_crossed_root(reps[0]))
            for (bb, sd), auc in sorted(_rpq.items()):
                if sd in words:
                    add(f"crossRepAuc{bb}{words[sd]}", num(auc))
            # Min and max over whatever seeds exist, for the same reason the
            # coefficients are listed rather than named: the abstract wrote
            # this range as "Szero--Sone", which kept typesetting after a
            # third seed landed and quietly reported two thirds of the arm.
            # On this arm that was not cosmetic -- seed 2 moved the GPS fit
            # from 0.953 to 0.985 and the range it was omitted from was the
            # evidence for "GINE leads near ceiling".
            for bb in sorted({b for b, _ in _rpq}):
                _v = [v for (b, _s), v in sorted(_rpq.items()) if b == bb]
                add(f"crossRepAuc{bb}Lo", num(min(_v)))
                add(f"crossRepAuc{bb}Hi", num(max(_v)))
                add(f"crossRepAuc{bb}List", _andlist([num(x) for x in _v]))
            # Counts of comparisons, not of successes: a name like
            # "NTransport" reads as "number that transported" and is
            # the kind of thing prose then asserts by accident.
            add("crossRepNComparisons", len(rts))
            # Pooled across arms only as a count of replications, never as an
            # estimate: a handful of arms at two seeds cannot support a rate.
            # Built from EVERY arm on disk. It used to be primary + reps[0],
            # which silently dropped a third arm from a count the prose reads
            # as "over the comparisons the arms give".
            allts = [t for d in [CROSSED_PRIMARY] + reps
                     for t in transport(_crossed(d), "gt_auroc")]
            add("crossAllNComparisons", len(allts))
            add("crossAllNInverting", sum(1 for t in allts if t.inverts))
            add("crossAllNSameBest", sum(1 for t in allts if t.same_best))

            # The primary analysis: the same comparison over the five
            # attributors the frozen-predictor defect does not touch.
            # GraphMask's cells record a prediction from a model its own
            # explainer training left perturbed, so they are excluded from
            # every reported coefficient until recomputed and verified; the
            # six-attributor figures above are printed only in grey, so that
            # the effect of the exclusion stays visible.
            from molsanity.benchmark.crossed import top_cluster
            _all5 = []
            # One family per arm: the primary, the pinned replication, then
            # any further arms as crossThirdFive, crossFourthFive, ...
            _fams = [("crossFive", _crossed(CROSSED_PRIMARY)),
                     ("crossRepFive", rarms)]
            _ordinals = ["Third", "Fourth", "Fifth", "Sixth"]
            for _i, _d in enumerate(reps[1:]):
                if _i >= len(_ordinals):
                    break
                _fams.append((f"cross{_ordinals[_i]}Five", _crossed(_d)))
            for _pfx, _src in _fams:
                _ts5 = transport([a for a in _src
                                  if a.attributor != "GraphMask"], "gt_auroc")
                # What a five-attributor comparison can certify at all: at
                # n=5 only a perfect coefficient reaches p<0.05, so the
                # primary analysis is explicitly descriptive.
                # Emitted once: the loop below runs for both prefixes and
                # the critical value depends only on n, not on the arm.
                _n5 = {t.n_attributors for t in _ts5}
                if len(_n5) == 1 and _pfx == "crossFive":
                    _c5 = exact_spearman_critical(next(iter(_n5)))
                    if _c5 is not None:
                        add("crossFiveCritRho", num(_c5))
                        add("crossFiveCritN", str(next(iter(_n5))))
                for i, t in enumerate(_ts5):
                    tag = f"{_pfx}{'ABCDEFGH'[i]}"
                    add(tag + "Rho", snum(t.rho))
                    add(tag + "P", pfmt(t.p))
                    add(tag + "N", t.n_attributors)
                    add(tag + "Seed", str(t.seed))
                if _ts5:
                    add(_pfx + "NInverting",
                        str(sum(1 for t in _ts5 if t.inverts)))
                    add(_pfx + "NSameBest",
                        str(sum(1 for t in _ts5 if t.same_best)))
                    # The complement, so prose can say "differs in N" without
                    # negating a counter that reads the other way -- the slip
                    # that once produced "differs in 0 of 2, that is, in all".
                    add(_pfx + "NDiffBest",
                        str(sum(1 for t in _ts5 if not t.same_best)))
                    add(_pfx + "NSeeds", str(len(_ts5)))
                    # Every seed's coefficient as one list, so the prose can
                    # report an arm without naming its seeds one at a time.
                    # The hand-enumerated version ("at seed A ... and at seed
                    # B ...") silently dropped the third seed the moment it
                    # landed, and its summary sentence -- "negative at both
                    # seeds" -- stayed true-looking while being false.
                    add(_pfx + "RhoList",
                        _andlist([f"${snum(t.rho)}$" for t in _ts5]))
                    add(_pfx + "PList",
                        _andlist([f"${pfmt(t.p)}$" for t in _ts5]))
                _all5.extend(_ts5)
            # Whether the "exact permutation test" the captions advertise was
            # computed against the right null. The tie-free enumeration is the
            # wrong null as soon as two attributors land on an identical
            # cell-mean score, and one comparison in this design does. Both
            # readings are emitted so the caption can quote the cost rather
            # than assert that it is small.
            from molsanity.benchmark.crossed import tie_audit
            _allarms = [a for _d in [CROSSED_PRIMARY] + reps
                        for a in _crossed(_d)]
            for _tag, _drop in (("crossTie", "GraphMask"),
                                ("crossTieSix", None)):
                _ta = tie_audit(_allarms, "gt_auroc", drop=_drop)
                add(_tag + "N", str(_ta["n"]))
                add(_tag + "NTied", str(_ta["n_tied"]))
                if _ta["worst"]:
                    _wd, _ws, _pf, _pa = _ta["worst"]
                    add(_tag + "WorstDataset", tex(_wd))
                    add(_tag + "WorstSeed", str(_ws))
                    add(_tag + "WorstPFree", pfmt(_pf))
                    add(_tag + "WorstPAware", pfmt(_pa))
            add_flag("HasCrossedTie",
                     tie_audit(_allarms, "gt_auroc",
                               drop="GraphMask")["n_tied"] > 0)
            # What the tie does to the resolution limit, as opposed to the
            # p-value. An earlier draft asserted that a tie makes the quoted
            # tie-free limit "optimistic". It does not: at n=5 the tie-free
            # limit is a perfect coefficient, a tied ranking cannot attain
            # one, and the limit computed from the tied ranks themselves comes
            # out LOWER and is attainable. The direction is computed here
            # rather than reasoned about, because reasoning about it has been
            # wrong twice.
            from molsanity.benchmark.crossed import (
                exact_spearman_critical_from_values)
            for _tt in transport([a for a in _allarms
                                  if a.attributor != "GraphMask"],
                                 "gt_auroc"):
                _ks = sorted(_tt.values_a)
                _xs = [_tt.values_a[k] for k in _ks]
                _ys = [_tt.values_b[k] for k in _ks]
                _got = exact_spearman_critical_from_values(_xs, _ys)
                if _got is None or not _got[2]:
                    continue
                _free = exact_spearman_critical(_tt.n_attributors)
                add("crossTieCritRho", num(_got[0], 4))
                add("crossTieReachRho", num(_got[1], 4))
                if _free is not None:
                    add("crossTieCritFreeRho", num(_free, 4))
                    add("crossTieDirection",
                        "lower and attainable" if _got[0] < _free
                        else ("higher" if _got[0] > _free else "unchanged"))
                    add_flag("CrossTieFreeUnreachable", _got[1] < _free - 1e-9)
                break
            # The tie audit the first version left out: the within-backbone
            # couplings. `tie_audit` iterates transport() only, so a footnote
            # under a coupling table went on quoting the tie-free resolution
            # limit beside a coupling that is itself tied -- by the same pair
            # of attributors, on the same arm. Where the tied null is
            # enumerable the limit is recomputed from it, which on this
            # design turns out to be LOWER than the tie-free one, i.e. the
            # correction ran the other way from the n=5 transport tie.
            from molsanity.benchmark.crossed import coupling_tie_audit
            _cta_n = _cta_tied = 0
            _cta_rows: list = []
            for _d in [CROSSED_PRIMARY] + reps:
                _cta = coupling_tie_audit([a for a in _crossed(_d)],
                                          drop="GraphMask")
                _cta_n += _cta["n"]
                _cta_tied += _cta["n_tied"]
                for _bb, _k, _crit, _reach in _cta["tied"]:
                    _cta_rows.append((_d, _bb, _k, _crit, _reach))
            add("crossCupTieN", str(_cta_n))
            add("crossCupTieNTied", str(_cta_tied))
            add_flag("HasCrossCupTie", bool(_cta_rows))
            if _cta_rows:
                _d, _bb, _k, _crit, _reach = _cta_rows[0]
                add("crossCupTieDataset", tex(_d))
                add("crossCupTieBackbone", tex(_bb))
                add("crossCupTieNObs", str(_k))
                add_flag("HasCrossCupTieCrit", _crit is not None)
                if _crit is not None:
                    add("crossCupTieCritRho", num(_crit))
                    add("crossCupTieReachRho", num(_reach))
                    _free = exact_spearman_critical(_k)
                    if _free is not None:
                        add("crossCupTieCritFreeRho", num(_free))
                        # Which way the correction moved here, computed
                        # rather than asserted: the manuscript spent a
                        # paragraph asserting a direction for the transport
                        # tie and had to withdraw it.
                        add("crossCupTieDirection",
                            "conservative" if _crit < _free else
                            ("optimistic" if _crit > _free else "unchanged"))
            # Which generation of the audit code wrote each seed of each arm.
            # The primary arm's third seed was landed months after its first
            # two and described as "nothing changed but the seed". The
            # configuration claim is exact; the code claim was not, and the
            # paper already treats this same confound as disqualifying on the
            # revalidation arm. Emitted so the discrepancy is a number in the
            # manuscript rather than something a reviewer has to diff.
            from molsanity.benchmark.crossed import schema_provenance
            _sp = schema_provenance(D.RES / "artifacts")
            _sp_split = sorted(k for k, v in _sp.items() if not v["uniform"])
            add("crossNArmsSchemaSplit", str(len(_sp_split)))
            add_flag("HasCrossSchemaSplit", bool(_sp_split))
            if _sp_split:
                _v = _sp[_sp_split[0]]
                _ds = {a.dataset for a in _crossed(CROSSED_PRIMARY)}
                add("crossSchemaArm",
                    tex(next(iter(_ds))) if len(_ds) == 1
                    else tex(_sp_split[0]))
                add("crossSchemaOldSeeds",
                    _andlist([str(s) for s in _v["oldest"]]))
                add("crossSchemaNewSeeds",
                    _andlist([str(s) for s in _v["newest"]]))
                add("crossSchemaNOld", str(min(_v["seeds"].values())))
                add("crossSchemaNNew", str(max(_v["seeds"].values())))
                # Added minus renamed, so "six added fields and one renamed"
                # is two counts rather than one number that means neither.
                _renamed = len(_v["removed"])
                add("crossSchemaNAdded", str(len(_v["added"]) - _renamed))
                add("crossSchemaNRenamed", str(_renamed))
                add("crossSchemaNArmsUniform",
                    str(sum(1 for v in _sp.values() if v["uniform"])))
            # --- and the control that turns that confound into a measurement.
            # schema_provenance says the later seed was written by later code.
            # It cannot say whether that code moved a number the earlier seeds
            # already reported. Re-running those seeds under the later code,
            # from a byte-identical configuration, can -- and this is the
            # arm that does it. Reported whether or not it reproduces: a
            # control quoted only when it agrees is not a control.
            try:
                from molsanity.benchmark.crossed import (CONTROL_MARKER,
                                                         control_roots,
                                                         reproduction_diff)
                _ctrl = [c for c in control_roots(D.RES / "artifacts")
                         if (c / CONTROL_MARKER).exists()]
                if _ctrl:
                    _c = _ctrl[0]
                    _rd = reproduction_diff(D.RES / "artifacts" / "crossed", _c)
                    _gm = {k: v for k, v in _rd["cells"].items()
                           if "GraphMask" in k[0]}
                    _non = {k: v for k, v in _rd["cells"].items()
                            if "GraphMask" not in k[0]}
                    add("reproArm", r"\texttt{" + tex(_c.name) + "}")
                    add("reproNCells", str(_rd["n_cells"]))
                    add("reproNRecords", str(_rd["n_records"]))
                    add("reproNFields", str(_rd["n_fields"]))
                    add("reproNSeeds",
                        str(len({s for _cell, s in _rd["cells"]})))
                    add("reproNCellsClean", str(len(_non)))
                    add("reproNDiffClean", str(sum(_non.values())))
                    add("reproNCellsGm", str(len(_gm)))
                    add("reproNDiffGm", str(sum(_gm.values())))
                    add_flag("ReproClean", sum(_non.values()) == 0)
                    add_flag("HasRepro", True)
                    # Second leg: do the control's GraphMask cells match the
                    # revalidation overlay the manuscript already reports? If
                    # they do, that overlay is reproducible from its config
                    # rather than being a single unrepeatable run.
                    _rev = D.RES / "artifacts" / "gm_revalidation" / "crossed"
                    if _rev.is_dir():
                        _rr = reproduction_diff(_rev, _c)
                        add("reproRevNCells", str(_rr["n_cells"]))
                        add("reproRevNRecords", str(_rr["n_records"]))
                        add("reproRevNFields", str(_rr["n_fields"]))
                        add("reproRevNDiff", str(_rr["n_differing"]))
                        add_flag("ReproRevClean", _rr["n_differing"] == 0)
                        add_flag("HasReproRev", True)
                    else:
                        add_flag("HasReproRev", False)
                        add_flag("ReproRevClean", False)
                else:
                    add_flag("HasRepro", False)
                    add_flag("ReproClean", False)
                    add_flag("HasReproRev", False)
                    add_flag("ReproRevClean", False)
            except Exception as exc:  # noqa: BLE001
                print(f"  reproduction-control macros unavailable "
                      f"({type(exc).__name__}: {exc})")
                add_flag("HasRepro", False)
                add_flag("ReproClean", False)
                add_flag("HasReproRev", False)
                add_flag("ReproRevClean", False)
            # Further arms: named, sized and scored, so the prose cannot cite
            # a third arm's coefficient without the reader being able to see
            # how well its backbones fit or how separable its attributors are.
            add_flag("HasCrossedThirdArm", len(reps) > 1)
            for _i, _d in enumerate(reps[1:]):
                if _i >= len(_ordinals):
                    break
                _ord = _ordinals[_i]
                _dar = _crossed(_d)
                add(f"cross{_ord}Dataset", tex(_d))
                add(f"cross{_ord}NCells", str(len(_dar)))
                for (bb, sd), auc in sorted(
                        predictive_quality(_crossed_root(_d)).items()):
                    if sd in words:
                        add(f"cross{_ord}Auc{bb}{words[sd]}", num(auc))
                _dtc = top_cluster([a for a in _dar
                                    if a.attributor != "GraphMask"],
                                   "gt_auroc")
                _dg = [v for (bb, _s), v in _dtc.items() if bb == "GINE"]
                if _dg:
                    add(f"cross{_ord}TiedMax", str(max(v[0] for v in _dg)))
                    add(f"cross{_ord}TiedOf", str(_dg[0][1]))
            # Arms whose two seeds disagree about the SIGN of the coefficient.
            # This is the sharpest limit on the design: when it happens, the
            # answer is not even a property of the arm.
            _sign_split = []
            for _d in [CROSSED_PRIMARY] + reps:
                _ts = [t for t in transport(
                    [a for a in _crossed(_d) if a.attributor != "GraphMask"],
                    "gt_auroc") if t.rho is not None]
                if len(_ts) > 1 and len({t.rho > 0 for t in _ts}) > 1:
                    _sign_split.append(_d)
            add("crossNArmsSignSplit", str(len(_sign_split)))
            if _sign_split:
                add("crossSignSplitArms",
                    " and ".join(tex(d) for d in _sign_split))
            add_flag("HasCrossedSignSplit", bool(_sign_split))
            # Pooled across arms as a count of replications only, exactly as
            # for the six-attributor version: two arms and two seeds cannot
            # support a rate, and nothing here isolates architecture.
            if _all5:
                add("crossAllFiveNComparisons", str(len(_all5)))
                add("crossAllFiveNInverting",
                    str(sum(1 for t in _all5 if t.inverts)))
                add("crossAllFiveNSameBest",
                    str(sum(1 for t in _all5 if t.same_best)))
                # The two counts do not partition the comparisons: a
                # comparison can be positively correlated and still disagree
                # about the best attributor. "N inverting to M same-best" out
                # of a larger total left one comparison unaccounted for and a
                # reader to wonder which claim was wrong.
                add("crossAllFiveNNeither",
                    str(sum(1 for t in _all5
                            if not t.inverts and not t.same_best)))
                # The agreeing side of the same tally, stated rather than left
                # to subtraction. "Inverting in N of M" read as though
                # inversion were the usual outcome; it is the minority one,
                # and the defensible claim is that a ranking CAN change
                # between backbones and seeds, not that it generally
                # reverses. Reported alongside the strongest agreement in the
                # design so the reader can see the spread, not just its worst
                # end.
                _pos5 = [t for t in _all5
                         if t.rho is not None and t.rho > 0]
                add("crossAllFiveNAgreeing", str(len(_pos5)))
                _perfect = [t for t in _pos5 if abs(t.rho - 1.0) < 1e-9]
                add("crossAllFiveNPerfect", str(len(_perfect)))
                add_flag("HasCrossFivePerfect", bool(_perfect))
                _rhos5 = [t.rho for t in _all5 if t.rho is not None]
                if _rhos5:
                    add("crossAllFiveRhoMin", snum(min(_rhos5)))
                    add("crossAllFiveRhoMax", snum(max(_rhos5)))
                    add("crossAllFiveRhoMedian", snum(_median(_rhos5)))
                # How many comparisons actually reach p<0.05, counted rather
                # than asserted. The abstract and three places in the body
                # said "nothing reaches p<0.05" as fixed prose, which was
                # true of seven comparisons and stopped being true the moment
                # a ninth landed at a perfect rho. A claim about the whole
                # design has to be generated from the whole design. Rebuilt
                # per arm rather than read off _all5, which carries no
                # dataset, so the prose can name where it happened.
                _sig5 = []
                for _d in [CROSSED_PRIMARY] + reps:
                    for _t in transport([a for a in _crossed(_d)
                                         if a.attributor != "GraphMask"],
                                        "gt_auroc"):
                        if _t.p is not None and _t.p < 0.05:
                            _sig5.append((_d, _t))
                add("crossAllFiveNSignificant", str(len(_sig5)))
                add_flag("HasCrossFiveSignificant", bool(_sig5))
                if _sig5:
                    add("crossFiveSigRhoList",
                        _andlist([f"${snum(t.rho)}$" for _, t in _sig5]))
                    add("crossFiveSigPList",
                        _andlist([f"${pfmt(t.p)}$" for _, t in _sig5]))
                    add("crossFiveSigArms",
                        _andlist(sorted({tex(d) for d, _ in _sig5})))
                    add("crossFiveSigSeedList",
                        _andlist([str(t.seed) for _, t in _sig5]))
            # The same two counts in the six-attributor reading, so the
            # sentence that compares the two readings can say how the arms
            # actually divide rather than assert "the same qualitative
            # contrast" from two hand-picked seeds. With a third seed the
            # primary arm's six-attributor coefficients are themselves
            # sign-split, so that assertion had stopped being true.
            _all6 = [t for _d in [CROSSED_PRIMARY] + reps
                     for t in transport(_crossed(_d), "gt_auroc")]
            _split6 = []
            for _d in [CROSSED_PRIMARY] + reps:
                _t6 = [t for t in transport(_crossed(_d), "gt_auroc")
                       if t.rho == t.rho]
                if len(_t6) > 1 and len({t.rho > 0 for t in _t6}) > 1:
                    _split6.append(_d)
            if _all6:
                add("crossAllSixNComparisons", str(len(_all6)))
                add("crossAllSixNInverting",
                    str(sum(1 for t in _all6 if t.inverts)))
                add("crossNArmsSignSplitSix", str(len(_split6)))
                add_flag("CrossSixSignSplitMatchesFive",
                         sorted(_split6) == sorted(_sign_split))

            # The consensus accuracy GraphMask's cells depart from, on the
            # arm where the departure is largest.
            try:
                import json as _json
                _accs = []
                for _d in sorted((D.RES / "artifacts"
                                  / "crossed_hard").glob("*__GINE__*")):
                    if _d.name.split("__")[2] == "GraphMask":
                        continue
                    for _sd in sorted(_d.glob("seed-*")):
                        _f = _sd / "records.json"
                        if not _f.exists():
                            continue
                        _rs = [r for r in _json.loads(_f.read_text())
                               if isinstance(r, dict)]
                        if _rs:
                            _accs.append(
                                sum(1 for r in _rs if r.get("correct") == 1)
                                / len(_rs))
                if _accs:
                    add("crossRepGineAcc", num(max(_accs)))
            except Exception:  # noqa: BLE001
                pass

            # How many of the audited molecules each arm's gt_auroc is
            # actually a mean over. On the replication arm half of them carry
            # no ground-truth AUROC at all -- a molecule with no positive
            # rationale atom has none to compute -- so "mean over the audited
            # molecules" is a mean over 20 of 40 there and 40 of 40 on the
            # primary arm. The rank correlation is like-for-like within an arm,
            # but it is one more way the two arms are not equivalent.
            import json as _json0
            import math as _math
            for _tag, _root in (("", _crossed_root(CROSSED_PRIMARY)),
                                ("Rep", _crossed_root(reps[0]))):
                _fin, _tot = set(), set()
                for _a in sorted(Path(_root).glob("*/seed-*/records.json")):
                    _rs = _json0.loads(_a.read_text())
                    _tot.add(len(_rs))
                    _fin.add(sum(1 for _r in _rs
                                 if isinstance(_r.get("gt_auroc"), (int, float))
                                 and not _math.isnan(_r["gt_auroc"])))
                if len(_fin) == 1 and len(_tot) == 1:
                    add(f"cross{_tag}GtNFinite", str(next(iter(_fin))))
                    add(f"cross{_tag}GtNAudited", str(next(iter(_tot))))

            # Is the "best attributor" a winner or a tie-break? On the
            # replication arm it is the latter, and nothing in the manuscript
            # said so until a reviewer pointed it out. Reported for both arms
            # so the asymmetry is visible rather than asserted.
            from molsanity.benchmark.crossed import top_cluster
            # Emitted twice per arm: once over all six attributors and once
            # over the five the coefficients are actually computed over. A
            # caveat on a five-attributor ordering stated with a denominator
            # of six understates itself, which is how "4 of 6" read.
            for _tag, _arms in (("Rep", rarms),
                                ("", _crossed(CROSSED_PRIMARY)),
                                ("RepFive",
                                 [a for a in rarms
                                  if a.attributor != "GraphMask"]),
                                ("Five",
                                 [a for a in _crossed(CROSSED_PRIMARY)
                                  if a.attributor != "GraphMask"])):
                tc = top_cluster(_arms)
                if not tc:
                    continue
                _gine = [v for (bb, _s), v in tc.items() if bb == "GINE"]
                if _gine:
                    add(f"cross{_tag}TiedMax", str(max(v[0] for v in _gine)))
                    add(f"cross{_tag}TiedOf", str(_gine[0][1]))
                    add(f"cross{_tag}TiedSpread",
                        num(max(v[2] for v in _gine)))
                    add(f"cross{_tag}TiedBackbone", "GINE")
    except Exception as exc:  # noqa: BLE001
        print(f"  crossed-design macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- direction: is the SIGN of an attribution right? -------------------
    try:
        from molsanity.benchmark.direction import (direction_vs_location,
                                                   load_direction_cells,
                                                   shift_effect)
        dcells = load_direction_cells(D.RES / "artifacts" / "crippen")
        add_flag("HasDirectionArm", bool(dcells))
        if dcells:
            scored = [c for c in dcells if c.has_direction]
            add("dirNCells", len(dcells))
            add("dirNScoredCells", len(scored))
            add("dirNAttr", len({c.attributor for c in scored}))
            add("dirNoDirection", ", ".join(
                SHORT.get(a, tex(a)) for a in sorted(
                    {c.attributor for c in dcells if not c.has_direction})))
            # Its localisation range, so the prose can make the
            # non-commensurability point with a number: it scores on location
            # and cannot be scored on direction at all.
            _nd = [c.metrics.get("gt_auroc") for c in dcells
                   if not c.has_direction
                   and c.metrics.get("gt_auroc") is not None]
            if _nd:
                add("dirNoDirectionGt",
                    f"{num(min(_nd))}--{num(max(_nd))}" if len(_nd) > 1
                    else num(_nd[0]))
            # Per-cell AUDIT SAMPLE, not the size of the arm. The two differ by
            # more than an order of magnitude, and conflating them in the prose
            # understates the relabelling by that factor.
            add("dirNAudited", max((c.n_molecules for c in dcells), default=0))
            # results/ first, data/ second. data/ is gitignored, so a clean
            # checkout of the release tag has only the tracked copy; building
            # the Supporting Information from the tag failed on an undefined
            # \dirArmResidual before this fallback existed.
            _prov = D.REPO / "results" / "crippen_provenance.json"
            if not _prov.exists():
                _prov = D.REPO / "data" / "CrippenLogP" / "provenance.json"
            add_flag("HasDirArmProvenance", _prov.exists())
            if _prov.exists():
                import json as _json
                _p = _json.loads(_prov.read_text())
                _b = _p.get("build") or {}
                add("dirArmNGraphs", str(_p.get("num_graphs", "")))
                if _b.get("worst_additivity_residual") is not None:
                    add("dirArmResidual",
                        f"{_b['worst_additivity_residual']:.1e}".replace(
                            "e-", r"\times 10^{-").replace("+", "") + "}")
                for _k, _name in (("n_skipped_untypable", "dirArmSkipUntypable"),
                                  ("n_skipped_single_signed",
                                   "dirArmSkipSingleSigned"),
                                  ("n_skipped_too_small", "dirArmSkipTooSmall")):
                    if _b.get(_k) is not None:
                        add(_name, str(_b[_k]))
            edges = [c.edge for c in scored if c.edge is not None]
            if edges:
                import statistics as _st
                add("dirMedianEdge", num(_st.median(edges)))
                add("dirBestEdge", num(max(edges)))
                add("dirWorstEdge", num(min(edges)))
                add("dirNAboveChance", sum(1 for e in edges if e > 0))
                add("dirNBelowChance", sum(1 for e in edges if e < 0))
                add("dirNEdges", len(edges))
            best = max(scored, key=lambda c: (c.edge is not None, c.edge or 0))
            add("dirBestAttr", SHORT.get(best.attributor, tex(best.attributor)))
            add("dirBestSplit", tex(best.split))
            words = {0: "Szero", 1: "Sone", 2: "Stwo", 3: "Sthree"}
            for c in scored:
                if c.seed in words and c.edge is not None:
                    tag = (f"dirEdge{c.attributor}{c.split.capitalize()}"
                           f"{words[c.seed]}")
                    add(tag, num(c.edge))
                    add(tag.replace("dirEdge", "dirAgr", 1),
                        num(c.metrics["dir_weighted_sign_agreement"]))
                    add(tag.replace("dirEdge", "dirChance", 1),
                        num(c.metrics["dir_weighted_chance"]))
                    # Signed rank correlation with the target. Computed and
                    # logged all along but never surfaced, and it refutes a
                    # claim the prose made: Integrated Gradients is
                    # POSITIVELY correlated with the signed target on the
                    # very cells described as anti-correlated with it.
                    _rho = c.metrics.get("dir_signed_spearman")
                    if _rho is not None:
                        add(tag.replace("dirEdge", "dirRho", 1), num(_rho))
            # One macro family per backbone, so adding a backbone adds names
            # rather than silently redefining the existing ones.
            dbb = sorted({c.backbone for c in dcells})
            for (bb, split, seed), (r, pv, k) in direction_vs_location(
                    dcells).items():
                if seed in words:
                    stem = f"{split.capitalize()}{words[seed]}"
                    tag = (f"dirLoc{stem}" if len(dbb) < 2
                           else f"dirLoc{tex(bb)}{stem}")
                    add(tag + "Rho", num(r))
                    add(tag + "P", pfmt(pv))
                    add(tag + "N", k)
            sh = shift_effect(dcells)
            if sh:
                deltas = [d for (_sc, _rn, d) in sh.values()]
                add("dirShiftNPairs", len(deltas))
                add("dirShiftMedian", num(_median(deltas)))
                add("dirShiftNWorse", sum(1 for d in deltas if d < 0))

            # Location against direction pooled over the scored cells of one
            # backbone. The per-block correlations above are over 4 points
            # each, which is too few to read; pooling over splits and seeds
            # gives the number the figure annotates and the prose quotes.
            #
            # Pooled WITHIN a backbone, never across: a coefficient taken over
            # two architectures mixes an attributor effect with a backbone
            # effect, which is the error sec:crossed exists to avoid.
            from scipy.stats import spearmanr
            add("dirPrimaryBackbone", tex(DIRECTION_PRIMARY_BACKBONE))
            for bb in sorted({c.backbone for c in scored}):
                pooled = [(c.metrics.get("gt_auroc"), c.edge) for c in scored
                          if c.backbone == bb and c.edge is not None
                          and c.metrics.get("gt_auroc") is not None]
                if len(pooled) < 3:
                    continue
                pr = spearmanr([a for a, _ in pooled], [e for _, e in pooled])
                for stem, val in (("Rho", num(float(pr.statistic))),
                                  ("P", pfmt(float(pr.pvalue))),
                                  ("N", len(pooled))):
                    add(f"dirLocPooled{tex(bb)}{stem}", val)
                    if bb == DIRECTION_PRIMARY_BACKBONE:
                        # The unqualified name keeps pointing at the backbone
                        # the prose was written about, so adding a second one
                        # cannot silently change what the abstract claims.
                        add(f"dirLocPooled{stem}", val)

            # The arm's negative result only means something if the model
            # actually learned the label and the attributions are faithful to
            # it in magnitude. Without these the reader cannot tell a sign
            # failure from a model that fit nothing.
            # Part of why the arm fails: an attribution with one sign across
            # every atom cannot express direction at all. Which of the two
            # constant-sign branches it lands on is a separate question,
            # handled below -- it does NOT score its own chance baseline by
            # construction.
            from molsanity.benchmark.direction import single_sign_share
            ss = single_sign_share(D.RES / "artifacts" / "crippen")
            if ss:
                shares = {a: k / n for a, (k, n) in ss.items() if n}
                worst = max(shares, key=shares.get)
                best = min(shares, key=shares.get)
                add("dirSingleSignMaxPct", f"{100 * shares[worst]:.0f}\\%")
                add("dirSingleSignMinPct", f"{100 * shares[best]:.0f}\\%")
                add("dirSingleSignMaxAttr", SHORT.get(worst, tex(worst)))
                add("dirSingleSignMinAttr", SHORT.get(best, tex(best)))
                add("dirSingleSignNMol", max(n for _k, n in ss.values()))
                add("dirSingleSignNAttr", len(ss))

            # The share above is DETECTED from the score, and detection is
            # sufficient but not exclusive: a mixed-sign map whose agreeing
            # atoms carry exactly the majority contribution mass ties the same
            # baseline. These macros come from counting the signs directly,
            # on the same molecules, so the prose can say how loose that
            # bound actually is instead of only conceding that it is one.
            from molsanity.benchmark.sign_recount import (compare_with_detector,
                                                          load_sign_recount)
            rc = load_sign_recount(D.RES / "artifacts" / "crippen")
            if rc and ss:
                summ = rc["summary"]
                one = {a: r["one_sign_share"] for a, r in summ.items()
                       if r["one_sign_share"] is not None}
                nost = {a: r["no_sign_structure_share"] for a, r in summ.items()
                        if r["no_sign_structure_share"] is not None}
                if one:
                    hi = max(one, key=one.get)
                    lo = min(one, key=one.get)
                    add("dirCountOneSignMaxPct", f"{100 * one[hi]:.0f}\\%")
                    add("dirCountOneSignMinPct", f"{100 * one[lo]:.0f}\\%")
                    add("dirCountOneSignMaxAttr", SHORT.get(hi, tex(hi)))
                    add("dirCountOneSignMinAttr", SHORT.get(lo, tex(lo)))
                    add("dirCountNMol", max(r["n"] for r in summ.values()))
                    add("dirCountNAttr", len(one))
                if nost:
                    hi2 = max(nost, key=nost.get)
                    add("dirCountNoStructMaxPct", f"{100 * nost[hi2]:.0f}\\%")
                    add("dirCountNoStructMaxAttr", SHORT.get(hi2, tex(hi2)))
                # All-zero maps: single-signed in the vacuous sense, invisible
                # to the detector because they tie no baseline. Reported
                # separately so the two sources of disagreement cannot be
                # confused with each other.
                zero = {a: r["all_zero"] for a, r in summ.items()
                        if r["all_zero"]}
                add("dirCountNAllZero", sum(r["all_zero"]
                                            for r in summ.values()))
                add("dirCountNAllZeroAttr", len(zero))
                if zero:
                    za = max(zero, key=zero.get)
                    add("dirCountAllZeroAttr", SHORT.get(za, tex(za)))
                    add("dirCountAllZeroMax", zero[za])
                cmp = compare_with_detector(summ, ss)
                if cmp:
                    # A net difference is only interpretable if both sides
                    # scored the same maps. Without this the macros below
                    # could report "agree" across mismatched populations.
                    assert all(c["populations_match"] for c in cmp.values()), (
                        "detector and recount scored different populations: "
                        + repr({a: (c["n_detector"], c["n_counted"])
                                for a, c in cmp.items()}))
                    deltas = [c["detector_minus_counted"]
                              for c in cmp.values()]
                    # Positive means the detector flagged maps that really do
                    # carry both signs, i.e. the bound was loose. Negative
                    # means it missed single-signed maps. Both are reported,
                    # because a pooled zero can hide one of each.
                    add("dirCountOverCountMax", max(deltas))
                    add("dirCountUnderCountMax", -min(deltas))
                    add("dirCountNAgree",
                        sum(1 for d in deltas if d == 0))
                    add("dirCountNCompared", len(deltas))
                    # Per cell, which removes that cancellation entirely.
                    from molsanity.benchmark.direction import (
                        max_weighted_chance, single_sign_by_cell)
                    _bycell = single_sign_by_cell(
                        D.RES / "artifacts" / "crippen")
                    _rawc = rc["counts"]
                    _agree = _tot = 0
                    for _k, (_kk, _nn) in _bycell.items():
                        _rows = _rawc.get(_k)
                        if _rows is None:
                            continue
                        _tot += 1
                        _one = sum(1 for _p, _q in _rows
                                   if (_p == 0) != (_q == 0))
                        if _one == _kk and _nn == len(_rows):
                            _agree += 1
                    if _tot:
                        add("dirCountNCellsAgree", _agree)
                        add("dirCountNCells", _tot)
                    # Whether the detector *could* see an all-zero map here.
                    _mwc = max_weighted_chance(D.RES / "artifacts" / "crippen")
                    if _mwc is not None:
                        add("dirMaxWeightedChance", num(_mwc))
                    # How much slack there is between "no mixed-sign map ties
                    # its baseline" and the opposite answer. The conclusion is
                    # tolerance-dependent and the margin says by how much.
                    from molsanity.benchmark.direction import nearest_tie_margin
                    _ntm = nearest_tie_margin(D.RES / "artifacts" / "crippen")
                    # Whether the detector's flag COULD have misfired here.
                    # Without this the agreement is an identity, not a result.
                    from molsanity.benchmark.sign_recount import (
                        TIE_REACHABILITY_NAME)
                    _tr = D.RES / "artifacts" / "crippen" / TIE_REACHABILITY_NAME
                    if _tr.exists():
                        import json as _js
                        _trj = _js.loads(_tr.read_text())
                        if _trj.get("n_molecules"):
                            add("dirTieReachN", _trj["n_reachable"])
                            add("dirTieReachOf", _trj["n_molecules"])
                    if _ntm:
                        from math import floor, log10
                        add("dirNearestTieMargin",
                            f"{_ntm:.1e}".replace("e-0", "\\times 10^{-")
                            + "}")
                        add("dirNearestTieExp", str(-int(floor(log10(_ntm)))))
                # How many distinct molecules the per-attributor map count
                # covers. The scaffold split carries no label and no seed, so
                # its two seeds audit the same molecules and a share over
                # maps is over fewer molecules than maps.
                _nd = rc.get("n_distinct_molecules")
                add_flag("HasSignRecountMolecules", bool(_nd))
                if _nd:
                    _nmaps = max(r["n"] for r in summ.values())
                    add("dirCountNMolecules", _nd)
                    add("dirCountNRepeated", _nmaps - _nd)

                # The same recount on the second backbone. The single-sign
                # share was a one-backbone number reported without a backbone
                # in its name, and it does not survive the move: on the arm
                # below the largest share is a different attributor and the
                # smallest is an order of magnitude smaller.
                _alt = [p for p in sorted(
                    (D.RES / "artifacts").glob("crippen*"))
                    if p.name != "crippen"
                    and load_sign_recount(p) is not None]
                add_flag("HasDirCountSecondBackbone", bool(_alt))
                for _p in _alt[:1]:
                    _rc2 = load_sign_recount(_p)
                    _s2 = _rc2["summary"]
                    # The backbone is read from the recount's own cell keys,
                    # which carry it, rather than from the directory name.
                    _bbs = {k.split("|")[1] for k in _rc2["counts"]
                            if len(k.split("|")) >= 4}
                    if len(_bbs) == 1:
                        add("dirCountAltBackbone", tex(sorted(_bbs)[0]))
                    _one2 = {a: r["one_sign_share"] for a, r in _s2.items()
                             if r["one_sign_share"] is not None}
                    if not _one2:
                        continue
                    _hi2, _lo2 = max(_one2, key=_one2.get), min(_one2,
                                                                key=_one2.get)
                    add("dirCountAltOneSignMaxPct", f"{100 * _one2[_hi2]:.0f}\\%")
                    add("dirCountAltOneSignMinPct", f"{100 * _one2[_lo2]:.0f}\\%")
                    add("dirCountAltOneSignMaxAttr", SHORT.get(_hi2, tex(_hi2)))
                    add("dirCountAltOneSignMinAttr", SHORT.get(_lo2, tex(_lo2)))
                    add("dirCountAltNMol", max(r["n"] for r in _s2.values()))
                    add("dirCountAltNAttr", len(_one2))
                    # Is the leading attributor even the same one?
                    add_flag("DirCountAltSameLeader",
                             bool(one) and _hi2 == max(one, key=one.get))
                    # The widest per-attributor gap between the two arms, and
                    # how many attributors the two agree on at all.
                    _shared = sorted(set(one) & set(_one2))
                    if _shared:
                        _gaps = {a: one[a] - _one2[a] for a in _shared}
                        _wa = max(_gaps, key=lambda a: abs(_gaps[a]))
                        add("dirCountAltGapAttr", SHORT.get(_wa, tex(_wa)))
                        add("dirCountAltGapHere", f"{100 * one[_wa]:.0f}\\%")
                        add("dirCountAltGapThere", f"{100 * _one2[_wa]:.0f}\\%")
                        add("dirCountAltNShared", len(_shared))
                        # Attributors whose share drops by more than half.
                        add("dirCountAltNHalved",
                            sum(1 for a in _shared
                                if one[a] > 0 and _one2[a] < 0.5 * one[a]))
                    # And does the detector agree with the recount here too?
                    # This is the first arm the detector was checked against
                    # that it was not built on.
                    from molsanity.benchmark.direction import (
                        single_sign_share as _sss)
                    _ss2 = _sss(_p)
                    _cmp2 = compare_with_detector(_s2, _ss2) if _ss2 else {}
                    if _cmp2:
                        assert all(c["populations_match"]
                                   for c in _cmp2.values()), (
                            f"{_p.name}: detector and recount scored "
                            "different populations: "
                            + repr({a: (c["n_detector"], c["n_counted"])
                                    for a, c in _cmp2.items()}))
                        _d2 = [c["detector_minus_counted"]
                               for c in _cmp2.values()]
                        add("dirCountAltNAgree", sum(1 for d in _d2 if d == 0))
                        add("dirCountAltNCompared", len(_d2))
                        add("dirCountAltOverCountMax", max(_d2))
                        add("dirCountAltUnderCountMax", -min(_d2))

            # The two branches of a single-signed attribution, which the
            # share above adds together: right constant (edge zero) and wrong
            # constant (edge about -0.4). The distinction is what the failure
            # IS, and the prose described the wrong one.
            from molsanity.benchmark.direction import (edge_on_sign_varying,
                                                      single_sign_branches)
            br = single_sign_branches(D.RES / "artifacts" / "crippen")
            if br:
                _novary = {k: v for k, v in br.items() if v[2] == 0}
                add("dirNCellsNoVariation", str(len(_novary)))
                add("dirNCellsBranched", str(len(br)))
                _worst_inv = max(br.items(), key=lambda kv: kv[1][1])
                add("dirMaxWrongConstant", str(_worst_inv[1][1]))
                add("dirMaxWrongConstantOf",
                    str(sum(_worst_inv[1])))
                add("dirMaxWrongConstantAttr",
                    SHORT.get(_worst_inv[0][1], tex(_worst_inv[0][1])))
                add("dirMaxWrongConstantSplit", tex(_worst_inv[0][2]))

            # Against the WEAKER, sign-blind null of 0.5 rather than the
            # best-constant-strategy baseline. Reported because the baseline
            # is an oracle and the headline is not invariant to that choice;
            # saying so is better than letting a reader discover it.
            # The mechanical penalty a wrong-constant attribution incurs,
            # 1 - 2*chance at this arm's chance, rather than typed as "-0.4".
            _ch = [c.metrics["dir_weighted_chance"] for c in scored
                   if c.metrics.get("dir_weighted_chance") is not None]
            if _ch:
                import statistics as _st3
                add("dirMeanChance", num(_st3.mean(_ch)))
                add("dirWrongConstantEdge",
                    num(1.0 - 2.0 * _st3.mean(_ch)))

            _blind = [c for c in scored
                      if c.metrics.get("dir_weighted_sign_agreement")
                      is not None]
            if _blind:
                add("dirNAboveBlindNull",
                    str(sum(1 for c in _blind
                            if c.metrics["dir_weighted_sign_agreement"] > 0.5)))
                add("dirNBlindNull", str(len(_blind)))

            # The check that the negative edge is not an artefact of the
            # degenerate molecules: drop them and it gets WORSE.
            ev = edge_on_sign_varying(D.RES / "artifacts" / "crippen")
            if ev:
                import statistics as _st2
                _e = [v[0] for v in ev.values()]
                add("dirVaryMedianEdge", num(_st2.median(_e)))
                add("dirVaryNCells", str(len(_e)))
                add("dirVaryNNegative", str(sum(1 for x in _e if x < 0)))

            from molsanity.benchmark.direction import regression_quality
            fits = regression_quality(D.RES / "artifacts" / "crippen")
            if fits:
                add("dirRmseMin", num(min(v[0] for v in fits.values())))
                add("dirRmseMax", num(max(v[0] for v in fits.values())))
                add("dirRsqMin", num(min(v[1] for v in fits.values())))
                add("dirRsqMax", num(max(v[1] for v in fits.values())))
                add("dirNFits", len(fits))
            occ = [c.metrics.get("occ_spearman") for c in dcells]
            occ = [o for o in occ if o is not None]
            if occ:
                add("dirOccMin", num(min(occ)))
                add("dirOccMax", num(max(occ)))
                add("dirOccNPositive", sum(1 for o in occ if o > 0))
                add("dirOccN", len(occ))

            # Second backbone on the signed arm. The direction result rests on
            # one backbone otherwise, and a sign failure that is really a GINE
            # artefact would be the obvious objection. Reported in its own
            # macros and never pooled with the GINE cells: the arms share the
            # molecules and the split, so a pooled count would double-count
            # them.
            _g = load_direction_cells(D.RES / "artifacts" / "crippen_gps")
            _gs = [c for c in _g if c.has_direction and c.edge is not None]
            add_flag("HasDirectionSecondBackbone", bool(_gs))
            if _gs:
                import statistics as _st3
                _ge = [c.edge for c in _gs]
                add("dirGpsNEdges", str(len(_ge)))
                add("dirGpsNAboveChance", str(sum(1 for e in _ge if e > 0)))
                add("dirGpsNBelowChance", str(sum(1 for e in _ge if e < 0)))
                add("dirGpsMedianEdge", num(_st3.median(_ge)))
                add("dirGpsBestEdge", num(max(_ge)))
                add("dirGpsWorstEdge", num(min(_ge)))
                add("dirGpsNAttr", str(len({c.attributor for c in _gs})))
                add("dirGpsBackbone", tex(sorted({c.backbone for c in _gs})[0]))
                _gf = regression_quality(D.RES / "artifacts" / "crippen_gps")
                if _gf:
                    add("dirGpsRsqMin", num(min(v[1] for v in _gf.values())))
                    add("dirGpsRsqMax", num(max(v[1] for v in _gf.values())))
                    add("dirGpsNFits", str(len(_gf)))
                # Paired cell by cell, so "it fails harder" cannot be read
                # as "every cell is worse". It is not: a third of the
                # gradient-family cells improve.
                _ge = {(c.attributor, c.split, c.seed): c.edge for c in _gs}
                _pe = {(c.attributor, c.split, c.seed): c.edge
                       for c in scored if c.edge is not None}
                _pk = sorted(set(_ge) & set(_pe))
                if _pk:
                    add("dirGpsNPaired", str(len(_pk)))
                    add("dirGpsNPairedWorse",
                        str(sum(1 for k in _pk if _ge[k] < _pe[k])))
                    add("dirGpsNPairedBetter",
                        str(sum(1 for k in _pk if _ge[k] > _pe[k])))
                    _by = {}
                    for k in _pk:
                        _by.setdefault(k[0], []).append(_ge[k] - _pe[k])
                    _med = sorted(_by, key=lambda a: _median(_by[a]))
                    add("dirGpsWorsenedMost",
                        " and ".join(SHORT.get(a, tex(a)) for a in _med[:2]))
                    add("dirGpsImprovedAttr",
                        " and ".join(SHORT.get(a, tex(a)) for a in _med[-1:]))
                # The no-direction control's localisation on this backbone,
                # so excluding it cannot be read as hiding a strong localiser
                # that happens to carry no sign.
                _gnd = [c.metrics.get("gt_auroc") for c in _g
                        if not c.has_direction
                        and c.metrics.get("gt_auroc") is not None]
                if _gnd:
                    add("dirGpsNoDirectionGt",
                        f"{num(min(_gnd))}--{num(max(_gnd))}")
                # The SAME statistic the prose quotes for GINE, computed on
                # the second backbone. Omitting it would use the second
                # backbone to generalise the conclusion it supports (the sign
                # failure) while hiding the one it does not: on GPS the
                # location-direction coefficient is not near zero.
                from scipy.stats import spearmanr as _sp2
                _gp = [(c.metrics.get("gt_auroc"), c.edge) for c in _gs
                       if c.edge is not None
                       and c.metrics.get("gt_auroc") is not None]
                if len(_gp) >= 3:
                    _pr = _sp2([a for a, _ in _gp], [e for _, e in _gp])
                    add("dirGpsLocPooledRho", num(float(_pr.statistic)))
                    add("dirGpsLocPooledP", pfmt(float(_pr.pvalue)))
                    add("dirGpsLocPooledN", str(len(_gp)))
                    _blocks = direction_vs_location(_g)
                    if _blocks:
                        add("dirGpsLocBlockMax",
                            num(max(v[0] for v in _blocks.values())))
                        add("dirGpsLocBlockMin",
                            num(min(v[0] for v in _blocks.values())))
                        add("dirGpsLocBlockN", str(len(_blocks)))
                        add("dirGpsLocBlockEach",
                            str(max(v[2] for v in _blocks.values())))
    except Exception as exc:  # noqa: BLE001
        print(f"  direction-arm macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- is the dissociation a property of faithfulness, or of one metric? --
    from molsanity.benchmark.sensitivity import contradicts_universal_null
    g = _sens_grid()
    surv = contradicts_universal_null(g)
    add("nSensRows", len(g))
    add("nSensMetrics", len({e.metric for e in g}))
    add("nSensSurvive", len(surv))
    by = {(e.metric, e.split): e for e in g}
    for key, short in (("occ_spearman", "Occ"),
                       ("occ_spearman_imputed", "OccImp"),
                       ("fidelity_plus", "Fid"),
                       ("characterization", "Char")):
        for split, ss in (("random", "Ind"), ("scaffold", "Shift")):
            e = by.get((key, split))
            if e is None:
                continue
            add(f"sens{short}{ss}Rho", num(e.rho))
            add(f"sens{short}{ss}P", pfmt(e.p))
            add(f"sens{short}{ss}Loo", f"{e.loo_survivors}/{len(e.loo)}")
            add(f"sens{short}{ss}N", e.n_cells)

    # --- is the regime contrast within cells, or composition across them? ---
    # The manuscript quotes a pooled drop in localisation on confidently-wrong
    # predictions. Cells differ enormously in how many confident errors they
    # produce, so the pooled difference can be composition. The paired
    # within-cell test is the one that settles it.
    try:
        from molsanity.audit.abstention import load_all_records
        from molsanity.benchmark.sensitivity import regime_contrast
        allrecs = load_all_records(D.RES / "artifacts" / "audit")
        for metric, short in (("gt_auroc", "Gt"), ("occ_spearman", "Occ")):
            c = regime_contrast(allrecs, metric)
            add(f"regPaired{short}N", c.n_cells)
            add(f"regPaired{short}PooledCC", num(c.pooled_cc))
            add(f"regPaired{short}PooledCE", num(c.pooled_ce))
            add(f"regPaired{short}PooledDelta", num(c.pooled_delta))
            add(f"regPaired{short}Median", num(c.median_delta))
            add(f"regPaired{short}Reversed", c.n_reversed)
            add(f"regPaired{short}P", pfmt(c.p))
            add(f"regPaired{short}Survives", "yes" if c.survives else "no")
            add(f"regPaired{short}Between",
                num(100.0 * c.share_between_cell, nd=0))
    except Exception as exc:  # noqa: BLE001
        print(f"  paired-regime macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- how many of the flagship table's bolded winners are inside noise ---
    # The caption quotes these, and the daggers in the table body come from
    # the same call, so a change to the rule moves both or neither.
    try:
        _, _, _, _tied, _counts, _inert, _odd = tier1_rows()
        for _metric, _short in (("gt_auroc", "Gt"), ("occ_spearman", "Occ")):
            _n_tied, _n_blocks = _counts[_metric]
            add(f"tierOneNTied{_short}", _n_tied)
            add(f"tierOneNBlocks{_short}", _n_blocks)
        add("nInertDatasets", str(len(_inert)))
        add("inertDatasets", ", ".join(tex(d) for d in sorted(_inert)))
        # Arms that audited a different molecule sample from their block.
        add("nOddSampleArms", str(len(_odd)))
        add("nOddSampleFamilies",
            str(len({(k[0], k[1], k[3]) for k in _odd})))
        _pc = D.prediction_consensus(RECS)
        add("nComparableArms", str(len(_pc)))
        _div = D.divergent_arms(RECS)
        add("nDivergentPredictorArms", str(len(_div)))
        if _div:
            _worst = max(_div.items(), key=lambda kv: kv[1]["pred_differs"])
            add("worstDivergentArm",
                f"{tex(_worst[0][0])}/{_worst[0][1]}/"
                f"{SHORT.get(_worst[0][3], _worst[0][3])}")
            add("worstDivergentPredDiffers", str(_worst[1]["pred_differs"]))
            add("worstDivergentComparable", str(_worst[1]["comparable"]))
        add_flag("HasTierOneTies",
                 any(c[0] for c in _counts.values()))
    except Exception as exc:  # noqa: BLE001
        print(f"  tier-1 tie macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- the comparability census over every records root -------------------
    # The two defective arms above were found by looking; the obvious next
    # question is how many were never looked at. These macros answer it over
    # every root in results/artifacts, so the manuscript can state the
    # denominator instead of leaving it to be guessed at. The GraphMask repair
    # is published as an overlay, so each root is read twice -- as stored and
    # as published -- and the published reading is the one the paper quotes.
    try:
        from molsanity.audit.consensus_gate import census

        _A = Path(__file__).resolve().parents[2] / "results" / "artifacts"
        _rows = census(_A)
        _roots = len(_rows)
        _arms = sum(s.n_arms for _n, s, _p in _rows)
        _fams = sum(s.n_families for _n, s, _p in _rows)
        _flag_stored = sum(len(s.flagged) for _n, s, _p in _rows)
        _flag_pub = sum(len(p.flagged) for _n, _s, p in _rows)
        _repaired = _flag_stored - _flag_pub
        add("nConsensusRoots", str(_roots))
        add("nConsensusArms", f"{_arms:,}")
        add("nConsensusFamilies", str(_fams))
        add("nConsensusFlagged", str(_flag_pub))
        add("nConsensusFlaggedStored", str(_flag_stored))
        add("nConsensusRepaired", str(_repaired))
    except Exception as exc:  # noqa: BLE001
        print(f"  consensus census macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # The per-checkpoint selection result and the validity gate's effect on it.
    # Generated rather than typed because the backbone extension
    # (configs/selection_backbones.yaml) will move every one of these numbers,
    # and a hand-entered p-value that silently went stale is the defect this
    # paper is about. ``selection_rerun`` lives in scripts/, which is not a
    # package, so it is loaded by path.
    try:
        import importlib.util as _ilu

        _repo = Path(__file__).resolve().parents[2]
        _spec = _ilu.spec_from_file_location(
            "_selrerun", _repo / "scripts" / "selection_rerun.py")
        _sr = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_sr)

        _rep = _sr.per_seed_report()
        _agr = _sr.agreement(_rep)
        _s = _sr.summary(_rep, _agr)
        add("nSeedFamilies", str(_s["n_multiseed_families"]))
        add("nSeedAgree", str(_s["n_agree"]))
        add("nSeedGtBestStable", str(_s["n_gt_best_stable"]))
        add("nSeedSelections", str(_s["n_selections"]))
        add("nSeedMismatch", str(_s["n_mismatch"]))
        add("nSeedSignificant", str(_s["n_significant"]))
        add("nSeedZeroGap", str(_s["n_significant_zero_gap"]))
        add("nSeedCostly", str(_s["n_costly"]))

        # Reviewer 1 asked for the headline selection test to be run per seed.
        # It was -- this is that run, on the same ten GINE cells, the same
        # seven attributors and the same three ranking metrics. Whether it
        # lands on the same mismatch rate as the pooled table is a fact about
        # these two roots, not something the design forces, so the comparison
        # is computed rather than asserted and the prose branches on it.
        def _emitted(name, default=None):
            for line in m:
                if line.startswith(f"\\newcommand{{\\{name}}}{{"):
                    return line.split("{", 2)[2].rsplit("}", 1)[0]
            return default

        try:
            _pool_m = int(_emitted("nSelMismatch"))
            _pool_n = int(_emitted("nSelectionTests"))
            _ps_m, _ps_n = int(_s["n_mismatch"]), int(_s["n_selections"])
            _same = (_pool_n and _ps_n
                     and _pool_m * _ps_n == _ps_m * _pool_n)
            add_flag("SeedRateMatchesPooled", bool(_same))
            add("pctSeedMismatch", f"{100.0 * _ps_m / _ps_n:.0f}")
            add("pctPooledMismatch", f"{100.0 * _pool_m / _pool_n:.0f}")
        except (TypeError, ValueError, ZeroDivisionError):
            add_flag("SeedRateMatchesPooled", False)
            add("pctSeedMismatch", "--")
            add("pctPooledMismatch", "--")

        # The same test over BOTH seeded roots, which between them carry every
        # backbone it has been asked on. This is the most comprehensive form of
        # the selection result the project has: 5 backbones against Table 5's
        # one, 3 recorded seeds against one unrecorded. The attributor pool is
        # levelled first -- selection/ has SubgraphX and selection_backbones/
        # does not -- because a 7-way choice misses more often than a 6-way one
        # for arithmetic reasons that have nothing to do with the finding.
        _pool = _sr.pooled_summary()
        add("nSelPooledBackbones", str(_pool["n_backbones"]))
        add("selPooledBackboneList", tex(", ".join(_pool["backbones"])))
        add("nSelPooledDatasets", str(_pool["n_datasets"]))
        add("nSelPooledSeeds", str(_pool["n_seeds"]))
        add("nSelPooledAttributors", str(_pool["n_attributors"]))
        add("selPooledDropped", tex(", ".join(_pool["dropped_for_common_pool"])
                                    or "none"))
        add("nSelPooledFamilies", str(_pool["n_families"]))
        add("nSelPooledSelections", str(_pool["n_selections"]))
        add("nSelPooledMismatch", str(_pool["n_mismatch"]))
        add("pctSelPooledMismatch",
            f"{100.0 * _pool['n_mismatch'] / _pool['n_selections']:.0f}")
        add("nSelPooledSignificant", str(_pool["n_significant"]))
        add("nSelPooledZeroGap", str(_pool["n_significant_zero_gap"]))
        add("nSelPooledCostly", str(_pool["n_costly"]))
        add("nSelPooledMultiseed", str(_pool["n_multiseed_families"]))
        add("nSelPooledAgree", str(_pool["n_agree"]))
        add("nSelPooledGtBestStable", str(_pool["n_gt_best_stable"]))
        add_flag("HasSelPooled", True)
        # Does the headline survive being asked this way? The rate may move;
        # whether it stays a majority is the thing the prose leans on.
        add_flag("SelPooledStillMajority",
                 _pool["n_mismatch"] * 2 > _pool["n_selections"])
        add_flag("SelPooledNoFamilyAgrees", _pool["n_agree"] == 0)
        add("nSelPooledTestsInd", str(_pool["n_selections_ind"]))
        add("nSelPooledMismatchInd", str(_pool["n_mismatch_ind"]))
        add("nSelPooledTestsShift", str(_pool["n_selections_shift"]))
        add("nSelPooledMismatchShift", str(_pool["n_mismatch_shift"]))
        # The paper's claim is that testing in distribution buys no safety.
        # On this family it is not merely no safer but worse, so the prose
        # branches rather than asserting a direction that could turn over.
        add_flag("SelPooledIndNoSafer",
                 _pool["n_mismatch_ind"] * _pool["n_selections_shift"]
                 >= _pool["n_mismatch_shift"] * _pool["n_selections_ind"])

        _c = _sr.gating_comparison()
        add("nGatePaired", str(_c["n_paired"]))
        add("nGateStableBefore", str(_c["n_stable_ungated"]))
        add("nGateStableAfter", str(_c["n_stable_gated"]))
        add("nGateImproved", str(_c["n_improved"]))
        add("nGateWorsened", str(_c["n_worsened"]))
        add("nGateEmptied", str(len(_c["emptied_by_gate"])))
        # The magnitude floor the "costly" count uses, and the survival rate of
        # the worst cell the gate empties. Both are statistics the prose quotes,
        # so neither may be typed as a literal (tests/test_paper_checks.py).
        add("gateGapFloor", f"{_sr.GAP_FLOOR:.2f}")
        _emp = _sr.emptied_survival()
        if _emp:
            _wk = min(_emp, key=lambda k: _emp[k])
            add("gateEmptiedWorstDataset", _wk.split("/")[0])
            add("pctGateEmptiedWorst", f"{100 * _emp[_wk]:.1f}")
        add("pGateStability", f"{_c['mcnemar_p']:.3f}")
        # A boolean the prose branches on, so the paper cannot claim a
        # significance the test did not give -- and so the passage rewrites
        # itself when the backbone extension lands rather than needing an edit.
        add_flag("GateStabilitySignificant", _c["significant"])

        # Is the gating result an artefact of which attributors were
        # affordable? SubgraphX was omitted from the backbone extension for
        # cost and PGExplainer cannot run on AttentiveFP at all, so the
        # extension's pools are not uniform. Re-asking the comparison with
        # those arms removed answers it instead of assuming it away.
        _ins = _sr.attributor_insensitivity()
        add("nGateSubsets", str(_ins["n_subsets"]))
        add("nGateArmsMax", str(max(r["n_attributors"] for r in _ins["runs"])))
        add("nGateArmsMin", str(min(r["n_attributors"] for r in _ins["runs"])))
        add_flag("GatePoolInvariant", _ins["invariant"])
    except Exception as exc:  # noqa: BLE001
        print(f"  per-seed selection macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # The cross-backbone extension of the same test, landed 2026-12-20. It is
    # a SEPARATE records root and a separate set of macros on purpose: the
    # paragraph reports both, and pooling them would average away the one
    # thing the extension establishes, which is that the GINE direction is
    # specific to GINE. A separate try so that a missing extension cannot
    # silently take the GINE macros down with it -- the prose branches on
    # HasGateBackboneExtension and simply says less when it is absent.
    try:
        import importlib.util as _ilu2

        _repo2 = Path(__file__).resolve().parents[2]
        _spec2 = _ilu2.spec_from_file_location(
            "_selrerun_bb", _repo2 / "scripts" / "selection_rerun.py")
        _sr2 = _ilu2.module_from_spec(_spec2)
        _spec2.loader.exec_module(_sr2)

        _bbroot = _repo2 / "results" / "artifacts" / "selection_backbones"
        if not _bbroot.is_dir():
            raise FileNotFoundError(_bbroot)

        _cbb = _sr2.gating_comparison(_bbroot)
        add("nGateBBPaired", str(_cbb["n_paired"]))
        add("nGateBBStableBefore", str(_cbb["n_stable_ungated"]))
        add("nGateBBStableAfter", str(_cbb["n_stable_gated"]))
        add("nGateBBImproved", str(_cbb["n_improved"]))
        add("nGateBBWorsened", str(_cbb["n_worsened"]))
        add("nGateBBEmptied", str(len(_cbb["emptied_by_gate"])))
        add("pGateBBStability", f"{_cbb['mcnemar_p']:.3f}")
        add_flag("GateBBStabilitySignificant", _cbb["significant"])

        # Coverage, so the prose can say what the extension actually spans
        # rather than the reader taking "across backbones" on trust.
        _bbrecs = _sr2.load_seeded_records(_bbroot)
        _bbs = sorted({k[1] for k in _bbrecs})
        add("nGateBBBackbones", str(len(_bbs)))
        add("gateBBBackboneList", _andlist([tex(b) for b in _bbs]))
        add("nGateBBCellRuns", f"{len(_bbrecs):,}")
        _repbb = _sr2.per_seed_report(_bbroot)
        add("nGateBBFamilies", str(len(_repbb)))

        _insbb = _sr2.attributor_insensitivity(_bbroot)
        add_flag("GateBBPoolInvariant", _insbb["invariant"])
        add("nGateBBArmsMax",
            str(max(r["n_attributors"] for r in _insbb["runs"])))
        add("nGateBBArmsMin",
            str(min(r["n_attributors"] for r in _insbb["runs"])))
        add_flag("HasGateBackboneExtension", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasGateBackboneExtension", False)
        print(f"  backbone-extension gating macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # R1.3: the manuscript ranked seven attributors on GINE alone. The two
    # selection roots together carry six of those attributors on five
    # backbones over the same datasets, splits and seeds, so the question the
    # reviewer raised -- is the ranking a property of the attributor or of the
    # backbone? -- can be asked rather than conceded. Guarded on its own, and
    # the prose branches on HasTransport.
    try:
        import importlib.util as _ilu3

        _repo3 = Path(__file__).resolve().parents[2]
        _sp3 = _ilu3.spec_from_file_location(
            "_attr_transport_macros",
            _repo3 / "scripts" / "attributor_transport.py")
        _tr = _ilu3.module_from_spec(_sp3)
        _sp3.loader.exec_module(_tr)
        _R = _tr.analyse()

        add("nTransportBackbones", str(len(_R["backbones"])))
        add("transportBackboneList",
            _andlist([tex(b) for b in _R["backbones"]]))
        add("nTransportAttributors", str(len(_R["common"])))
        add("transportReference", tex(_R["reference"]))
        add("nTransportCellRuns", f"{_R['n_cell_runs']:,}")
        add("transportExcluded",
            _andlist([SHORT.get(a, tex(a))
                      for a in _R["dropped"].get(_R["reference"], [])])
            or "none")

        for metric, tag in (("gt_auroc", "Gt"), ("occ_spearman", "Occ")):
            _t = _R["transport"][metric]
            _w = _R["within"][metric]
            _c = _R["chance"][metric]
            _p = _R["pooled"][metric]
            _l = _R["leave_one_out"][metric]
            pre = "transport" + tag
            add(f"nTransport{tag}Comparisons", str(_t["n"]))
            add(f"{pre}MeanRho", f"{_t['mean_rho']:.3f}")
            add(f"{pre}TopOneAgree", str(_t["n_top1_agree"]))
            add(f"{pre}TopOnePct", f"{_t['pct_top1_agree']:.1f}")
            add(f"{pre}ChancePct", f"{_c['pct_chance']:.1f}")
            add(f"{pre}ChanceP", f"{_c['p_value']:.3f}")
            add_flag(f"Transport{tag}AboveChance",
                     _c["distinguishable_from_chance"])
            # The control: same backbone, different seed.
            add(f"{pre}CtrlPairs", str(_w["n"]))
            add(f"{pre}CtrlMeanRho", f"{_w['mean_rho']:.3f}")
            add(f"{pre}CtrlTopOneAgree", str(_w["n_top1_agree"]))
            add(f"{pre}CtrlTopOnePct", f"{_w['pct_top1_agree']:.1f}")
            add(f"nTransport{tag}DistinctLeaders",
                str(_p["n_distinct_winners"]))
            add(f"{pre}LeaderList",
                _andlist([SHORT.get(_p["winners"][b]["best"],
                                    tex(_p["winners"][b]["best"])) + " on "
                          + tex(b) for b in _p["backbones"]]))
            add_flag(f"Transport{tag}ControlExceedsCross",
                     _l["invariant_control_exceeds_cross"])
            add_flag(f"Transport{tag}CrossAtChanceInvariant",
                     _l["invariant_cross_at_chance"])
            # When the at-chance invariant does not hold in every subset, the
            # guarded sentence disappears and the paper says nothing about the
            # leave-one-out at all. Silence is safe but wasteful: the weaker
            # statement is still true and still answers the reader's "is this
            # one arm?" question. These name how many subsets hold and which
            # attributors break it, so the \else branch can say so.
            _lo_runs = _l["runs"]
            _at_chance = [r for r in _lo_runs if r["cross_at_chance"]]
            _not = [r for r in _lo_runs if not r["cross_at_chance"]]
            add(f"{pre}LooSubsets", str(len(_lo_runs)))
            add(f"{pre}LooAtChance", str(len(_at_chance)))
            add(f"{pre}LooBreaking", str(len(_not)))
            add(f"{pre}LooDroppedBreaking",
                _andlist([SHORT.get(r["dropped"], tex(r["dropped"]))
                          for r in _not]) or "none")
            if _not:
                add(f"{pre}LooBreakPct",
                    f"{max(r['cross_pct_top1'] for r in _not):.1f}")
                add(f"{pre}LooChancePct",
                    f"{100.0 / _not[0]['n_attributors']:.1f}")
            add_flag(f"Transport{tag}LooPartial",
                     bool(_not) and bool(_at_chance))

        # The single most reversing arm, named rather than left for a reader
        # to find: it is the one that decides whether a GINE-only ranking
        # misleads in practice or merely reshuffles the middle.
        _pg = _R["pooled"]["gt_auroc"]
        _rank = {}
        for bb in _pg["backbones"]:
            order = _pg["winners"][bb]["order"]
            for i, at in enumerate(order):
                _rank.setdefault(at, {})[bb] = i + 1
        _swing = max(_rank, key=lambda a: max(_rank[a].values())
                     - min(_rank[a].values()))
        # Ranks tie. PGExplainer sits last of six on three of the five
        # backbones, and ``max`` would have handed back whichever came first
        # in the dict -- GAT, because the backbones are sorted alphabetically.
        # The manuscript then named GAT as the attributor's worst cell while
        # its genuinely lowest score sat on GINE, which is the backbone the
        # whole argument is about. Break the tie on the score, so the named
        # cell is the extreme one and does not move if a dict is reordered.
        def _pick(worst: bool):
            tied_rank = (max if worst else min)(_rank[_swing].values())
            tied = [bb for bb, r in _rank[_swing].items() if r == tied_rank]
            return (min if worst else max)(
                tied, key=lambda bb: (_pg["cell"][_swing][bb]["mean"], bb))

        _best_bb = _pick(worst=False)
        _worst_bb = _pick(worst=True)
        add("transportSwingAttributor", SHORT.get(_swing, tex(_swing)))
        add("transportSwingBestBackbone", tex(_best_bb))
        add("transportSwingBestRank", str(_rank[_swing][_best_bb]))
        add("transportSwingWorstBackbone", tex(_worst_bb))
        add("transportSwingWorstRank", str(_rank[_swing][_worst_bb]))
        add("transportSwingBestValue",
            f"{_pg['cell'][_swing][_best_bb]['mean']:.3f}")
        add("transportSwingWorstValue",
            f"{_pg['cell'][_swing][_worst_bb]['mean']:.3f}")
        add_flag("HasTransport", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasTransport", False)
        print(f"  cross-backbone transport macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- the occlusion operator --------------------------------------------
    # The zeroing operator is near-inert on a topology-carried label: a
    # "removed" node still passes messages and still occupies a pooling slot.
    # Whether that invalidates the paper's headline is an empirical question,
    # and these macros are its answer. Guarded, because the sweep that
    # produces them is an overnight run that a fresh checkout will not have.
    try:
        import importlib.util as _ilu
        _repo = Path(__file__).resolve().parents[2]
        _spec = _ilu.spec_from_file_location(
            "_occ_matrix", _repo / "scripts" / "occlusion_operator_matrix.py")
        _om = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_om)
        _OR = _om.analyse(_repo / "results" / "artifacts" / "selection_delete",
                          _repo / "results" / "artifacts" / "selection")

        _pm = _OR["per_molecule"]
        add("occOpMolecules", f"{_pm['n']:,}")
        add("occOpSignFlips", f"{_pm['n_sign_flips']:,}")
        add("occOpSignFlipPct", f"{100 * _pm['n_sign_flips'] / _pm['n']:.1f}")
        add("occOpMeanAbsDelta", f"{_pm['mean_abs_delta']:.3f}")
        add("occOpCellRuns", str(_OR["n_cell_runs"]))

        _lead = _OR["lead_result"]["both_splits"]
        add("occOpN", str(_lead["n"]))
        add("occOpRhoZero", f"{_lead['rho_zeroing']:+.3f}")
        add("occOpPZero", f"{_lead['p_zeroing']:.3f}")
        add("occOpRhoDelete", f"{_lead['rho_deleting']:+.3f}")
        add("occOpPDelete", f"{_lead['p_deleting']:.3f}")
        # The number the whole re-run exists to produce: how far apart the
        # two instruments can be made to disagree on the lead question.
        _gaps = [abs(r["rho_zeroing"] - r["rho_deleting"])
                 for r in _OR["lead_result"].values() if "rho_zeroing" in r]
        add("occOpMaxGap", f"{max(_gaps):.3f}")
        add_flag("OccOpBothNull",
                 not _lead["zeroing_significant"]
                 and not _lead["deleting_significant"])

        _sel = _OR["selection"]
        add("occOpFamilies", str(_sel["n"]))
        add("occOpPickChanges", str(_sel["n_pick_changed"]))
        add("occOpPickChangePct", f"{_sel['pct_pick_changed']:.0f}")
        add("occOpZeroCorrect", str(_sel["n_zeroing_correct"]))
        add("occOpDeleteCorrect", str(_sel["n_deleting_correct"]))
        add("occOpWithGt", str(_sel["n_with_gt"]))

        _rc = _OR.get("reference_control", {})
        _conf = _rc.get("confounded_datasets") or []
        add("occOpConfoundedCount", str(len(_conf)))
        add("occOpConfoundedList",
            _andlist([tex(d) for d in _conf]) if _conf else "none")
        add_flag("OccOpReferenceHolds", not _conf)

        _cs = _OR.get("clean_subset") or {}
        if _cs.get("n_cell_runs"):
            _cl = _cs["lead_result"]["both_splits"]
            add("occOpCleanArms", str(len(_cs["datasets"])))
            add("occOpCleanCellRuns", str(_cs["n_cell_runs"]))
            add("occOpCleanN", str(_cl["n"]))
            add("occOpCleanRhoZero", f"{_cl['rho_zeroing']:+.3f}")
            add("occOpCleanPZero", f"{_cl['p_zeroing']:.3f}")
            add("occOpCleanRhoDelete", f"{_cl['rho_deleting']:+.3f}")
            add("occOpCleanPDelete", f"{_cl['p_deleting']:.3f}")
            add("occOpCleanMaxGap", f"{_cs['max_operator_gap']:.3f}")
            add_flag("HasOccOpCleanSubset", True)
        else:
            add_flag("HasOccOpCleanSubset", False)
        add_flag("HasOccOp", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasOccOp", False)
        add_flag("HasOccOpCleanSubset", False)
        print(f"  occlusion-operator macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- real ADMET endpoints with no answer key ---------------------------
    # Reviewers asked for OpenADMET and for multi-centre ADMET rationales.
    # OpenADMET has the data and not the rationales, so this arm tests the
    # framework rather than the attributors: if the only axis that said
    # anything useful needed a ground truth, the audit does not transfer to
    # the data practitioners actually hold.
    try:
        import importlib.util as _ilu
        _repo = Path(__file__).resolve().parents[2]
        _spec = _ilu.spec_from_file_location(
            "_oa_audit", _repo / "scripts" / "openadmet_audit.py")
        _oa = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_oa)
        _AR = _oa.analyse(_repo / "results" / "artifacts" / "openadmet",
                          _repo / "results" / "artifacts" / "selection")

        def _short_ds(name):
            """``OpenADMET-KSOL`` reads as ``KSOL`` in prose that has already
            said which collection the endpoints come from."""
            return name.split("-", 1)[1] if name.startswith("OpenADMET-") \
                else name

        add("admetCellRuns", str(_AR["n_cell_runs"]))
        add("admetEndpoints", str(len(_AR["datasets"])))
        add("admetAttributors", str(len(_AR["attributors"])))
        _nk = _AR["no_answer_key"]
        add_flag("AdmetAnswerKeyAbsent", _nk["answer_key_absent"])
        add("admetKeylessAxes", str(len(_nk["keyless_axes_populated"])))

        _sh = _AR["shift"]
        _worse = [d for d, r in _sh.items()
                  if r.get("faithfulness_falls_further")]
        add("admetShiftEndpoints", str(len(_sh)))
        add("admetShiftWorse", str(len(_worse)))
        add("admetShiftWorseList", _andlist([tex(_short_ds(d))
                                             for d in _worse]))
        add_flag("AdmetFaithfulnessFallsFurther", bool(_worse))
        if _worse:
            # The sharpest case, named, since a ratio averaged over endpoints
            # would hide that one of the three shows nothing at all.
            _top = max(_worse, key=lambda d: _sh[d].get("loss_ratio", 0))
            _r = _sh[_top]
            add("admetWorstEndpoint", tex(_short_ds(_top)))
            add("admetWorstAccLoss",
                f"{100 * _r['accuracy_loss_frac']:.1f}")
            add("admetWorstFaithLoss",
                f"{100 * _r['faithfulness_loss_frac']:.1f}")
            add("admetWorstRatio", f"{_r['loss_ratio']:.1f}")
            add("admetWorstRtwo", f"{_r['r2']['random']:.3f}")
            add("admetWorstRtwoShift", f"{_r['r2']['scaffold']:.3f}")
            add("admetWorstTopOne", f"{_r['occ_top1_agreement']['random']:.3f}")
            add("admetWorstTopOneShift",
                f"{_r['occ_top1_agreement']['scaffold']:.3f}")
        _stable = [d for d, r in _sh.items()
                   if r.get("faithfulness_falls_further") is False]
        add("admetStableList", _andlist([tex(_short_ds(d))
                                         for d in _stable]) or "none")

        _tr = _AR["transport"]
        if _tr.get("available"):
            add("admetTransportAgree", str(_tr["n_top1_agree"]))
            add("admetTransportComparisons", str(_tr["n_comparisons"]))
            add("admetTransportRho", f"{_tr['mean_rho']:+.3f}")
            add_flag("HasAdmetTransport", True)
        else:
            add_flag("HasAdmetTransport", False)

        _op = _AR["operator"]
        add("admetOpFamilies", str(_op["n_families"]))
        add("admetOpPickChanges", str(_op["n_pick_changes"]))
        add("admetOpMeanAbsChange", f"{_op['mean_abs_change']:.3f}")
        add_flag("HasAdmet", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasAdmet", False)
        add_flag("HasAdmetTransport", False)
        print(f"  OpenADMET macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- the search for a label-free reliability signal ---------------------
    # A negative result, and the arithmetic that makes it one: thirteen signals
    # were tried, so the threshold that matters is the corrected one. Quoting
    # the uncorrected nearest miss without the count of attempts is how a
    # search gets published as a discovery.
    try:
        import json as _jsd
        _sd = _jsd.loads(
            (Path(__file__).resolve().parents[2] / "results"
             / "shift_detector.json").read_text())
        _v = _sd["validation"]
        add("detArms", str(_v["n_arms_usable"]))
        add("detCellRuns", str(_sd["n_cell_runs"]))
        _sw = _sd["sweep"]
        add("detSignals", str(len(_sw["signals_tried"])))
        add("detTests", str(_sw["n_tests"]))
        add("detAlphaCorrected", f"{_sw['alpha_bonferroni']:.5f}")
        add("detNominal", str(_sw["n_nominally_significant"]))
        add("detSurvivors", str(len(_sw["survivors"])))
        add_flag("DetNoSurvivors", not _sw["survivors"])
        add_flag("HasDetector", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasDetector", False)
        add_flag("DetNoSurvivors", False)
        print(f"  shift-detector macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # --- the one pre-registered out-of-sample test -------------------------
    # The 13-signal search in results/SHIFT_DETECTOR.md found no label-free
    # detector; its nearest miss, `fidelity_ratio`, cannot be cited from that
    # search because the search chose it. results/PREREGISTRATION_shapeggen.md
    # fixed the signal, candidate, target, direction, test, threshold and arm
    # floor before any of this data existed, so exactly one of three outcomes
    # can be reported and the prose for all three was written in advance.
    try:
        import importlib.util as _ilu
        _repo = Path(__file__).resolve().parents[2]
        _spec = _ilu.spec_from_file_location(
            "_prereg", _repo / "scripts" / "preregistered_test.py")
        _pg = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_pg)
        _PR = _pg.run([_repo / "results" / "artifacts" / "crippen_oos"])
        if not _PR["n_cell_runs"]:
            raise FileNotFoundError(
                "results/artifacts/crippen_oos holds no cell runs; the "
                "out-of-sample run has not landed")

        add("preregSignal", tex(_PR["signal"]))
        add("preregTarget", tex(_PR["target"]))
        add("preregMinArms", str(_PR["min_arms"]))
        add("preregAlpha", f"{_PR['alpha']:g}")
        add("preregCellRuns", str(_PR["n_cell_runs"]))
        add("preregArms", str(_PR["n_arms_usable"]))
        add("preregArmsFormed", str(_PR["n_arms_total"]))
        add("preregOutcome", tex(_PR["outcome"]))
        _ds = sorted({a["dataset"] for a in _PR["arms"]})
        add("preregDatasets", _andlist([tex(d) for d in _ds]) or "none")
        add("preregBackbones",
            str(len({a["backbone"] for a in _PR["arms"]})))
        add("preregAttributors",
            str(len({a["attributor"] for a in _PR["arms"]})))
        # The coefficient exists only above the arm floor: below it the script
        # returns before computing one, so there is no number to quote and the
        # flags must say so rather than leaving a stale macro behind.
        _has_rho = _PR.get("rho") is not None
        add_flag("HasPreregRho", _has_rho)
        if _has_rho:
            add("preregRho", f"{_PR['rho']:+.3f}")
            add("preregP", f"{_PR['p_one_tailed']:.4f}")
            add("preregRankVar", f"{100 * _PR['rho'] ** 2:.1f}")
        add_flag("PreregConfirmed", _PR["outcome"] == "confirmed")
        add_flag("PreregNotConfirmed", _PR["outcome"] == "not_confirmed")

        # Post-hoc, and named so in every macro. The registered test is
        # one-tailed in the predicted direction, so it reports p = 1 whenever
        # the association runs the other way and says nothing about how large
        # that association is. The prose written in advance assumed a null
        # would be uninformative; if it is not, saying so is a correction of
        # fact, not a second bite at the test. These macros exist so the
        # paper can state the reversal and the chance-level target without
        # either being mistaken for the pre-registered result.
        _spec_ph = _ilu.spec_from_file_location(
            "_prereg_ph", _repo / "scripts" / "crippen_posthoc.py")
        _ph_mod = _ilu.module_from_spec(_spec_ph)
        _spec_ph.loader.exec_module(_ph_mod)
        _PH = _ph_mod.analyse(_PR)
        add("preregPostHocRho", f"{_PH['two_tailed']['rho']:+.3f}")
        # "1.6e-05" renders verbatim in math mode, exponent and all, so the
        # exponent is turned into LaTeX here rather than in the prose.
        _php = _PH["two_tailed"]["p"]
        if _php and _php < 1e-3:
            _m, _e = f"{_php:.1e}".split("e")
            add("preregPostHocP", f"{_m}\\times 10^{{{int(_e)}}}")
        else:
            add("preregPostHocP", f"{_php:.3g}")
        add("preregGtMin", f"{_PH['target']['gt_auroc_min']:.3f}")
        add("preregGtMedian", f"{_PH['target']['gt_auroc_median']:.3f}")
        add("preregGtMax", f"{_PH['target']['gt_auroc_max']:.3f}")
        add("preregGtFloor", f"{_PH['target']['weak_floor']:.2f}")
        add("preregGtAboveFloor",
            str(_PH["target"]["n_arms_above_weak_floor"]))
        add("preregGtDropMedian",
            f"{_PH['target']['abs_gt_drop_median']:.3f}")
        add("preregCentredRho", f"{_PH['backbone']['centred_rho']:+.3f}")
        add("preregCentredP", f"{_PH['backbone']['centred_p']:.3g}")
        # The whole point of section 1 of the post-hoc note: if no arm clears
        # the floor, the target was not measurable and a null cannot be read
        # as evidence of absence.
        add_flag("PreregTargetAtChance",
                 _PH["target"]["n_arms_above_weak_floor"] == 0)
        add_flag("PreregReversed",
                 _has_rho and _PR["rho"] < 0 and _PH["two_tailed"]["p"] < 0.05)
        add_flag("HasPreregPostHoc", True)
        add_flag("PreregInconclusive", _PR["outcome"] == "inconclusive")
        # Amendment 2: a null at this power refutes nothing, so the power the
        # test achieved is a required number beside it, not a footnote.
        if _PR.get("power_achieved") is not None:
            add("preregPredictedRho", f"{_PR['predicted_rho']:.3f}")
            add("preregPower", f"{_PR['power_achieved']:.2f}")
            add("preregArmsForPower", str(_PR["arms_for_80pct_power"]))
            add("preregDetectableRho",
                f"{_PR['detectable_rho_at_80pct']:.3f}")
            add_flag("HasPreregPower", True)
        else:
            add_flag("HasPreregPower", False)
        # The original sweep's nearest miss, quoted beside the out-of-sample
        # coefficient so a reader can see whether it replicated or evaporated.
        try:
            import json as _jpr
            _sdj = _jpr.loads(
                (_repo / "results" / "shift_detector.json").read_text())
            _best = (_sdj.get("sweep", {}).get("per_signal", {})
                     .get(_PR["signal"], {}).get("faith_drop_only"))
            if _best and _best.get("rho") is not None:
                add("preregInSampleRho", f"{_best['rho']:+.3f}")
                add("preregInSampleP", f"{_best['p']:.5f}")
                add_flag("HasPreregInSample", True)
            else:
                add_flag("HasPreregInSample", False)
        except Exception:  # noqa: BLE001
            add_flag("HasPreregInSample", False)
        add_flag("HasPrereg", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasPrereg", False)
        add_flag("HasPreregRho", False)
        add_flag("HasPreregInSample", False)
        add_flag("PreregConfirmed", False)
        add_flag("PreregNotConfirmed", False)
        add_flag("PreregInconclusive", False)
        add_flag("HasPreregPower", False)
        add_flag("HasPreregPostHoc", False)
        add_flag("PreregTargetAtChance", False)
        add_flag("PreregReversed", False)
        print(f"  pre-registered-test macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # The SECOND pre-registered test, kept in its own block and under its own
    # macro prefix so neither result can be quoted as the other. This one was
    # powered (120 arms by design, 0.86 against the predicted effect) and ran
    # on planted graph ground truth, which is why it could return a reading at
    # all where the molecular test could not. Its own amendment added the
    # condition the first test lacked -- that the target be recoverable on the
    # unshifted control -- and the flags below expose whether that condition
    # passed, so the prose can never assert a confirmed result without it.
    try:
        import importlib.util as _ilut
        _repot = Path(__file__).resolve().parents[2]
        _spt = _ilut.spec_from_file_location(
            "_preregt", _repot / "scripts" / "preregistered_test.py")
        _pgt = _ilut.module_from_spec(_spt)
        _spt.loader.exec_module(_pgt)
        _TR = _pgt.run([_repot / "results" / "artifacts" / "synthetic_transfer"],
                       shift="motif")
        if not _TR["n_cell_runs"]:
            raise FileNotFoundError(
                "results/artifacts/synthetic_transfer holds no cell runs; the "
                "synthetic transfer run has not landed")
        add("transferArms", str(_TR["n_arms_usable"]))
        add("transferArmsFormed", str(_TR["n_arms_total"]))
        add("transferCellRuns", str(_TR["n_cell_runs"]))
        add("transferOutcome", tex(_TR["outcome"]))
        add("transferParents",
            str(len({a["dataset"] for a in _TR["arms"]})))
        # An arm is a (dataset, backbone, attributor) combination, so the arm
        # count is the product of these three -- not a count of datasets. The
        # manuscript states that product explicitly, which needs all three.
        add("transferAttributors",
            str(len({a["attributor"] for a in _TR["arms"]})))
        # How many other arms each arm shares a dataset/backbone/attributor
        # with: the manuscript quotes these to say plainly that the arms are
        # not independent experiments.
        _nt = len(_TR["arms"])
        for _k, _nm in (("dataset", "Dataset"), ("backbone", "Backbone"),
                        ("attributor", "Attributor")):
            _lev = len({a[_k] for a in _TR["arms"]})
            add(f"transferArmsPer{_nm}", str(_nt // _lev - 1) if _lev else "0")
        add("transferMeasurable", str(_TR["n_arms_target_measurable"]))
        add("transferFloor", f"{_TR['target_measurable_floor']:.2f}")
        add("transferGtMax", f"{_TR['gt_random_max']:.3f}")
        _has_tr = _TR.get("rho") is not None
        add_flag("HasTransferRho", _has_tr)
        if _has_tr:
            add("transferRho", f"{_TR['rho']:+.3f}")
            add("transferP", f"{_TR['p_one_tailed']:.4f}")
            add("transferRankVar", f"{100 * _TR['rho'] ** 2:.1f}")
        if _TR.get("power_achieved") is not None:
            add("transferPower", f"{_TR['power_achieved']:.2f}")
            add("transferPredictedRho", f"{_TR['predicted_rho']:.3f}")
            add("transferDetectableRho",
                f"{_TR['detectable_rho_at_80pct']:.3f}")
        add_flag("TransferConfirmed", _TR["outcome"] == "confirmed")
        add_flag("TransferNotConfirmed", _TR["outcome"] == "not_confirmed")
        # The one flag that must gate every claim drawn from this test: if the
        # target was not measurable the outcome is void, whatever the
        # coefficient says.
        add_flag("TransferVoid", _TR["outcome"] == "void")
        add_flag("TransferTargetMeasurable",
                 _TR.get("validity") == "target_measurable")
        _sec = _TR.get("secondary_target_measurable") or {}
        if _sec.get("rho") is not None:
            add("transferSecRho", f"{_sec['rho']:+.3f}")
            add("transferSecP", f"{_sec['p_one_tailed']:.4f}")
            add("transferSecN", str(_sec["n"]))
            add_flag("HasTransferSecondary", True)
            add_flag("TransferSecUnderpowered", bool(_sec.get("underpowered")))
        else:
            add_flag("HasTransferSecondary", False)
            add_flag("TransferSecUnderpowered", False)
        # Post hoc, and named so. A confirmed result is examined exactly as
        # hard as the null one was.
        _spth = _ilut.spec_from_file_location(
            "_preregt_ph", _repot / "scripts" / "crippen_posthoc.py")
        _pht = _ilut.module_from_spec(_spth)
        _spth.loader.exec_module(_pht)
        _TH = _pht.analyse(_TR)
        add("transferGtMedian", f"{_TH['target']['gt_auroc_median']:.3f}")
        add("transferGtMin", f"{_TH['target']['gt_auroc_min']:.3f}")
        add("transferCentredRho", f"{_TH['backbone']['centred_rho']:+.3f}")
        add("transferCentredP", f"{_TH['backbone']['centred_p']:.3g}")
        _bb = _TH["backbone"]["per_backbone"]
        add("transferBackbonesAgreeing", str(sum(
            1 for v in _bb.values()
            if v["within_rho"] is not None
            and _has_tr and v["within_rho"] * _TR["rho"] > 0)))
        add("transferBackbones", str(len(_bb)))
        add_flag("TransferSurvivesCentring",
                 _has_tr and _TH["backbone"]["centred_p"] < 0.05
                 and _TH["backbone"]["centred_rho"] * _TR["rho"] > 0)
        add_flag("HasTransfer", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasTransfer", False)
        add_flag("HasTransferRho", False)
        add_flag("HasTransferSecondary", False)
        add_flag("TransferConfirmed", False)
        add_flag("TransferNotConfirmed", False)
        add_flag("TransferVoid", False)
        add_flag("TransferTargetMeasurable", False)
        add_flag("TransferSurvivesCentring", False)
        add_flag("TransferSecUnderpowered", False)
        print(f"  synthetic-transfer macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # The third pre-registered test: the same prediction against an answer key
    # made of laboratory measurements on real molecules, matched-molecular-pair
    # rationales rather than planted graph motifs. Read from the JSON that
    # scripts/mmp_shift_test.py writes, so the paper can quote it only once the
    # test has actually run; until then every flag below is false and the prose
    # gated on them disappears. The exclusions are macros too, because the
    # pre-registration excluded an endpoint and an attributor on measured
    # grounds and the manuscript must be able to say which and why.
    try:
        import json as _jmm
        _repom = Path(__file__).resolve().parents[2]
        _MM = _jmm.loads(
            (_repom / "results" / "mmp_shift_test.json").read_text())
        add("mmpArms", str(_MM["n_arms_usable"]))
        add("mmpArmsFormed", str(_MM["n_arms_total"]))
        add("mmpOutcome", tex(_MM["outcome"]))
        add("mmpFloor", f"{_MM['floor']:.2f}")
        add("mmpPairs", str(_MM["max_pairs_per_arm"]))
        _eps = sorted(_MM["validity_gate"]["per_endpoint"])
        add("mmpEndpoints", tex(", ".join(_eps)))
        add("mmpEndpointCount", str(len(_eps)))
        _meas = sum(v["n_target_measurable"]
                    for v in _MM["validity_gate"]["per_endpoint"].values())
        add("mmpMeasurable", str(_meas))
        # A void run has to be able to say WHICH endpoint failed the gate and
        # by how much, or the reader cannot tell a gate that nearly held from
        # one that collapsed. Named the failing and passing endpoints
        # separately rather than as a count, because "one of two endpoints
        # failed" is the kind of sentence a referee rightly distrusts.
        _pe = _MM["validity_gate"]["per_endpoint"]
        _failed = sorted(k for k, v in _pe.items() if not v["passes"])
        _passed = sorted(k for k, v in _pe.items() if v["passes"])
        add("mmpGateFailedEndpoints", tex(", ".join(_failed)) or "none")
        add("mmpGatePassedEndpoints", tex(", ".join(_passed)) or "none")
        add("mmpGateRequired", str(_MM["min_measurable_per_endpoint"]))
        if _failed:
            _f = _pe[_failed[0]]
            add("mmpGateFailedMeasurable", str(_f["n_target_measurable"]))
            add("mmpGateFailedArms", str(_f["n_arms"]))
        if _passed:
            _s = _pe[_passed[0]]
            add("mmpGatePassedMeasurable", str(_s["n_target_measurable"]))
            add("mmpGatePassedArms", str(_s["n_arms"]))
        add_flag("MmpGateOneEndpointFailed", len(_failed) == 1)
        _has_mm_rho = "rho" in _MM
        if _has_mm_rho:
            add("mmpRho", f"{_MM['rho']:+.3f}")
            add("mmpP", f"{_MM['p_one_tailed']:.4f}")
            add("mmpN", str(_MM["n"]))
            add("mmpRankVar", f"{100 * _MM['rank_variance_explained']:.1f}")
        add_flag("HasMmpRho", _has_mm_rho)
        add_flag("MmpConfirmed", _MM["outcome"] == "confirmed")
        add_flag("MmpNotConfirmed", _MM["outcome"] == "not_confirmed")
        add_flag("MmpVoid", _MM["outcome"] == "void")
        add_flag("MmpUnderpowered",
                 _MM["outcome"] == "underpowered_not_tested")
        add_flag("MmpGatePassed", bool(_MM["validity_gate"]["passes"]))
        add_flag("HasMmp", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasMmp", False)
        add_flag("HasMmpRho", False)
        add_flag("MmpConfirmed", False)
        add_flag("MmpNotConfirmed", False)
        add_flag("MmpVoid", False)
        add_flag("MmpUnderpowered", False)
        add_flag("MmpGatePassed", False)
        add_flag("MmpGateOneEndpointFailed", False)
        print(f"  matched-pair shift macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # The measured exclusions behind that test's arm set. These come from the
    # recoverability check, which exists whether or not the test has run, so
    # they are emitted independently of the block above.
    try:
        import json as _jmr
        import statistics as _stmr
        _repor = Path(__file__).resolve().parents[2]
        _MR = _jmr.loads(
            (_repor / "results" / "mmp_recoverability.json").read_text())
        _ra = [a for a in _MR["arms"] if a.get("mean_auroc") is not None]
        _grad = [a for a in _ra if a["attributor"] != "GNNExplainer"]
        _gnn = [a for a in _ra if a["attributor"] == "GNNExplainer"]
        add("mmpRecArms", str(len(_ra)))
        add("mmpRecFloor", f"{_MR['floor']:.2f}")
        for _ep, _key in (("KSOL", "Ksol"), ("LogD", "Logd"),
                          ("MLM CLint", "Mlm")):
            _r = [a for a in _grad if a["endpoint"] == _ep]
            if not _r:
                continue
            _l = [a["lift_over_control"] for a in _r]
            add(f"mmpLift{_key}", f"{_stmr.median(_l):+.3f}")
            add(f"mmpAuroc{_key}", f"{_stmr.median([a['mean_auroc'] for a in _r]):.3f}")
            add(f"mmpPos{_key}", str(sum(1 for x in _l if x > 0)))
            add(f"mmpArmsPer{_key}", str(len(_r)))
        if _gnn:
            _gl = [a["lift_over_control"] for a in _gnn]
            add("mmpGnnLift", f"{_stmr.median(_gl):+.3f}")
            add("mmpGnnArms", str(len(_gnn)))
            add("mmpGnnAboveChance",
                str(sum(1 for a in _gnn if a["mean_auroc"] > 0.5)))
            add("mmpGnnAurocMin", f"{min(a['mean_auroc'] for a in _gnn):.3f}")
            add("mmpGnnAurocMax", f"{max(a['mean_auroc'] for a in _gnn):.3f}")
        add_flag("HasMmpRecoverability", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasMmpRecoverability", False)
        print(f"  matched-pair recoverability macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # ---------------------------------------------------------------- probes
    # What was tried after Pre-registration 3 came back void. A void result is
    # only honest if the reader can see what was done about it, so the endpoint
    # probes and the two rejected candidate attributors are macros rather than
    # a sentence in a changelog. Each number comes from the artifact the probe
    # wrote; a missing artifact silences the prose rather than faking it.
    try:
        import json as _jp
        import statistics as _stp
        _repop = Path(__file__).resolve().parents[2]
        _FLOORP = 0.6
        _GRAD = {"Saliency", "InputXGradient", "IntegratedGradients",
                 "GuidedBackprop"}

        def _ep_rows(path, endpoint):
            arms = _jp.loads((_repop / "results" / path).read_text())["arms"]
            v = [a for a in arms
                 if a["endpoint"] == endpoint and a["attributor"] in _GRAD]
            med = [x["median_auroc"] for x in v]
            return {
                "auroc": _stp.median(med),
                "control": _stp.median([x["control_mean_auroc"] for x in v]),
                "lift": _stp.median([x["lift_over_control"] for x in v]),
                "above": sum(1 for m in med if m >= _FLOORP),
                "n": len(v),
            }

        for _key, _path, _ep in [
                ("Hlm", "mmp_recoverability_hlm.json", "HLM CLint"),
                ("Papp", "mmp_recoverability_caco2.json",
                 "Caco-2 Permeability Papp A>B"),
                ("Efflux", "mmp_recoverability_caco2.json",
                 "Caco-2 Permeability Efflux")]:
            r = _ep_rows(_path, _ep)
            add(f"probe{_key}Auroc", f"{r['auroc']:.3f}")
            add(f"probe{_key}Control", f"{r['control']:.3f}")
            add(f"probe{_key}Lift", f"{r['lift']:+.3f}")
            add(f"probe{_key}Above", str(r["above"]))
            add(f"probe{_key}Arms", str(r["n"]))

        def _cand(path, name):
            arms = _jp.loads((_repop / "results" / path).read_text())["arms"]
            v = [a for a in arms if a["attributor"] == name]
            med = [x["median_auroc"] for x in v]
            return (_stp.median(med),
                    _stp.median([x["lift_over_control"] for x in v]),
                    sum(1 for m in med if m >= _FLOORP), len(v),
                    sum(x["n_undefined"] for x in v))

        for _nm, _short in [("Deconvolution", "Deconv"), ("GraphMask", "Gm")]:
            for _epk, _pth in [("Hlm", "mmp_recoverability_candidates_hlm.json"),
                               ("Papp", "mmp_recoverability_candidates_papp.json")]:
                a, l, ab, n, und = _cand(_pth, _nm)
                add(f"cand{_short}{_epk}Auroc", f"{a:.3f}")
                add(f"cand{_short}{_epk}Lift", f"{l:+.3f}")
                add(f"cand{_short}{_epk}Above", str(ab))
                add(f"cand{_short}{_epk}Arms", str(n))
                add(f"cand{_short}{_epk}Undefined", str(und))
        add("probeFloor", f"{_FLOORP:.2f}")
        add_flag("HasProbes", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasProbes", False)
        print(f"  probe macros unavailable ({type(exc).__name__}: {exc})")

    # ------------------------------------------------------- SoM validation
    # Pre-registration 5: the reliability signal against an EXPERIMENTAL
    # per-atom key (AstraZeneca site-of-metabolism annotations). Emitted from
    # scripts/som_test.py's output, never hand-entered, so the manuscript
    # cannot quote a figure the test did not produce. The outcome word itself
    # is a macro: if the sweep returns not_confirmed, the prose that uses it
    # says so without anyone editing the sentence.
    try:
        import json as _jsom
        _som = _jsom.loads((HERE.parents[1] / "results" / "som_test.json").read_text())
        add("somOutcome", str(_som["outcome"]).replace("_", " "))
        add("somArms", str(_som.get("n_arms", 0)))
        add("somCellRuns", str(_som.get("cell_runs_found", 0)))
        if _som.get("rho") is not None:
            # Sign is carried explicitly: a positive rho is the pre-registered
            # direction and a reader must be able to see which way it went.
            add("somRho", f"{float(_som['rho']):+.3f}")
        if _som.get("p_one_tailed") is not None:
            _p = float(_som["p_one_tailed"])
            add("somP", "<0.0001" if _p < 1e-4 else f"{_p:.4f}")
        if _som.get("achieved_power") is not None:
            add("somPower", f"{float(_som['achieved_power']):.2f}")
        add("somArmsMissingSplit", str(_som.get("arms_missing_a_split", 0)))
        add("somArmsUndefined", str(_som.get("arms_with_undefined_metric", 0)))
        _stats = _jsom.loads(
            (HERE.parents[1] / "results" / "som_eval_set_stats.json").read_text())
        add("somMolecules", str(_stats["kept"]))
        add("somLabelledAtoms", str(_stats["labelled_atoms"]))
        add_flag("HasSom", True)
        add_flag("SomConfirmed", _som.get("outcome") == "confirmed")
    except Exception as exc:  # noqa: BLE001
        add_flag("HasSom", False)
        add_flag("SomConfirmed", False)
        print(f"  SoM macros unavailable ({type(exc).__name__}: {exc})")

    # POST HOC AND DESCRIPTIVE, from scripts/som_localisation.py. Reports the
    # LEVEL of ground-truth localisation rather than its drop, which is what a
    # reader needs to interpret the null above: a correlation between two drops
    # says little if the quantity never rose above chance. Flagged separately
    # from the pre-registered macros so prose cannot present it as the test.
    try:
        import json as _jloc
        _loc = _jloc.loads(
            (HERE.parents[1] / "results" / "som_localisation.json").read_text())
        _o = _loc["overall"]
        add("somLocMean", f"{float(_o['mean']):.3f}")
        add("somLocCILo", f"{float(_o['ci95_lo']):.3f}")
        add("somLocCIHi", f"{float(_o['ci95_hi']):.3f}")
        add("somLocN", str(_o["n"]))
        add("somLocAboveChance", str(_o["above_chance"]))
        _att = _loc.get("by_attributor", {})
        if _att:
            _worst = min(_att.items(), key=lambda kv: kv[1]["mean"])
            add("somLocWorstAttributor", _worst[0])
            add("somLocWorstMean", f"{float(_worst[1]['mean']):.3f}")
            add("somLocWorstAbove", str(_worst[1]["above_chance"]))
            add("somLocWorstN", str(_worst[1]["n"]))
        add_flag("HasSomLoc", True)
        # True when the interval sits clear of chance in EITHER direction, so
        # the prose cannot claim localisation that the interval does not show.
        add_flag("SomLocExcludesChance", bool(_o.get("excludes_chance")))
    except Exception as exc:  # noqa: BLE001
        add_flag("HasSomLoc", False)
        add_flag("SomLocExcludesChance", False)
        print(f"  SoM localisation macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # Pre-registration 6: the activity-cliff key. Emitted from
    # scripts/cliff_test.py, never hand-entered. The outcome word is a macro,
    # and so is the ordering accuracy, because Amendment 1 makes the latter a
    # primary diagnostic: prose that quoted a localisation figure without it
    # would overstate what the arm establishes.
    try:
        import json as _jcl
        _cl = _jcl.loads(
            (HERE.parents[1] / "results" / "cliff_test.json").read_text())
        add("cliffOutcome", str(_cl["outcome"]).replace("_", " "))
        add("cliffArms", str(_cl.get("n_arms", 0)))
        add("cliffCellRuns", str(_cl.get("cell_runs_found", 0)))
        if _cl.get("rho") is not None:
            add("cliffRho", f"{float(_cl['rho']):+.3f}")
        if _cl.get("p_one_tailed") is not None:
            _p = float(_cl["p_one_tailed"])
            add("cliffP", "<0.0001" if _p < 1e-4 else f"{_p:.4f}")
        if _cl.get("achieved_power") is not None:
            add("cliffPower", f"{float(_cl['achieved_power']):.2f}")
        _s2 = _cl.get("secondary_level", {})
        if _s2.get("mean") is not None:
            add("cliffLevelMean", f"{float(_s2['mean']):.3f}")
            add("cliffLevelCILo", f"{float(_s2['ci95_lo']):.3f}")
            add("cliffLevelCIHi", f"{float(_s2['ci95_hi']):.3f}")
            add("cliffLevelN", str(_s2["n_cell_runs"]))
            add("cliffLevelAbove", str(_s2["above_chance"]))
        _oa = _cl.get("ordering_accuracy", {})
        if _oa.get("mean") is not None:
            add("cliffOrderMean", f"{float(_oa['mean']):.3f}")
            add("cliffOrderMin", f"{float(_oa['min']):.3f}")
            add("cliffOrderMax", f"{float(_oa['max']):.3f}")
            add("cliffOrderFloor", f"{float(_oa['floor']):.2f}")
            add("cliffArmsBelowFloor", str(_oa["arms_below_floor"]))
        _sb = _cl.get("selection_bias_check", {})
        if _sb.get("median_gap_all") is not None:
            add("cliffGapAll", f"{float(_sb['median_gap_all']):.2f}")
            add("cliffGapRetained", f"{float(_sb['median_gap_retained']):.2f}")
        try:
            _ck = _jcl.loads((HERE.parents[1] / "results"
                              / "cliff_key_audit.json").read_text())
            add("cliffKeyRecords", str(_ck["records"]))
        except Exception:  # noqa: BLE001
            pass
        add_flag("HasCliff", True)
        add_flag("CliffConfirmed", _cl.get("outcome") == "confirmed")
        add_flag("CliffLevelExcludesChance",
                 bool(_s2.get("excludes_chance")))
        # Direction, which "excludes chance" alone does not carry. The body
        # rendered "attributions localise the causal atoms above chance" off the
        # flag above while the interval excluded chance from *below*; a
        # significant result in the wrong direction is not the same claim.
        add_flag("CliffLevelBelowChance",
                 bool(_s2.get("excludes_chance"))
                 and float(_s2["mean"]) < 0.5)
        add_flag("CliffLevelAboveChance",
                 bool(_s2.get("excludes_chance"))
                 and float(_s2["mean"]) > 0.5)
        # True only when the models actually discriminated. Guards the prose
        # from claiming a localisation result the ordering accuracy does not
        # license.
        add_flag("CliffOrderingAboveFloor",
                 bool(_oa.get("mean") is not None
                      and float(_oa["mean"]) >= float(_oa.get("floor", 0.55))))
    except Exception as exc:  # noqa: BLE001
        add_flag("HasCliff", False)
        add_flag("CliffConfirmed", False)
        add_flag("CliffLevelExcludesChance", False)
        add_flag("CliffLevelBelowChance", False)
        add_flag("CliffLevelAboveChance", False)
        add_flag("CliffOrderingAboveFloor", False)
        print(f"  cliff macros unavailable ({type(exc).__name__}: {exc})")

    # --------------------------------------------------------- key geometry
    # Post hoc, and flagged as such wherever it is quoted. Emitted from
    # scripts/key_geometry.py. Carries both halves of that probe's answer: the
    # structural baseline a real key hands a scaffold-focused attributor, AND
    # the synthetic counter-example which shows geometry is not sufficient to
    # depress a score. Quoting the first without the second would turn a
    # finding into an excuse, so the worst synthetic baseline is a macro too.
    try:
        import json as _jkg
        _kg = _jkg.loads(
            (HERE.parents[1] / "results" / "key_geometry.json").read_text())
        _keys = _kg["keys"]

        def _kgb(_key, _base, _field="mean_auroc"):
            return float(_keys[_key]["baselines"][_base][_field])

        add("keyGeomCliffInRing", f"{_kgb('ActivityCliff', 'in_ring'):.3f}")
        add("keyGeomCliffLabelled",
            f"{_keys['ActivityCliff']['mean_frac_atoms_labelled'] * 100:.1f}")
        add("keyGeomCliffRingShare",
            f"{_keys['ActivityCliff']['mean_frac_labelled_atoms_in_ring'] * 100:.1f}")
        add("keyGeomCliffMols", str(_keys["ActivityCliff"]["n_molecules"]))
        add("keyGeomSomInRing", f"{_kgb('AZ-SoM', 'in_ring'):.3f}")
        add("keyGeomSomRingShare",
            f"{_keys['AZ-SoM']['mean_frac_labelled_atoms_in_ring'] * 100:.1f}")
        add("keyGeomMutagInRing", f"{_kgb('MUTAG', 'in_ring'):.3f}")
        add("keyGeomMutagRingShare",
            f"{_keys['MUTAG']['mean_frac_labelled_atoms_in_ring'] * 100:.1f}")
        # The control, as a range over every key that was scored. If this ever
        # drifts off chance the probe is broken and the prose must not quote it.
        _rand = [_kgb(_k, "random") for _k, _v in _keys.items()
                 if "baselines" in _v]
        add("keyGeomRandomLo", f"{min(_rand):.3f}")
        add("keyGeomRandomHi", f"{max(_rand):.3f}")
        _meas = _kg.get("measured_localisation", {})
        _have_meas = {}
        for _tag, _key in (("Som", "AZ-SoM"), ("Cliff", "ActivityCliff")):
            _pa = (_meas.get(_key) or {}).get("per_attributor", {})
            _have_meas[_tag] = "GNNExplainer" in _pa
            if _have_meas[_tag]:
                add(f"keyGeomGnn{_tag}",
                    f"{float(_pa['GNNExplainer']['mean_gt_auroc']):.3f}")
        add_flag("HasKeyGeom", True)
        # Prose that quotes the second key's agreement is gated separately:
        # the structural baselines come from the key file, the measured mean
        # from the sweep, and the two can exist independently.
        add_flag("HasKeyGeomSom", bool(_have_meas.get("Som")))
        add_flag("HasKeyGeomCliff", bool(_have_meas.get("Cliff")))
        # True only while the control still lands at chance on every key.
        add_flag("KeyGeomControlAtChance",
                 bool(_rand and all(abs(_r - 0.5) < 0.05 for _r in _rand)))
        # The refutation, as a flag: a synthetic key more peripheral than the
        # real ones. Prose that reasons from key geometry is gated on it.
        add_flag("KeyGeomSyntheticCounterexample",
                 bool(_kgb("MUTAG", "in_ring") < _kgb("ActivityCliff", "in_ring")))
    except Exception as exc:  # noqa: BLE001
        add_flag("HasKeyGeom", False)
        add_flag("HasKeyGeomSom", False)
        add_flag("HasKeyGeomCliff", False)
        add_flag("KeyGeomControlAtChance", False)
        add_flag("KeyGeomSyntheticCounterexample", False)
        print(f"  key-geometry macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # -------------------------------------------- cliff per-attributor/backbone
    # The breakdown the pooled Pre-registration 6 figures hide. Read from a
    # committed summary of the 250 cell-runs rather than from the run directory,
    # which is ephemeral.
    import json as _jcb
    try:
        _cb = _jcb.loads((HERE.parents[1] / "results"
                          / "cliff_breakdown.json").read_text())
        _pa = _cb["per_attributor"]
        _gn = _pa["GNNExplainer"]
        add("cliffGnnMean", f"{float(_gn['mean']):.3f}")
        add("cliffGnnAbove", str(_gn["above_chance"]))
        add("cliffGnnN", str(_gn["n"]))
        add("cliffGnnMax", f"{float(_gn['max']):.3f}")
        _pb = _cb["pooled_gradient_by_backbone"]
        _best = max(_pb, key=lambda k: _pb[k]["mean"])
        add("cliffBestBackbone", _best)
        add("cliffBestBackboneMean", f"{float(_pb[_best]['mean']):.3f}")
        add("cliffBestBackboneAbove", str(_pb[_best]["above_chance"]))
        add("cliffBestBackboneN", str(_pb[_best]["n"]))
        _rest = [v["mean"] for k, v in _pb.items() if k != _best]
        add("cliffOtherBackboneLo", f"{min(_rest):.3f}")
        add("cliffOtherBackboneHi", f"{max(_rest):.3f}")
        # Per-target spread of the leading backbone: the range is the result,
        # not the mean, because one target breaks the pattern.
        _ptb = _cb["per_target_backbone"]
        _bestv = [_ptb[t][_best]["gradient_mean"] for t in _ptb
                  if _best in _ptb[t]]
        add("cliffBestTargetHi", f"{max(_bestv):.3f}")
        add("cliffBestTargetLo", f"{min(_bestv):.3f}")
        add("cliffTargetsN", str(len(_ptb)))
        _lead = sum(1 for t in _ptb
                    if _best in _ptb[t]
                    and _ptb[t][_best]["gradient_mean"]
                    == max(v["gradient_mean"] for v in _ptb[t].values()))
        add("cliffBestTargetsLeading", str(_lead))
        add_flag("HasCliffBreakdown", True)
        # True only when the leading backbone does NOT lead everywhere, so the
        # prose cannot state a clean sweep the data does not show.
        add_flag("CliffBestBackboneBreaksSomewhere", _lead < len(_ptb))
        add_flag("CliffGnnNeverAboveChance", _gn["above_chance"] == 0)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasCliffBreakdown", False)
        add_flag("CliffBestBackboneBreaksSomewhere", False)
        add_flag("CliffGnnNeverAboveChance", False)
        print(f"  cliff breakdown macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # ------------------------------------------------- shuffled-key control
    # Post hoc, and labelled so in the manuscript. Three arms: the strong one,
    # a weak one and the target where the strong backbone failed.
    import json as _jsk
    try:
        _sk = _jsk.loads((HERE.parents[1] / "results"
                          / "shuffled_key_control.json").read_text())
        _skp = _sk["per_attributor"]
        _reals = [v["real_mean_auroc"] for v in _skp.values()]
        _perms = [v["permuted_mean"] for v in _skp.values()]
        add("shufArmBackbone", _sk["backbone"])
        add("shufArmTarget", _sk["target"].replace("_", r"\_"))
        add("shufPerms", str(_sk["permutations"]))
        add("shufRealLo", f"{min(_reals):.3f}")
        add("shufRealHi", f"{max(_reals):.3f}")
        add("shufPermLo", f"{min(_perms):.3f}")
        add("shufPermHi", f"{max(_perms):.3f}")
        _ge = sum(v["permutations_ge_real"] for v in _skp.values())
        _tot = sum(v["permutations"] for v in _skp.values())
        add("shufPermsGeReal", str(_ge))
        add("shufPermRuns", str(_tot))
        add("shufPFloor", f"{1 / (int(_sk['permutations']) + 1):.3f}")
        add_flag("HasShuffledKey", True)
        # The control only licenses the prose when NO permutation reached the
        # real score. Anything else and the paragraph must not claim a collapse.
        add_flag("ShuffledKeyCollapsed", _ge == 0)
        _neg = []
        for _f in ("shuffled_key_control_gcn.json",
                   "shuffled_key_control_t5.json"):
            try:
                _d = _jsk.loads((HERE.parents[1] / "results" / _f).read_text())
                _neg.append(all(v["permutations_ge_real"] > 0
                                for v in _d["per_attributor"].values()
                                if v["real_mean_auroc"] < 0.5))
            except Exception:  # noqa: BLE001
                _neg.append(False)
        # True when the same procedure failed to separate on arms where it
        # should not: the control's own control.
        add_flag("ShuffledKeyNegativeArmsHeld", bool(_neg) and all(_neg))
        add("shufNegativeArms", str(len(_neg)))
    except Exception as exc:  # noqa: BLE001
        add_flag("HasShuffledKey", False)
        add_flag("ShuffledKeyCollapsed", False)
        add_flag("ShuffledKeyNegativeArmsHeld", False)
        print(f"  shuffled-key macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # ------------------------------------------------------------- attention
    # The R1.4 arm. Read from the landed per-seed aggregates so the manuscript
    # cannot quote a number the records do not carry. The like-for-like
    # comparison is restricted to the same datasets, backbones and splits the
    # attention arm covers -- attention runs on two backbones of five, so an
    # unrestricted comparison would flatter or damn it by coverage alone.
    try:
        import json as _ja
        import statistics as _sta
        _repoa = Path(__file__).resolve().parents[2]
        _DSA = {"MUTAG", "MolMotif", "MolMotifHard", "Benzene",
                "FluorideCarbonyl"}
        _BBA = {"GAT", "AttentiveFP"}
        _by: dict[str, list[float]] = {}
        _acc: list[float] = []
        for _f in (_repoa / "results" / "artifacts").glob(
                "*/*/seed-*/aggregate.json"):
            _cell = _f.parent.parent.name.split("__")
            if len(_cell) < 4:
                continue
            _ds, _bb, _att = _cell[0], _cell[1], _cell[2]
            if _ds not in _DSA or _bb not in _BBA:
                continue
            _d = _ja.loads(_f.read_text().replace("NaN", "null"))
            _g = _d.get("gt_auroc")
            if not isinstance(_g, dict) or _g.get("mean") is None:
                continue
            _m = _g["mean"]
            if _m != _m:
                continue
            _by.setdefault(_att, []).append(float(_m))
            if _att == "Attention":
                _a = _d.get("accuracy")
                _av = _a.get("mean") if isinstance(_a, dict) else _a
                if _av is not None and _av == _av:
                    _acc.append(float(_av))
        _at = _by["Attention"]
        add("attnCells", str(len(_at)))
        add("attnGtAuroc", f"{_sta.median(_at):.3f}")
        add("attnAcc", f"{_sta.median(_acc):.3f}")
        add("attnAboveFloor", str(sum(1 for x in _at if x >= 0.6)))
        add("attnAboveChance", str(sum(1 for x in _at if x > 0.5)))
        add("attnRank", str(sorted(
            _by, key=lambda k: -_sta.median(_by[k])).index("Attention") + 1))
        add("attnOfN", str(len(_by)))
        _best = max((k for k in _by if k != "Attention"),
                    key=lambda k: _sta.median(_by[k]))
        add("attnBestRival", tex(_best))
        add("attnBestRivalAuroc", f"{_sta.median(_by[_best]):.3f}")
        add_flag("HasAttention", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasAttention", False)
        print(f"  attention macros unavailable ({type(exc).__name__}: {exc})")

    # The key itself. Read from the small summary rather than the key, which is
    # 45 MB expanded and would be paid on every build.
    try:
        import json as _jmk
        _repok = Path(__file__).resolve().parents[2]
        _MK = _jmk.loads(
            (_repok / "results" / "mmp_key_summary.json").read_text())
        add("mmpKeyEntries", f"{_MK['n_pair_key_total']:,}")
        add("mmpKeyPairs", f"{_MK['n_matched_pairs']:,}")
        add("mmpKeyMolecules", f"{_MK['n_molecules_total']:,}")
        add("mmpKeyEndpoints", str(_MK["n_endpoints"]))
        for _ep, _k in (("KSOL", "Ksol"), ("LogD", "Logd"),
                        ("MLM CLint", "Mlm")):
            _e = _MK["endpoints"].get(_ep)
            if not _e:
                continue
            add(f"mmpKeyEntries{_k}", f"{_e['n_pair_key']:,}")
            add(f"mmpKeyMolecules{_k}", f"{_e['n_molecules']:,}")
            add(f"mmpKeyRationale{_k}", f"{_e['rationale_atoms_median']:.0f}")
        add_flag("HasMmpKey", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasMmpKey", False)
        print(f"  matched-pair key macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # The alternative grouping rule asked for in review, and the reason its
    # The congeneric-corpus search, from the committed ChEMBL query rather than
    # from the manuscript. The original figures were obtained by a manual search
    # that left no script and no source file, and three of the five did not
    # survive re-derivation -- all in the direction of understating the paper's
    # own argument. Emitted as macros so the paragraph cannot drift again.
    try:
        import json as _jcs

        _repocs = Path(__file__).resolve().parents[2]
        _CS = _jcs.loads(
            (_repocs / "results" / "congeneric_search.json").read_text(
                encoding="utf-8"))
        _tg = {t["name"]: t for t in _CS["targets"]}
        for _nm, _mac in (("EGFR", "Egfr"), ("VEGFR2", "Vegfr"),
                          ("PI3Kalpha", "Pithree")):
            _t = _tg[_nm]
            add(f"congeneric{_mac}Assays", f"{_t['n_binding_assays']:,}")
            add(f"congeneric{_mac}Largest",
                f"{_t['largest_assay']['n_compounds']:,}")
        _na = _CS["named_assay"]
        add("congenericNamedAssay", str(_na["assay_chembl_id"]))
        add("congenericNamedCompounds", f"{_na['n_compounds']:,}")
        add("congenericNamedDensity",
            f"{_na['density']['pairs_per_compound']:.1f}")
        add("congenericNamedPairs", f"{_na['density']['pairs']:,}")
        # The biggest of the three, so the manuscript can name it without a
        # hand-comparison that would go stale the next time ChEMBL grows.
        _big = max(_CS["targets"], key=lambda t: t["largest_assay"]["n_compounds"])
        add("congenericLargestOverall", f"{_big['largest_assay']['n_compounds']:,}")
        add("congenericLargestTarget", str(_big["name"]))
        add_flag("congenericScanComplete",
                 all(not t["largest_assay"].get("capped") for t in _CS["targets"]))
    except Exception as _exc:  # pragma: no cover - absent artifact
        print(f"  (congeneric search macros unavailable: {_exc})")
        add_flag("congenericScanComplete", False)

    # The AstraZeneca assay sizes, from scripts/fetch_chembl_az.py --manifest.
    # The CSVs themselves are not committed, so these were typed by hand until
    # the manifest existed; they reproduce exactly, but a number that happens to
    # be right is not the same as a number that is checked.
    try:
        import json as _jaz

        _AZ = _jaz.loads(
            (Path(__file__).resolve().parents[2] / "results"
             / "chembl_az_manifest.json").read_text(encoding="utf-8"))["assays"]
        for _aid, _mac in (("CHEMBL3301363", "AzLogd"),
                           ("CHEMBL3301364", "AzSolubility"),
                           ("CHEMBL3301370", "AzClint")):
            add(f"n{_mac}Compounds", f"{_AZ[_aid]['usable_compounds']:,}")
    except Exception as _exc:  # pragma: no cover - absent artifact
        print(f"  (AZ manifest macros unavailable: {_exc})")

    # The headline selection table resolved by seed (R1.5). The manuscript said
    # this could not be done, which was true of the original records -- they
    # carry no seed -- but read as a statement about the question rather than
    # about one artifact's layout. scripts/selection_table_by_seed.py answers it
    # from the seeded root, which covers the same ten cells, and trains nothing.
    try:
        import json as _jsbs

        _SBS = _jsbs.loads(
            (Path(__file__).resolve().parents[2] / "results"
             / "selection_by_seed.json").read_text(encoding="utf-8"))
        add("nSbsFamilies", str(_SBS["n_families"]))
        add("nSbsModels", str(_SBS["n_trained_models"]))
        add("nSbsGtStable", str(_SBS["families_with_stable_gt_best"]))
        add("sbsAucSpreadMax", f"{_SBS['test_auc_spread_max']:.3f}")
        add("sbsAucSpreadMedian", f"{_SBS['test_auc_spread_median']:.3f}")
        # The worst metric, named rather than asserted, so a change in the data
        # moves the sentence instead of contradicting it.
        _pm = _SBS["per_metric"]
        _worst = min(_pm, key=lambda k: _pm[k]["families_stable"])
        add("sbsWorstMetric", _worst.replace("_", r"\_"))
        add("nSbsWorstStable", str(_pm[_worst]["families_stable"]))
        add("nSbsMetrics", str(len(_pm)))
        # Whether any metric is stable everywhere: if one were, the instability
        # would be a property of particular metrics, not of the procedure.
        add_flag("sbsAnyMetricFullyStable",
                 any(v["families_stable"] == v["families"] for v in _pm.values()))
    except Exception as _exc:  # pragma: no cover - absent artifact
        print(f"  (selection-by-seed macros unavailable: {_exc})")
        add_flag("sbsAnyMetricFullyStable", False)

    # headline result is not reported as one. The ECFP4 column is circular --
    # the rule clusters on that kernel at that threshold -- so the verdict is
    # decided by the MACCS column and an exact sign test over the datasets.
    # Both counts are emitted so the manuscript can show the disagreement
    # rather than assert a conclusion from it.
    try:
        import json as _jsr
        from math import comb as _comb

        _reposr = Path(__file__).resolve().parents[2]
        _SR = _jsr.loads(
            (_reposr / "results" / "split_rule_comparison.json").read_text())
        _ds = [d for d in _SR["datasets"] if "error" not in d]

        def _wins(key):
            fp = sc = 0
            for d in _ds:
                a = d["rules"].get("fingerprint", {}).get(key)
                b = d["rules"].get("scaffold", {}).get(key)
                if a is None or b is None:
                    continue
                if a < b:
                    fp += 1
                elif b < a:
                    sc += 1
            return fp, sc

        _ef, _es = _wins("frac_test_with_train_analogue")
        _mf, _ms = _wins("frac_test_with_train_analogue_maccs")
        _n = _mf + _ms
        _p = (min(1.0, 2.0 * sum(_comb(_n, i) for i in range(min(_mf, _ms) + 1))
                  / (2.0 ** _n)) if _n else 1.0)
        add("splitRuleDatasets", str(len(_ds)))
        add("splitRuleEcfpThreshold", f"{_SR['nn_threshold']:.2f}")
        add("splitRuleMaccsThreshold", f"{_SR['maccs_threshold']:.2f}")
        add("splitRuleEcfpWinsFp", str(_ef))
        add("splitRuleEcfpWinsScaffold", str(_es))
        add("splitRuleMaccsWinsFp", str(_mf))
        add("splitRuleMaccsWinsScaffold", str(_ms))
        add("splitRuleSignP", f"{_p:.3f}")
        _byname = {d["dataset"]: d for d in _ds}
        for _nm, _k in (("OpenADMET-KSOL", "Ksol"), ("OpenADMET-LogD", "Logd"),
                        ("OpenADMET-MLM", "Mlm"), ("BACE", "Bace"),
                        ("Lipophilicity", "Lipo")):
            _d = _byname.get(_nm)
            if not _d:
                continue
            for _rule, _rk in (("scaffold", "Scaffold"), ("random", "Random"),
                               ("fingerprint", "Fingerprint")):
                _v = _d["rules"].get(_rule, {}).get(
                    "frac_test_with_train_analogue")
                if _v is not None:
                    add(f"splitLeak{_rk}{_k}", f"{_v:.3f}")
        # The verdict as a flag, so the prose cannot claim the wrong one.
        add_flag("SplitRuleSurvives", _p < 0.05 and _mf > _ms)
        add_flag("HasSplitRules", True)
    except Exception as exc:  # noqa: BLE001
        add_flag("HasSplitRules", False)
        add_flag("SplitRuleSurvives", False)
        print(f"  split-rule comparison macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # Beat 2 of the argument: whether a benchmark's answer key is valid is a
    # property of the (model, benchmark) PAIR. These numbers lived only in
    # results/RESULTS.md, so the manuscript could not state the finding it now
    # leads with. Generated here from the same script that writes that report.
    try:
        import importlib.util as _ilu2

        _repo2 = Path(__file__).resolve().parents[2]
        _sp2 = _ilu2.spec_from_file_location(
            "_valgate", _repo2 / "scripts" / "validity_gate.py")
        _vg = _ilu2.module_from_spec(_sp2)
        _sp2.loader.exec_module(_vg)

        _cells = _vg.load_cells(_repo2 / "results" / "artifacts" / "audit")
        _resp = _vg.occlusion_response(_cells)
        # Datasets the occlusion operator cannot move contribute the same
        # near-zero reliance to every backbone, so they are excluded from the
        # per-backbone comparison -- including them would compress exactly the
        # differences that comparison exists to show.
        _inert = {d for d, v in _resp.items() if v < _vg.INERT_RESPONSE}
        (_pd, _pb, _arms, _groups, _common, _disputed) = _vg.survival(
            _cells, exclude_from_backbone=_inert)

        def _rate(row):
            _t = row["valid"] + row["invalid"]
            return row["valid"] / _t if _t else None

        # The inert datasets are excluded from the dataset totals as well as
        # the per-backbone ones. A near-zero numerator over a near-zero
        # denominator is not evidence that a benchmark is invalid, and
        # results/RESULTS.md excludes them from every total for that reason.
        _pdv = {d: r for d, r in _pd.items() if d not in _inert}
        _ds_rates = {d: _rate(r) for d, r in _pdv.items()
                     if _rate(r) is not None}
        _tot = sum(r["valid"] + r["invalid"] for r in _pdv.values())
        _val = sum(r["valid"] for r in _pdv.values())
        add("nGateDatasets", str(len(_ds_rates)))
        add("nGateMolecules", f"{_tot:,}")
        # The gate's unit is (molecule, trained model): survival() deduplicates
        # on (dataset, backbone, split, graph_id), so a molecule run under five
        # backbones and two splits contributes ten rows. That is the right unit
        # -- validity is a property of the benchmark-model pair, which is this
        # paper's claim -- but calling the total "molecules" overstates the
        # sample, so the distinct count ships alongside it.
        _distinct = {(_ds, _r.get("graph_id"))
                     for (_ds, _b, _x, _sp), _d in _cells.items()
                     if _ds not in _inert
                     for _r in _d["valid"] + _d["invalid"]
                     if _r.get("graph_id") is not None}
        add("nGateDistinctMolecules", f"{len(_distinct):,}")
        add("nGateValid", f"{_val:,}")
        add("pctGateValid", f"{100 * _val / _tot:.1f}")
        # The strict rule asks the labelled atoms to move the prediction more
        # than the rest of the molecule does. The weaker rule asks only that
        # they move it in the right direction. Both are reported, because
        # failing the strict rule does not establish that a model ignores the
        # labelled atoms -- it establishes that they are not the dominant
        # influence on that prediction.
        _weakv = sum(r.get("weak", 0) for r in _pdv.values())
        add("nGateWeakValid", f"{_weakv:,}")
        add("pctGateWeakValid", f"{100 * _weakv / _tot:.1f}" if _tot else "n/a")
        _weak_rates = {d: (r.get("weak", 0) / (r["valid"] + r["invalid"]))
                       for d, r in _pdv.items() if (r["valid"] + r["invalid"])}
        if _weak_rates:
            add("pctGateWeakWorstDataset",
                f"{100 * min(_weak_rates.values()):.1f}")
            add("gateWeakWorstDataset", min(_weak_rates, key=_weak_rates.get))
            add("pctGateWeakOnWorstStrict",
                f"{100 * _weak_rates[_worst_for_weak]:.1f}"
                if (_worst_for_weak := min(_ds_rates, key=_ds_rates.get))
                in _weak_rates else "n/a")
        # How differently the two rules order the benchmarks. Quoted so the
        # paper does not imply they are interchangeable.
        _sr = [_ds_rates[d] for d in sorted(_ds_rates)]
        _wr = [_weak_rates[d] for d in sorted(_ds_rates) if d in _weak_rates]
        if len(_sr) == len(_wr) and len(_sr) > 2:
            add("gateRuleRho", f"{_vg._spearman(_sr, _wr):+.3f}")
            add("nGateRuleRhoDatasets", str(len(_sr)))
        _worst = min(_ds_rates, key=_ds_rates.get)
        add("gateWorstDataset", _worst)
        add("pctGateWorstDataset", f"{100 * _ds_rates[_worst]:.1f}")
        add("nGateInertExcluded", str(len(_inert)))

        _bb_rates = {b: _rate(r) for b, r in _pb.items() if _rate(r) is not None}
        _bb_n = max((r["valid"] + r["invalid"] for r in _pb.values()), default=0)
        add("nGateBackbones", str(len(_bb_rates)))
        add("nGateBackboneMolecules", f"{_bb_n:,}")
        # Restricting to one backbone removes the backbone dimension from the
        # dedup key but not the split: a molecule in both the random and the
        # scaffold test set still contributes two rows. Ship the distinct count
        # so the prose can name the unit instead of calling rows "molecules".
        _bb_best = max(_pb, key=lambda _k: _pb[_k]["valid"] + _pb[_k]["invalid"])
        _bb_distinct = {(_ds, _r.get("graph_id"))
                        for (_ds, _b, _x, _sp), _d in _cells.items()
                        if _b == _bb_best and _ds in _common
                        for _r in _d["valid"] + _d["invalid"]
                        if _r.get("graph_id") is not None}
        add("nGateBackboneDistinctMolecules", f"{len(_bb_distinct):,}")
        add("pctGateBackboneMax", f"{100 * max(_bb_rates.values()):.1f}")
        add("pctGateBackboneMin", f"{100 * min(_bb_rates.values()):.1f}")
        add("gateBackboneMax", max(_bb_rates, key=_bb_rates.get))
        add("gateBackboneMin", min(_bb_rates, key=_bb_rates.get))

        # The point that the pooled ordering is an aggregation artefact: within
        # each benchmark it does not hold, and the per-benchmark orderings of
        # architectures are mutually uncorrelated.
        _bbs = sorted(_bb_rates)
        # Each entry is [valid, total]; turn it into a rate, skipping cells
        # the gate left empty so a 0/0 is not read as a 0% survival.
        _raw = _vg.backbone_by_dataset(_cells, sorted(_common), _bbs)
        _tab = {d: {b: (c[0] / c[1]) for b, c in row.items() if c[1]}
                for d, row in _raw.items()}
        _vals = [v for row in _tab.values() for v in row.values()]
        add("pctGateCellMax", f"{100 * max(_vals):.1f}")
        add("pctGateCellMin", f"{100 * min(_vals):.1f}")
        # The same grid as data, for the TOC graphic. A macro holds one number;
        # the graphic draws the whole table, and typing it there would be the
        # one hand-entered figure in the submission. Written here so it comes
        # from the same computation as the macros above and cannot drift.
        import json as _jg
        (Path(__file__).resolve().parent.parent / "generated"
         / "gate_grid.json").write_text(_jg.dumps(
             {"grid": {d: {b: round(100 * v, 1) for b, v in row.items()}
                       for d, row in _tab.items()},
              "backbones": _bbs}, indent=1, sort_keys=True) + "\n")
        # Computed exactly as scripts/validity_gate.py writes it to
        # results/VALIDITY_GATE.md -- over the rank ORDERINGS, not the raw
        # rates. The two differ in how ties are handled (-0.017 against -0.066
        # on this corpus), and the manuscript must not disagree with the report
        # it cites, so the published code path is reproduced rather than
        # reimplemented.
        _orders = {d: sorted([b for b in _bbs if b in row], key=lambda b: -row[b])
                   for d, row in _tab.items()}
        _rhos, _dss = [], sorted(_orders)
        for _i, _d1 in enumerate(_dss):
            for _d2 in _dss[_i + 1:]:
                _r1 = {b: k for k, b in enumerate(_orders[_d1])}
                _r2 = {b: k for k, b in enumerate(_orders[_d2])}
                _shared = [b for b in _r1 if b in _r2]
                if len(_shared) >= 3:
                    _r = _vg._spearman([_r1[b] for b in _shared],
                                       [_r2[b] for b in _shared])
                    if _r == _r:
                        _rhos.append(_r)
        add("nGateBackboneLeaders",
            str(len({o[0] for o in _orders.values() if o})))
        if _rhos:
            add("nGateDatasetPairs", str(len(_rhos)))
            add("gateBackboneRankRho", f"{sum(_rhos) / len(_rhos):+.3f}")
        _n, _oa, _ob, _pmc = _vg.mcnemar_backbones(
            _cells, sorted(_common),
            max(_bb_rates, key=_bb_rates.get), min(_bb_rates, key=_bb_rates.get))
        add("nGateMcnemarPairs", f"{_n:,}")
        add("nGateMcnemarOnlyMax", f"{_oa:,}")
        add("nGateMcnemarOnlyMin", f"{_ob:,}")
        add("pGateMcnemar", f"{_pmc:.3g}" if _pmc > 0 else "<1e-300")
    except Exception as exc:  # noqa: BLE001
        print(f"  validity-by-model macros unavailable "
              f"({type(exc).__name__}: {exc})")

    # The MAGE comparison. It ran to completion, 45 cells over five
    # backbones, and reached the manuscript only as a licensing note, which is
    # not reporting it. The reading that matters is not MAGE's rank: a rule
    # that never consults the model tops this benchmark, so by this paper's
    # own protocol no ordering on it is evidence about explanation quality.
    try:
        import json as _mj
        import statistics as _mst
        _msrc = D.REPO / "results" / "mage_benchmark.json"
        if _msrc.exists():
            _mb = _mj.loads(_msrc.read_text())
            _mc = _mb.get("cells") or []
            if _mc:
                _mby = {}
                for _mcell in _mc:
                    _mby.setdefault(_mcell["attributor"], []).append(_mcell)
                _MBLIND = {"RingMembership", "Degree", "Random"}
                _mrows = []
                for _ma, _mcs in _mby.items():
                    _mms = [_x["gt_auroc_mean"] for _x in _mcs]
                    _mrows.append((_ma, _mst.mean(_mms), _ma in _MBLIND))
                _mrows.sort(key=lambda r: -r[1])

                add("mageNCells", str(len(_mc)))
                add("mageNBackbones", str(len(_mb.get("backbones") or [])))
                add("mageNAttributors", str(len(_mby)))
                add("mageNEligible", str(_mb.get("n_eligible", 0)))
                add("mageDataset", tex(_mb["dataset"]))
                add("mageSplit", tex(_mb.get("split", "random")))
                add("mageSamples", str(_mb.get("mage_samples", 0)))

                _mself = _mby.get("MAGE")
                if _mself:
                    _mv = [_x["gt_auroc_mean"] for _x in _mself]
                    add("mageMean", f"{_mst.mean(_mv):.3f}")
                    add("mageLo", f"{min(_mv):.3f}")
                    add("mageHi", f"{max(_mv):.3f}")
                    add("mageSecPerMol",
                        f"{_mst.mean([_x['seconds_per_molecule'] for _x in _mself]):.1f}")
                    add("mageRank",
                        str(1 + sum(1 for r in _mrows
                                    if r[1] > _mst.mean(_mv))))
                    add("mageNBeating",
                        str(sum(1 for r in _mrows
                                if r[1] > _mst.mean(_mv) and not r[2])))

                _mbl = [r for r in _mrows if r[2]]
                if _mbl:
                    add("mageBlindBest", tex(SHORT.get(_mbl[0][0], _mbl[0][0])))
                    add("mageBlindBestAuroc", f"{_mbl[0][1]:.3f}")
                    add_flag("MageBlindBeatsAll",
                             _mbl[0][1] >= max(r[1] for r in _mrows))
                add_flag("HasMageBenchmark", True)

                # The Benzene arm of the same experiment ran the pool without
                # MAGE. Say so rather than leave a reader to infer that MAGE
                # was tested on both.
                _mb2 = D.REPO / "results" / "mage_benchmark_benzene.json"
                if _mb2.exists():
                    _bb = _mj.loads(_mb2.read_text())
                    _battrs = {_x["attributor"] for _x in (_bb.get("cells") or [])}
                    add("mageSecondDataset", tex(_bb.get("dataset", "")))
                    add("mageSecondNCells", str(len(_bb.get("cells") or [])))
                    add_flag("MageRanOnSecondDataset", "MAGE" in _battrs)
    except Exception as exc:  # noqa: BLE001
        print(f"  mage macros unavailable ({type(exc).__name__}: {exc})")

    # The fingerprint-split attribution comparison. It ran: 51 matched pairs
    # are on disk. The Supporting Information said no cell had been run
    # across that split, which was simply false. The artifact also records
    # its own confound, so the numbers go in with that attached rather than
    # as a result about partition difficulty.
    # Measured test-set overlap between the two split rules. The SI asserted
    # that no molecule appears on both sides of a matched pair; it is not zero,
    # so the measured range is reported instead (scripts/measure_split_overlap.py).
    _ovp = HERE.parents[1] / "results" / "split_overlap.json"
    if _ovp.exists():
        import json as _json
        _ov = _json.loads(_ovp.read_text())
        _shared, _jac = [], []
        for _per in _ov.get("datasets", {}).values():
            if not isinstance(_per, dict) or "error" in _per:
                continue
            for _s in _per.values():
                if isinstance(_s, dict) and _s.get("n_shared") is not None:
                    _shared.append(_s["n_shared"])
                    if _s.get("jaccard") is not None:
                        _jac.append(_s["jaccard"])
        if _shared:
            add("splitOverlapMin", str(min(_shared)))
            add("splitOverlapMax", str(max(_shared)))
            add("splitOverlapJaccardMax", f"{100.0 * max(_jac):.1f}")
            add("splitOverlapNComparisons", str(len(_shared)))
            add_flag("HasSplitOverlap", True)

    _fpp = HERE.parents[1] / "results" / "fingerprint_attribution.json"
    if _fpp.exists():
        import json as _json
        _fp = _json.loads(_fpp.read_text())
    else:
        _fp = None
    if _fp and _fp.get("n_matched_pairs"):
        add("fpAttrNPairs", str(_fp["n_matched_pairs"]))
        add("fpAttrNArmCells", str(_fp["n_arm_cells"]))
        add("fpAttrNRefCells", str(_fp["n_reference_cells"]))
        add("fpAttrReference", tex(str(_fp.get("reference", "random"))))
        _fpm = _fp.get("metrics") or {}
        for _key, _stem in (("gt_auroc", "fpAttrGt"),
                            ("fid_plus", "fpAttrFidPlus"),
                            ("fid_minus", "fpAttrFidMinus")):
            _m = _fpm.get(_key) or {}
            if not _m.get("n"):
                continue
            add(_stem + "Median", f"{_m['median_delta']:+.3f}")
            add(_stem + "NLower", str(_m.get("n_arm_lower", 0)))
        add_flag("HasFingerprintAttribution", True)
    else:
        add_flag("HasFingerprintAttribution", False)

    write("macros.tex", "\n".join(m) + "\n")


# ------------------------------------------------------------- tier-1 table
def tier1_rows():
    """The ground-truth rows, their blocks, the bolded winners and the ties.

    Shared by ``macros`` and ``tab_tier1`` so the caption's counts and the
    daggers in the body of the table cannot drift apart -- they are the same
    computation, not two readings of it.

    A "tie" is a bolded winner whose lead over the runner-up in its
    dataset x split block is smaller than the larger of their two across-seed
    standard deviations. Every value in the table is a mean over the arm's
    seeds, and the table bolds a winner in every block, which is exactly the
    reading Section~\\ref{sec:crossed} spends itself arguing against. Without
    the spread beside it, bold reports a ranking the data does not support,
    and one block is an exact tie broken arbitrarily by ``max``.
    """
    rows = [r for r in CLS if r["gt_auroc"] is not None]
    rows.sort(key=lambda r: (r["dataset"], r["split"],
                             r["backbone"], r["attributor"]))
    blocks: dict[tuple, list] = {}
    for r in rows:
        blocks.setdefault((r["dataset"], r["split"]), []).append(r)
    # Occlusion does not move the prediction on every dataset: where it does
    # not, occ_spearman and the fidelities are noise over noise, so no winner is
    # bolded and no tie is counted in those blocks. Measured, not named.
    inert = D.inert_datasets(RECS)
    # An arm that audited a different molecule sample from the rest of its
    # block was never in the comparison the bold marks, so it cannot win it.
    odd = D.odd_sample_arms(RECS)
    best = {"gt_auroc": set(), "occ_spearman": set()}
    tied = {"gt_auroc": set(), "occ_spearman": set()}
    counts: dict[str, tuple[int, int]] = {}
    for metric in ("gt_auroc", "occ_spearman"):
        n_tied = n_blocks = 0
        for (ds, _split), block in blocks.items():
            if metric == "occ_spearman" and ds in inert:
                continue
            v = [r for r in block
                 if (r["dataset"], r["backbone"], r["attributor"],
                     r["split"]) not in odd]
            if len(v) < 2:
                continue
            vv = [r for r in v if r.get(metric) is not None]
            if not vv:
                continue
            vv.sort(key=lambda r: r[metric], reverse=True)
            best[metric].add(id(vv[0]))
            if len(vv) < 2:
                continue
            n_blocks += 1
            winner, runner = vv[0], vv[1]
            sd = max(winner.get(f"{metric}_sd") or 0.0,
                     runner.get(f"{metric}_sd") or 0.0)
            if winner[metric] - runner[metric] < sd:
                tied[metric].add(id(vv[0]))
                n_tied += 1
        counts[metric] = (n_tied, n_blocks)
    return rows, blocks, best, tied, counts, inert, odd


def tab_tier1():
    """Every ground-truth cell, split across floats rather than shrunk to fit.

    This was one ``table*`` wrapped in ``adjustbox{max width=\\textwidth,
    max totalheight=0.80\\textheight}``. At 100 rows the HEIGHT constraint is
    the binding one, and adjustbox scales uniformly -- so clamping the height
    also shrank the width, producing a half-column-wide block of ~5pt type with
    empty margins either side. A reference table nobody can read is not a
    reference table.

    Now split on dataset boundaries into floats that each fit a page at
    \\footnotesize, using the same approach as ``tab_molecular``. Width still
    fills the text block; height is never scaled.
    """
    rows, blocks, best, tied, _, inert, odd = tier1_rows()
    best_gt, best_occ = best["gt_auroc"], best["occ_spearman"]
    tied_gt, tied_occ = tied["gt_auroc"], tied["occ_spearman"]

    # Pack whole datasets into parts of at most MAX_ROWS; a dataset is never
    # split across floats, so no block of comparable rows is separated.
    MAX_ROWS = 46
    datasets = sorted({r["dataset"] for r in rows})
    parts, cur, cur_n = [], [], 0
    for ds in datasets:
        k = sum(1 for r in rows if r["dataset"] == ds)
        if cur and cur_n + k > MAX_ROWS:
            parts.append(cur)
            cur, cur_n = [], 0
        cur.append(ds)
        cur_n += k
    if cur:
        parts.append(cur)

    n_carried = sum(1 for r in rows if r.get("provenance") == "carried")
    carried_note = (
        " Rows marked \\textsuperscript{c} are \\emph{carried}: they survive in "
        "the results matrix from an earlier reduced-budget run because the "
        "corresponding cell failed in the latest one; every other row was "
        "produced by the run reported here."
        if n_carried else
        " Every row was produced by the single run reported here; "
        "none are carried over from an earlier one.")

    # The occlusion operator zeroes node features and leaves the edges in
    # place, so on a dataset classified from topology it moves nothing and the
    # whole occlusion half of this table is noise there. Say so, with the
    # measured response, rather than letting a reader rank those rows.
    if inert:
        _resp = D.occlusion_response(RECS)
        _worst = max(_resp[d] for d in inert)
        _least = min(v for d, v in _resp.items() if d not in inert)
        inert_note = (
            " Values marked \\textsuperscript{\\ddag} come from cells where "
            "the occlusion operator does not move the prediction: it blanks "
            "node features and leaves the edges intact, so a model that "
            "classifies from topology alone is invisible to it. Removing the "
            "atoms the attribution ranks highest and then removing the rest "
            "moves the predicted probability by at most "
            f"${_worst:.3f}$ in total on "
            + " and ".join(tex(d) for d in sorted(inert))
            + f", against ${_least:.3f}$ or more on every other dataset here. "
            "Occlusion $\\rho$ and the fidelities are ratios of that movement, "
            "so for those rows they are noise over noise: they are printed "
            "because they were measured, no winner is bolded among them, and "
            "they support no claim in either direction.")
    else:
        inert_note = ""

    # An arm that audited a different molecule sample from the rest of its
    # block is not comparable with it, and the predictor it was scored against
    # need not be the same one either. Both are measured, not assumed.
    if odd:
        _pc = D.prediction_consensus(RECS)
        _parts = []
        for (ds, bb, at, sp), n_out in sorted(odd.items()):
            e = _pc.get((ds, bb, sp, at), {})
            frag = (f"{SHORT.get(at, at)} on {tex(ds)}/{bb}/{sp} "
                    f"({n_out} of its {int(e.get('comparable', 0)) + n_out} "
                    "molecules are outside the sample the other arms share")
            if e.get("pred_differs"):
                frag += (f"; on the {e['comparable']} shared molecules it also "
                         f"predicts a different class for {e['pred_differs']}")
            _parts.append(frag + ")")
        odd_note = (
            " An attributor marked \\textsuperscript{s} audited a different "
            "sample of molecules from the other arms of its block: "
            + "; ".join(_parts)
            + ". Those rows are reported but excluded from the bolded "
            "within-block comparison, which assumes a common molecule set; "
            "the cells are queued for a re-run under the frozen predictor and "
            "the shared sample.")
    else:
        odd_note = ""

    head = ("\\textbf{Every committed cell in which attribution "
            "\\emph{correctness} is measurable.} Ground truth is exact for the "
            "synthetic sets and for \\molDataset{}/\\hardDataset{} (the label "
            "\\emph{is} the substructure), and a chemically motivated "
            "nitro-motif proxy for MUTAG. GT AUROC $=0.5$ is chance; below "
            "$0.5$ the attribution is anti-aligned with the true motif. "
            "Occlusion $\\rho$ is the attribution--occlusion rank agreement "
            "(higher $=$ more faithful to the model)." + carried_note +
            " Every value is a mean over the $\\nPooledSeeds{}$ seeds of its "
            "cell; per-seed means, standard deviations, minima and maxima are "
            "in Supporting Information file~3. Bold marks the best GT AUROC "
            "and the best occlusion $\\rho$ within each "
            "dataset$\\times$split block (emphasis only; values are "
            "unaltered). A bold value carrying \\textsuperscript{\\dag} leads "
            "the runner-up in its block by less than the larger of their two "
            "across-seed standard deviations, so the ordering is inside the "
            "seed-to-seed noise and should not be read as a ranking: this "
            "holds for $\\tierOneNTiedGt{}$ of $\\tierOneNBlocksGt{}$ blocks "
            "on GT AUROC and $\\tierOneNTiedOcc{}$ of "
            "$\\tierOneNBlocksOcc{}$ on occlusion $\\rho$, which is the same "
            "instability the main text measures directly when it separates the "
            "attributor from the backbone."
            + inert_note + odd_note)

    for pi, part in enumerate(parts):
        sub = [r for r in rows if r["dataset"] in part]
        cap = head if pi == 0 else (
            f"\\textbf{{Ground-truth cells, continued (part {pi + 1} of "
            f"{len(parts)}).}} Columns and conventions as in the first part of "
            "this table.")
        L = ["\\begin{table*}[t]"]
        # The four parts are one table split over four floats because the row
        # set does not fit on a page. \ContinuedFloat keeps them under a single
        # table number, which is what a reader cross-referencing "Table 1"
        # expects; without it they were numbered as four unrelated tables.
        if pi:
            L.append("\\ContinuedFloat")
        L += ["\\centering", "\\caption{" + cap + "}"]
        if pi == 0:
            L.append("\\label{tab:tier1}")
        else:
            L.append(f"\\label{{tab:tier1part{pi + 1}}}")
        L += ["\\footnotesize",
              "\\renewcommand{\\arraystretch}{1.15}",
              # Width only. Never clamp height here: see the docstring.
              "\\adjustbox{max width=\\textwidth}{%",
              "\\begin{tabular}{lllcrrrrrrrrr}",
              "\\toprule",
              "\\textbf{dataset} & \\textbf{backbone} & \\textbf{attributor} & "
              "\\textbf{split} & \\textbf{$n$} & \\textbf{acc} & \\textbf{AUC} & "
              "\\textbf{GT AUROC} & \\textbf{GT AUPRC} & \\textbf{occ.\\ $\\rho$} & "
              "\\textbf{Fid+} & \\textbf{Fid--} & \\textbf{stab.} \\\\",
              "\\midrule"]
        prev = None
        for r in sub:
            b = bench_of(r)
            if prev is not None and (r["dataset"], r["split"]) != prev:
                L.append("\\addlinespace[2pt]")
            prev = (r["dataset"], r["split"])
            _odd_mark = ("\\textsuperscript{s}" if
                         (r["dataset"], r["backbone"], r["attributor"],
                          r["split"]) in odd else "")
            L.append(" & ".join([
                tex(r["dataset"]) + prov_mark(r), r["backbone"],
                SHORT.get(r["attributor"], r["attributor"]) + _odd_mark,
                r["split"],
                f"{int(r['n_mol'])}", n(r["acc"]), n(r["auc"]),
                bold(n(r["gt_auroc"]), id(r) in best_gt)
                + ("\\textsuperscript{\\dag}" if id(r) in tied_gt else ""),
                n(r["gt_auprc"]),
                bold(n(r["occ_spearman"]), id(r) in best_occ)
                + ("\\textsuperscript{\\dag}" if id(r) in tied_occ else "")
                + ("\\textsuperscript{\\ddag}"
                   if r["dataset"] in inert else ""),
                n(r["fid+"]) + ("\\textsuperscript{\\ddag}"
                                if r["dataset"] in inert else ""),
                n(r["fid-"]) + ("\\textsuperscript{\\ddag}"
                                if r["dataset"] in inert else ""),
                n(b.get("stability")),
            ]) + " \\\\")
        L += ["\\bottomrule", "\\end{tabular}}", "\\end{table*}"]
        name = "tab_tier1.tex" if len(parts) == 1 else f"tab_tier1_{pi + 1}.tex"
        write(name, "\n".join(L) + "\n")
    return len(parts)


# --------------------------------------------------------------- run ledger
def tab_ledger():
    led = D.load_ledger()
    per: dict[str, dict] = {}
    for e in led:
        d = per.setdefault(e["dataset"], {"done": 0, "failed": 0, "skipped": 0})
        d[e["status"]] = d.get(e["status"], 0) + 1
    carried: dict[str, int] = {}
    for k in COV["carried_cells"]:
        carried[k[0]] = carried.get(k[0], 0) + 1

    carried_note = (
        " \\emph{carried} counts cells whose row still appears in the results "
        "matrix from an earlier reduced-budget CPU run because this run's "
        "attempt failed. Those rows are marked \\textsuperscript{c} throughout "
        "this paper and are never mixed into a this-run aggregate."
        if COV["n_carried"] else
        " The \\emph{carried} column counts rows surviving from an earlier "
        "reduced-budget run because this run's attempt failed; it is zero, so "
        "every row in this paper is from the sweep reported here.")
    L = ["\\begin{table}[t]", "\\centering",
         "\\caption{\\textbf{The run ledger.} Outcome of every cell the "
         "\\texttt{" + tex(MAN["config_name"]) + "} sweep attempted, as recorded "
         "in \\texttt{results/PROGRESS.md}." + carried_note + "}",
         "\\label{tab:ledger}",
         "\\footnotesize",
         "\\renewcommand{\\arraystretch}{1.25}",
         "\\begin{tabular}{lrrrr}",
         "\\toprule",
         "\\textbf{dataset} & \\textbf{done} & \\textbf{failed} & "
         "\\textbf{skipped} & \\textbf{carried} \\\\",
         "\\midrule"]
    for ds in sorted(per):
        d = per[ds]
        L.append(f"{tex(ds)} & {d.get('done', 0)} & {d.get('failed', 0)} & "
                 f"{d.get('skipped', 0)} & {carried.get(ds, 0)} \\\\")
    t = COV["ledger"]
    L += ["\\midrule",
          f"\\textbf{{total}} & \\textbf{{{t['done']}}} & "
          f"\\textbf{{{t['failed']}}} & \\textbf{{{t['skipped']}}} & "
          f"\\textbf{{{COV['n_carried']}}} \\\\",
          "\\bottomrule", "\\end{tabular}"]
    reasons = sorted(D.failure_reasons().items(), key=lambda kv: -len(kv[1]))
    # A clean sweep leaves no reasons to list; emitting the heading anyway
    # printed a bare "Failure reasons. ." under the table.
    if reasons:
        L.append("\\\\[4pt]\\raggedright\\footnotesize "
                 "\\textbf{Failure reasons.} ")
        L.append("; ".join(f"{len(v)}~$\\times$ ``{tex(k[:66])}\\dots''"
                           for k, v in reasons) + ".")
    else:
        L.append("\\\\[4pt]\\raggedright\\footnotesize "
                 "No cell failed and none was skipped.")
    L.append("\\end{table}")
    write("tab_ledger.tex", "\n".join(L) + "\n")


# ------------------------------------------------- magnitude versus signed
def _signed_pairs():
    """Cells where both the magnitude and the signed channel are defined.

    Only the attributors that report a direction have a signed channel at all
    (the rest return non-negative masks), so the comparison is confined to
    those and paired within a cell: same model, same molecules, same split,
    one reduction of the raw attribution against the other.
    """
    arms = _crossed()
    return [(a, a.metrics["gt_auroc"], a.metrics["gt_auroc_signed"])
            for a in arms
            if a.metrics.get("gt_auroc") is not None
            and a.metrics.get("gt_auroc_signed") is not None]


def _dir_aurocs(cells):
    """Localisation scores on the direction arm, including unscorable cells.

    An attributor that reports no sign still has a GT AUROC, and that is the
    point of the comparison: it is scoreable on location and not on
    direction, so the two are not interchangeable.
    """
    return [c.metrics.get("gt_auroc") for c in cells]


def tab_direction():
    """The signed-ground-truth arm: is the attribution's *sign* right?

    The caption states whatever the arm found. Nothing here is phrased so
    that only one outcome reads naturally, because the interesting outcome on
    an exactly additive label is the bad one.
    """
    from molsanity.benchmark.direction import (direction_vs_location,
                                               load_direction_cells)

    cells = load_direction_cells(D.RES / "artifacts" / "crippen")
    if not cells:
        print("  no direction-arm artifacts; tab_direction skipped")
        return
    scored = [c for c in cells if c.has_direction and c.edge is not None]
    if not scored:
        print("  direction arm present but nothing scored; tab_direction skipped")
        return
    edges = [c.edge for c in scored]
    above = sum(1 for e in edges if e > 0)
    undirected = sorted({c.attributor for c in cells if not c.has_direction})
    dv = direction_vs_location(cells)

    verdict = (f"{above} of {len(edges)} scored cells beat their own chance "
               "baseline")
    if above == 0:
        verdict = ("No scored cell beats its own chance baseline: on this "
                   "arm the attributions carry no recoverable direction at all")
    elif above == len(edges):
        verdict = ("Every scored cell beats its own chance baseline, by "
                   + n(min(edges)) + " to " + n(max(edges)))
    loc = ""
    if dv:
        # The range is always reported; the conclusion is appended only when
        # every block supports it. A single threshold deciding between two
        # narratives is how a caption comes to assert more than it measured.
        rr = [r for (r, _p, _k) in dv.values()]
        pp = [p for (_r, p, _k) in dv.values()]
        kk = sorted({k for (_r, _p, k) in dv.values()})
        loc = (" Rank correlation between localisation and direction over the "
               + str(len(rr)) + " (split, seed) blocks: " + n(min(rr))
               + " to " + n(max(rr)) + ", over "
               + "/".join(str(k) for k in kk) + " scored attributors per "
               "block, smallest $p$ " + pfmt(min(pp)) + ". That is too few "
               "points to establish or exclude a relationship, so it is "
               "reported and not interpreted.")
        # The firmer statement does not rest on that correlation at all: it
        # rests on direction and localisation being separately observable,
        # and on one attributor having no sign to score. A single threshold
        # deciding between two narratives is how a caption comes to assert
        # more than it measured, so no threshold is applied here.
        loc += (" What a location-only benchmark cannot do is stand in for "
                "this measurement: localisation here spans "
                + n(min(a for a in _dir_aurocs(cells) if a is not None))
                + " to " + n(max(a for a in _dir_aurocs(cells)
                                 if a is not None))
                + " while the direction column is at or below chance almost "
                "everywhere, and an attributor that reports no sign scores on "
                "location yet cannot be scored on direction at all.")

    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{Direction, on the one arm where direction is "
         "defined.} Molecules relabelled with Crippen logP, whose per-atom "
         "contributions RDKit computes analytically, carry a sign, and sum "
         "exactly to the label. \\emph{Agreement} is sign agreement between "
         "attribution and target weighted by $|$contribution$|$; "
         "\\emph{chance} is the same quantity for an attribution that assigns "
         "every atom the majority direction, which is the null the raw rate "
         "lacks; \\emph{edge} is their difference and is the column to read. "
         + verdict + "." + loc
         + " An exactly additive label is the easiest attribution problem "
         "there is, so a good score here is necessary for trusting an "
         "attributor and not sufficient, while a poor one is decisive: a "
         "method that cannot recover a decomposition this clean has no claim "
         "on a harder one."
         + (" " + ", ".join(SHORT.get(a, tex(a)) for a in undirected)
            + (" report" if len(undirected) > 1 else " reports")
            + " no direction and so cannot be scored here at all, which is "
            "recorded rather than entered as zero." if undirected else "")
         + "}",
         "\\label{tab:direction}",
         "\\footnotesize",
         "\\renewcommand{\\arraystretch}{1.25}",
         "\\begin{tabular}{llrrrrr}",
         "\\toprule",
         "\\textbf{split} & \\textbf{attributor} & \\textbf{seed} & "
         "\\textbf{agreement} & \\textbf{chance} & \\textbf{edge} & "
         "\\textbf{GT AUROC} \\\\",
         "\\midrule"]
    last = None
    for c in sorted(cells, key=lambda c: (c.split != "scaffold", c.attributor,
                                          (c.seed is None, c.seed))):
        if last is not None and c.split != last:
            L.append("\\midrule")
        last = c.split
        auroc = c.metrics.get("gt_auroc")
        if not c.has_direction or c.edge is None:
            L.append(f"{tex(c.split)} & "
                     f"{SHORT.get(c.attributor, tex(c.attributor))} & {c.seed}"
                     " & -- & -- & -- & "
                     + ("--" if auroc is None else n(auroc)) + " \\\\")
            continue
        L.append(
            f"{tex(c.split)} & {SHORT.get(c.attributor, tex(c.attributor))} & "
            f"{c.seed} & {n(c.metrics['dir_weighted_sign_agreement'])} & "
            f"{n(c.metrics['dir_weighted_chance'])} & "
            # Bold marks the cells that beat chance, so the count in the
            # caption is visible in the body. Bolding the whole column, as
            # this once did, marks nothing.
            + ("\\textbf{" + n(c.edge) + "}" if c.edge > 0 else n(c.edge))
            + " & " + ("--" if auroc is None else n(auroc)) + " \\\\")
    L += ["\\bottomrule", "\\end{tabular}",
          "\\\\[4pt]\\raggedright\\footnotesize A dash in the direction "
          "columns means the attributor reports no sign, not a sign that was "
          "wrong. Atoms whose Crippen contribution is exactly zero are "
          "excluded: they have no direction to recover. A bold edge is one "
          "above chance.",
          "\\end{table*}"]
    write("tab_direction.tex", "\n".join(L) + "\n")


def tab_signed():
    pairs = _signed_pairs()
    if not pairs:
        print("  no signed-channel artifacts; tab_signed skipped")
        return
    deltas = [g - m for _a, m, g in pairs]
    try:
        from scipy.stats import wilcoxon
        pv = pfmt(float(wilcoxon(deltas).pvalue))
    except Exception:  # noqa: BLE001
        pv = "---"
    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{Ranking atoms by signed contribution instead of by "
         "magnitude changes individual cells a great deal and the average not "
         "at all.} Ground-truth localisation for the "
         + str(len({a.attributor for a, _m, _g in pairs}))
         + " attributors that report a direction, each computed twice on the "
         "same cell: atoms ranked by $a_v=\\sum_j|a_{vj}|$ and by "
         "$\\tilde a_v=\\sum_j a_{vj}$. The median shift is "
         + n(st.median(deltas)) + " over " + str(len(pairs)) + " cells, the "
         "signed channel is ahead in " + str(sum(1 for d in deltas if d > 0))
         + " of them, and a paired test does not separate the two "
         "($p=" + pv + "$). Per cell the difference ranges from "
         + n(min(deltas)) + " to $+" + n(max(deltas)).lstrip("+")
         + "$, so the choice matters for any single explanation while "
         "carrying no systematic advantage. Note that MUTAG's mask marks "
         "\\emph{where} the rationale is, not which way it pushes the "
         "prediction, so neither column measures whether a sign is "
         "\\emph{correct}; this compares two ways of ordering atoms, nothing "
         "more.}",
         "\\label{tab:signed}",
         "\\footnotesize",
         "\\renewcommand{\\arraystretch}{1.25}",
         "\\begin{tabular}{llrrrr}",
         "\\toprule",
         "\\textbf{backbone} & \\textbf{attributor} & \\textbf{seed} & "
         "\\textbf{magnitude} & \\textbf{signed} & $\\boldsymbol{\\Delta}$ \\\\",
         "\\midrule"]
    for a, m, g in sorted(pairs, key=lambda t: (t[0].seed, t[0].backbone,
                                                t[0].attributor)):
        L.append(f"{tex(a.backbone)} & {SHORT.get(a.attributor, tex(a.attributor))}"
                 f" & {a.seed} & {n(m)} & {n(g)} & {n(g - m)} \\\\")
    L += ["\\bottomrule", "\\end{tabular}", "\\end{table*}"]
    write("tab_signed.tex", "\n".join(L) + "\n")


# ------------------------------------------------------- the crossed design
#: The arm the crossed design was first run on. Named once so the primary
#: table and the replication table cannot disagree about which is which.
# The largest test-AUC spread across an arm's (backbone, seed) cells that the
# captions will describe as the two models fitting "comparably". An editorial
# line, not a measurement; the captions always print the measured spread too.
COMPARABLE_AUC_SPREAD = 0.03

CROSSED_PRIMARY = "MUTAG"
# The replication the manuscript's prose is written about. Pinned, not taken
# as ``reps[0]``: the moment a third arm landed, dict order made ``reps[0]``
# a different dataset, which would have silently re-pointed every
# ``crossRep*`` macro at an arm the prose does not describe.
CROSSED_REPLICATION = "MolMotifHard"
#: The artifact directory holding ``CROSSED_PRIMARY``. Needed where a reading
#: is keyed by arm directory rather than by dataset -- the revalidation, whose
#: cells are keyed by (backbone, seed) within an arm.
CROSSED_PRIMARY_ARM = "crossed"
# The backbone the direction prose is written about. A second backbone adds
# its own macro family rather than redefining this one.
DIRECTION_PRIMARY_BACKBONE = "GINE"


def _crossed(dataset: str | None = CROSSED_PRIMARY):
    """Cells of one crossed-design arm, or of all of them when ``dataset`` is None."""
    from molsanity.benchmark.crossed import crossed_arms_by_dataset

    groups = crossed_arms_by_dataset(D.RES / "artifacts")
    if dataset is None:
        return [a for arms in groups.values() for a in arms]
    return groups.get(dataset, [])


def _crossed_replications() -> list[str]:
    """Datasets the design was replicated on, primary arm excluded.

    ``CROSSED_REPLICATION`` first when it exists, so that ``reps[0]`` -- which
    every ``crossRep*`` macro is keyed to -- stays the arm the prose
    describes however many further arms land.
    """
    from molsanity.benchmark.crossed import crossed_arms_by_dataset

    reps = [d for d in crossed_arms_by_dataset(D.RES / "artifacts")
            if d != CROSSED_PRIMARY]
    if CROSSED_REPLICATION in reps:
        reps = ([CROSSED_REPLICATION]
                + [d for d in reps if d != CROSSED_REPLICATION])
    return reps


from molsanity.benchmark.crossed import transport  # noqa: E402


def _median(xs):
    import statistics as _st

    return _st.median(list(xs))


#: How a replication table refers to its own position. It said "on a second
#: arm" for every non-primary arm, so the third arm's table called itself the
#: second. The seed count beside it said "the same N seeds", which stopped
#: being true the moment the primary arm gained a third.
_ORDINALS = {2: "a second arm", 3: "a third arm", 4: "a fourth arm",
             5: "a fifth arm"}


def _crossed_title(dataset: str, ts, tex_) -> str:
    """The caption's BOLD lead-in, computed rather than typed.

    It read "On <dataset> the attributor ranking does not transport between
    backbones" -- scoped to the arm after a second arm falsified the
    unconditional version, but still a verdict about the whole arm. A third
    SEED then did to the arm-scoped title exactly what the second arm did to
    the unconditional one: the ranking transports at one of three seeds, and
    the bold sentence a skimming reader takes as the table's verdict said
    otherwise. Derived from the same transport results as the body of the
    caption, so the two cannot disagree again.
    """
    name = tex_(dataset)
    if not ts:
        return "\\textbf{The crossed design on " + name + ".} "
    inv = sum(1 for t in ts if t.inverts)
    n = len(ts)
    if inv == n:
        verdict = ("the attributor ranking does not transport between "
                   "backbones at any seed")
    elif inv == 0:
        verdict = "the attributor ranking transports between backbones"
    else:
        verdict = (f"the attributor ranking inverts between backbones at "
                   f"{inv} of {n} seeds and transports at {n - inv}")
    return "\\textbf{On " + name + " " + verdict + ".} "


def _crossed_claim(ts) -> str:
    """The caption's verdict, computed from the transport results it describes.

    Typed by hand once, as "negatively correlated at both seeds and the best
    attributor differs in every case". That was true of the arm in front of
    me and would have stayed in the caption unchanged when a second arm was
    added.
    """
    if not ts:
        return ""
    neg = [t for t in ts if t.inverts]
    diff = [t for t in ts if not t.same_best]
    what = []
    if len(neg) == len(ts):
        what.append("The orderings are negatively correlated at every seed")
    elif neg:
        what.append(f"The orderings are negatively correlated at {len(neg)} "
                    f"of {len(ts)} seeds")
    else:
        what.append("The orderings are not negatively correlated")
    if len(diff) == len(ts):
        what.append("the best attributor differs in every case")
    elif diff:
        what.append(f"the best attributor differs at {len(diff)} of "
                    f"{len(ts)} seeds")
    else:
        # NOT "the same at every seed": the claim is agreement BETWEEN
        # backbones at each seed. Within one backbone the winner can still
        # differ between seeds, which it does on the replication arm, and
        # the body says so.
        what.append("the best attributor agrees across backbones at each "
                    "seed")
    out = " and ".join(what) + ". "
    # Whether any of these comparisons contains a tie, and therefore whether
    # the exactness claim the primary caption makes needs qualifying here too.
    # RESULTS.md carries a `tie` column per comparison; the captions carried
    # nothing, so the one tie-aware p in the tables read as tie-free.
    from molsanity.benchmark.crossed import average_ranks, has_ties
    tied = []
    for t in ts:
        ks = sorted(t.values_a)
        if (has_ties(average_ranks([t.values_a[k] for k in ks]))
                or has_ties(average_ranks([t.values_b[k] for k in ks]))):
            tied.append(t.seed)
    if tied:
        out += ("At seed " + _andlist([str(x) for x in tied])
                + " two attributors tie on the cell mean, so that "
                + ("coefficient's" if len(tied) == 1 else "coefficients'")
                + " exact null is computed from the observed ranks rather "
                "than from tie-free permutations (\\S\\ref{sec:crossed}). ")
    else:
        out += ("No two attributors tie on the cell mean here, so the exact "
                "null is the tie-free permutation one. ")
    return out


def _gt_coverage(root):
    """(with a ground-truth AUROC, audited, scored-set is exactly the positives).

    A molecule with no positive rationale atom has no AUROC to compute, so a
    cell's "mean ground-truth AUROC" can be a mean over a strict subset of the
    molecules it audited. Returns (None, None, False) unless every cell under
    ``root`` agrees on both counts, since a figure that varies by cell is not
    something a caption can state.

    The third value is measured, not assumed: on one arm the molecules with an
    AUROC are exactly the positive-label ones, which makes correctness there a
    within-positive-class statistic, and on another both labels carry one.
    A caption asserting the first without checking would be a guess.
    """
    import json as _j
    import math as _m

    def _fin(r):
        v = r.get("gt_auroc")
        return isinstance(v, (int, float)) and not _m.isnan(v)

    fin, tot, pos_only = set(), set(), set()
    for f in sorted(Path(root).glob("*/seed-*/records.json")):
        rs = _j.loads(f.read_text())
        tot.add(len(rs))
        fin.add(sum(1 for r in rs if _fin(r)))
        labs = [k for k in ("label", "y", "target") if k in (rs[0] if rs else {})]
        if labs:
            k = labs[0]
            pos_only.add(({r[k] for r in rs if _fin(r)} == {1}
                          and {r[k] for r in rs if not _fin(r)} <= {0}))
        else:
            pos_only.add(False)
    if len(fin) == 1 and len(tot) == 1:
        return next(iter(fin)), next(iter(tot)), pos_only == {True}
    return None, None, False


def _crossed_table(dataset: str, arms, label: str, primary: bool,
                   others: list[tuple[str, str]] | None = None,
                   ordinal: int = 1) -> str:
    from molsanity.benchmark.crossed import (exact_spearman_critical,
                                             predictive_quality,
                                             within_backbone_coupling)


    # Both captions carry the GraphMask caveat and the tie-cluster count. A
    # reader checks the numbers the abstract quotes in these tables, so the
    # table has to say that one of its columns predates the frozen-predictor
    # guard, and how much of the top of the ordering the measurement can
    # actually separate.
    def _fit_note(q_) -> str:
        """Whether this arm's two backbones fit the task comparably.

        Measured, not asserted: the sentence used to be emitted whenever any
        predictive quality existed at all, which was true of the primary arm
        by luck. On the replication arm the same code would have claimed
        comparability of 0.997 against 0.918.
        """
        if not q_:
            return ""
        spread = max(q_.values()) - min(q_.values())
        # 0.03 is a stated editorial threshold, not a measured quantity: it is
        # the largest AUC gap we are willing to call "comparable" in prose. It
        # is the one number in this caption pipeline that is not derived from
        # data, so it is named here rather than buried, and the caption prints
        # the measured spread either way so a reader can disagree with it.
        if spread <= COMPARABLE_AUC_SPREAD:
            return (" Both models fit comparably (test AUC within "
                    f"{spread:.3f}), so this is not one backbone failing.")
        return (" The two models do \\emph{not} fit comparably here (test AUC "
                f"spans {spread:.3f}), so part of the ordering may follow the "
                "fit rather than the architecture.")

    def _caveats(arms_, tr_) -> str:
        """Caveats on the coefficients printed above, from the same cells.

        ``arms_`` must be the set the coefficients are computed over, which
        excludes GraphMask: a tie-cluster stated as "4 of 6" when the
        correlation is over 5 attributors understates its own caveat.
        """
        out = ""
        if any(a.attributor == "GraphMask" for a in arms):
            from molsanity.benchmark.crossed import (prediction_consensus,
                                                     revalidation,
                                                     revalidated_datasets,
                                                     suspect_disagreement)
            _ds = {a.dataset for a in arms}
            _done = _ds <= set(revalidated_datasets())
            # Is this arm's GraphMask column affected at all? Measured, not
            # inferred from when the arm was run: the "predate the guard"
            # sentence used to be emitted for every arm with a GraphMask
            # column, which said of the arm that ran UNDER the guard exactly
            # what the body says is false of it.
            _armdirs = [p for p in sorted((D.RES / "artifacts").glob("crossed*"))
                        if any(q.name.split("__")[0] in _ds
                               for q in p.iterdir() if q.is_dir())]
            _dis = sum(suspect_disagreement(prediction_consensus(p))[0]
                       for p in _armdirs)
            out += (" The GraphMask column is shown for completeness but "
                    "is \\emph{excluded} from every $\\rho_{\\mathrm{rank}}$ "
                    "above")
            if _dis == 0 and not _done:
                # Clean and never recomputed: excluded for comparability with
                # the other arms, which is a different reason and has to read
                # as one.
                out += (", for comparability with the arms whose column is "
                        "affected rather than because this one is: these "
                        "cells were computed under the frozen-predictor guard "
                        "of \\siref{sec:negative} and their recorded "
                        "predictions agree with the other attributors' in "
                        "every cell.")
            else:
                out += (": the cells printed here predate the "
                        "frozen-predictor guard of \\siref{sec:negative} and "
                        "were computed against a perturbed predictor.")
            if _dis and not _done:
                out += " They are provisional pending recomputation."
            elif _done:
                # Whether recomputation moved GraphMask's position in the
                # ordering this table prints, measured on this arm rather than
                # carried over from another one.
                _cells = [c for a in revalidation()["arms"].values()
                          if _ds <= set(a.get("datasets", ()))
                          for c in a["cells"].values()]
                _dgt = max((abs((c["before"]["gt_auroc"] or 0)
                                - (c["after"]["gt_auroc"] or 0))
                            for c in _cells), default=None)
                _docc = max((abs((c["before"]["occ_spearman"] or 0)
                                 - (c["after"]["occ_spearman"] or 0))
                             for c in _cells), default=None)
                out += (" Recomputing them under the guard moves their "
                        "cell-mean occlusion $\\rho$ by up to $"
                        + nm(_docc) + "$ and their "
                        "$\\mathrm{AUROC}_{\\mathrm{GT}}$ by up to $"
                        + nm(_dgt) + "$; \\S\\ref{sec:crossed} reports the "
                        "comparison.")
        from molsanity.benchmark.crossed import top_cluster
        tc = top_cluster(arms_, "gt_auroc")
        gine = [v for k, v in tc.items() if k[0] == "GINE"]
        if gine:
            k_ = max(v[0] for v in gine)
            if k_ > 1:
                out += (" On GINE the top " + str(k_) + " of "
                        + str(gine[0][1]) + " attributors are within two "
                        "standard errors of each other, so that part of the "
                        "ordering is a tie-break rather than a measurement.")
        # How many of the audited molecules the entries are actually a mean
        # over. On an arm where half the molecules carry no positive rationale
        # atom, "mean over the audited molecules" is a mean over half of them.
        _fin, _tot, _pos_only = _gt_coverage(_crossed_root(dataset))
        if _fin is not None and _fin < _tot:
            out += (" Only " + str(_fin) + " of the " + str(_tot)
                    + " audited molecules per cell carry a ground-truth AUROC "
                    "on this arm")
            if _pos_only:
                out += (": they are exactly the positive-label molecules, so "
                        "correctness here is measured entirely within the "
                        "positive class")
            else:
                out += " (the rest have no positive rationale atom)"
            out += ("; it is the same " + str(_fin) + " in every cell, so the "
                    "ranking is like-for-like within the arm.")
        return out

    bbs = sorted({a.backbone for a in arms})
    seeds = sorted({a.seed for a in arms}, key=lambda s: (s is None, s))
    splits = sorted({a.split for a in arms})
    ats = [a for a in ATTR_ORDER + ["GraphMask"]
           if any(x.attributor == a for x in arms)]
    look = {(a.backbone, a.attributor, a.seed): a for a in arms}
    tr = {t.seed: t for t in transport(arms, "gt_auroc")}
    # The PRIMARY coefficient excludes GraphMask, whose records were computed
    # against a perturbed predictor. The six-attributor value is reported
    # beneath it as the superseded figure, not above it as the headline.
    _unaffected = [x for x in arms if x.attributor != "GraphMask"]
    tr5 = {t.seed: t for t in transport(_unaffected, "gt_auroc")}
    cup = within_backbone_coupling(_unaffected)
    cup6 = within_backbone_coupling(arms)
    q = predictive_quality(_crossed_root(dataset))

    if primary:
        # The title is scoped to the arm. It used to read "The attributor
        # ranking does not transport between backbones" unconditionally,
        # which a second arm falsified while leaving the title untouched --
        # two adjacent tables then made opposite universal claims.
        caption = (
            _crossed_title(dataset, list(tr5.values()), tex)
            + "Every attributor audited on "
            "\\emph{both} backbones, "
            "same dataset (" + tex(dataset) + "), same "
            + " and ".join(tex(x) for x in splits) + " split, same molecules, "
            + str(len(seeds)) + " seeds, the smallest design that varies "
            "attributor and backbone together, which the main sweep does not "
            "(the coverage table of the main text). Entries are mean ground-truth AUROC "
            "over the audited molecules that have one -- a molecule with no "
            "positive rationale atom has no AUROC to compute -- with occlusion "
            "$\\rho$ beneath. "
            "$\\rho_{\\mathrm{rank}}$ is the Spearman correlation between the "
            "two backbones' orderings of the attributors at that seed. "
            + _crossed_claim(list(tr5.values()))
            # The sentence that used to sit here -- "an attributor chosen on
            # one backbone is therefore not merely a weaker choice on the
            # other" -- was dropped when a third seed made this table 50%
            # taller than the page could hold. It restated the bold lead-in
            # and is made at length in the section body, so it was the
            # cheapest line to lose.
            + "This is a descriptive comparison of two orderings, not a "
            "demonstration that the architecture caused the difference.")
        if others:
            # What the OTHER arms show, derived from their own coefficients.
            # This clause was a fixed string reading "where the ranking is
            # preserved instead" -- true of the one replication that existed
            # when it was written, and false the moment a third arm landed
            # whose two seeds disagree in sign. A caption that summarises
            # another table has to read that table.
            _oth = []
            for _, _od in others:
                _oth.extend(transport([x for x in _crossed(_od)
                                       if x.attributor != "GraphMask"],
                                      "gt_auroc"))
            _ninv = sum(1 for t in _oth if t.inverts)
            if not _oth:
                _what = "the same design on further arms"
            elif _ninv == 0:
                _what = "the same design on further arms, where the ordering " \
                        "transports instead"
            elif _ninv == len(_oth):
                _what = "the same design on further arms, where it does not " \
                        "transport either"
            else:
                _what = ("the same design on further arms, where it inverts "
                         "at " + str(_ninv) + " of " + str(len(_oth))
                         + " seeds")
            caption += (
                " " + (" and ".join("Table~\\ref{" + x + "}"
                                    for x, _d in others))
                + (" is " if len(others) == 1 else " are ")
                + _what
                + "; the arms are reported side by side and never pooled.")
        _n = max((t.n_attributors for t in tr5.values()), default=0)
        _crit = exact_spearman_critical(_n) if _n else None
        if _crit is not None:
            caption += (
                " $p$-values are exact permutation tests, not the "
                "$t$-approximation, which is unreliable at this $n$: with "
                + str(_n) + " attributors no coefficient below $|\\rho| = "
                + f"{_crit:.3f}" + "$ can reach $p<0.05$, so the coefficients "
                "are read as effect sizes rather than tested.")
        caption += _fit_note(q)
        caption += _caveats(_unaffected, list(tr5.values()))
    else:
        caption = (
            "\\textbf{The crossed design, replicated on " + tex(dataset)
            + ".} The same design as Table~\\ref{tab:crossed} on "
            + _ORDINALS.get(ordinal, f"arm {ordinal}")
            + ": different molecules, different label, the same two backbones "
            "and " + str(len(seeds)) + " seeds. "
            + _crossed_claim(list(tr5.values()))
            + "The arms are reported side by side and not pooled; with "
            "this many seeds a replication is a replication, not an estimate "
            "of how often the ranking transports."
            + _fit_note(q)
            + _caveats(_unaffected, list(tr5.values())))

    # Row spacing scales with the design, because the page does not. Each
    # seed contributes two backbone rows, each of those two printed lines, and
    # two summary rows -- so a third seed adds half again to the height of a
    # table that already carried a long caption, and LaTeX reported the float
    # as too large for any page by 49pt rather than shrinking it. Derived from
    # the seed count so that a fourth seed tightens it again instead of
    # silently overflowing.
    _stretch = 1.25 if len(seeds) < 3 else 1.05
    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{" + caption + "}",
         "\\label{" + label + "}",
         "\\footnotesize",
         "\\renewcommand{\\arraystretch}{%.2f}" % _stretch,
         "\\begin{tabular}{ll" + "r" * len(ats) + "}",
         "\\toprule",
         "\\textbf{seed} & \\textbf{backbone} & "
         + " & ".join("\\textbf{" + SHORT.get(a, tex(a)) + "}" for a in ats)
         + " \\\\",
         "\\midrule"]
    for sd in seeds:
        for bb in bbs:
            cells = []
            for a in ats:
                arm = look.get((bb, a, sd))
                v = arm.metrics.get("gt_auroc") if arm else None
                cells.append("--" if v is None else n(v))
            L.append(f"{sd} & {tex(bb)} & " + " & ".join(cells) + " \\\\")
            occ = []
            for a in ats:
                arm = look.get((bb, a, sd))
                v = arm.metrics.get("occ_spearman") if arm else None
                occ.append("" if v is None
                           else "\\textcolor{gray}{\\scriptsize " + n(v) + "}")
            L.append(" & & " + " & ".join(occ) + " \\\\")
        t5 = tr5.get(sd)
        if t5 is not None:
            L.append("\\multicolumn{" + str(2 + len(ats)) + "}{l}{\\quad "
                     "$\\rho_{\\mathrm{rank}}$ between backbones at seed "
                     + str(sd) + ": $" + nm(t5.rho) + "$ ($p=" + pfmt(t5.p)
                     + "$, $n=" + str(t5.n_attributors) + "$); best on "
                     + tex(t5.backbone_a) + " "
                     + SHORT.get(t5.best_a, t5.best_a)
                     + ", best on " + tex(t5.backbone_b) + " "
                     + SHORT.get(t5.best_b, t5.best_b) + "} \\\\")
        t = tr.get(sd)
        if t is not None and t5 is not None and t.n_attributors != \
                t5.n_attributors:
            L.append("\\multicolumn{" + str(2 + len(ats)) + "}{l}{\\quad "
                     "\\textcolor{gray}{\\scriptsize superseded, "
                     "GraphMask included: $" + nm(t.rho) + "$ ($p="
                     + pfmt(t.p) + "$, $n=" + str(t.n_attributors)
                     + "$)}} \\\\")
        L.append("\\midrule" if sd != seeds[-1] else "")
    L = [x for x in L if x != ""]
    note = ("\\\\[4pt]\\raggedright\\footnotesize Grey figures are occlusion "
            "$\\rho$ for the same cell. ")
    if cup:
        note += ("Faithfulness and correctness within a backbone, over the "
                 "unaffected attributors: "
                 + "; ".join(f"{tex(b)} $\\rho={nm(r)}$ ($p={pfmt(pv)}$, $n={k}$)"
                             for b, (r, pv, k, _ex) in sorted(cup.items()))
                 + ". ")
        # Says which null each p came from. The transport p-values above are
        # exact permutation tests and the caption says so; a coupling p from
        # the t-approximation printed beside them without a label was reading
        # as exact too.
        _cex = {ex for (_r, _p, _k, ex) in cup.values()}
        _ck = {k for (_r, _p, k, _e) in cup.values()}
        if _cex == {True}:
            _ccrit = (exact_spearman_critical(next(iter(_ck)))
                      if len(_ck) == 1 else None)
            note += ("Those $p$ are exact permutation tests"
                     + (f"; at $n={next(iter(_ck))}$ the smallest $|\\rho|$ "
                        f"that can reach $p<0.05$ is ${_ccrit:.3f}$"
                        if _ccrit is not None else "")
                     + ". ")
        elif _cex == {False}:
            note += ("Those $p$ are scipy's asymptotic approximation; $n$ is "
                     "too large to enumerate exactly. ")
            # If one of them crosses 0.05, say here that we do not treat it as
            # significant. The body argues this at length, but the table is
            # where a skimming reader meets the number, and it sat next to a
            # sentence disavowing the very approximation that produced it.
            _sub = [(b, pv) for b, (_r, pv, _k, _e) in sorted(cup.items())
                    if pv is not None and pv < 0.05]
            if _sub:
                note += ("The " + " and ".join(tex(b) for b, _ in _sub)
                         + (" coupling crosses" if len(_sub) == 1
                            else " couplings cross")
                         + " $p<0.05$ on that approximation and "
                         + ("is" if len(_sub) == 1 else "are")
                         + " \\emph{not} reported as significant: the same "
                         "approximation is anticonservative on this design "
                         "where an exact null is available "
                         "(\\S\\ref{sec:crossed}). ")
    if cup6 and cup6 != cup:
        note += ("With GraphMask included: "
                 + "; ".join(f"{tex(b)} $\\rho={nm(r)}$"
                             for b, (r, _pv, _k, _ex) in sorted(cup6.items()))
                 + " (no $p$: $n$ is too large to enumerate exactly). ")
    if q:
        note += ("Test AUC: "
                 + "; ".join(f"{tex(bb)} seed {sd} {v:.3f}"
                             for (bb, sd), v in sorted(q.items()))
                 + ". ")
    note += "A dash marks a cell this design does not contain."
    L += ["\\bottomrule", "\\end{tabular}", note, "\\end{table*}"]
    return "\n".join(L)


def _crossed_root(dataset: str):
    """The artifact directory an arm's cells were read from."""
    from molsanity.benchmark.crossed import discover_crossed_roots, load_arms

    parent = D.RES / "artifacts"
    for root in discover_crossed_roots(parent):
        if any(a.dataset == dataset for a in load_arms(root)):
            return root
    return parent / "crossed"


def tab_crossed():
    """One table for the primary arm, one for each replication."""
    from molsanity.benchmark.crossed import crossed_arms_by_dataset

    groups = crossed_arms_by_dataset(D.RES / "artifacts")
    if not groups:
        print("  no crossed-design artifacts; tab_crossed skipped")
        return
    # Primary, then the replication the prose describes, then any further
    # arms -- the same order the macros use, so "the second arm" in the text
    # and the second table are the same arm.
    order = ([CROSSED_PRIMARY] if CROSSED_PRIMARY in groups else []) + [
        d for d in _crossed_replications() if d in groups]
    # Labels are computed up front so the primary caption can point at the
    # replication tables by name. Hard-coding one arm's label there breaks the
    # moment a third arm changes the ordering.
    labels = {d: ("tab:crossed" if i == 0 else
                  "tab:crossed-" + d.lower().replace("_", "-"))
              for i, d in enumerate(order)}
    blocks = []
    for i, dataset in enumerate(order):
        # (label, dataset) pairs, because the primary caption now summarises
        # what those arms SHOW, which means reading their coefficients.
        others = ([(labels[d], d) for d in order if d != dataset]
                  if i == 0 else [])
        blocks.append(_crossed_table(dataset, groups[dataset],
                                     labels[dataset], i == 0, others,
                                     ordinal=i + 1))
    write("tab_crossed.tex", "\n\n".join(blocks) + "\n")


# -------------------------------------------------- metric sensitivity grid
METRIC_LABEL = {
    "occ_spearman": "Occlusion $\\rho$ (zero baseline)",
    "occ_spearman_imputed": "Occlusion $\\rho$ (training-mean baseline)",
    "fidelity_plus": "Fidelity$+$",
    "characterization": "Characterisation",
}
METRIC_SOURCE = {
    "occ_spearman": "this work",
    "occ_spearman_imputed": "this work",
    "fidelity_plus": "GraphXAI",
    "characterization": "GraphFramEx",
}


def _sens_grid():
    """Pooled faithfulness--correctness correlation for each faithfulness metric.

    The manuscript's central claim was read off one occlusion operator. Whether
    it holds is a property of that operator, not of faithfulness, and the only
    way to know which is to recompute the same pooled statistic under every
    faithfulness metric the audit records. That is what this returns.
    """
    from pathlib import Path

    from molsanity.benchmark import sensitivity as S

    rows = list(CLS) + list(REG)
    return S.grid(rows, list(D.MOLECULAR_GT),
                  root=D.RES / "artifacts" / "audit")


def tab_sensitivity():
    from molsanity.benchmark.sensitivity import contradicts_universal_null

    g = _sens_grid()
    surv = contradicts_universal_null(g)
    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{The disconnect is a property of the "
         "faithfulness metric, not of faithfulness.} Pooled Spearman "
         "correlation between each faithfulness metric and ground-truth "
         "localisation, over the same $n$ cells of the same "
         + str(len(ARMS)) + " ground-truth arms, recomputed per metric and per "
         "split. \\textbf{LOO} counts leave-one-arm-out refits that stay "
         "significant at $p<0.05$ out of " + str(len(ARMS)) + ". The occlusion "
         "family (this paper's own operator, under either baseline) shows "
         "no relationship that survives, which is the result reported in "
         "\\siref{sec:fnotc}. Two externally defined metrics do: under "
         "scaffold shift Fidelity$+$ and Characterisation are both "
         "significantly positive and survive every refit. A reader who "
         "concluded from the occlusion rows that faithfulness carries no "
         "information about correctness would be drawing a conclusion the "
         "other two rows contradict, so both are reported.}",
         "\\label{tab:sensitivity}",
         "\\footnotesize",
         "\\renewcommand{\\arraystretch}{1.25}",
         "\\begin{tabular}{llrrrrl}",
         "\\toprule",
         "\\textbf{faithfulness metric} & \\textbf{split} & "
         "$\\boldsymbol{\\rho}$ & \\textbf{p} & \\textbf{n} & \\textbf{LOO} & "
         "\\textbf{seeds} \\\\",
         "\\midrule"]
    for e in sorted(g, key=lambda x: (x.metric, x.split)):
        lab = METRIC_LABEL.get(e.metric, tex(e.metric))
        star = "$^{*}$" if e.significant else ""
        L.append(f"{lab} & {e.split} & {n(e.rho)}{star} & {pfmt(e.p)} & "
                 f"{e.n_cells} & {e.loo_survivors}/{len(e.loo)} & "
                 f"{tex(e.seeds)} \\\\")
    L += ["\\bottomrule", "\\end{tabular}",
          "\\\\[4pt]\\raggedright\\footnotesize $^{*}$significant at "
          "$p<0.05$. Metrics the across-seed per-cell table does not carry are "
          "pooled from the per-molecule records, which hold one seed per cell; "
          "the \\emph{seeds} column says which applies to each row. "
          + (str(len(surv)) + " of " + str(len(g)) + " rows are significant and "
             "survive every leave-one-arm-out refit: "
             + ", ".join(METRIC_LABEL.get(e.metric, e.metric).replace(
                 "$\\rho$", "rho") + " (" + e.split + ")" for e in surv) + "."
             if surv else
             "No row is both significant and robust to leave-one-arm-out."),
          "\\end{table*}"]
    write("tab_sensitivity.tex", "\n".join(L) + "\n")


# ------------------------------------------------------------- real coverage
def _cov_objects():
    """Factorial coverage of the sweep, over all cells and over the GT arms.

    ``msdata.coverage`` measures completion against the cells this sweep
    *planned*, which is why the ledger reads as a clean sweep. That says
    nothing about which combinations were planned. This measures the audited
    cells against the full (dataset x backbone x attributor x split) product,
    which is the quantity a reader needs to know whether an attributor effect
    and a backbone effect can be told apart at all.
    """
    from molsanity.benchmark.coverage import coverage as _coverage

    rows = list(CLS) + list(REG)
    return _coverage(rows), _coverage(rows, datasets=[a[0] for a in ARMS])


def tab_coverage():
    cov, cov_gt = _cov_objects()
    attrs = cov.attributors
    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{What the sweep actually covers.} Audited "
         "(backbone $\\times$ attributor) combinations, both splits pooled; "
         "\\checkmark{} marks a pair that was run on at least one dataset. The "
         "sweep is not a factorial: it audits " + str(cov.n_audited) + " of the "
         + str(cov.n_product) + " cells the full product would contain. "
         "Only " + (", ".join(cov.backbones_with_all_attributors) or "no backbone")
         + " varies the attributor and only "
         + (", ".join(SHORT.get(a, a) for a in cov.attributors_with_all_backbones)
            or "no attributor")
         + " varies the backbone, so every attributor comparison in this paper "
         "is made at one backbone and every backbone comparison at one "
         "attributor. The two factors are never varied together, and no "
         "decomposition over them is identifiable from this sweep however many "
         "cells it holds, which is why the crossed comparison of "
         "the crossed design was run. Restricted to the "
         + str(len(ARMS)) + " ground-truth arms the coverage is "
         + str(cov_gt.n_audited) + " of " + str(cov_gt.n_product) + ".}",
         "\\label{tab:coverage}",
         "\\footnotesize",
         "\\renewcommand{\\arraystretch}{1.25}",
         "\\begin{tabular}{l" + "c" * len(attrs) + "r}",
         "\\toprule",
         "\\textbf{backbone} & "
         + " & ".join("\\textbf{" + SHORT.get(a, tex(a)) + "}" for a in attrs)
         + " & \\textbf{n} \\\\",
         "\\midrule"]
    for b in cov.backbones:
        have = set(cov.attributors_by_backbone.get(b, []))
        L.append(tex(b) + " & "
                 + " & ".join("\\checkmark" if a in have else "--"
                              for a in attrs)
                 + f" & {len(have)} \\\\")
    ds_per_attr = {a: len({c[0] for c in cov.cells if c[2] == a})
                   for a in attrs}
    L += ["\\midrule",
          "\\textit{datasets} & "
          + " & ".join(str(ds_per_attr[a]) for a in attrs)
          + f" & {len(cov.datasets)} \\\\",
          "\\bottomrule", "\\end{tabular}",
          "\\\\[4pt]\\raggedright\\footnotesize The last row counts the "
          "datasets each attributor was audited on; " + str(len(cov.datasets))
          + " datasets were audited in total.",
          "\\end{table*}"]
    write("tab_coverage.tex", "\n".join(L) + "\n")


# ------------------------------------------------------- selection experiment
def _transport():
    """The cross-backbone attributor analysis, loaded once and cached.

    A separate module rather than an inline computation because the committed
    report and the tests read the same functions: a table that recomputed the
    analysis its own way could disagree with the report beside it and nothing
    would notice.
    """
    import importlib.util as _ilu

    repo = Path(__file__).resolve().parents[2]
    spec = _ilu.spec_from_file_location(
        "_attr_transport", repo / "scripts" / "attributor_transport.py")
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, mod.analyse()


def tab_transport():
    """Tables 6--11 asked on every backbone instead of on GINE alone (R1.3).

    Guarded: a checkout without the two selection roots writes nothing, and
    the prose branches on ``\\ifHasTransport`` rather than referring to a
    table that is not there.
    """
    try:
        mod, R = _transport()
    except Exception as exc:  # noqa: BLE001
        print(f"  tab_transport skipped ({type(exc).__name__}: {exc})")
        return

    P = R["pooled"]["gt_auroc"]
    T = R["transport"]["gt_auroc"]
    W = R["within"]["gt_auroc"]
    CH = R["chance"]["gt_auroc"]
    bbs = P["backbones"]
    n_per = next(iter(next(iter(P["cell"].values())).values()))["n"]

    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{The attributor that localises best is a property "
         "of the backbone, not of the attributor.} Mean ground-truth AUROC "
         "for each of the " + str(len(P["attributors"])) + " attributors "
         "common to all " + str(len(bbs)) + " backbones, over " + str(n_per)
         + " cell runs apiece (" + str(len(D.MOLECULAR_GT)) + " molecular "
         "ground-truth datasets $\\times$ 2 splits $\\times$ 3 seeds); the "
         "same grid for every entry, so columns are comparable. SubgraphX ran "
         "on GINE alone and is excluded rather than compared across unequal "
         "pools. The leader is bold per column. Ranking the attributors on one "
         "backbone and transporting that ranking to another gives mean "
         "Spearman $\\rho=" + nm(T["mean_rho"]) + "$ over " + str(T["n"]) +
         " comparisons, and picks the same leader " + str(T["n_top1_agree"]) +
         " times of " + str(T["n"]) + " (" + f"{T['pct_top1_agree']:.1f}" +
         "\\%), indistinguishable from the " +
         f"{CH['pct_chance']:.1f}" + "\\% expected by choosing at random "
         "among " + str(len(P["attributors"])) + " (exact binomial $p=" +
         f"{CH['p_value']:.3f}" + "$). The control holds the backbone fixed "
         "and varies only the seed: there the leader agrees " +
         str(W["n_top1_agree"]) + " of " + str(W["n"]) + " times (" +
         f"{W['pct_top1_agree']:.1f}" + "\\%, mean $\\rho=" +
         nm(W["mean_rho"]) + "$), so the disagreement across backbones is not "
         "seed noise. Dropping any one attributor leaves both statements "
         "standing (\\S\\ref{sec:limits}).}",
         "\\label{tab:transport}",
         "\\small",
         "\\renewcommand{\\arraystretch}{1.2}",
         "\\begin{tabular}{l" + "r" * len(bbs) + "}",
         "\\toprule",
         "\\textbf{attributor} & "
         + " & ".join("\\textbf{" + tex(b) + "}" for b in bbs) + " \\\\",
         "\\midrule"]
    for at in P["attributors"]:
        cells = []
        for bb in bbs:
            c = P["cell"][at].get(bb)
            if c is None:
                cells.append("---")
                continue
            lead = P["winners"].get(bb, {}).get("best") == at
            cells.append(bold(n(c["mean"]), lead))
        L.append(SHORT.get(at, tex(at)) + " & " + " & ".join(cells) + " \\\\")
    L += ["\\midrule",
          "\\textbf{leader} & "
          + " & ".join(SHORT.get(P["winners"][b]["best"],
                                 tex(P["winners"][b]["best"]))
                       for b in bbs) + " \\\\",
          "\\bottomrule", "\\end{tabular}", "\\end{table*}"]
    write("tab_transport.tex", "\n".join(L) + "\n")


def tab_selection():
    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{Does a faithfulness-only ranking pick the "
         "ground-truth-best attributor?} " + str(len(ARMS)) + " molecular cell "
         "families, each audited on both splits with the same backbone and the "
         "same " + str(len(ATTR_ORDER)) + " attributors, so within "
         "a family only the split changes and the contrast isolates distribution "
         "shift rather than confounding it with a change of dataset. Each row "
         "ranks the attributors by one faithfulness/fidelity metric and asks "
         "whether its top choice is the one the ground truth ranks best. $p$ is a "
         "paired Wilcoxon test on per-molecule GT AUROC between the selected and "
         "the ground-truth-best attributor, over the molecules both audited, and "
         "$q$ its Benjamini--Hochberg adjustment over FAMILYSIZE. $p$ and $q$ "
         "are two-sided; $q_{1}$ is the adjusted one-sided value under the "
         "alternative that the ground-truth-best attributor localises better, "
         "computed from the data rather than by halving $p$, and corrected over "
         "the same family. Because a "
         "paired per-molecule test needs the same molecules on both sides and "
         "the split is a function of the seed, this table is computed within a "
         "single seed rather than across the three. Which seed is not "
         "recorded: the records predate a layout that puts the seed in their "
         "path, so the retained seed was whichever ran last rather than one "
         "chosen (\\S\\ref{sec:limits}). The across-seed spread for "
         "the same cells is supplementary material.}",
         "\\label{tab:selection}",
         "\\small",
         "\\renewcommand{\\arraystretch}{1.3}",
         "\\resizebox{\\textwidth}{!}{%",
         "\\begin{tabular}{llllrlrcrrrr}",
         "\\toprule",
         "\\textbf{cell} & \\textbf{regime} & \\textbf{ranking metric} & "
         "\\textbf{its top pick} & \\textbf{pick GT} & \\textbf{GT-best} & "
         "\\textbf{GT-best} & \\textbf{mismatch} & \\textbf{Wilcoxon $p$} & "
         "\\textbf{$q$} & \\textbf{$q_{1}$} & \\textbf{$\\rho$(faith,GT)} \\\\",
         "\\midrule"]
    names = {"occ_spearman": "occlusion $\\rho$", "fidelity_plus": "Fidelity+",
             "characterization": "characterisation"}

    # Collect every selection test first so the false discovery rate is
    # controlled over the whole family (each cell x split x ranking metric),
    # which is the set a reader draws conclusions from.
    blocks, excluded = [], []
    # The same table computed with the floor switched off, so the caption can
    # report the count both ways. A filter introduced after seeing the data has
    # to show what it removed: reporting only the filtered count asks a reader
    # to take on trust that the removal was not what produced the number.
    unfiltered_tests = 0
    worst_auc = []
    for ds, bb, _arm in ARMS:
        for sp in ("random", "scaffold"):
            raw = D.selection_test(ds, bb, sp, auc_floor=None)
            if raw is not None:
                unfiltered_tests += len(raw["selections"])
                by_seed = raw.get("predictor", {}).get("auc_by_seed") or {}
                if by_seed:
                    worst_auc.append((min(by_seed.values()), ds, bb, sp))
    for ds, bb, _arm in ARMS:
        for sp, label in (("random", "in-distribution"), ("scaffold", "scaffold shift")):
            sel = D.selection_test(ds, bb, sp)
            if sel is None:
                continue
            # A cell whose predictor does not rank above chance is reported,
            # not dropped: a count whose denominator quietly shrank is the
            # failure the guard exists to prevent.
            if sel.get("excluded"):
                excluded.append((ds, bb, sp, sel["excluded"]))
                continue
            blocks.append((ds, bb, sp, label, sel))

    # The caption was written before the exclusions were known, and asserted a
    # test count of len(ARMS) x 2 splits x 3 metrics. Any exclusion makes that
    # literal wrong, and a caption that overstates its own denominator is the
    # same error as a silently shrunken one. Both are corrected from the data.
    n_tests = sum(len(sel["selections"]) for _, _, _, _, sel in blocks)
    # The FDR family is NOT every row. A selection whose pick already IS the
    # ground-truth-best attributor has nothing to compare and carries no
    # p-value, and benjamini_hochberg excludes it from the family size on the
    # stated grounds that a test which could not be computed is not a test that
    # was performed. The q-values printed below were therefore corrected over
    # the tested rows only; the caption used to describe the family as every
    # row, which overstated it and did not match the arithmetic behind its own
    # numbers.
    n_family = sum(1 for _, _, _, _, sel in blocks for x in sel["selections"]
                   if x["paired_gt_pvalue"] is not None
                   and x["paired_gt_pvalue"] == x["paired_gt_pvalue"])
    assert "FAMILYSIZE" in L[2], "the caption's family-size placeholder is gone"
    L[2] = L[2].replace(
        "FAMILYSIZE",
        f"the {n_family} of this table's {n_tests} selections that were tested "
        "at all, a row whose chosen attributor already \\emph{is} the "
        "ground-truth-best one has nothing to compare and carries no $p$, so "
        "it is not in the family")
    assert L[2].endswith("}"), "caption no longer ends where this appends"
    if excluded:
        names_ex = ", ".join(
            f"{ds}/{bb} ({sp}, worst-seed test AUC {info['test_auc']:.3f})"
            for ds, bb, sp, info in excluded)
        L[2] = L[2][:-1] + (
            " Excluded from the table and from the count above: " + names_ex
            + ". A predictor at or below chance does not rank, so ranking "
            "attributors by how well they explain it measures the inversion "
            "rather than the attributors; the exclusion is named here rather "
            "than left to shrink the denominator unannounced.}")

    # State the filter and its effect whether or not it fired. A screen that
    # removes nothing still has to be declared, because a reader cannot
    # otherwise tell a screen that found nothing from one that was never
    # applied -- and this one was added after the data were seen.
    if worst_auc:
        lo, lds, lbb, lsp = min(worst_auc)
        if excluded:
            effect = (f"Without that screen the table would hold "
                      f"{unfiltered_tests} tests instead of {n_tests}.")
        else:
            effect = (f"It removes nothing here: the same {unfiltered_tests} "
                      "tests stand with the screen applied or lifted.")
        L[2] = L[2][:-1] + (
            " \\emph{Post hoc screen.} Cells whose predictor does not rank "
            "above chance are not asked this question, the floor being test "
            "AUC $>$ 0.50 for the \\emph{worst} seed rather than the "
            "across-seed mean, since a mean conceals a single anti-predictive "
            "checkpoint. This screen was added after the runs, in response to "
            "one such checkpoint found elsewhere in the matrix, and is "
            "reported as a post hoc screen rather than a pre-registered "
            "criterion. " + effect + " The weakest predictor among the cells "
            f"below is {tex(lds)}/{lbb} on the {lsp} split at worst-seed test "
            f"AUC {lo:.3f}.}}")

    qs = D.benjamini_hochberg([x["paired_gt_pvalue"]
                               for _, _, _, _, sel in blocks
                               for x in sel["selections"]])
    qi = iter(qs)
    # R2 asked for the test to be one-sided. Rather than tell the reader to
    # halve the two-sided column -- which is only the right transformation when
    # the effect runs the hypothesised way -- the one-sided value is computed
    # and corrected over the same family, and printed beside it.
    q1i = iter(D.benjamini_hochberg([x.get("paired_gt_pvalue_onesided")
                                     for _, _, _, _, sel in blocks
                                     for x in sel["selections"]]))

    first = True
    for ds, bb, sp, label, sel in blocks:
        if not first:
            L.append("\\addlinespace[2pt]")
        first = False
        nmol = max(v["n_mol"] for v in sel["per_attributor"].values())
        cell = tex(ds) + "$\\cdot$" + bb + ", $n$=" + str(nmol)
        for si, x in enumerate(sel["selections"]):
            rho = sel["rank_correlation"][x["faithfulness_metric"]]["rho"]
            L.append(" & ".join([
                cell if si == 0 else "", label if si == 0 else "",
                names[x["faithfulness_metric"]],
                SHORT.get(x["faithfulness_pick"], x["faithfulness_pick"]),
                n(x["faithfulness_pick_gt_auroc"]),
                SHORT.get(x["gt_best"], x["gt_best"]), n(x["gt_best_gt_auroc"]),
                "\\textbf{yes}" if x["mismatch"] else "no",
                pfmt(x["paired_gt_pvalue"]), pfmt(next(qi)),
                pfmt(next(q1i)), n(rho),
            ]) + " \\\\")
    L += ["\\bottomrule", "\\end{tabular}}", "\\end{table*}"]
    write("tab_selection.tex", "\n".join(L) + "\n")


# ------------------------------------------------------------- paired stats
def tab_paired():
    ds, bb = ARM  # the molecular arm; the exact-GT arm is in the repository
    L = ["\\begin{table}[t]", "\\centering",
         "\\caption{\\textbf{Paired attributor comparisons on shared "
         "molecules}, computed from the committed per-molecule records "
         "(Wilcoxon signed-rank on per-molecule occlusion faithfulness, "
         "$\\Delta = A - B$). Same cell family as "
         "Table~\\ref{tab:selection}. $p$ is the raw two-sided Wilcoxon value "
         "and $q$ its Benjamini--Hochberg adjustment, controlling the false "
         "discovery rate over the contrasts within each cell block, which is "
         "the family a reader compares across.}",
         "\\label{tab:paired}",
         "\\footnotesize",
         "\\renewcommand{\\arraystretch}{1.2}",
         "\\begin{tabular}{lrrrr}",
         "\\toprule",
         "\\textbf{A vs.\\ B} & \\textbf{$n$} & \\textbf{median $\\Delta$} & "
         "\\textbf{$p$} & \\textbf{$q$} \\\\",
         "\\midrule"]
    for bi, sp in enumerate(("random", "scaffold")):
        cells = D.attributor_cells(ds, bb, sp)
        attrs = [a for a in ATTR_ORDER if a in cells]
        if len(attrs) < 2:
            continue
        if bi:
            L.append("\\addlinespace[3pt]")
        L.append("\\multicolumn{5}{l}{\\itshape " + tex(ds) + ", " + bb + ", "
                 + sp + " split} \\\\")
        L.append("\\addlinespace[1pt]")
        pairs = []
        for i, a in enumerate(attrs):
            for b in attrs[i + 1:]:
                A, B = D.by_graph(cells[a]), D.by_graph(cells[b])
                shared = sorted(set(A) & set(B))
                w = D.paired_wilcoxon([A[g]["occ_spearman"] for g in shared],
                                      [B[g]["occ_spearman"] for g in shared])
                pairs.append((a, b, w))
        # Control the false discovery rate over the contrasts within this
        # cell, which is the family a reader compares across.
        qs = D.benjamini_hochberg([w["p"] for _, _, w in pairs])
        for (a, b, w), q in zip(pairs, qs):
            L.append(" & ".join([
                f"{SHORT.get(a, a)} vs.\\ {SHORT.get(b, b)}",
                str(w["n"]), n(w["median_delta"]), pfmt(w["p"]), pfmt(q),
            ]) + " \\\\")
    L += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
    write("tab_paired.tex", "\n".join(L) + "\n")


# ------------------------------------------------------------ regime table
def tab_regime():
    pooled: dict[str, list] = {}
    for recs in RECS.values():
        for r in recs:
            pooled.setdefault(r.get("regime", "?"), []).append(r)
    fields = [("occ_spearman", "occlusion $\\rho$"),
              ("gt_auroc", "GT AUROC"),
              ("stability", "stability")]
    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{Reliability stratified by confidence/correctness "
         "regime}, pooled over the "
         + str(sum(len(v) for v in pooled.values()))
         + " per-molecule records this run committed. A molecule is "
         "\\emph{confident-correct} or \\emph{confident-error} when its "
         "temperature-scaled confidence is at least $0.8$, \\emph{borderline} "
         "otherwise. $n$ is given per metric because ground truth exists for "
         "only a minority of molecules. In particular the confident-error "
         "GT mean rests on too few molecules to interpret, and is printed "
         "rather than hidden.}",
         "\\label{tab:regime}",
         "\\footnotesize",
         "\\renewcommand{\\arraystretch}{1.25}",
         "\\begin{tabular}{l" + "rr" * len(fields) + "}",
         "\\toprule",
         "\\textbf{regime} & "
         + " & ".join("\\multicolumn{2}{c}{\\textbf{" + lab + "}}"
                      for _, lab in fields) + " \\\\",
         " & " + " & ".join("\\textit{mean} & \\textit{n}" for _ in fields)
         + " \\\\",
         "\\midrule"]
    for reg in ("confident_correct", "confident_error", "borderline"):
        sub = pooled.get(reg, [])
        cells = []
        for f, _ in fields:
            vals = [r[f] for r in sub
                    if r.get(f) is not None and not math.isnan(r[f])]
            cells += [n(st.mean(vals)) if vals else "---", str(len(vals))]
        L.append(reg.replace("_", "-") + " & " + " & ".join(cells) + " \\\\")
    L += ["\\bottomrule", "\\end{tabular}", "\\end{table*}"]
    write("tab_regime.tex", "\n".join(L) + "\n")


# --------------------------------------------------- molecular classification
def tab_molecular():
    rows = [r for r in CLS if r["gt_auroc"] is None]
    rows.sort(key=lambda r: (r["dataset"], r["backbone"], r["attributor"],
                             r["split"]))
    datasets = sorted({r["dataset"] for r in rows})
    half = len(rows) / 2
    cut, seen = len(datasets), 0
    for i, dsx in enumerate(datasets):
        seen += sum(1 for r in rows if r["dataset"] == dsx)
        if seen >= half:
            cut = i + 1
            break
    # 56 rows do not fit one rotated page at a legible size; split on a
    # dataset boundary near the halfway row so each part is readable.
    parts = [datasets[:cut], datasets[cut:]]
    blocks: dict[str, list] = {}
    for r in rows:
        blocks.setdefault(r["dataset"], []).append(r)
    best_occ = {id(max(v, key=lambda r: (r["occ_spearman"] is not None,
                                         r["occ_spearman"])))
                for v in blocks.values() if len(v) > 1}
    head = ("\\textbf{Molecular classification cells (no node-level ground "
            "truth available)")
    tail = (".} Every committed classification cell on a real molecular "
            "dataset. The ground-truth localisation column does not exist for "
            "these datasets, since no per-atom labels are published, so only "
            "model-side reliability can be measured, which is the gap the "
            "Tier-1 cells are needed to close. \\emph{charact.} is the "
            "GraphFramEx characterisation score and \\emph{unfaith.} the "
            "PyG/DIG unfaithfulness metric, computed on the same molecules"
            + ("; both are blank for carried rows (\\textsuperscript{c}), whose "
               "per-molecule records this run did not regenerate"
               if any(r.get("provenance") == "carried" for r in rows) else "")
            + ". Bold marks the "
            "highest occlusion $\\rho$ per dataset (emphasis only).}")
    for pi, part in enumerate(parts):
        sub = [r for r in rows if r["dataset"] in part]
        suffix = "" if len(parts) == 1 else f", part {pi + 1} of {len(parts)}"
        # A continued part repeats the number, not the whole caption.
        cap = (head + suffix + tail if pi == 0 else
               head + suffix + ".} Columns and conventions as in the first "
               "part of this table.}")
        L = ["\\begin{sidewaystable*}[p]"]
        # One table split over several floats because the rows do not fit on a
        # page; \ContinuedFloat keeps them under a single table number. See
        # tab_tier1 for the same treatment and the reason.
        if pi:
            L.append("\\ContinuedFloat")
        L += ["\\centering",
             "\\captionsetup{width=\\rotmaxw}",
             "\\caption{" + cap,
             "\\label{tab:molecular" + ("" if pi == 0 else chr(97 + pi)) + "}",
             "\\renewcommand{\\arraystretch}{1.15}",
             # Constrain BOTH dimensions. A rotated float has at most
             # \\textheight of width and \\textwidth of height; a width-only
             # \\resizebox scales a tall table *up* and runs it off the page.
             "\\adjustbox{max width=\\rotmaxw,max totalheight=\\rotmaxh}{%",
             "\\begin{tabular}{lllcrrrrrrrrrrrr}",
             "\\toprule",
             "\\textbf{dataset} & \\textbf{backbone} & \\textbf{attributor} & "
             "\\textbf{split} & \\textbf{$n$} & \\textbf{acc} & \\textbf{AUC} & "
             "\\textbf{ECE} & \\textbf{motif top-1} & \\textbf{occ.\\ $\\rho$} & "
             "\\textbf{occ.\\ top-1} & \\textbf{Fid+} & \\textbf{Fid--} & "
             "\\textbf{stab.} & \\textbf{charact.} & \\textbf{unfaith.} \\\\",
             "\\midrule"]
        prev = None
        for r in sub:
            b = bench_of(r)
            if prev is not None and r["dataset"] != prev:
                L.append("\\addlinespace[2pt]")
            prev = r["dataset"]
            L.append(" & ".join([
                tex(r["dataset"]) + prov_mark(r), r["backbone"],
                SHORT.get(r["attributor"], r["attributor"]), r["split"],
                f"{int(r['n_mol'])}", n(r["acc"]), n(r["auc"]), n(r["ece"]),
                n(r["motif_top1"]), bold(n(r["occ_spearman"]), id(r) in best_occ),
                n(r["occ_top1"]), n(r["fid+"]), n(r["fid-"]),
                n(b.get("stability")), n(b.get("characterization")),
                n(b.get("unfaithfulness")),
            ]) + " \\\\")
        L += ["\\bottomrule", "\\end{tabular}}", "\\end{sidewaystable*}"]
        name = "tab_molecular.tex" if len(parts) == 1 else f"tab_molecular_{pi + 1}.tex"
        write(name, "\n".join(L) + "\n")


# -------------------------------------------------------------- regression
def tab_regression():
    rows = sorted(REG, key=lambda r: (r["dataset"], r["backbone"],
                                      r["attributor"], r["split"]))
    vals = [r for r in REG if r["occ_spearman"] is not None]
    neg = [r for r in vals if r["occ_spearman"] < 0]
    # The caption used to be written for the case where some cells run
    # negative. With none of them negative it read "In 0 of the 12 cells the
    # agreement is negative" and then named five cells, which a reader can
    # only take as a contradiction -- and the five were the DISTINCT
    # dataset-backbone pairs behind the twelve cells, so the counts did not
    # reconcile either. Both halves are now derived from what actually holds.
    def _pairs(rs):
        return sorted({f"{tex(r['dataset'])}$\\cdot${r['backbone']}"
                       for r in rs})

    if neg:
        verdict = ("In " + str(len(neg)) + " of the " + str(len(vals))
                   + " committed regression cells the attribution--occlusion "
                   "agreement is \\emph{negative}: the atoms an attributor "
                   "ranks highest are not the atoms whose removal moves the "
                   "prediction most, on "
                   + ", ".join(_pairs(neg)) + ". ")
    else:
        verdict = ("All " + str(len(vals)) + " committed regression cells run "
                   "\\emph{positive}: on none of them do the atoms an "
                   "attributor ranks highest fail to be the atoms whose "
                   "removal moves the prediction most. Those cells span "
                   + str(len(_pairs(vals))) + " dataset--backbone pairs ("
                   + ", ".join(_pairs(vals)) + "), each audited with several "
                   "attributors. ")
    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{Molecular regression cells.} Occlusion "
         "faithfulness is computed in output space (predicted-value shift) "
         "rather than probability space. " + verdict + "Note "
         "the Fidelity$\\pm$ columns leave the $[-1,1]$ range a probability-space "
         "fidelity would occupy (up to " + n(max(r["fid+"] for r in REG
                                                 if r["fid+"] is not None), 2)
         + "), which is why we report but do not interpret their sign. Bold "
         "marks the highest occlusion $\\rho$ per dataset (emphasis only). "
         "PGExplainer is classification-only and therefore absent by "
         "construction.}",
         "\\label{tab:regression}",
         "\\small",
         "\\renewcommand{\\arraystretch}{1.3}",
         "\\resizebox{\\textwidth}{!}{%",
         "\\begin{tabular}{lllcrrrrrrrrr}",
         "\\toprule",
         "\\textbf{dataset} & \\textbf{backbone} & \\textbf{attributor} & "
         "\\textbf{split} & \\textbf{$n$} & \\textbf{RMSE} & \\textbf{MAE} & "
         "\\textbf{$R^2$} & \\textbf{motif top-1} & \\textbf{occ.\\ $\\rho$} & "
         "\\textbf{occ.\\ top-1} & \\textbf{Fid+} & \\textbf{stab.} \\\\",
         "\\midrule"]
    blocks: dict[str, list] = {}
    for r in rows:
        blocks.setdefault(r["dataset"], []).append(r)
    best = {id(max(v, key=lambda r: r["occ_spearman"]))
            for v in blocks.values() if len(v) > 1}
    prev = None
    for r in rows:
        b = bench_of(r)
        if prev is not None and r["dataset"] != prev:
            L.append("\\addlinespace[2pt]")
        prev = r["dataset"]
        L.append(" & ".join([
            tex(r["dataset"]) + prov_mark(r), r["backbone"],
            SHORT.get(r["attributor"], r["attributor"]), r["split"],
            f"{int(r['n_mol'])}", n(r["rmse"]), n(r["mae"]), n(r["r2"]),
            n(r["motif_top1"]), bold(n(r["occ_spearman"]), id(r) in best),
            n(r["occ_top1"]), n(r["fid+"], 2), n(b.get("stability")),
        ]) + " \\\\")
    L += ["\\bottomrule", "\\end{tabular}}", "\\end{table*}"]
    write("tab_regression.tex", "\n".join(L) + "\n")


# ------------------------------------------------------------- related work
def tab_related():
    txt = (D.REPO / "paper" / "RELATED_WORK.md").read_text()
    header, rows = None, []
    for h, rws in D._md_tables(txt):
        if "Capability" in h[0]:
            header, rows = h, rws
            break
    if header is None:
        raise KeyError("no capability matrix in RELATED_WORK.md")

    def mark(c):
        c = c.strip().replace("**", "")
        c = c.replace("✓", "\\ding{51}").replace("✗", "\\ding{55}")
        return tex(c.replace("~", "$\\sim$"))

    L = ["\\begin{table*}[t]", "\\centering",
         "\\caption{\\textbf{Where MolSanity sits relative to existing "
         "evaluation frameworks.} \\ding{51}~$=$ core capability, "
         "$\\sim$~$=$ partial or possible but not central, \\ding{55}~$=$ not a "
         "focus. The contribution is the combination, not any single row: "
         "ground-truth validation and faithfulness both exist elsewhere, but "
         "not jointly with cross-checkpoint stability, calibration linkage and "
         "shift stratification over a motif-native decomposition.}",
         "\\label{tab:related}",
         "\\small",
         "\\renewcommand{\\arraystretch}{1.3}",
         "\\resizebox{\\textwidth}{!}{%",
         "\\begin{tabular}{l" + "c" * (len(header) - 1) + "}",
         "\\toprule",
         " & ".join(f"\\textbf{{{tex(h.replace('**', ''))}}}" for h in header)
         + " \\\\", "\\midrule"]
    for r in rows:
        if len(r) != len(header):
            continue
        L.append(" & ".join([tex(r[0].replace("**", ""))]
                            + [mark(c) for c in r[1:]]) + " \\\\")
    L += ["\\bottomrule", "\\end{tabular}}", "\\end{table*}"]
    write("tab_related.tex", "\n".join(L) + "\n")


def tab_mage():
    """The MAGE comparison table, reported in the Supporting Information.

    Written from the same artifact the macros read. The caption's point is not
    MAGE's rank but that a model-blind rule tops the benchmark, which by this
    paper's own protocol makes every ordering in the table uninterpretable as
    evidence about explanation quality.
    """
    import json as _json
    import statistics as _st
    src = D.REPO / "results" / "mage_benchmark.json"
    if not src.exists():
        return
    blob = _json.loads(src.read_text())
    cells = blob.get("cells") or []
    if not cells:
        return

    by = {}
    for c in cells:
        by.setdefault(c["attributor"], []).append(c)
    BLIND = {"RingMembership", "Degree", "Random"}
    rows = []
    for a, cs in by.items():
        ms = [c["gt_auroc_mean"] for c in cs]
        rows.append((a, _st.mean(ms), min(ms), max(ms),
                     _st.mean([c["seconds_per_molecule"] for c in cs]),
                     a in BLIND))
    rows.sort(key=lambda r: -r[1])

    L = [r"\begin{table}[t]", r"\centering",
         r"\caption{\textbf{MAGE scored against the attributor pool.} Mean "
         r"ground-truth localisation AUROC over the \mageNBackbones{} "
         r"backbones, the range across them, and the mean cost per molecule. "
         r"\mageNEligible{} held-out molecules of \mageDataset{}, "
         r"\mageSplit{} split. Rules marked $b$ never consult the model. "
         r"\mageBlindBest{} reaches \mageBlindBestAuroc{} without reading "
         r"the model, so this benchmark fails check four of the suitability "
         r"protocol and no ordering here, MAGE's included, is evidence about "
         r"explanation quality.}",
         r"\label{tab:mage}", r"\small",
         r"\begin{tabular}{lrrr}", r"\toprule",
         r"\textbf{Attributor} & \textbf{Mean GT AUROC} & \textbf{Range} & "
         r"\textbf{s/molecule} \\", r"\midrule"]
    for a, mean, lo, hi, sec, blind in rows:
        nm = tex(SHORT.get(a, a)) + (r"\,$^{b}$" if blind else "")
        L.append(f"{nm} & {mean:.3f} & {lo:.3f}--{hi:.3f} & {sec:.2f} "
                 + r"\\")
    L += [r"\bottomrule", r"\end{tabular}",
          r"\\[2pt]{\footnotesize $^{b}$ model-blind rule.}",
          r"\end{table}"]
    write("tab_mage.tex", "\n".join(L) + "\n")


if __name__ == "__main__":
    print("Generating LaTeX tables and macros from results/ …")
    macros()
    tab_related()
    tab_mage()
    tab_ledger()
    tab_coverage()
    tab_sensitivity()
    tab_crossed()
    tab_direction()
    tab_signed()
    tab_tier1()
    tab_selection()
    tab_transport()
    tab_paired()
    tab_regime()
    tab_molecular()
    tab_regression()
    print("done.")
