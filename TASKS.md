# TASKS.md — MolSanity task tracker

Status legend: `[ ]` todo · `[~]` in progress · `[x]` done · `[!]` blocked

> `RESULTS.md` holds only validated numbers. This file holds everything
> unfinished. Update continuously.

## AFTER MOLSANITY IS SUBMITTED — do this next

- [ ] **Submit the Correction to the published M-JEPA paper.** Deliberately
      deferred until MolSanity is out of the door, at the author's request
      (2026-12-17). It is a *different* paper and a *different* repository, so
      it will not surface on its own: M-JEPA, J. Chem. Inf. Model.,
      [10.1021/acs.jcim.6c00828](https://doi.org/10.1021/acs.jcim.6c00828).

      The draft is written and pushed —
      `karthik-iyer-au/M-JEPA`, branch `claude/checkpoint-archive-proof`,
      `reports/wandb_record/CORRECTION_DRAFT.md`.

      In one line: Table 2's rows were taken from two different repeats of the
      locked run while the abstract and all statistics came from a third, so
      the table does not average to the abstract's numbers. Four changes —
      replace Table 2, ROC-AUC improved assays `11/12` → `12/12` in three
      places and in Table S13, and move the largest-gain sentence from
      NR-PPAR-γ (+0.21, an artifact) to NR-AR-LBD (+0.19). The analysis itself
      is sound: Table S13 and the abstract both recompute exactly. The
      correction *strengthens* the central claim. No retraining is needed.

      Still open when it was parked: whether to reformat the draft as an ACS
      Correction submission.

## PAPER EDITS PENDING — the running list

Everything found during the sweeps that changes what the manuscript may claim.
Read this before `make -C paper`. Ordered by how much damage it does if missed.

### The PDF is rebuilt — 2026-12-14

`paper/main.pdf` had been stale for fourteen commits: no LaTeX engine was
installed in the dev container, so `make -C paper pdf` could not run and every
prose change since `a085a4d` existed only in the sources. Fixed by installing
`texlive-latex-{base,recommended,extra}`, `texlive-fonts-recommended` and
`texlive-science`, and rebuilding with `XELATEX=pdflatex make -C paper pdf`
(XeTeX is not installed; the preamble supports both engines). Two defects the
rebuild exposed, both now fixed and both covered by a test or a check:

- `\cite{schlichtkrull2021}` — the GraphMask reference, carrying the whole
  adversarial-case paragraph — had **no `\bibitem` at all** and was shipping as
  "[?]". Added, and `tests/test_paper_checks.py` now fails on any `\cite` with
  no matching `\bibitem`, because LaTeX reports this only as a warning.
- Under pdfTeX the sans and typewriter families resolved to the T1 EC fonts,
  which have no Type 1 build, so `figs/check_fonts.py` found 4 bitmap Type 3
  font objects — the thing arXiv and several publisher compile services
  reject. `\sfdefault`/`\ttdefault` now point at Latin Modern in the pdfTeX
  branch; the PDF is 45 pages, 128 font objects, all embedded, no Type 3, and
  `check_macros` reports no undefined control sequences and LaTeX no warnings.

### Claims that changed with the corrected split — DONE 2026-08-03

The 3 August re-run inverted or weakened four claims the manuscript made. All
four are now rewritten from the regenerated macros and cross-checked against
`results/BENCHMARK_GT.json` and `results/RATIONALE_USE.md`.

- [x] **"Faithfulness and correctness invert under shift" was too strong.**
      Faithfulness rankings mismatch the ground truth *in-distribution too*
      (3 of 3 metrics). The claim is now a collapse in rank correlation
      (occlusion +0.143 -> -0.643; mean over metrics +0.20 -> -0.24), stated as
      such in the abstract and the contribution list.
- [x] **"The attributor ordering does not survive the split" was backwards.**
      It largely does: rho = 0.821 on MUTAG, 0.964 on MolMotif. The *backbone*
      ordering is what does not survive (rho = 0.100). Rewritten to separate
      what shift breaks from what it leaves alone, and the MolFaith positioning
      now turns on "stability of a proxy is not validity of a proxy".
- [x] **"Ground-truth localisation falls below chance on confidently-wrong
      predictions" was false.** It is 0.612, above chance, down from 0.787 on
      confident-correct. The stronger honest version replaced it: localisation
      degrades exactly there, while occlusion faithfulness *improves*
      (0.170 -> 0.443) and stability does not worsen (0.787 -> 0.825). Both
      cheap proxies point away from the failure.
- [x] **"The calibration link reverses sign when pooled" was false.** It
      attenuates, +0.160 per-cell median to +0.037 pooled. Still a Simpson
      trap, no longer a sign flip.

### Scope corrections — DONE 2026-08-03

- [x] **SynthMotifs, BA-2Motifs and ShapeGGen are out of the shift contrast.**
      Not molecules, so no Bemis-Murcko scaffold; the splitter reports
      `frac_grouped = 0.000, degenerate = True`. `ARMS` in `make_tables.py` no
      longer includes SynthMotifs, and the molgrid caption says explicitly that
      SynthMotifs is a structural illustration only.
- [x] **MolMotif replaces it as the second arm, and cannot adjudicate.**
      Molecular and exactly labelled, but saturated: top attributors at GT AUROC
      0.99-1.00, so ranking among them is noise around a ceiling, and its
      faithfulness-truth correlation is negative in *both* regimes. Reported as
      a probe that the audit works, not as a second shift contrast.
- [x] **The shift contrast rests on MUTAG alone**, n=53 per arm, proxy ground
      truth. Stated in the abstract and Limitations, not buried.
- [x] **SubgraphX was missing from every paper-side attributor map** (SHORT,
      ATTR_ORDER, tags, ATTRIBUTOR_COLOR, ATTRIBUTOR_MARKER), so `make tables`
      crashed once it entered the selection test. Added, with `#000000` (the
      eighth Okabe-Ito colour) and marker `v`.
- [x] **The Faber objection now has a section** (`sec:rationale`) rather than
      only a citation. 6,257 molecules carry a rationale the model does not use
      against 4,565 that it does; of the latter, **722** (0.158) still receive an
      anti-aligned attribution. Macros recompute the partition from the records
      with the same rule as `molsanity/audit/rationale.py`, so the paper and the
      report cannot drift.

### Still open

- [x] **ShapeGGen's scaffold cells now run rather than crash**, producing a
      degenerate partition flagged as such. **Verified 2026-12-17**: the body
      states twice that SynthMotifs, BA-2Motifs and ShapeGGen take no part in
      the shift contrast because a Bemis-Murcko scaffold is undefined for
      non-molecules (sec:limits and the BA-2Motifs paragraph), and the pooled
      analysis is scoped to the molecular arms by macro. No table implies
      otherwise.
- [x] **Re-decide whether the flagship table should be single-seed.**
      The premise was stale: `tab:tier1` is **not** single-seed. All 142
      ground-truth rows carry `n_seeds = 3` and an across-seed sd for every
      metric; `BENCHMARK_GT.md` reporting seed 0 is a property of that
      artifact, not of the table the paper prints.

      The real defect was the other way round. The table bolds a leader in
      every dataset x split block, and the spread was nowhere beside it — so
      the flagship table read as a ranking of attributors while
      §sec:crossed spends itself arguing that no such ranking is stable.
      Measured: on **14 of 16** blocks on GT AUROC and **12 of 16** on
      occlusion rho, the bolded leader is ahead of its runner-up by less than
      the larger of their two across-seed standard deviations, and one block
      is an exact tie broken arbitrarily by `max`. Those values now carry a
      dagger; the caption states the seed count, points at Supporting
      Information file 3 for the per-seed spread, and quotes both counts from
      generated macros.

      One prose claim went with it: §Results said GNNExplainer "the ground
      truth ranks best" on the MUTAG scaffold block, a lead of 0.207 against
      an across-seed sd of 0.231. Rewritten to say the lead is inside the
      noise, and to rest the inversion on the group of three rather than on
      that one ordering, which is what the data supports.

      `tier1_rows()` computes the bolding and the ties once, so the caption's
      counts and the daggers cannot drift apart. Two tests, mutation-checked.

### Reproducibility statement — WRITTEN, verified 2026-12-17

All four are in `body.tex` under "Device policy", macro-driven where they
quote a number. Left here as a record of what the section must keep saying.

- [x] **Attribution runs on CPU.** The worker pool forks, and CUDA cannot
      survive fork, so the audit loop is CPU-only while training uses the GPU.
- [x] **GNNExplainer is device-sensitive at the third decimal.** IG, Saliency,
      GuidedBackprop and InputXGradient were bit-identical GPU vs CPU;
      GNNExplainer moved 0.003-0.012 because it fits a mask with Adam over ~100
      steps. A reader reproducing on GPU will not match it beyond two decimals.
- [x] **Parallel equals serial.** Verified field-by-field over full records, so
      a reader may trade cores for time freely. Worth one sentence: it is the
      kind of claim reviewers assume is untested.
- [x] **SubgraphX seeding was a real defect, now fixed.** DIG draws from
      `np.random`, which `torch.manual_seed` never reset, so results depended on
      how many molecules preceded them. Seeding per molecule made it
      order-independent and resume-safe.

### Compute paragraph — WRITTEN, verified 2026-12-17

In `body.tex` under "Cost", every figure from a macro read out of the run log.
It also distinguishes the measured resumed-run cost from the estimated cold
cost and labels the estimate as one.

- [x] Reproduction cost: cell-runs, wall clock, hardware,
      derivable from the log timestamps rather than hand-typed.
- [x] **The cost asymmetry is a finding, not filler.** SubgraphX measured at
      23.67 s per molecule on 12 workers (~79 min per 200-molecule cell) against
      0.01-0.07 s for the gradient family — two to three orders of magnitude.
      Compute cost is a hidden selection pressure on which attributors get
      benchmarked at all, and it biases the literature toward cheap ones. Our
      own first instinct was to cap SubgraphX's n, which would have introduced
      exactly the small-n weakness the field criticises.
- [x] Do **not** write a "future compute directions" roadmap. (Checked: there
      is none.) Anything genuinely
      compute-limited belongs in Limitations, phrased as a limitation.

### Positioning

- [ ] **MolFaith is prior art** (Hiltscher, Bianciotto, Grisoni; chemRxiv,
      27 Jan 2026): 8 methods, 2 representations, 5 architectures, ~14,000
      molecules, faithfulness only. Already cited with its exact scope and the
      concession that it is larger on that axis. Keep the distinction explicit
      in the abstract: their finding is that *faithfulness* ordering is stable
      across **architectures**; ours is that *correctness* ordering is unstable
      across **splits**. Not a contradiction, but a reviewer will land on it.
- [x] ~~Target venue: Journal of Cheminformatics, "AI and XAI in Drug
      Discovery" collection, deadline 13 January 2027.~~ **Superseded.** The
      manuscript was rejected there on 2026-12-12. The target is now JCIM, an
      ACS journal with no such collection and no deadline attached to this
      submission. The APC question moves with it: ACS's licence and open-access
      options are **not established** from its author guidelines (see
      `paper/SUBMISSION.md`), so whether a waiver or a read-and-publish
      agreement applies has to be checked against ACS's own pages, not
      Springer Nature's.

### Done this session

- [x] `LICENSE` (MIT) added; `THIRD_PARTY_LICENSES.md` records that DIG is
      GPL-3.0, not vendored, and optional.
- [x] n=200 for every attributor, SubgraphX included — the small-n criticism is
      answered rather than traded away.
- [x] Across-seed variance added to the related-work capability matrix; none of
      GraphXAI, GraphFramEx, DIG or MolFaith reports it.

## Cost of the strengthened sweep

`configs/full.yaml` is now **58 cells x 2 splits x 3 seeds = 348 cell-runs**, up
from 88, and SubgraphX runs a Monte-Carlo tree search per molecule. If that
budget is not available, run `configs/groundtruth.yaml` instead: **36 cells,
216 cell-runs**, covering every dataset on which attribution *correctness* can
be measured at all. That is where the selection experiment, the seed variance
and the shift contrast live; the no-ground-truth molecular cells only ever
contributed the faithfulness axis.

## Next sweep — what a re-run must pick up

Four code changes landed after the committed `full.yaml` run
(`20260730-184508`). None of them changed a published number; all of them
change what the *next* run produces. Re-run `python -m molsanity.run_all
--config configs/full.yaml` to collect them.

- [ ] **BA-2Motifs becomes a third exact-ground-truth arm.** Node labels are now
      recovered from the release's node ordering and structurally verified.
      `configs/full.yaml` gives it the full attributor sweep. The selection
      experiment can then be replicated on a second exact-GT dataset, which is
      the single biggest strengthening available to the paper.
- [ ] **SubgraphX populates the perturbation family.** Needs
      `pip install -e ".[subgraphx]"`; `torch_sparse`/`torch_scatter` build from
      source and take roughly 15 minutes. SubgraphX runs a Monte-Carlo tree
      search per molecule and is by far the most expensive attributor in the
      sweep — budget for it (`sgx_rollouts`, `sgx_max_nodes`).
- [ ] **Regression faithfulness gets recomputed under the corrected operator.**
      The current regression numbers are withdrawn from interpretation. After
      the re-run, either restore the regression faithfulness claim or state the
      corrected finding.
- [ ] **MolMotif gives a molecular AND exactly-labelled arm.** 906 balanced
      BBBP molecules whose label is presence of an aromatic halogen, mask = the
      matched atoms grown by one bond. Removes the proxy objection outright on
      one arm.
- [ ] **The rationale-use test runs on every ground-truth molecule.** Reports
      whether the model actually reads the ground-truth substructure, so the
      central finding can be restated on the subset where the Faber objection
      provably does not apply.
- [ ] **ShapeGGen closes the grid.** The 2 skipped cells in the 86/88 tally
      were both ShapeGGen. It is now wired as graph classification by taking
      each labelled node's k-hop enclosing subgraph, which is where a node's
      explanation lives, giving ~164 instances with exact node ground truth.
      Needs GraphXAI from a source checkout plus `ipdb`; its published wheel
      omits the subpackages.
- [ ] **Three seeds instead of one.** `seeds: [0, 1, 2]`. `SEED_VARIANCE.md`
      reports the across-seed mean and sd per cell. Read it against the effect
      sizes in RESULTS.md: an effect smaller than the spread is not evidence.
- [ ] **Bigger ground-truth arms.** The test fold went 0.1 -> 0.3 and
      SynthMotifs 200 -> 1000 graphs, so n per arm goes from 20 to roughly 56
      (MUTAG), 200 (SynthMotifs, capped), 200 (BA-2Motifs) and 49 (ShapeGGen).
      This retrains every model, so every number moves.
- [ ] **Occlusion measured under two counterfactuals.** Each record now also
      carries `occ_spearman_imputed`, computed with removed nodes set to the
      training-set mean feature vector instead of zero. The gap between the two
      bounds how much of a faithfulness score is an off-manifold artefact.
- [ ] **The 38 carried rows become current.** They survive from an earlier
      reduced-budget run because those cells failed in an older sweep; the GPU
      defects behind that are fixed, so a clean re-run should retire the
      `carried` provenance class entirely.

After the sweep: `cd paper && make` regenerates every figure, table and inline
number, then re-read the withdrawn regression paragraph and the two BA-2Motifs
paragraphs in `body.tex`, which are written for the pre-fix state.

## After the sweep — analyses that need its output

- [ ] **Read `ABSTENTION.md` first.** If a signal shows positive lift, the paper
      gains an actionable rule ("keep the top X% by <signal>") and answers the
      "no practical utility" criticism. If no signal works, that is a reportable
      negative and the Discussion should say so plainly rather than hedging.
- [ ] **Read `RATIONALE_USE.md`.** `n_anti_aligned_despite_model_using_it` is
      the number that answers Faber et al. Promote it into the Results if it is
      non-trivial; it converts the strongest reviewer objection from a framing
      argument into a statistic.
- [ ] **Restate the headline on the MolMotif arm.** It is the only arm that is
      both molecular and exactly labelled, so if the inversion replicates there
      it should lead, with MUTAG demoted to a supporting proxy result.

## Validity gate — built 2026-12-19, follow-ups open

Built: `scripts/validity_gate.py`, `tests/test_validity_gate.py` (33 tests),
report at `results/VALIDITY_GATE.md`, summarised in `RESULTS.md`. It reuses the
package rule (`rationale_reliance > 0.5`, `molsanity/audit/rationale.py`) rather
than inventing a threshold, and a test fails if the two ever drift apart.

Measured and committed:

- The occlusion operator is **inert on BA-2Motifs and ShapeGGen** (mean total
  movement 0.034 and 0.011, against 0.34–1.07 elsewhere). No survival claim is
  made for them, and they are excluded from every total.
- **53.7% of 5,031 (model, molecule) pairs survive** on the other six.
  MUTAG 8.6% — still rankable, but on 48 molecules rather than 555.
  MolMotifHard loses its random-split group; nothing else loses a group.
- **Backbone, same 903 molecules**: AttentiveFP 63.7%, GCN 58.6%, GINE 51.5%,
  MPNN 40.3%, GAT 37.0%; exact McNemar on the extremes 245 against 4,
  p = 3.5e-67. **But that pooled order is an aggregation artefact**: within
  each benchmark three different backbones lead, and the per-benchmark
  rankings are uncorrelated (mean pairwise Spearman rho = -0.017). Survival
  for a given (model, benchmark) pair runs 0% to 99%.
- Gated selection cost 0.295 → 0.169 over 11 cells, p = 0.219. Suggestive only.
- **53.7% of 5,031 molecules survive: 2,703 pass, 2,328 fail.** The gate and
  `paper/figs/make_tables.py` now agree exactly on those three numbers, which
  they did not before (the paper counted 7,524/8,085 molecule-*scores* and
  called them molecules, and included the two inert datasets).

Found while checking the gate's own premises, 2026-12-19:

- **The paper's Faber partition was counting the wrong unit and the wrong
  molecules.** Corrected to 2,703 molecules that carry a rationale the model
  reads against 2,328 that do not, over 12,509 attribution records, with the
  two inert datasets excluded. Mean GT AUROC 0.787 against 0.697 (was 0.781 /
  0.719); the headline fraction of anti-aligned attributions despite model use
  is 0.184 (was 0.185), now stated over the 7,166 records it is computed on.
  The direction of every claim survived; the counts and the prose did not, and
  `paper/body.tex` had to stop saying the objection "applies to more molecules
  than it does not" — it applies to 46%.
- **Two arms were not comparing the same thing.** `Benzene / GINE / random`
  PGExplainer and `FluorideCarbonyl / GINE / random` SubgraphX each audited a
  different 200-molecule sample (55 shared) and, on the shared molecules, a
  different predictor (20 and 1 class differences). See `RESULTS.md`.

- [~] **Re-run the two non-comparable cells** under the frozen predictor and
      the shared sample: `Benzene__GINE__PGExplainer__random` and
      `FluorideCarbonyl__GINE__SubgraphX__random`. Until then their rows are
      marked in Table 1 and excluded from its bolded comparison, which is a
      disclosure, not a fix.
      *The computation is done.* The selection re-run completed on 2026-12-19
      (210/210 arms, zero errors) and landed at `results/artifacts/selection/`.
      Both cells have clean three-seed replacements: each agrees with its block
      exactly at all three seeds — 200 of 200 molecules shared, zero class and
      zero confidence differences, maximum gap 0.00e+00. **What remains is only
      a decision**: whether Table 1 quotes the re-run's records for those two
      cells (clean, but a different seed set from the rest of the table) or
      keeps the marked rows and cites the re-run as the check. Do not mix: a
      table with two cells from a different sweep and no note would be the same
      category of defect this gate exists to catch. **For the user to decide.**
- [x] **Point the consensus check at every arm, not just the tier-1 records.**
      Done 2026-12-19: `molsanity/audit/consensus_gate.py` checks both
      preconditions of a block comparison — same molecules (in both directions,
      so a *missing* molecule counts too) and same predictor — over any records
      root, keyed by (dataset, backbone, split, seed). `run_all` runs it at the
      end of every sweep and writes `CONSENSUS_GATE.md`; `make consensus-gate
      ROOT=<root>` runs it against a root produced elsewhere and exits non-zero
      on a failure. Over every committed root: 324 arms, 54 families, exactly
      the 2 known arms flagged as published, and the 8 pre-repair GraphMask arms
      cleared by the `gm_revalidation` overlay — the repair claim checked by a
      third implementation. The in-flight selection re-run is clean at 206 arms.
      Census and threshold headroom in `RESULTS.md`; 27 tests in
      `tests/test_consensus_gate.py`.
      `scripts/land_arm.py` now **refuses to land** a run with an uncomparable
      arm (exit 3, `--uncomparable` to override, separate from `--force`), which
      is the last point before every downstream table reads the records. A
      two-arm family is compared pairwise and a disagreement there blocks the
      landing too, even though the gate cannot say which of the two is wrong.
      One hole closed while writing it: a regression cell records
      `confidence: NaN`, which is not `None`, so NaN survived the null check and
      two such arms were silently recorded as agreeing about a model neither
      reported. NaN is now treated as absent on both code paths, and a `pred`
      that never varies is not accepted as evidence of agreement.

- [x] **Re-run the selection arm per seed.** Done 2026-12-19. All 210 arms (70
      cells × 3 seeds), zero errors, comparability gate clean, landed at
      `results/artifacts/selection/` as the eighth census root. Analysed per
      checkpoint by `scripts/selection_rerun.py` (21 tests,
      `results/SELECTION_RERUN.md`, `make selection-rerun`). No published number
      moves: `msdata` reads `results/artifacts/audit` only, and this root is
      separate on purpose.

## The restructure, decided 2026-12-19

The author chose the four-beat arc below and authorised the compute to support
it. Beats 1-3 are measured; **beat 4 is the open one**, and the run that closes
it is in flight.

1. **The scoring used to judge attributions is flawed --- but not because the
   faithfulness metric is invalid. Because the answer key is poor.** This is the
   thesis, and it is the inversion the paper now leads with.
2. **To establish that, train a model and ask whether it reads the key.** The
   rationale-use test (`molsanity/audit/rationale.py`, `reliance > 0.5`) is the
   instrument. 53.7% of 5,031 molecules survive; MUTAG 8.6%. Half of every
   balanced binary dataset has no computable key at all, because a
   negative-class molecule's key is empty.
3. **Train several models and each gives a different answer; they fail the
   reliability checks.** Two scales, both measured: across *architectures*
   validity runs 0%-99% with per-benchmark rankings uncorrelated (mean pairwise
   Spearman rho = -0.017); across *seeds of one architecture* the selection
   verdict never repeats (0 of 10 families agree, only 2 of 10 agree on which
   attributor the ground truth ranks best).
4. **So gate to the molecules whose key the model demonstrably reads, and the
   answer becomes reproducible.** Measured on the GINE re-run, paired over the
   same 8 families: ground-truth stability 2/8 -> 6/8, 5 families improved and
   1 worsened. **Exact McNemar p = 0.219 --- the direction is strong and the
   power is absent**, because families are (dataset x backbone x split) and one
   backbone caps the design at 10.

- [x] **Beat 4 is closed, and it closed the wrong way. 2026-12-20 02:45.**
      The extension landed: `results/artifacts/selection_backbones/`, 720
      cell-runs, **0 failed cells**, comparability gate passing over 120
      families of 6 arms with 0 flagged and 0 disagreeing pairs. It does not
      reproduce the GINE direction, it reverses it: over 29 paired families
      gating moves stability from 15 to 13, **0 improved and 2 worsened**,
      exact McNemar *p* = 0.500, against 2 -> 6 with 5 improved and *p* = 0.219
      on GINE. The backbone sets are disjoint, so this is not a failed
      replication of the same cells but the absence of the effect on every
      other backbone tested. Pool invariance also fails here (`invariant:
      False`) where it held on GINE. Numbers in `RESULTS.md`, report in
      `results/SELECTION_BACKBONES.md`, consequences in `LIMITATIONS.md`.
      **So the four-beat arc does not have its fourth beat.** The gate is not
      the thing that turns the flawed answer key into a reliable one --- not on
      these backbones, not on this design. *p* = 0.500 is not evidence of harm
      either; both results are consistent with no effect.

- [x] **Decided by the author, 2026-12-20: scope to GINE and report the
      extension as a negative result.** Implemented. The gating paragraph now
      names GINE, the false forward reference to an "outstanding" extension is
      gone, and a new `\paragraph{The direction does not survive a change of
      backbone}` gives the extension's numbers in full: 15 -> 13 of 29, 0
      improved, 2 worsened, p = 0.500, against 5 of 8 improving on GINE. The
      pool-invariance sentence now says the invariance is itself GINE-specific.
      The "fix the key and the target stops moving" claim is withdrawn and
      replaced by what the records support. The abstract carries both results
      and stays inside JCIM's limit at 248 words.
      **Macros are computed, not typed.** A second block in `make_tables.py`
      reads `results/artifacts/selection_backbones` into `nGateBB*` /
      `pGateBBStability` and the flags `GateBBStabilitySignificant`,
      `GateBBPoolInvariant` and `HasGateBackboneExtension`, in its own
      try/except so a missing extension cannot take the GINE macros down with
      it --- the prose branches on the flag and says less rather than lying.
      **Pooling the two roots was rejected**, not forgotten: different
      attributor pools, and baselines of 25% against 52% already-stable, so
      pooling would average away the backbone-specificity that is the finding.
      Build: 52 pages, 0 undefined control sequences, 0 unresolved references.
      Full suite 701 passed, 7 skipped.

- [~] **Superseded by the above: extend the gating test across backbones.**
      `configs/selection_backbones.yaml`, launched 2026-12-19 (task `blpnalhp0`,
      `bash /tmp/claude-0/s/406924990131/scratchpad/run_backbones.sh`). GCN,
      GAT, MPNN and AttentiveFP x 5 datasets x 2 splits x 3 seeds x 6
      attributors = 120 cells, 720 cell-runs, taking the design from 10
      families to 50. **SubgraphX deliberately omitted**: measured over the
      GINE re-run it was 14.12 of 15.44 hours (91.4%), and the finding is
      identical without it --- restricting the GINE analysis to the same six
      attributors gives the same 2/8 -> 6/8 and the same p = 0.219. That was
      written here as making the attributor set identical across all five
      backbones; **that claim was wrong and is corrected below.**
      **Corrected ETA.** The "~5 hours instead of ~62" first written here was
      wrong: it scaled the GINE run's *attribution* time, and the GINE run had
      already trained its models. This run needs 120 fresh 150-epoch trainings
      (one per dataset x backbone x split x seed), and training, not
      attribution, now dominates. Observed rate over the first 38 cells is
      about 1.1 cells/min, so the realistic figure is **10-12 hours**, i.e.
      roughly six 2-hour chunks, relaunched the way the GINE run was.
      **Parallelised 2026-12-19.** Split one backbone per process, four
      processes on four cores: `configs/selection_bb_{gcn,gat,mpnn,
      attentivefp}.yaml`, launched with `bash /tmp/claude-0/s/406924990131/
      scratchpad/run_bb.sh <Backbone>` (tasks `beb95t7qg`, `bxphzj1ic`,
      `bz063r3yy`, `b15il5q03`). Why it was worth doing, measured rather than
      assumed: over the serial run's first 66 cells, attribution accounted for
      only 14.7 of about 45 minutes. The other two thirds was training,
      per-cell dataset reloading and figure writing --- serial work drawing
      about 2 of 4 cores, while attribution's own workers were already
      *oversubscribed* at 600%. Splitting by backbone overlaps one process's
      serial phase with another's attribution; CPU now sits at 397% of 400%.
      Two details that made it safe: `attribution_workers` is in
      `EXECUTION_ONLY_KEYS`, so dropping it from `auto` to 1 does not change
      any stage hash, and `stage_config()` hashes the cell rather than the cell
      list, so a single-backbone config takes a cache hit on every cell the
      four-backbone config finished --- GCN carried over all 67 of its
      completed cells. Each process writes to its own `bb_<backbone>/`
      directory; land them by copying the four `artifacts/audit` trees into one
      root, then `scripts/land_arm.py --name selection_backbones`, which will
      refuse unless the comparability gate passes over the merged root.
      **The merge is no longer a hand-run `cp -r`, 2026-12-20.**
      `scripts/merge_sweep.py` does it, and refuses two things a hand merge
      would have landed silently: partitions that are not disjoint (a cell
      computed twice means the split was wrong, and picking one copy hides
      that) and an incomplete merge (a sweep that stopped early leaves every
      finished cell intact and simply has no directory for the rest, so
      counting what is on disk cannot detect it). `--allow-partial` forgives
      the second and never the first. The landing sequence is now:

          python scripts/merge_sweep.py --out <merged> \
              --config selection_backbones.yaml \
              <scratch>/bb_{gcn,gat,attentivefp,mpnn,mpnn_benzene,mpnn_fluoride,mpnn_mmhard}
          python scripts/land_arm.py --from <merged> \
              --name selection_backbones --config selection_backbones.yaml

      Dry-run against the live sweep at 674/720: **229 of 240 cell
      directories present, zero overlaps**, the 11 absent being exactly the
      tail still computing. A test asserts the eight partition configs tile
      `selection_backbones.yaml` exactly --- the assumption the whole split
      rests on --- and another asserts `merge_sweep.planned_cells` agrees with
      `land_arm._planned_cells`, so a merge cannot pass one and be refused by
      the other.
      **Correction, 2026-12-19: the attributor set as run is NOT uniform.**
      PGExplainer cannot be instantiated on AttentiveFP at all --- PyG's
      embedding hook returns AttentiveFP's post-readout graph-level row and
      PGExplainer indexes it per node --- so all 30 AttentiveFP x PGExplainer
      cells fail and AttentiveFP contributes five arms, not six. GCN and GAT
      run PGExplainer without trouble; MPNN had not reached it yet. The
      failures were logged and the run continued, as the working agreement
      requires; nothing else fails anywhere. Mechanism, and why the analysis
      survives it, in LIMITATIONS.md. The verdict was re-asked on the GINE
      records with the pool cut from seven arms to six and then to five
      (dropping SubgraphX, then PGExplainer): identical paired counts and an
      identical McNemar p in all three cases, now computed by
      `selection_rerun.attributor_insensitivity` and printed in
      `results/SELECTION_RERUN.md` rather than asserted.

- [~] **Fix PGExplainer's node-embedding extraction for post-readout
      backbones.** Done 2026-12-19 on the author's instruction; the remaining
      step is computing the repaired cells. `PGExplainerAttributor` now passes
      PyG's `PGExplainer` with `_get_embeddings` overridden to select the last
      **per-node** message-passing output instead of the last output of any
      kind. Nothing else is reimplemented: the mask MLP, the concrete
      relaxation and the training loop are still PyG's.
      **The expensive part turned out not to exist.** This entry previously
      said the fix would strand the completed GINE arm and force a GINE re-run.
      Measured instead of assumed: for GINE, GCN, GAT and MPNN the last
      `MessagePassing` module is already per-node, so the fix selects *the same
      tensor object* and end-to-end attributions are bit-identical (max
      difference exactly 0 on all four). No published number moves, and the
      only compute owed is the 30 AttentiveFP x PGExplainer cells.
      **Why those 30 still have to run.** The AttentiveFP process imported the
      unfixed module when it launched, and editing a file does not reach a
      running interpreter, so every PGExplainer cell in the current pass fails
      regardless. A failed cell writes no `.done` marker (verified: its
      artifact directory is empty), so re-invoking
      `configs/selection_bb_attentivefp.yaml` after this pass finishes runs
      exactly those 30 and takes a cache hit on the other 150. Note that
      `run_bb.sh` exits once the log says "Run complete", so the relaunch is
      manual rather than automatic. Armed as task `b8hti0pe1`,
      `bash /tmp/claude-0/s/406924990131/scratchpad/rerun_attentivefp_pg.sh`:
      it waits for the current pass to end on its own (it never kills it),
      re-invokes the config directly rather than through `run_bb.sh`, and
      reports the PGExplainer record count and any remaining error logs so a
      silent failure cannot read as success. Once the 30 land, AttentiveFP
      carries six arms like the other backbones and the five configs'
      correction notes can be closed out.
      **Verified in production, 23:27.** The watcher was not needed in the
      end: GAT and AttentiveFP both hit the 2-hour background limit and were
      restarted, which re-invoked the config with the fixed module already on
      disk, so the watcher was retired to avoid two processes writing one
      directory. The restarted run logs "PGExplainer trained on 116 graphs
      (30 epochs), final loss 0.7385" --- a line the unfixed code could never
      reach, because it raised `IndexError` first --- and AttentiveFP now
      carries PGExplainer records where it carried none. The error count is
      unchanged at 18, all of them written before the fix, so the repair adds
      no new failures.
      **Confirmed across the whole arm, 2026-12-20 00:56.** Not just the two
      cells checked at 23:27: all six AttentiveFP x PGExplainer cells that
      failed before the fix --- MUTAG, MolMotif and MolMotifHard, each on both
      splits --- now carry records, which is exactly the 6 cells x 3 seeds = 18
      error logs. All seven ledgers report `failed_cells=0`, and no error log
      has been written since the fix. The stale `error_*` files are kept rather
      than deleted: they are the evidence of what the bug did.

- [~] **Split MPNN by dataset: the backbone split, one level down.**
      2026-12-19, 23:10. MPNN was the critical path by about four hours --- 41
      of 180 cell-runs in 1h44m against GCN's completed 180 --- because its
      median training is 91 s where GAT's is 8 and every process is pinned to
      one thread. GCN finishing freed a core, so MPNN's remaining work was
      partitioned by dataset into `configs/selection_bb_mpnn_{molmotif,
      benzene,fluoride,mmhard}.yaml`, 6 cells (36 cell-runs) each, generated
      from the parent and asserted block-by-block against it. Run with
      `bash /tmp/claude-0/s/406924990131/scratchpad/run_mpnn_part.sh <part>`
      (tasks `buifz6aoj` molmotif, `b2awiewgc` benzene, `bbt12g1ck` fluoride;
      `mmhard` waits for GAT or AttentiveFP to free a core). MPNN now holds 3
      of the 5 live processes instead of 1 of 4, and CPU sits at ~419%.
      **Why it is safe, for the same two reasons the backbone split was:**
      `stage_config()` hashes the cell and not the cell list, so a partition
      takes a cache hit on anything already finished --- verified, the molmotif
      partition reused MolMotif's 5 completed cells as `[cached]` and
      recomputed none --- and `attribution_workers` is in
      `EXECUTION_ONLY_KEYS`, so pinning it changes no stage hash.
      **Why each partition needs its own directory:** `run_all` rewrites its
      rolling reports after every cell, so partitions sharing a directory
      would clobber each other's `RESULTS.md` and `PROGRESS.md`. `molmotif`
      reuses `bb_mpnn/` (which holds MUTAG's finished 36); the others start
      clean, since models are per (dataset, split, seed) and there is nothing
      to carry over. The trees merge at landing time like the backbones'.
      **Cost of the switch:** the running process was stopped rather than left
      to collide with a partition over the same cell. At most the one cell in
      flight was lost; 41 records and 0 `.partial` stores survived the stop.
      The `promote_mpnn.sh` supervisor was retired at the same time: four MPNN
      processes beat one process with four attribution workers, because this
      parallelises training too, and its `pkill` pattern no longer matched the
      renamed configs anyway.
      **molmotif done, 2026-12-20 00:55.** `Run complete: {'done': 36,
      'failed': 0, 'skipped': 0}`, so `bb_mpnn/` now holds 72 records ---
      MUTAG's 36 plus MolMotif's 36 --- and that worker has exited. The split
      paid for itself: MolMotif went from 0.39 cells/min on the unpartitioned
      run to roughly 1.2. The task IDs above are from before the container
      restart and are dead; the live ones are `b63qqb507` benzene,
      `b2jb4eiz4` fluoride, `bjk5h6rep` mmhard, each at 5 of 36 and each to be
      relaunched at its 2-hour limit. Nothing is owed for `molmotif`.

- [x] **Do NOT bother caching the per-cell dataset reload.** Measured and
      dropped, 2026-12-19. An earlier version of this entry called it "the
      largest remaining waste in the sweep", at roughly 30 s per cell and on
      the order of 15 minutes per backbone per dataset. **That was wrong by
      about two orders of magnitude, and the error was mine.** It came from
      reading successive `Scaffold split:` log lines about 30 s apart and
      attributing the gap to the split; the gap was the *training* that runs
      between them. Timed directly from the interval between `Loaded <dataset>`
      and the split line that follows it: the median load-plus-split is
      **0.10 s on MUTAG and 0.25 s on MolMotif**, totalling 5.7 s over 45 cells
      --- **0.3% of productive work**. There is nothing here to win, and the
      cache would have added a correctness risk (a stale partition silently
      reused) for no measurable gain.
      For the record, the real composition per process under the parallel
      split, from the same logs: **attribution 74%, training 26%, dataset
      handling 0.3%**. Attribution's share rose because each process now runs
      `attribution_workers: 1`, so what four workers used to overlap inside one
      process is now overlapped *across* the four processes instead. Neither
      the epoch budget nor the attribution work can be cut without changing
      results, and the box is already saturated at 397% of 400% CPU, so the
      sweep is now compute-bound with no further headroom to recover.
      **One exception, and it is the tail.** MPNN trains 4-11x slower than the
      other backbones (median 91 s against GAT 8 s, AttentiveFP 10 s, GCN 21 s)
      and has 30 trainings to get through, so it is the critical path and will
      be the last process on the box. While it shares four cores it runs one
      attribution worker; alone it should run four.
      `scratchpad/promote_mpnn.sh` (task `bbhoq0slk`) waits for the other three
      to exit, edits MPNN's run-directory config from `attribution_workers: 1`
      to `4`, and kills the python process so `run_bb.sh`'s existing loop
      relaunches it. Three properties make the restart cheap rather than
      wasteful, and each was checked: the worker count is execution-only so no
      stage hash moves and every finished cell still hits cache; `run_all`
      keeps a `.partial` per-molecule store keyed on the (cell, model)
      identity and clears it only once `records.json` is written, so a kill
      costs at most the molecule in flight; and `run_bb.sh` copies the config
      into the run directory once and then loops, so editing that copy is
      enough. The script re-counts records after the relaunch and prints a
      warning if the count went *down*, which is the only way this could
      silently destroy work. Land with `scripts/land_arm.py
      --name selection_backbones`; the comparability gate must pass first.
      **Do not report beat 4 as a result until this lands** --- p = 0.219 is
      not a claim.
      **Landed 2026-12-20, and beat 4 does not hold.** 0 of 29 families
      improved, 2 worsened, p = 0.500. The instruction above was written to
      stop an underpowered direction being reported as a result; the extension
      it was waiting on has removed the direction rather than confirmed it.
      Nothing may be reported as beat 4 at all.
- [ ] **Guard against the gate flattering itself.** The gate must be justified
      independently of the fact that it improves stability, because "filter
      until the answer looks good" is the exact failure this paper accuses
      others of. Three protections, to be stated in the paper and not just
      here: the threshold is the package's own published `reliance > 0.5` and
      was not tuned; the comparison is **paired** over the same families, so an
      improvement cannot come from dropping hard families; and the families the
      gate empties (MolMotif, where only 2.9% of molecules pass) are reported
      as emptied rather than dropped silently. If the backbone run comes back
      null, that is the result and it gets reported as one.

- [ ] **Decide what the paper says about per-seed instability.** *New, and it
      outranks the lead question below because it bears on it.* Asking the
      selection test once per checkpoint instead of once per cell:
      **0 of 10 families give the same verdict at all three seeds**, and only
      **2 of 10** agree even on which attributor the ground truth ranks best.
      78 of 90 per-seed selections are mismatches, 71 survive BH at 0.05, and
      51 of 90 are both significant and cost ≥ 0.10 AUROC on the median shared
      molecule. So the pooled verdict Table 1 reports is an average over real
      disagreement, not a point estimate with seed noise around it. Three
      options, none free: (a) keep the pooled table and add the instability as
      a stated caveat; (b) report per-seed verdicts alongside the pooled one;
      (c) make the instability the finding. Caveats that bound all three: all
      ten families are GINE, and three seeds cannot separate "unstable" from
      "stable but unlucky". Recorded in `LIMITATIONS.md`. **For the user.**

- [ ] **Decide what leads the paper.** Three candidates, in descending order of
      how well they are supported. (1) *Benchmark validity is a property of the
      (model, benchmark) pair, ranging 0%-99%, and is not predictable from the
      architecture* — best-powered result here, and it implies every published
      single-number benchmark validity claim is underspecified. (2) *Survival
      rates*: a census, no inference needed, with MUTAG at 8.6% the striking
      case. (3) *Gating fixes selection*: p = 0.219, cannot be led with. Not a
      decision to take quietly — (1) is a different paper from the one drafted.
      The per-seed instability above is now a fourth candidate, and it is the
      one most directly about the paper's own instrument.
- [ ] **Fix or bound the inert-operator problem.** `occ_spearman`,
      `occ_top1_agreement`, `fidelity_plus/minus` and `rationale_reliance` are
      all reported for BA-2Motifs and ShapeGGen in `RESULTS.md` and are
      uninterpretable there for the same reason. Either mark those rows in the
      matrix, or add an edge-deleting occlusion operator and re-run. A reviewer
      who notices this before we do is the worst case; `LIMITATIONS.md` now
      states it.
- [ ] **Gate every axis, not just selection, and re-run the matrix.** Right now
      only the selection test has a gated variant; `gt_auroc` and every
      coherence number in `RESULTS.md` are still ungated. Doing it properly
      means a `--gate-rationale` flag through `audit/run.py` and a re-run, which
      is GPU work, not a re-analysis.
- [ ] **Decide what to say about the interaction.** Rank correlation of ~0
      across benchmarks means the variation is not an architecture main effect,
      and with four datasets and five backbones there is no power to model the
      interaction properly. State it as measured, or extend the sweep. Do not
      reach for a mechanism: MPNN at 0.0% on MolMotif and 69.7% on MolMotifHard
      has no obvious architectural explanation and inventing one would be
      storytelling.
- [ ] **Extend the gated selection test beyond GINE.** All 11 selection cells
      are GINE because only GINE has four or more attributor arms committed per
      group; the other backbones have two or three. This needs the sweep, not a
      re-analysis.

- [x] **Check the gate across backbones.** Done — see above, and it became the
      strongest result here.
- [x] **Explain BA-2Motifs at 0.5%.** Done, and it was not what it looked like:
      the model is accurate (93.2%) and unsaturated (0.697), but occlusion
      cannot move it because occlusion removes node features and BA-2Motifs is
      classified from topology. The 0.5% was an artefact of the instrument, not
      a property of the benchmark. The earlier claim that "BA-2Motifs cannot
      support a correctness claim about attributions" has been retracted from
      `RESULTS.md`.

## Decided, not to be revisited before submission

- **Checkpoints stay as raw Git objects, not Git LFS** (decided 2026-12-19).
  This repository tracks **911 `.pt` files, about 420 MB**, committed directly
  with no `.gitattributes` — 839 under `results/artifacts/`, 72 under
  `artifacts/checkpoints/`, and `.git` is **471 MB** as a result. That is
  deliberate: `.gitignore` re-includes `artifacts/checkpoints/**` so that
  "where are the checkpoints?" is answered by the clone itself.

  Converting to LFS would need `git lfs migrate import`, which **rewrites
  history**: every existing clone breaks and the commit behind the
  `v1.0.0-jcheminf` tag changes, which is the tag a Zenodo deposit points at.
  That is not a trade worth making weeks before a JCIM submission, so it is not
  being made. Revisit after acceptance, if at all.

  For contrast, the M-JEPA repository took the opposite decision the same day
  and archives through LFS (`tools/archive/storage.py:GitLfsBackend`), because
  it starts from nothing and its full set is only ~250 MB. The two repositories
  differ on purpose; this note exists so neither looks like an oversight.

- **In-flight exposure while the selection re-run was going.** *Resolved
  2026-12-19 — the run completed and the records are committed.* The run's
  output lived in the session scratchpad, not the repo, and would not have
  survived the session being reclaimed; the expensive part was roughly ten
  hours of SubgraphX. All 210 arms are now under
  `results/artifacts/selection/`. The landing was deliberately all-or-nothing:
  `scripts/land_arm.py` refuses a partial run, because `scripts/` globs
  `results/artifacts/*/records` and a half-populated directory would feed
  incomplete cells into generated tables.

## Known-good, do not regress

- [x] CI has two jobs: the smoke pipeline on the **pinned** stack
      (`requirements-lock.txt`), and a paper rebuild that fails on a LaTeX
      error, a missing glyph or a non-embeddable font. The reproducibility
      claim in the paper is exactly what those jobs test.
- [x] `configs/smoke.yaml` runs two seeds, so CI exercises the multi-seed path.
      A single-seed smoke config could not have caught the row-key bug that
      would have discarded two thirds of a three-seed matrix.
- [x] Fonts: `make` runs `figs/check_fonts.py`, which fails the build on a Type 3
      or non-embedded font. arXiv rejects both. matplotlib's PDF default is
      Type 3, so any new figure code must set `pdf.fonttype: 42`.

## Milestone 0 — Scaffold & environment
- [x] Create package layout (`molsanity/{data,models,attributors,audit,benchmark,viz}`)
- [x] `pyproject.toml`, `CLAUDE.md`, `TASKS.md`, `PROGRESS.md`
- [x] CI smoke workflow (`.github/workflows/pipeline.yml`)
- [x] Install CPU torch + torch-geometric + rdkit + captum stack

## Milestone 1 — Data (`molsanity.data`)
- [x] Manifest schema (loader, source, licence, cache path, checksum)
- [x] Idempotent caching + checksum verification + provenance logging
- [x] Wire Tier-1 MUTAG (PyG TUDataset) and verify a load
- [!] Wire BA-2Motifs — loader written + GT extractor ready, but the PyG source
      returns **HTTP 403** in this environment (network policy). Handled
      gracefully (skip+log); retry where the source is reachable.
- [x] Exact-GT synthetic Tier-1: **SynthMotifs** (BA base + house/cycle motif,
      generated offline via PyG ExplainerDataset). Replaces the 403-blocked
      BA-2Motifs for validating the audit against real ground truth.
- [ ] Wire ShapeGGen via GraphXAI (blocked-tolerant: skip+log if unavailable)
- [x] Bemis–Murcko scaffold split (deterministic) + random split reference

## Milestone 2 — First vertical slice (MUTAG)
- [x] GINE backbone (PyG) + training loop + checkpointing
- [x] Temperature-scaling calibration on validation
- [x] Integrated Gradients via Captum (`CaptumExplainer`) adapter
- [x] Uniform attribution schema (node/edge/motif)
- [x] RDKit motif decomposition (SSSR rings + Bemis–Murcko + fragments)
- [x] Audit metrics: GT accuracy (AUROC/AUPRC), coherence battery
- [x] Occlusion–attribution faithfulness (per-motif Δlogit, Spearman)
- [x] First real `RESULTS.md` row (MUTAG × GINE × IG)
- [x] Ground-truth validation figure (vector)

## Milestone 3 — Resumable pipeline
- [x] Staged runner with `.done` markers + config-hash idempotency
- [x] `configs/smoke.yaml` + `configs/full.yaml`
- [x] Run ledger + graceful per-cell failure
- [x] `python -m molsanity.run_all` entrypoint + `make all`

## Milestone 4 — Broaden matrix (after slice verified)
- [x] Backbones: GCN, GAT, MPNN, AttentiveFP (registry, shared forward)
- [x] Attributors: GNNExplainer + gradient family (Saliency, InputXGradient,
      GuidedBackprop, Deconvolution) via Captum adapter
- [x] Attributor PGExplainer: parametric explainer wrapped (trains a mask MLP on
      the training graphs; edge→node aggregation; BN-frozen model copy so training
      can't corrupt predictions; reproducible). Distinct profile: most faithful
      (occ≈0.93) yet near-chance GT on MUTAG, and does not flip on SynthMotifs.
- [!] Attributor SubgraphX: DIG installs but **cannot import** here — it needs the
      pre-2.5 PyG `torch_sparse` compiled extension, which has no wheel for torch
      2.13 and won't build. Adapter slot stays blocked-tolerant (KeyError note).
- [x] Datasets Tier-2: BBBP, BACE (classification) + ESOL/FreeSolv/Lipophilicity
      (regression) wired, audited on non-degenerate models (BBBP AUC 0.81/0.89).
- [x] Datasets Tier-3: ClinTox (AUC 0.82), SIDER, Tox21 rehomed to MoleculeNet as
      single-task views. **DILI/hERG now wired via PyTDC** (`_load_tdc`,
      `from_smiles` featurisation): DILI GINE acc 0.80/AUC 0.82 (balanced),
      hERG GCN acc 0.90/AUC 0.80 (and notably faithful, occ_spearman 0.71).
- [x] Cross-checkpoint stability, calibration linkage, regime stratification
- [x] Paired statistics (Wilcoxon, bootstrap CIs, fraction-positive)

## Milestone 5 — SOTA benchmarking & deliverables
- [x] Field-standard metrics (Fidelity± / sparsity) + **GraphFramEx characterization
      score** computed alongside MolSanity metrics on the same molecules
- [ ] Reproduce full GraphXAI / DIG / MolFaith metric suites in-repo (PyG
      `unfaithfulness` available; wiring it per-cell is the remaining piece)
- [x] Head-to-head table (`BENCHMARK.md`) + paired attributor comparisons
- [x] `paper/OUTLINE.md` + related-work matrix (`paper/RELATED_WORK.md`)
- [x] README, LIMITATIONS.md kept current with validated numbers

## Milestone 6 — Remaining for journal-ready
- [x] Regression datasets (ESOL/FreeSolv/Lipophilicity) + regression audit path
      (RMSE/MAE/R2 head, output-space occlusion; ESOL R2≈0.67–0.69 across
      GINE/GCN/GAT, FreeSolv≈0.61, Lipophilicity≈0.40)
- [x] Class-aware scaffold split: repairs towards every fold having every class
      (moves whole scaffold groups, no leakage) — fixes degenerate imbalanced
      Tier-2. Described here and in the paper as a *guarantee* until 2026-12-21;
      it is best-effort and can fail silently, see `_ensure_class_coverage`.
- [x] Multi-task datasets (Tox21, SIDER): single-task views (task 0), NaN-filtered,
      SMILES-retained; loadable via MoleculeNet (no TDC needed)
- [x] PGExplainer (parametric) wired; SubgraphX still needs DIG (blocked)
- [x] Class-weighted loss + AUC model-selection (opt-in) for imbalanced Tier-2/3
- [x] Random-split (in-distribution) references alongside scaffold shift
- [x] `configs/full.yaml` = complete overnight sweep (44 cells × 2 splits)
- [x] DILI/hERG (Therapeutics Data Commons) wired via PyTDC — see Milestone 4.
- [x] **Scaled-out matrix (CPU): 75 audit rows.** Full gradient battery
      (Saliency/InputXGradient/GuidedBackprop) + GNNExplainer/PGExplainer on the
      real molecular Tier-2/3 sets (BBBP/BACE/SIDER/ClinTox/DILI/hERG), the
      **regression** sets (ESOL/FreeSolv/Lipophilicity — where occlusion
      faithfulness is consistently *negative* across attributors, ≈ −0.15 to
      −0.80), and SynthMotifs exact-GT across GCN/GAT/MPNN/AttentiveFP. Attributor-
      adds reuse the committed backbone checkpoints (no retraining).
- [x] **Tox21 (single-task NR-AR): audited on CPU** — 7.3k molecules, ~4%
      positive; class-weighted GINE reaches test AUC 0.83. Gradient attributors
      are anti-faithful here too (occ ≈ −0.34 to −0.41), GNNExplainer ≈ chance.
- [x] **Fix:** gradient attributors on integer-featured data (MoleculeNet/TDC)
      failed ("differentiated Tensor does not require grad") — the model casts
      x→float *inside* forward, so Captum's leaf tensor was int. Now the explainer
      is fed float inputs (identity for already-float MUTAG/SynthMotifs, so those
      results are unchanged). Unblocks the battery on all molecular datasets.
- [x] **Head-to-head with statistical significance (the SOTA-comparison claim).**
      `BENCHMARK_GT.md` + `benchmark/faithfulness_vs_truth.py`: on exact/proxy
      ground truth, test whether a faithfulness-only ranking (GraphFramEx
      Fidelity+/characterisation) selects the GT-best attributor. Result:
      *in-distribution* it does (SynthMotifsXL n≈120, rank corr ρ≈0.77–0.94, no
      mismatch); *under scaffold shift* it does NOT — characterisation picks
      Saliency (GT 0.03), Fidelity+ picks GuidedBackprop (0.11) vs GT-best IG
      (0.54), paired Wilcoxon p<0.001, ρ collapses to ≈−0.4. Added SynthMotifsXL
      (600-graph exact-GT twin) for the powered in-distribution arm.
- [x] **Capstone figure + single figure home.** `figures/` is now the one
      committed, browsable folder for every generated figure (key / summary /
      per-cell + generated `INDEX.md`), mirrored from `artifacts/figures` at the
      end of each run by `viz.collect`; the old partial `results_figures/` is
      retired. Added `viz.dissociation` — the two-regime faithfulness-vs-truth
      capstone (`figures/key/dissociation.pdf`).
- [ ] Overnight `full.yaml` run on GPU for publication scale (higher epochs /
      IG steps / eval-molecule caps; Tox21 already audited on CPU above). Would
      also power the *shift* arm of BENCHMARK_GT beyond MUTAG's n≈20.
- [!] ShapeGGen (GraphXAI) synthetic exact-GT — GraphXAI's PyPI/GitHub install is
      broken here (wheel omits subpackages) and depends on the same pre-2.5 PyG
      stack as DIG. Its exact-GT role is already filled by SynthMotifs, so this is
      redundant, not a gap.
- [x] Publication figures: house style (validated CVD-safe palette, fixed entity
      colours, panel letters, inline labels); GT-by-attributor bars, faithfulness/
      stability ECDFs, regime stratification, and the signature attributor ×
      molecule/graph grid (RDKit skeletal + node-link, GT motif outlined)
- [ ] Full overnight `configs/full.yaml` run on GPU

## Blockers / notes
- **GNNExplainer is device-sensitive at the third decimal, and this belongs in
  the reproducibility statement.** Every other attributor returns bit-identical
  values on GPU and on the CPU worker pool (IG 0.8886, Saliency 0.96492,
  GuidedBackprop 0.91328, InputXGradient 0.95144 all matched exactly across the
  two). GNNExplainer moved by 0.003-0.012 (e.g. 0.66812 -> 0.67156). It is the
  only attributor that fits a mask with Adam over ~100 steps, so floating-point
  differences compound. Not a determinism defect -- the per-molecule seeding in
  `base.py` is correct -- but a reader reproducing on a GPU will not match the
  committed GNNExplainer numbers to more than two decimals, and the paper
  should say so rather than let them discover it.
- **Parallel attribution: on, after fixing a real reproducibility defect.**
  The first attempt produced results that did not match the serial path, and the
  cause turned out to be a bug in the serial path rather than in the pool.
  `dig/xgraph/method/shapley.py` estimates the Shapley value with
  `np.random.permutation` — the *global* NumPy generator, which
  `torch.manual_seed` never touched. A molecule's SubgraphX attribution
  therefore depended on how many molecules preceded it, so a resumed run, or one
  that skipped a cached cell, could return a different subgraph for the same
  input. Seeding NumPy and `random` per molecule alongside torch fixes both:
  pooled results are now bit-identical to serial ones at the realistic
  configuration (20 rollouts, 30-node graphs), and a molecule attributed alone
  matches the same molecule attributed mid-run. Pinned by two tests in
  `tests/test_subgraphx.py`.
  Speed remains unproven on this hardware: 1.22x on a 4-core container that is
  almost certainly CPU-quota-limited. The mechanism scales with real cores, but
  the number to quote is whatever the Colab runtime actually reports.
- **BA-2Motifs**: PyG download source returns HTTP 403 in this environment.
  Loader + ground-truth extractor are implemented; blocked on data fetch only.
- **SubgraphX (DIG)**: no longer blocked, and no longer needs
  `torch_sparse`/`torch_scatter` at all — those come from DIG's package
  `__init__`, which the wrapper now bypasses. Install with
  `pip install --no-deps dive-into-graphs`; `--no-deps` is required because
  DIG pins `captum==0.2.0`, which breaks Integrated Gradients under PyG's
  `CaptumExplainer` (this cost the 31 July run all 204 of its IG cells).
- **ShapeGGen (GraphXAI)**: GraphXAI's PyPI wheel omits its subpackages, so it
  imports but is unusable; install from a source checkout. Its exact-GT role is
  covered by SynthMotifs, so this is redundant rather than a gap.
- **TDC (PyTDC)**: installed and wired (DILI, hERG). Install needs a minimal
  footprint (`pip install --no-deps PyTDC` + `huggingface_hub`/`httpx`) because
  the full dependency set conflicts with the pinned numpy/rdkit here.
- MUTAG ground truth is a nitro-motif *proxy* (documented in LIMITATIONS.md),
  not annotator labels; exact GT comes from synthetic Tier-1 sets.

### Audit records are written without the seed in their path

`run_all.py` builds `cell_id` as `dataset__backbone__attributor__split`, with
no seed, so each seed's run overwrites the previous one's
`artifacts/audit/<cell_id>/records.json`. What survives on disk is whichever
seed ran last, unlabelled.

- [x] Put the seed in the records path and keep all three. **Done in code**
      (`molsanity/audit/paths.py`): writers always pass a seed, readers accept
      both layouts, and a flat file reports `seed=None` rather than a guess.
      What is *not* fixed is the committed data: all 186 per-molecule record
      files predate the change, so the seed behind the selection tests is
      unrecoverable without re-running the sweep. The manuscript now says so
      (sec:limits and the Table 5 caption) instead of writing "a single seed",
      which read as though the seed were known.
- The consequence today: the selection tests, which read per-molecule records,
  are single-seed. That is *methodologically* correct — the split is a function
  of the seed, so a paired per-molecule test must stay within one seed — but
  the retained seed is arbitrary rather than chosen, and it happened to be the
  one where MUTAG·GINE·GNNExplainer scores 0.826 against an across-seed mean of
  0.774 ± 0.086. Same ordering, materially different number.
- The paper now states this and quotes both figures (§7, Table 5 caption,
  abstract), and SEED_VARIANCE.md ships as supplementary material. Fixing the
  path lets a future run pick the seed deliberately, or report the paired test
  per seed and pool.

### Two third-party molecular ground-truth arms, built but not yet run

GraphXAI repackages the Sanchez-Lengeling et al. (NeurIPS 2020) attribution
tasks as `graphxai/datasets/real_world/{benzene,fluoride_carbonyl,
alkane_carbonyl}`: real ZINC-derived molecules with per-atom rationales
published by someone other than us. The original build brief listed them as a
Tier-1 target "if loadable" and they were never attempted.

- [x] `graphxai_mol` loader (`molsanity/data/datasets.py`), manifest entries for
      Benzene and FluorideCarbonyl, ground-truth wiring, `configs/full.yaml`
      cells, and `tests/test_graphxai_mol.py` (6 tests against a stand-in
      package, since GraphXAI does not import in this container).
- [ ] **Run them.** 14 new cells x 2 splits x 3 seeds = 84 cell-runs. At the
      measured medians (SubgraphX 55 min, IG 4 min) the SubgraphX column alone
      is ~11 h; budget a day.
- [ ] If FluorideCarbonyl replicates the shift contrast, §5.3 changes from "one
      arm carries this and two we built are consistent with it" to a claim with
      independent corroboration. Leave-one-out currently says MUTAG alone
      carries the pooled effect (rho -0.027, p 0.907 without it).
- [ ] Expect Benzene to saturate like MolMotif -- a benzene ring is
      conspicuous. Report it either way; a third arm bunching at the ceiling is
      itself evidence about what these benchmarks can and cannot adjudicate.
- Not yet in the paper. Nothing in the manuscript claims these arms exist.

---

## JCIM revision — status 2026-12-14

Landed in this revision (all computed, all in the manuscript):

- [x] **Metric sensitivity.** One pooled statistic recomputed under 4
      faithfulness metrics x 2 splits on the same 47 cells, with
      leave-one-arm-out. Withdraws the universal null: Fidelity+ (+0.450,
      p=0.0015) and characterisation (+0.375, p=0.0095) under shift survive all
      5 refits; the occlusion family survives none and its two baselines
      disagree in sign in distribution. New §5.2, Table, Figure 7a.
- [x] **Crossed attributor x backbone design.** 6 attributors x GINE/GPS x 2
      seeds on MUTAG, of which the 5 unaffected by the GraphMask
      frozen-predictor defect carry every reported coefficient. Ranking
      correlates at -0.400 and -0.900 between backbones; IG goes 0.873 -> 0.053
      on the same molecules. New §5.4, Table, Figure 7b. (The six-attributor
      -0.429/-0.829 appear only as explicitly superseded figures: in grey
      under each table row, and once in the text under a heading that says
      so.)
- [x] **Signed channel.** Reported alongside magnitude for the 4 attributors
      that report a direction. Negative result (median -0.019 over 12 cells,
      p=0.700) with a large per-cell spread (-0.172 to +0.288). New §5.3.
- [x] **Coverage stated honestly.** 186/1260 factorial cells, 94/350 on the
      ground-truth arms, and the cross-shaped design named as the reason
      attributor and backbone are not separable from the sweep. New table, new
      limitation, §4 rewritten.
- [x] **Regime claim re-tested within cells.** Median -0.009 over 49 cells,
      18 reversed, p=0.056; reported as composition in abstract and body.
- [x] **Power and prediction interval.** Q has power 0.12-0.34 here; the
      interval for an unaudited arm is -0.917 to +0.924.
- [x] **GraphMask fixed and reporting.** PyG's inference readout returned an
      all-zero mask; readout overridden, training path untouched. This then
      looked like the adversarial case — most faithful on GINE, below-chance
      localisation — and **that reading has since been withdrawn**: a second
      defect in the same adapter (the instrumentation leak) had inflated the
      faithfulness side, and the recomputation under the frozen-predictor
      guard drops GraphMask from rank 1 of 6 to rank 3–5 on that arm. See the
      revalidation entry below. The all-zero-mask fix itself stands.

Open, in priority order:

- [x] **Replicate the crossed design on a second arm.** Done, and it did not
      reproduce. MolMotifHard, identical design (6 attributors x 2 backbones x
      2 seeds, 24 cells, 0 failed): over the 5 unaffected attributors the
      orderings correlate at +0.900 (p=0.083) and +0.700 (p=0.233) under an
      exact permutation test, with the same best attributor on both backbones
      at both seeds. (The 0.042/0.072 first recorded here came from scipy's
      t-approximation, which at n=6 is anticonservative; nothing reaches
      p<0.05 on this design, and at n=5 only a perfect |rho|=1.000 could.)
      MUTAG inverted at 2 of its 3 seeds (-0.400, -0.900, +0.300; the third
      seed was landed later -- see the 2026-12-14 entry below). The paper
      states the contrast descriptively -- the benchmarks disagree and so do
      seeds within an arm -- rather than as a law or as an architectural
      cause, and the arms are reported side by side, never pooled.
- [x] **Count the attribution signs instead of detecting them.** Done. The
      published single-signed share came from the score (a map tying its
      constant-sign baseline was taken to carry one sign), which is sufficient
      but not exclusive. `molsanity.benchmark.sign_recount` re-derives every
      audited map from the arm's own config, splits and cached checkpoints and
      counts the signs; artifact
      `results/artifacts/crippen/sign_recount.json`. The counts match the
      detected figures in all four attributors (44, 45, 4, 44) — no mixed-sign
      map ties its baseline anywhere in the arm — so the upper-bound hedge is
      withdrawn. The one disagreement is the other way: 4 GuidedBackprop maps
      are entirely zero, invisible to the detector, lifting that attributor's
      no-sign-structure share from 56% to 61%.
- [x] **Verify the revision with adversarial reviewer agents.** Done, and they
      found real defects in it. A reviewer read of the direction arm found
      three wrong or overstated statements in the recount passage (the
      all-zero mechanism, "never flagged" stated as structural, and maps
      quoted as molecules) plus a flag I had added that defined
      single-signedness differently from the summariser; an editorial
      coherence read found each of the revision's corrections had been written
      into one section and asserted unqualified in six others. Both sets are
      fixed in 8d71c41, fd7284e, e7a78bc and 69618a7, with the findings
      recorded in LIMITATIONS.md rather than only in the diff.
- [ ] **Read `cfg["cells"]` in `sign_recount.recount`.** It fixes the dataset,
      the single GINE backbone and the two splits, and ignores per-attributor
      `max_eval_molecules` overrides, while `single_sign_share` pools across
      backbones. On this arm the populations coincide exactly (80 maps each
      side, 20 per cell, 16 of 16 cells agreeing). The consequence is guarded,
      not removed: `compare_with_detector` reports `populations_match` and the
      figure generator asserts it before emitting a macro. Adding a second
      backbone to this arm needs the refactor first.
- [x] **Re-land `crossed_mm` and `crippen_gps` after the 2026-12-14 restart.**
      Both background arms stopped mid-flight around 12:42 when the container
      was restarted (`uptime` at 20:36 reported 22 minutes), not through CPU
      contention, and were relaunched at 20:28, serialised anyway so GraphMask
      is not sharing four cores. A restart can happen again; the `.done`
      markers are what makes that survivable. The `AUDIT_SCHEMA_VERSION` bump to 6
      invalidated their cached cells, so both recompute from scratch — which is
      what we want, since schema 6 is what carries the attribution sign counts.
      Both finished, 0 failed, and both are landed: `crippen_gps` (20
      cell-runs) at `results/artifacts/crippen_gps` and `crossed_mm` (24
      cell-runs) at `results/artifacts/crossed_mm`.
- [x] **Commit the CrippenLogP checkpoints, or their hashes, to the repo.**
      Done. All 16 weights behind the signed-oracle arm — 8 from `crippen`
      (GINE) and 8 from `crippen_gps` (GPS), final plus `_early` — are now under
      `results/artifacts/checkpoints/CrippenLogP/`. Each was verified against
      the sha256 its arm's `sign_recount.json` recorded before being copied in:
      16 of 16 match, 0 mismatch, 0 missing. `CrippenLogP` was the only one of
      the 20 datasets absent from the committed checkpoint tree, so
      §sec:direction could not be re-derived from a fresh clone; it can now.

      Two stale counts surfaced while closing this and are fixed:
      `MANIFEST.{json,md}` listed **35** checkpoints while **438** were
      committed, because it had been generated inside a single run directory
      and copied in rather than regenerated over the committed tree. The 35 old
      rows survive byte-identically in the regenerated manifest; 403 were
      missing from it. Both READMEs quoted the stale figure (22 and 35 models,
      68 `.pt` files, 7.7 MB) against a tree that now holds 839 `.pt` files and
      410 MB. `tests/test_paper_checks.py` now checks the manifest row count
      against the tree, the README counts against the manifest, and that every
      manifest path resolves — paper/README.md promises reviewers the last of
      those and nothing was testing it.
- [x] **Revalidate GraphMask's committed cells against the frozen predictor.**
      Done, and it changed a claim. All 8 GraphMask cells on `crossed` (MUTAG)
      and `crossed_hard` (MolMotifHard) were recomputed under the guard — same
      checkpoints, same molecules, same seeds — and landed under
      `results/artifacts/gm_revalidation/`, outside the `crossed*` glob so a
      revalidation is never counted as another arm. The defect is repaired: 6
      of 8 comparable cells disagreed with the five-attributor prediction
      consensus as committed, 0 of 8 after, and those 6 are every disagreeing
      cell in the design (the third arm ran under the guard from the start, 0
      of 4). **The adversarial case does not survive.** On MUTAG GraphMask led
      the design on occlusion ρ in 4 of 4 cells before and 0 of 4 after,
      falling to rank 3–5 of 6, its cell-mean occlusion ρ down in every cell by
      0.119–0.545; its correctness is almost untouched (AUROC_GT moves ≤0.011,
      still below chance in all 4). The body now withdraws the strong form
      rather than restating it conditionally, and says why the shape of the
      error is the paper's own subject. Per-molecule: on MUTAG the attribution
      changed only where the explained class did (0–14 of 40) while the
      occlusion measurement changed in 24–36, and in 2 of 4 cells the
      explanation is bit-identical and only its faithfulness score moved — so
      the consensus test is a lower bound on the defect, not a certificate, and
      the body says that too. Design-level: the six-attributor transport
      coefficients are identical before and after on both arms; the
      six-attributor coupling moves to +0.126 / −0.622 at n=12. The
      five-attributor primary analysis is untouched by construction.
- [ ] **Revalidate the third arm (`crossed_mm`) too, or leave it as is.** Its
      GraphMask cells ran under the guard, so there is nothing to repair, but
      no before/after comparison exists for them either. Its table caption says
      so rather than inheriting the other two arms' result. Low value: the
      comparison would measure a defect that arm never had.
- [x] **A third crossed arm.** Done: MolMotif, 24 cells, run under the
      frozen-predictor guard. It gives +0.600 at seed 0 and -0.359 at seed 1
      over the five unaffected attributors -- the two seeds disagree about the
      sign -- on an arm whose two backbones fit as closely as MUTAG's (test AUC
      1.000 against 0.984-0.992). The manuscript's "transport failure is a
      property of the arm" is withdrawn as a result; across 3 arms and 7
      comparisons the split is 3 inverting to 3 same-best, with 1 neither. The
      arm is near
      ceiling on correctness (3 of 5 attributors on GINE within two standard
      errors), which is the likeliest reading of the flip.
- [ ] **More seeds on the crossed design.** All three arms are at three seeds
      as of 2026-12-17. They still disagree between arms and, on 2 of the 3,
      between seeds, and cannot say which is typical or what predicts the
      difference. A fourth seed per arm is the next increment, and under the
      rule below it must land with a control attached.
      FluorideCarbonyl was named here as the next one and is **blocked**:
      `pip install git+https://github.com/mims-harvard/GraphXAI.git` fails to
      build a wheel, the same GraphXAI packaging failure already recorded in
      `LIMITATIONS.md`. Do not retry it. MolMotif (BBBP source,
      halogen_aromatic motif) is the substitute and is running. Note the arms
      also differ in
      backbone-quality gap (MUTAG 0.929-0.947 both; MolMotifHard GINE
      0.990-0.997 vs GPS 0.918-0.953), which is a candidate explanation worth
      testing rather than assuming.
- [x] **A signed ground truth.** Done. `CrippenLogP` relabels 600 real BBBP
      molecules with Crippen logP; per-atom contributions are analytic, signed,
      and sum to the label to <1e-6 (the arm refuses to build otherwise). 20
      cells audited (5 attributors x GINE x {scaffold, random} x 2 seeds).
      Result is negative and reported as such: 15 of 16 scored cells at or
      below their own chance baseline, median edge -0.111, worst -0.433
      (Input x Gradient, in-distribution). Not a model-quality artefact —
      test R^2 0.621-0.815 and occlusion faithfulness positive in all 20
      cells. See §sec:direction, Table tab:direction, Figure fig:direction.
- [~] **Extend the direction arm beyond one backbone and one label.** The
      backbone half is done and in the paper. `crippen_gps` runs the same 5
      attributors x {scaffold, random} x 2 seeds on a GPS graph transformer,
      reported in its own macros (`dirGps*`, 27 uses in `body.tex`) and never
      pooled with the GINE cells, since the two arms share the molecules and
      the split. It separates the two readings the way a reviewer would ask:
      GPS fails *harder*, not less, at comparable $R^2$, so the sign failure is
      not a GINE artefact. The cell-by-cell pairing is reported too, so "it
      fails harder" cannot be read as "every cell is worse" — about a third of
      the gradient-family cells improve.

      What is left is the label: both arms use Crippen logP, which is
      synthetic-but-additive by construction (per-atom contributions sum to the
      label to <1e-6). A *measured* signed property would remove the
      additivity crutch, and nothing in the repo supplies one.
- [ ] **Fill the factorial on the 5 GT arms.** 256 cells makes attributor and
      backbone separable at the sweep level rather than only in the small
      crossed design.
- [ ] **Split-sensitivity at further train fractions.** Unblocked now that
      `split_fracs` is in the cache key; previously 0.6 and 0.8 hashed
      identically and the second run took a cache hit.
- [~] More seeds on the crossed design. Superseded by the section below: a
      third seed landed on the primary arm (and changed the finding); the
      other two arms are still at two seeds and are tracked there.

## Crossed design, third seed — landed 2026-12-14

- [x] **A third seed on the primary crossed arm.** Two seeds cannot estimate
      their own spread; three barely can, and this one changed the finding.
      MUTAG gives +0.300 at seed 2 against −0.400 and −0.900 at seeds 0 and 1,
      with the same best attributor on both backbones. The "negative at both
      seeds" wording is withdrawn throughout and every per-seed sentence is
      now generated from a list macro. Full detail in `LIMITATIONS.md`.
- [x] **A third seed on `crossed_hard` and `crossed_mm`.** Done 2026-12-17.
      All three arms now carry three seeds; the pooled count is 9. Both arms
      were re-run at seeds 0, 1 and 2 *together* so the new seed arrived with
      its own reproduction control, and only seed-2 was landed so the
      pre-guard GraphMask cells the revalidation table reads stay intact.
      Control: 0 differing field-molecules over 800 records on the 20
      non-GraphMask cells of each arm; `crossed_hard`'s GraphMask cells match
      the `gm_revalidation` overlay exactly, as the primary arm's did.
      Artifacts: `reproduction_control_seed2.json` in each arm.

      **It weakened the findings, as the primary arm's third seed did.**
      MolMotifHard gives +0.100 (p=0.950) against +0.900 and +0.700, and is
      the first seed where that arm's backbones disagree about the best
      attributor, so "the replication gives the opposite answer" is withdrawn
      for a difference in central tendency. MolMotif gives +1.000 (p=0.017),
      the design's only comparison to clear 0.05 — which falsified the
      "nothing reaches p<0.05" sentence in the abstract and three body
      passages. All of it is now generated rather than asserted.

- [x] **Decide whether the couplings stay at n=15 on all three arms.**
      Done 2026-12-17, and resolved rather than labelled. Reporting per seed
      was the obvious move and is the wrong one: it drops n to 5, where only
      a perfect |rho| = 1.000 is reachable, so it trades an approximation for
      a test that cannot resolve anything. Raising `_EXACT_MAX_N` is not
      available either (15! is 1.3e12). The couplings now fall back to a
      **Monte Carlo permutation test** over 200,000 relabellings of the
      observed ranks, seeded fixed for reproducibility, reported with its
      Monte Carlo standard error (<=0.002 here). The t-approximation is used
      nowhere in the crossed section any more. Validated against enumeration
      at n<=10 across twelve random draws: largest discrepancy 0.58 MC
      standard errors.

      **It changed a judgement.** MUTAG/GPS reads p = 0.039, and the paper
      had declined to call it significant *because the test was untrustworthy*.
      That ground is gone -- the permutation test returns essentially the same
      number. The body now declines it for the right reason instead: 6
      couplings, no multiplicity correction, so one crossing 0.05 is close to
      what the design produces by chance.
- [ ] **Decide whether the primary arm's coupling should stay at n=15.** Three
      seeds take it past the n=10 exact-enumeration ceiling, so its p-values
      are now the t-approximation the rest of the section disavows. Options:
      raise `_EXACT_MAX_N` (11! is forty times 10!, 12! four hundred — likely
      impractical in pure Python), report the coupling per seed instead of
      pooled, or keep the approximation and the label. Currently labelled.

## Independent recomputation pass, and the JCIM retarget — 2026-12-14

- [x] **Fix the figure that dropped a seed.** `fig_metric_sensitivity` panel
      (b) truncated its seed loop against a two-marker tuple and omitted the
      third seed — the one that inverts the sign — from the published figure.
      It now raises rather than truncates, and
      `tests/test_crossed_figure_plots_every_seed.py` pins plotted seeds ==
      landed seeds, against both a synthetic arm and the built PDF.
- [x] **Restore the macro-typo guard.** The f-string wildcard in
      `tests/test_macros_resolve.py` accepted any name ending in `Rho`, `N`,
      `P`, `Dataset` or `Backbone`. Replaced with an explicit `CONDITIONAL`
      list; detection re-verified against three planted names.
- [x] **State the audit-code difference behind the third seed.**
      `schema_provenance()` reports it per arm, `RESULTS.md` tabulates it, and
      the body says it where it reports the seed.
- [x] **Audit the couplings for ties too,** and stop asserting which way the
      correction moves. `coupling_tie_audit` and
      `exact_spearman_critical_from_values` compute it; both tied comparisons
      move the resolution limit *down*, which is the opposite of what two
      earlier drafts claimed.
- [x] **Retarget the submission package to JCIM,** from the current ACS
      guidelines, with every requirement marked verified or not established.
- [x] **Say in the abstract what the headline numbers exclude.** The crossed
      coefficients were already computed over the five unaffected attributors
      and the tables already printed the six-attributor figures as superseded,
      but the abstract said only ``the \crossFiveAN{} unaffected attributors''
      without saying unaffected by what. It now names the GraphMask
      instrumentation fault and says the method is held out until revalidated.
      The four-sentence draft in `SUBMISSION.md` says the same. Trimmed three
      sentences elsewhere to stay under the 350-word ceiling the test enforces
      (348).
- [x] **TOC graphic: resolved, and it was required all along.** The ACS
      specification document (fetched and text-extracted 2026-12-15) says "A
      graphic must be included with each manuscript", with no article-type
      exception — the author-guidelines page, which only names Viewpoints,
      Reviews and Perspectives, is not the whole rule. The paper had none.
      `paper/figs/make_toc_graphic.py` now builds one at the exact 3.25 × 1.75
      in cap, in EPS and 300 dpi RGB TIF, from numbers read out of
      `macros.tex`; `main.tex` places it on the last page under the required
      label. **Needs your sign-off on the three statistics chosen and on the
      originality declaration.**
- [x] **Figure widths: the submission file was claiming compliance it did not
      have.** It said every figure was "drawn at 7.0 in wide = 504 points ...
      No figure needs resizing". They were drawn at 7.1 in, and the text block
      renders full-width figures at 508.3 ACS points against a 504 maximum,
      single-column at 244.1 against 240. Figures are now drawn at 7.0 in, the
      overage is stated with the point/bp conversion spelled out, and
      `tests/test_figure_sizes.py` measures it every run. Whether those bands
      bind the initial-submission PDF at all is **not established**.
- [ ] **Resolve the three JCIM questions still open** under *Open items before
      submitting* in `paper/SUBMISSION.md`: manuscript file format at initial
      submission, licence and copyright options, and abstract length. All three
      live on `pubs.acs.org`, which refuses automated fetches (HTTP 403), so
      they need a browser or the submission form itself. None should be
      answered from memory.
- [ ] **Cut a fresh release tag at submission and deposit it to Zenodo.** The
      existing `v1.0.0-jcheminf` holds one of the seven artifact arms; the six
      it is missing carry the crossed design, the signed-oracle arm and the
      GraphMask revalidation. The manuscript now says so rather than claiming
      otherwise, but until a new tag exists there is no immutable archive
      behind most of the abstract. Do **not** rename the old tag — the
      existing Zenodo archive is keyed to it; add a second one.
- [ ] **Decide the abstract.** JCIM's stated instruction is 3–4 sentences and
      ours is ~350 words. A four-sentence draft is in `SUBMISSION.md`. Whether
      the instruction is enforced for Articles was not checked.
- [x] **Re-run a landed seed under one code version.** Done 2026-12-15 and
      committed as `results/artifacts/crossed_repro/`. 24 cells, 0 failed. The
      20 non-GraphMask cells reproduce exactly (0 differing field-molecules
      over 29 shared fields, 800 records); the 4 GraphMask cells differ in
      1,666 and match the `gm_revalidation` overlay exactly instead. So the
      schema confound is bounded by measurement, and the overlay is
      reproducible from its configuration. The arm is excluded from every
      coefficient via a `REPRODUCTION_CONTROL` marker.
- [x] **Land future seeds on an existing arm with a reproduction diff
      attached.** The procedure exists (`reproduction_diff()`, the marker,
      `tests/test_reproduction_control.py`) and was followed by hand for the
      2026-12-17 third seeds: run the arm at *all* its seeds, diff the old
      ones, land only the new one. It is now a precondition rather than a thing
      someone remembers. `land_arm.py` refuses (exit 3) to land onto an arm
      that already holds seed directories unless it finds a
      `reproduction_control*.json` carrying a real diff block — in the run,
      where it belongs, since the diff has to be computed before the landing
      overwrites what it compares against, or in the arm, where the third
      seeds' controls were put. A control that *reports* differences still
      counts: `crossed_hard` landed with 1,611 differing field-molecules, all
      four GraphMask cells, deliberately, and refusing on nonzero would have
      blocked the very landing the measurement existed to describe. A diff over
      zero cells does not count, because it reads exactly like a perfect
      reproduction. `--uncontrolled` overrides it and prints that it did,
      separately from `--force`, since an uncontrolled landing and an
      incomplete one are different things.

## Model selection on small validation splits (opened 2026-12-18)

- [ ] **Decide whether model selection should use a continuous monitor for
      every cell, not only weighted ones.** `models/train.py` already selects
      by AUC when `train.class_weight` is set (`select_by_auc`), and by
      validation *accuracy* otherwise. Accuracy over MUTAG's 19-molecule
      validation split is quantised to steps of 1/19, which is what let an
      epoch-1 fluke be kept for a whole 150-epoch budget
      (see `LIMITATIONS.md`, "A validation split small enough to break model
      selection"). The warmup guard shipped as `MODEL_SELECTION_VERSION = 2`
      is a backstop against the pathological case; it does not make a
      19-point accuracy a good selection signal.

      Not done unilaterally because it would change model selection for the
      entire matrix and therefore every trained checkpoint and every number
      downstream of one — a methodological decision, not a repair. If taken,
      it needs its own `MODEL_SELECTION_VERSION` bump, a full re-run, and a
      reproduction control against the committed numbers.

- [x] **JCIM blocker 3b (back matter) was already done; the checklist was
      stale. 2026-12-20.** `paper/SUBMISSION.md` listed `Corresponding
      Authors`, `Author Contributions` and `Funding and Competing Interests` as
      **missing from the manuscript** and `Data and code availability` as
      sitting after Acknowledgements under the wrong heading. All four had been
      fixed; nothing checked, so the list stayed wrong for three days. Verified
      by reading the section order out of `body.tex` rather than by eye: the
      five sections the accepted M-JEPA manuscript carries are all present and
      in its order, with Acknowledgements inserted --- deliberately, since
      M-JEPA has none and ours carries the generative-AI disclosure the
      guidelines ask for.
      **Pinned by `tests/test_back_matter_structure.py`** (10 tests) so the
      structure cannot regress and the checklist cannot go stale again without
      a test failing: each accepted section present, the order, ACS's heading
      rather than ours, an ORCID and an email per author in the corresponding
      block, funding and competing interests both covered, and the AI
      disclosure protected against being "tidied" toward the exemplar by
      someone reading only the comparison table.
      **Blocker 3 (abstract length) is also resolved**: 248 words against the
      239 JCIM accepted from this author, held by a test. Only the sentence
      count remains over the "3--4 sentences" instruction, which M-JEPA's
      accepted five-sentence abstract shows is not enforced literally.
      **Reference style is the one structural difference left** --- ours is
      initials-first, ACS is surname-first --- and is deliberately deferred,
      as `SUBMISSION.md` recommends, because ACS typesets the version of
      record itself.

- [x] **The archive-gap sentence now accounts for the backbone extension.**
      Landing `selection_backbones` took the arms outside tag
      `v1.0.0-jcheminf` from 8 to 9. The count was already computed from
      `git ls-tree` on each build so it could not go stale, but the prose
      enumerating *what* those arms carry named only the crossed design, the
      signed-oracle arm and the GraphMask revalidation. It now names the
      cross-backbone gating extension too, guarded on
      `\ifHasGateBackboneExtension`.

- [ ] **Everything left on the JCIM checklist needs the author, not the
      build.** Licence on the Journal Publishing Agreement (do not assume
      CC BY); sign-off on the three TOC-graphic statistics --- confirmed
      current 2026-12-20, `26 of 30`, `1 of 16`, `3 of 12`, none of which
      reads from the new records root --- and on the originality declaration;
      the ChemRxiv DOI and version; whether the institutional address is still
      live; and a fresh release tag plus Zenodo deposit, keeping
      `v1.0.0-jcheminf` unrenamed because the existing deposit is keyed to it.

- [x] **RESOLVED 2026-12-21 by option 1: the arm is landed, 84 cell-runs, 0
      failed.** The author chose the pinned toolchain. SubgraphX ran in
      `/home/user/msdeps/sgx-venv` (torch 2.9.1, PyG 2.8.1, captum 0.2.0,
      dive-into-graphs 1.1.0) and **loaded** the main run's checkpoints rather
      than training its own: `Saved checkpoint` appears 0 times in its log,
      and the two checkpoints it loaded are among the twelve the main run
      used. The cross-toolchain comparability argument the option required is
      not an argument — `land_arm.py` ran `audit.consensus_gate` over the
      merged block and raised nothing, which is the check that the SubgraphX
      cells audited the same molecules against the same predictor as their six
      siblings.

      Landed with a reproduction control at
      `results/artifacts/selection/reproduction_control_mm.json`, recording
      both halves: the committed cells do **not** reproduce (84 cells, 10,731
      records, 139,846 differing field-molecules, every cell affected), and
      the replacement **does** (10 of 84 cell-runs re-run from the same
      checkpoints under today's code: 555 records, 43 fields, **0**
      differing). The determinism half is scoped — MUTAG × GINE × five
      gradient/mask attributors at seed 0, not SubgraphX, not PGExplainer, not
      MolMotif. The earlier "two independent runs agree 72/72 bit-for-bit"
      line had no artifact behind it and is not relied on; this measured
      subset replaces it. The MUTAG and MolMotif cells of
      `results/artifacts/selection` are **no longer provisional**.

- [x] ~~**DECISION NEEDED: SubgraphX is unreproducible on this toolchain, and
      it blocks replacing the MUTAG/MolMotif cells.**~~ Opened 2026-12-20,
      closed 2026-12-21 (see above).
      The committed numbers for those two arms are now *proven* irreproducible
      (two independent runs under today's code agree 72/72 bit-for-bit; the
      committed arm agrees with neither, max difference 0.498). The
      replacement run is ready except for SubgraphX, which cannot run here:
      DIG needs `torch_sparse`, whose wheels stop at torch 2.9.1 against this
      environment's torch 2.11.0 / Python 3.13, and PyG has dropped the
      dependency entirely. Patching DIG's import was rejected as it would
      change what SubgraphX computes, unverifiably.

      Three ways out, none of them free, and the choice is the author's:

      1. **Pin an older toolchain** (torch <= 2.9) in a separate environment
         and re-run only the SubgraphX cells there. Keeps all seven
         attributors; costs a second environment and a cross-toolchain
         comparability argument.
      2. **Drop SubgraphX from every dataset**, making the arm six
         attributors throughout. Internally clean and already matches
         `selection_backbones` and `selection_delete`; costs a published
         attributor and some rewriting.
      3. **Report six attributors for these two arms with SubgraphX
         disclosed as unreproducible.** Cheapest; leaves the arm internally
         inconsistent, which `audit.consensus_gate` will keep flagging, and
         `land_arm.py` currently refuses.

      Until this is decided the MUTAG and MolMotif cells of
      `results/artifacts/selection` stay provisional, and both the record and
      the manuscript say so.

- [~] **A label-free detector of degraded explanations — tested, not found.**
      Opened and closed on 2026-12-20. The OpenADMET arms suggested that the
      gap between accuracy loss and faithfulness loss under shift might warn
      that an explanation had gone bad without needing an answer key. Validated
      against the 155 answer-key arms, it does not: rho = -0.006 (faithfulness
      drop), +0.080 (accuracy drop), -0.070 (excess), all p > 0.32, holding
      under both normalisations and within every dataset.

      An exhaustive sweep of all 13 label-free signals, Bonferroni-corrected
      over 26 tests, leaves **0 survivors** from 4 nominally significant.
      Nearest miss `fidelity_ratio`: rho = +0.247, p = 0.00196 against
      alpha = 0.00192.

      **The out-of-sample test ran 2026-12-21 and did not confirm.** 25 arms
      on CrippenLogP, 150 cell runs: registered one-tailed rho = -0.749,
      p = 1.0000, power 0.32 against the predicted 0.247. Outcome **NOT
      CONFIRMED**, which by Amendment 2's rule is not a refutation. Reported
      in `RESULTS.md` and `results/PREREGISTERED_TEST_crippen.md`.

      **But the test set cannot settle it either way**, found afterwards and
      recorded in `results/POSTHOC_crippen_test.md`: ground-truth AUROC never
      rises above chance on CrippenLogP — 0.357 to 0.562, median 0.438, 0 of
      25 arms clearing 0.60 — so the registered target is a 0.022 wobble in
      noise. The pre-registration set no gate on whether its target was
      measurable. Also recorded there: the coefficient is large and negative
      (two-tailed p = 1.6e-05, rho = -0.545 after centring within backbone),
      which we report without interpreting, because two chance-level
      quantities from the same rankings can be coupled arithmetically.

      **The powered synthetic transfer test CONFIRMED, 2026-12-21.** 720 cell
      runs, 0 failed, 120 arms over 4 generated ShapeGGen parents: registered
      one-tailed **rho = +0.286, p = 0.0008, power 0.86**, outcome
      **CONFIRMED**. Amendment 1's measurability gate passed — 90 of 120 arms
      clear 0.60 gt_auroc on the unshifted control, best 0.873, median
      arm-half 0.705 — so unlike CrippenLogP the registered target is a drop
      in something that was being recovered. Post hoc: centring within
      backbone leaves rho = +0.267, p = 0.0032, with 4 of 5 backbones carrying
      it internally, so it is not a backbone artefact. Declared secondary
      (measurable arms only): rho = +0.239, p = 0.0115, n = 90, underpowered.
      Reported in `RESULTS.md`, `results/PREREGISTERED_TEST_synthetic.md` and
      `results/POSTHOC_synthetic_transfer.md`; paper Section "A powered test
      on planted ground truth".

      The observed +0.286 sits close to the +0.247 the original search
      reported — the effect the search found is the effect that appeared on
      data the search never saw.

      **Still open, and this is the limit of the claim.** The effect is weak
      (8.2% of rank variance: ranks arms, does not judge a molecule) and it is
      on *planted graph structure, not chemistry*. Nothing establishes that it
      transfers to a molecular benchmark, and the transport analysis shows a
      signal's behaviour does not carry across attributor families. The
      matched-molecular-pair ground-truth dataset from R1.2 is now the
      critical path, not an extension: it is the only way to test this on real
      molecules, and CrippenLogP's failure removed the one real-molecule
      answer key we thought we had.

- [~] **R1/R2 remediation programme, opened 2026-12-20.** The author's
      decision after a reviewer-style read: fix the first rejection's two
      unaddressed holes rather than resubmit around them. Ordered by
      (impact x feasibility), not by reviewer number.
      1. **[x] Inert occlusion operator.** DONE 2026-12-20. The one that
         could have turned the headline into an artifact: "faithfulness is not
         correctness" was measured under a single node-zeroing operator that
         is near-inert where the label is structural. A deleting operator was
         built, wired into the audit behind `occlusion_deleting`, and the
         whole selection sweep re-run with both operators computed on the same
         molecules, against the same checkpoint, in the same forward pass ---
         180 cell runs (`results/artifacts/selection_delete`,
         `results/OCCLUSION_MATRIX.md`,
         `results/occlusion_operator_matrix.json`).

         **The headline survives.** Seed-pooled, faithfulness against
         ground-truth localisation is rho=+0.042 (p=0.748) under zeroing and
         +0.043 (p=0.743) under deleting; largest gap between the two on any
         split 0.065 in rho. Indistinguishable from zero under both.

         **Per molecule the operator matters enormously**, and that is now a
         result rather than a caveat: 11,740 of 28,971 molecules (40.5%) flip
         the sign of their faithfulness score, and the attributor a
         faithfulness-only ranking picks changes in 15 of 30 families. The
         occlusion operator is a free parameter that published comparisons do
         not report.

         Replicated independently on the OpenADMET arms, where it is far less
         disruptive (pick changes in 1 of 6 families) --- the zeroing
         operator's bluntness is a property of topology-carried synthetic
         labels more than of molecular property prediction.

         **Residuals**, all recorded in `LIMITATIONS.md`: the reproduction
         control failed on MUTAG and MolMotif, which retrained fresh
         checkpoints during the run, so those two arms cannot be read beside
         the committed numbers (the within-run comparison is unaffected); and
         on the three arms that do reproduce, the lead relationship is
         positive and marginally significant (+0.347, p=0.038) where on all
         five it is null --- under *both* operators, so it is an arm-subset
         disagreement and not an operator effect, and it is not resolved.
         ShapeGGen remains an order of magnitude below the molecular
         benchmarks and BA-2Motifs is still blocked on an HTTP 403; neither
         now matters to the claim, since the claim was tested directly on the
         molecular arms instead.
      2. **[x] R1.3, the 7-attributor comparison ran only on GINE.** DONE
         2026-12-20. `scripts/attributor_transport.py` crosses the two
         selection roots into one grid: 6 attributors x 5 backbones x 5
         datasets x 2 splits x 3 seeds = 930 cell runs, every entry on the
         identical grid. Result (`results/ATTRIBUTOR_TRANSPORT.md`,
         `results/attributor_transport.json`, Table `tab:transport`): the
         ranking does NOT transport. 4 of 5 backbones have different leaders;
         top-1 agreement with GINE is 18.3%, indistinguishable from the 16.7%
         of random choice (p=0.624), against a same-backbone-different-seed
         control of 58.7%. Survives leave-one-attributor-out on both metrics.
         PGExplainer is last of six on GINE and first on AttentiveFP.
         Residuals: all five backbones are message-passing (GPS is only in the
         smaller crossed design), and PGExplainer on AttentiveFP uses a
         modified node-embedding selection — both disclosed in the paper's
         limitations section and in `LIMITATIONS.md`.
      3. **[ ] R1.2 / R2, unrealistic ground-truth datasets.** The deepest
         hole, and the most expensive: single-substructure synthetics plus a
         SMARTS nitro proxy on MUTAG. A paper arguing that answer keys do not
         describe models is itself resting on toy keys. OpenADMET was the
         reviewers' suggestion.

         **Scoped 2026-12-20, and the suggestion does not do what the review
         implies.** OpenADMET's released datasets (openadmet.org/datasetsmodels,
         hosted on HuggingFace) are *molecule-level* endpoint measurements —
         CYP Challenge 35.5k rows, PXR 28.7k, Octant CYP 51.4k, ExpansionRx
         15.2k across 9 ADMET endpoints, ASAP-Polaris antiviral, pKa 717,
         AHR induction. Licences are stated and permissive (Apache-2.0,
         CC-BY-4.0, CC0 on the teaser; the Phare Bio set is "OTHER" and the
         ExpansionRx train/blinded-test splits list no licence). **None is
         described as carrying per-atom rationales.** So adopting OpenADMET
         gives realistic molecules and realistic endpoints but *no answer key*
         — it cannot replace MUTAG/MolMotif/Benzene/FluorideCarbonyl on the
         ground-truth axis. Verify the HuggingFace pages for credentialing
         before any download (Hard Rule 4); the site itself does not say.

         Two separable follow-ups, and they are not the same task:

         - **[x] Cheap and immediate: OpenADMET on the no-ground-truth axis.**
           DONE 2026-12-20. Three endpoints with usable coverage were loaded
           (LogD 94.6%, KSOL 96.3%, mouse liver microsomal clearance 84.9%;
           the other six OpenADMET endpoints fall below 71% and were not run).
           90 cell runs, `results/artifacts/openadmet`,
           `results/OPENADMET_AUDIT.md`, `results/openadmet_audit.json`.

           All four ground-truth axes are NaN on all 90 cells, and that is
           asserted rather than assumed --- a loader that quietly invented a
           rationale would produce numbers indistinguishable from results. All
           ten answer-key-free axes populate on every cell.

           **The finding is stronger than "the audit still runs".** Under
           scaffold shift, on 2 of 3 endpoints the attribution stops being
           faithful far faster than the model stops being accurate: KSOL loses
           10.3% of held-out r2 and 82.0% of top-1 occlusion agreement (8.0x);
           MLM loses 9.8% and 29.2% (3.0x). A practitioner checking held-out
           error would see a healthy model in both cases. LogD loses neither
           and is reported as the negative result. And the attributor the
           synthetic benchmarks would pick transports to these real endpoints
           in only 3 of 6 comparisons (mean rho +0.283) --- the cross-backbone
           non-transport result again, now benchmark-to-real.

           Still missing on these arms: no ground-truth axis means no
           independent check that the attributions pointed at the right atoms
           to begin with, so an attribution wrong on both splits would not
           show up. That is the expensive half below.

         - **[~] Expensive and genuinely novel: matched-pair-derived atom
           rationales. SCOPED 2026-12-21, see `results/MMP_SCOPE.md`.**
           Yield measured before any compute was committed: 72,527 matched
           pairs over 5,971 distinct molecules (one acyclic cut, variable part
           bounded at 1/3 of its own molecule and 13 heavy atoms, core >= 8
           heavy atoms, median core 21). All 9 endpoints carry over 1,000 pairs
           whose measured change exceeds one endpoint SD; 70,165 such pairs in
           total. 9 endpoints x 5 backbones x 6 attributors = 270 candidate
           arms against the 101 that gave 80% power synthetically. RDKit's own
           `rdMMPA` does the fragmentation, the measurements are the already
           cached OpenADMET expansion set, so there is no new dependency, no
           download and no GPU. **Neither data nor power is a reason not to
           build this.**

           Two things the scope does NOT settle, both recorded on the page.
           First, what an MMP delta licenses as an atom label: the changed
           atoms caused the measured difference, but it does not follow that
           the constant core is irrelevant, so the key labels "atoms that
           caused this difference" rather than "atoms that matter". Defending
           that is the contribution. Second, recoverability --- the condition
           Amendment 1 added after CrippenLogP --- cannot be pre-checked
           cheaply because `node_attr` is not persisted and the `openadmet`
           arm computed no ground-truth axis, which puts that deferred task on
           the critical path.

           MolLedger (arXiv:2608.30636) read 2026-12-21: it evaluates
           attributions against matched pairs and reports its additive
           architecture aligning with MMP changes where other methods do not,
           so the chemical premise is already argued in the literature. Its
           metric is not reusable as a key --- it checks whether attribution
           magnitudes on the changed atoms track the measured delta, suiting an
           architecture whose atom scores sum to the prediction, where this
           framework's ground-truth axis is a ranking metric for which an MMP
           gives a binary atom mask directly.

           **KEY BUILT 2026-12-21, `results/MMP_KEY.md`,
           `results/mmp_key.json.gz`.** 74,129 pair-level key entries across
           all 9 endpoints, from 65,074 matched pairs. Each entry is two
           molecules, the atom indices whose swap moved the endpoint on each
           side, and the measured delta.

           **The unit is the pair, not the molecule, and that was measured
           rather than assumed.** Three labelling rules were tried. (1)
           "implicated by any large-change pair wins" degenerates --- roughly
           18 conflicted atoms per keyed molecule on LogD, more atoms than
           these molecules have. (2) A rate rule with an explicit ambiguous
           class is the honest version and collapses the key to **72**
           molecule-endpoint keys against 12,865 ambiguous atoms on LogD alone.
           That collapse is structural, not a threshold to tune: the atoms of a
           swapped fragment vary together and so are indistinguishable within a
           pair, while the same atom appears in many fragments across cuts so
           its large-change rate averages to the base rate. (3) Keeping the
           pair as the unit works, and is what MolLedger's evaluation also
           does.

           **Cost, stated plainly: this does not drop into the existing
           harness.** `gt_auroc` scores one molecule against one atom mask. A
           pair-level key needs a new scoring path --- does the attributor rank
           the changed atoms above the unchanged ones *for this pair* --- not
           just a new dataset behind the old axis.

           **Still open: recoverability.** Nothing yet shows any attributor
           recovers this key, and Amendment 1's condition forbids writing a
           pre-registered test until that is measured. The key being large is
           not the key being recoverable; CrippenLogP was large too.

           **RECOVERABILITY MEASURED 2026-12-21,
           `results/MMP_RECOVERABILITY.md`. The key IS recoverable on 2 of 3
           endpoints.** 90 arms (GINE, 6 checkpoints x 3 endpoints x 5
           attributors, 60 pairs each): 36 clear the 0.60 floor and 50 beat a
           same-size random fragment of the same molecule, best arm 0.993
           (KSOL/GuidedBackprop). The control sits at 0.50 median across all 90
           arms, so the lifts are real and not an artefact of the key's
           rationales always being small peripheral fragments --- a control
           without which an inverted AUROC cannot be read at all.

           Per endpoint, over the four attributors a test on this key would
           use: KSOL median AUROC 0.748, lift +0.254, 22/24 positive. LogD
           0.584, +0.088, 20/24. **MLM CLint 0.437 against a 0.501 control,
           lift -0.063, only 8/24** --- there the attributors rank the
           experimentally implicated atoms BELOW the molecule's other atoms,
           consistently. A pre-registered test may be written for KSOL and
           LogD; writing one for MLM CLint would repeat the CrippenLogP mistake
           with the sign reversed.

           (The first version of this entry read 72 arms, median lift +0.105
           and MLM CLint -0.050, because the measuring script passed no `task`
           to `build_attributor` and so ran every explainer in multiclass mode
           against a one-output regression head. That is corrected above; the
           superseded numbers are at
           `results/mmp_recoverability_precorrection.json` and the correction
           is recorded in Amendment 1 of
           `results/PREREGISTRATION_mmp_shift.md`.)

         - **[x] Does the all-zero GNNExplainer node mask affect the committed
           `openadmet` arm? No --- and the zero mask was never a property of
           the checkpoints.** `build_attributor(name, model)` defaults
           `task="graph-classification"`, which sets the explainer's mode to
           `multiclass_classification`; against a one-output regression head
           GNNExplainer's objective is degenerate and its node mask comes back
           identically zero. `scripts/mmp_recoverability.py` omitted the
           argument, so all 18 of its GNNExplainer arms were undefined by
           construction. On the same checkpoint
           (`gine_01cf05febeb155e4.pt`, LogD) the mask is identically zero in
           classification mode (1 unique value) and varied in regression mode
           (24 unique values over 24 atoms, range 1.97--3.52).
           `run_all.run_cell` has always passed `task=task`
           (`molsanity/run_all.py:335-336`), so no pipeline cell was affected,
           and the committed arm's aggregates agree: GNNExplainer's
           `atom_gini` is 0.077 (random) / 0.084 (scaffold) and
           `occ_spearman` 0.428 / 0.235 --- low, near-uniform, but not
           degenerate, where an identically-zero mask would give gini exactly
           0. **The committed `openadmet` GNNExplainer cells stand.** The bug
           was confined to the two analysis scripts and is fixed in both, with
           the task taken from each checkpoint payload and three tests pinning
           it. Consequence: the GNNExplainer exclusion in
           `results/PREREGISTRATION_mmp_shift.md` rests on a faulty
           measurement and needs an amendment --- see the item below.

      3b. **[x] The matched-pair shift test ran and came back VOID.**
         Settled 2026-12-22. The gate failed on LogD at 10 target-measurable
         arms of the 12 required; KSOL passed at 20 of 20. Reported in
         `results/MMP_SHIFT_TEST.md` and `RESULTS.md`; the consequences,
         including the three post-hoc repairs refused, are in
         `LIMITATIONS.md`. The coefficient the void run produced was
         rho = +0.389 at one-tailed p = 0.0066 over 40 arms --- in the
         registered direction and larger than predicted --- and is recorded
         only so it cannot reappear as new. The author declined the endpoint
         expansion costed in
         `results/PREREGISTRATION_4_DRAFT_endpoint_expansion.md` on
         2026-12-22, so the real-molecule detector question stays open.
         Original entry follows.

      3b-orig. **[~] The matched-pair shift test is running, and may come back
         void.** `configs/mmp_shift.yaml`, 40 arms, executed by
         `scripts/mmp_shift_test.py` against
         `results/PREREGISTRATION_mmp_shift.md`. Amendment 2 records the
         forecast: on the control split GINE clears the 0.60 floor on 7 of 12
         LogD checkpoint-arms, so roughly 12 of LogD's 20 registered arms would
         be target-measurable against a gate requiring at least 12. KSOL's gate
         is safe at 12 of 12.

         **Contingency, planned rather than improvised.** If LogD voids the run,
         the answer is NOT to lower the floor --- that is the degree of freedom
         the document exists to prevent, and Amendment 2 says so with the
         control-split values already in hand. The answer is a **fourth
         pre-registration restricted to KSOL**, where the key is recoverable by
         a wide margin, buying back the lost power with more arms rather than a
         looser gate: additional attributors (the gradient family is only four
         of the ones the package wraps) and, if needed, additional endpoints
         from the nine the key covers whose recoverability has not yet been
         measured --- HLM CLint, both Caco-2 endpoints, MPPB, MBPB, MGMB. The
         recoverability check must come first on any such endpoint, as it did
         here. Do not write that document until this one has resolved.

      4. **[~] R1.4, edge attributions and post-2021 explainers.** Partly
         addressed 2026-12-21 by wrapping PyG's `AttentionExplainer`
         (`molsanity/attributors/attention.py`, 26 tests), the one algorithm
         the installed PyG exposes that was not already wrapped. It is
         edge-native and it formalises a practice rather than adding a method:
         attention weights from GAT and AttentiveFP encoders are routinely
         published as chemical interpretation, and this package can test that
         against a rationale exact by construction.
         Measured with PyG's own hook, GAT and AttentiveFP emit coefficients
         and GCN, GINE and MPNN do not, so the attributor refuses on three of
         five backbones with `NotImplementedError` (recorded as *skipped*, not
         *failed*) and any table including it is unbalanced --
         `BACKBONE_RESTRICTED` names the restriction.
         Validated on the committed MolMotif/GAT checkpoint: edge-mask Gini
         0.1989, median 43 distinct values per molecule (so not the degenerate
         GraphMask readout), node GT AUROC 0.737 over 63 molecules. **Those are
         adapter validations from a standalone probe, not results** -- no
         pipeline cell has run.
         `configs/attention.yaml` is written, proven to invalidate no existing
         cell (`hash_config(stage_config(...))` = `e1a48ee568d62d46` for a
         completed GAT cell under both the old and the new config), and is
         waiting on the matched-pair run.
         **RUN 2026-12-22: 60 cell-runs, 60 landed, 0 skipped, 0 failed.**
         Median accuracy 0.900 against median ground-truth AUROC 0.496, with
         7 of 60 cells at or above the 0.60 floor, MUTAG inverted on both
         architectures, and attention last of seven attributors on a
         like-for-like 60-cell comparison. Reported in
         `results/ATTENTION_ARM.md` and `RESULTS.md`. The 121 retrained
         checkpoints are committed as this config promised, including the
         first GAT and AttentiveFP weights for Benzene and FluorideCarbonyl.
         The standalone probe's 0.737 turned out to be representative of its
         one MolMotif/GAT cell (the run measures 0.749-0.756 there) and
         unrepresentative of the arm --- recorded in `LIMITATIONS.md`, because
         that is what a single-cell validation is worth.
         **It was also described here as costing no training. That was wrong,
         and the reason is worth more than the correction.** Checked against the
         disk on 2026-12-21: six of the ten cells hit cache, and four do not,
         because no GAT or AttentiveFP checkpoint survives for Benzene or
         FluorideCarbonyl anywhere. The hash check above was run on a *MUTAG*
         GAT cell, where a checkpoint does exist; it proved the config
         equivalence it was asked about and said nothing about whether the file
         it would resolve to is present. The arm therefore trains
         4 cells x 3 seeds x 2 splits = 24 models first. The author's decision
         (2026-12-21) is to run all ten regardless, rather than narrow the arm
         to three datasets. The four missing checkpoints are a separate finding
         in their own right, recorded in `LIMITATIONS.md`, because those cells
         also feed the pooled selection result the paper now leads with.
         **Still open, and the edge half more than the first write-up of this
         item said.** Eq. (motifscore) is node-only, and the edge mask is not
         stored either: each edge-native adapter projects it onto endpoint
         atoms and the edge vector is then read by nothing -- no consumer of
         `Attribution.edge_attr` exists outside `molsanity/attributors/`, and
         `MoleculeAuditRecord` has no attribution field at all. Persisting it
         would bump `AUDIT_SCHEMA_VERSION` and invalidate every cached cell, so
         it waits for the in-flight run. `tests/test_edge_attribution_scope.py`
         pins the current state in both directions so the claim and the code
         cannot drift apart again.
         CF-GNNExplainer, RCExplainer, GSAT, GFlowExplainer and Myerson/MAGE
         are all still absent, none of them shipping with PyG.
      5. **[x] R2, one-sided tests** (2026-12-21). The one-sided paired
         Wilcoxon is computed, FDR-corrected over its own family and printed as
         a `q_1` column beside the two-sided one, in the package
         (`molsanity/audit/stats.py`) and the generator
         (`paper/figs/msdata.py`) alike; a test asserts neither derives it by
         halving. **The manuscript's previous answer contained a false claim
         and it has been withdrawn.** It told the reader to halve every p and
         asserted that no conclusion turned on the choice. Halving is correct
         only where the observed effect runs in the hypothesised direction --
         where it runs the other way the one-sided p is 1 - p/2 and rises
         toward 1 -- and on these data the effect does run that way in 26 of 26
         tests, so halving happened to be right, which is a property of the data
         and not a licence. The second claim was simply false: at q <= 0.05 the
         two-sided family declares 25 of 26 selections significant and the
         one-sided family 26. The one that moves is Fidelity+ on
         MolMotif/GINE in distribution, q = 0.091 against q_1 = 0.046, crossing
         both raw and after Benjamini-Hochberg. It is reported as borderline,
         not promoted; the selection argument rests on the 25 significant under
         either reading. A first screen using the sign of the paired median
         flagged three reversed cases and was wrong -- all three have a median
         of exactly zero with a one-directional signed-rank sum, so the median
         cannot see the direction. `tests/test_sidedness.py`, 15 tests.
      6. **[x] R2, fingerprint-clustering split** (2026-12-21).
         `molsanity.data.splits.fingerprint_split`: Taylor-Butina on ECFP4 at
         Tanimoto distance 0.35, whole clusters assigned by the same rule the
         scaffold split uses, `FINGERPRINT_SPLIT_VERSION` in the cache key.
         Measured against scaffold and random on all 15 real-molecule datasets
         that load (`results/SPLIT_RULES.md`); DILI and hERG skipped, PyTDC not
         installed, logged per Hard Rule 4.
         **The headline result did not survive its own validity check and is
         reported as not surviving.** The fingerprint rule leaves fewer test
         molecules with a close training analogue on 15 of 15 datasets under
         ECFP4 at 0.65 — the kernel and threshold it clusters on — and on 8 of
         15 under MACCS at 0.85, sign test p = 1.000. The report states the
         circularity before the numbers and the verdict branches on the sign
         test. What may be claimed: an alternative grouping that does not
         require a shared ring system exists, is wired in, and gives different
         folds on every dataset. **Still open: no audit cell has been run
         across a fingerprint split**, so nothing is known about what
         attributions do under it. That is a sweep, and it must wait for the
         matched-pair run to finish.
         Byproduct worth keeping, in LIMITATIONS.md: under the *scaffold*
         split, 0.620 / 0.622 / 0.600 of test molecules on OpenADMET
         KSOL / LogD / MLM CLint have an ECFP4 >= 0.65 training neighbour
         (random: 0.889 / 0.884 / 0.871). The rule halves the leakage and does
         not remove it, so "scaffold shift" overstates the regime.
      7. **[x] R2, introduction restructure** (2026-12-21). The nine-item
         contributions list, each item a paragraph of macro statistics, is
         replaced by prose organised around the answer-key argument, with
         section pointers instead of restated numbers. Every statistic removed
         was checked macro-by-macro to appear later in the body first — all 20
         sampled did, which is the evidence for the objection. Intro macros
         ~60 -> 11; 58 pages from 59; `check_macros` clean.
      8. **[ ] R1.4 edge attributions remains the only untouched R1 item**, and
         one latent LaTeX defect was fixed in passing: `\ifHasCrossedTie` in
         body.tex opened and never closed. With that flag false TeX would skip
         for a `\fi` that does not exist and swallow every remaining section;
         the arm that sets it is optional. `test_every_conditional_in_the_body_is_closed`
         and `test_the_build_log_reports_no_incomplete_conditional` now guard it.

- [~] **Pre-registration 5 (SoM) sweep running** — 250 cell-runs, 125 arms, power 0.873. Resume command and follow-up steps are in the session task list; `scripts/som_test.py` computes the result, `make_tables.py` emits the macros, and the manuscript section is already written for either outcome.

- [ ] **Persist per-atom attributions so ranking-agreement tests are possible.**
      `scripts/key_geometry.py` finds that GNNExplainer's mean localisation sits
      within 0.03 of a ring-membership baseline on both real-molecule keys
      (0.308 vs 0.303 on AZ-SoM, 0.158 vs 0.128 interim on ActivityCliff). That
      is a coincidence of means and cannot be upgraded to "the rankings agree"
      from the existing artifacts, because cells persist aggregates only and the
      trained models are not checkpointed. The direct test is a per-molecule
      Spearman between each attributor's atom ranking and the structural
      baselines, which needs `node_attr` written per (cell, molecule). Not done
      mid-sweep: changing what a running experiment records would invalidate its
      own checkpoints. Claimed in RESULTS.md and LIMITATIONS.md as unestablished.

- [~] **Pre-registration 6 (activity-cliff) sweep running** — 250 cell-runs,
      125 arms, power 0.873, resumable via `scripts/cliff_checkpoint.sh`. An
      interim look at 30 cells is disclosed in `results/PREREGISTRATION_cliff.md`
      and changed nothing. `scripts/cliff_test.py` computes the result,
      `make_tables.py` emits the 19 macros, and the three-branch manuscript
      section in `paper/body.tex` is written for either outcome.

- [x] **DONE 2026-12-24 — Shuffled-key control on an AttentiveFP cliff arm.**
  Run on three arms by `scripts/shuffled_key_control.py`; reports in
  `results/SHUFFLED_KEY_CONTROL*.md`. The artefact is ruled out: on
  AttentiveFP/CHEMBL214_Ki the real key gives 0.710-0.808 and permuted keys give
  0.499-0.505, with 0 of 20 permutations reaching the real score on any
  attributor. The procedure was then checked against itself on two arms where it
  should *not* separate, and it did not — GCN on the same target returns real
  below permuted (20/20 permutations beating the real key on two attributors),
  and AttentiveFP on CHEMBL264_Ki, the target where it failed, returns real
  indistinguishable from permuted. One procedure, three outcomes, matching the
  three arms' known behaviour. Original entry kept below for the record.

- [ ] ~~**Shuffled-key control on an AttentiveFP cliff arm.**~~ Two targets now show
  AttentiveFP's gradient attributors at 0.705 and 0.797 against the activity-cliff
  key, with every other backbone at 0.256-0.382 and no overlap. The gap is not
  explained by ordering accuracy (MPNN orders better on CHEMBL214_Ki and still
  localises at 0.335). What is not excluded is an artefact in how AttentiveFP's
  node gradients are extracted. The control: score the same attributions against
  a permuted answer key and confirm the result collapses to chance. Blocked on the
  fact that `scripts/cliff_validation.py` persists aggregates only and does not
  checkpoint models, so the arm must be re-run with the model saved. Cheap once
  the sweep releases the cores. **Owed before this is reported as a finding
  outside `results/PREREGISTRATION_cliff.md`.**

- [ ] **Convert the remaining 13 multi-line `write_text()` calls to explicit
      UTF-8.** The single-line forms were done mechanically on 2026-12-26 after a
      cp1252 `UnicodeDecodeError` killed every Windows run; these were skipped
      because a regex cannot safely rewrite a call spanning lines. Until then,
      Windows runs need `PYTHONUTF8=1`, which is a mitigation rather than a fix.
      Find them with:
      `grep -rn "write_text(" molsanity/ scripts/ --include=*.py | grep -v encoding=`

- [ ] Record `split` and `seed` in every checkpoint payload, and re-emit the
      existing manifest with them where recoverable. Today the payload's config
      hash identifies the model configuration only, and the same hash appears
      under two datasets, so no held-out claim resting on a checkpoint can be
      fully verified. See LIMITATIONS.md.
- [ ] Re-derive the R1.6 matched comparison from per-seed records rather than the
      pooled table: match on per-checkpoint accuracy and calibration, hold the
      predicted class fixed per molecule, and cover more than IntegratedGradients.
- [ ] Triage MAGE against the correct paper (Bui et al., ICML 2024, Myerson-Taylor
      Structure-Aware Graph Explainer). The earlier exclusion was based on an
      unrelated repository and has been withdrawn.
- [ ] Registering the three model-blind baselines in `ATTRIBUTORS` silently widened
      every script whose default is "every known attributor" from 5 to 13,
      SubgraphX included. The edge re-run was relaunched with an explicit
      five-attributor list after 78 minutes had gone into a 13-attributor sweep
      that would also not have been comparable with the table it replaces. Scripts
      that sweep attributors should name them, or opt in to the registry
      explicitly rather than inheriting it.

- [ ] **Recompute the edge-attribution statistic per molecule.** Every edge AUROC
  in `results/edge_attribution.json` pools all edges of all molecules into one
  ranking, which compares scores between molecules and assumes a comparable scale.
  Report the per-molecule distribution (median, IQR, fraction below chance) so the
  projection finding rests on molecules rather than on 25 pooled cell statistics.
- [ ] **Repeat the new-explainer comparison on a key no trivial baseline solves.**
  The MAGE benchmark runs on SynthMotifs, where ring membership scores 1.000
  without consulting the model, so it cannot rank attributors by faithfulness.
- [ ] **Run a paired equivalence test for MAGE against the structural baselines**,
  or state plainly that none was run. The current table reports a difference of two
  means on shared molecules, which does not license an equivalence claim.
- [ ] Wire GFlowExplainer and GraphCFE, now that `_graphframex_api.py` unblocks
  them; both carry the same training cost problem as RCExplainer on 4 CPU cores.

- [ ] **Run GFlowExplainer on a suitable key, on hardware that can afford it.** The
  wrapper is written and its upstream defects are handled; what is missing is a
  benchmark no trivial baseline solves, and a machine where training does not take
  days. Both are prerequisites, not one.

- [ ] **Ask the MAGE and GraphFramEx authors to add a licence.** Neither repository
  carries one, so neither can be legally reused by a reader reproducing those
  comparisons. MolSanity redistributes no upstream code, so this blocks third-party
  reproduction rather than this paper.

## Before submitting to JCIM — the archive, in order

Written up in full in `paper/SUBMISSION.md`, §Archiving and the Zenodo deposit.
Each step depends on the one before it; the tag becomes immutable at step 5.

1. Update both preprints. ChemRxiv becomes `/v3`, Research Square `/v2`.
2. Write the resulting DOIs into `paper/SUBMISSION.md` and `.zenodo.json`.
3. Re-cut `v2.0.0-jcim-revision` from the author's machine (tag pushes return
   403 from the build container, and that machine has no global git identity,
   so pass `-c user.name=... -c user.email=...`).
4. Re-run `scripts/verify_freeze.sh`; it must print `OK: … reproduces the
   local build`.
5. Deposit to Zenodo from that tag, using Zenodo's *New version* flow so the
   record has a concept DOI. This cannot be retrofitted later.
6. Never move the tag again.
7. Submit, citing the deposit DOI and both preprint DOIs with version paths.

Decisions still owned by the authors: whether K.I.'s UTS present address
should appear on the Zenodo record as it does on the manuscript, and whether
the Research Square posting is updated or left to lapse.
