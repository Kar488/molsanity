# Preprint / journal submission metadata

Paste-ready fields for the ChemRxiv submission form and, later, the Journal of
Cheminformatics one. The abstract below is the manuscript's abstract with the
LaTeX macros expanded and the PDF's line-break hyphenation removed — it is a
copy of what the PDF says, not a reworded version. If the numbers in the paper
change, regenerate the PDF and re-copy this from it.

## Which venue needs what

The two submissions do not take the same things, and the differences are not
cosmetic — a ChemRxiv deposit takes the built PDF, a journal submission takes
editable source.

| | ChemRxiv (preprint) | J. Cheminformatics (journal) |
| --- | --- | --- |
| Main file | `paper/main.pdf` — the built two-column PDF | `submission/molsanity_latex_sources.zip` — **a PDF is not accepted** |
| Cover letter | not required | required |
| Collection | — (ChemRxiv has categories, not collections) | AI and XAI in Drug Discovery |
| Author contributions | — (the manuscript's own statement stands) | separate form field |
| Data availability | — (§ of the manuscript stands) | separate form field |
| Supplementary | `Additional_file_1..4` | `Additional_file_1..4` |

Everything below the abstract that is marked *(journal only)* can be ignored
for the preprint deposit; it is kept because the journal submission reuses it.

---

## Title

MolSanity: A Reliability Audit for Feature Attributions on Molecular Graph
Neural Networks

## Authors

Karthik Iyer (corresponding, ORCID 0009-0004-0593-1602), Nasser Sabar.
Department of Computer Science and Information Technology, La Trobe
University, Melbourne, Victoria 3086, Australia.

Correspondence: 22557016@students.latrobe.edu.au (institutional);
karthik.iyer@hotmail.com. Give the institutional address as the primary
contact — several publishers verify affiliation against the domain, and a
free-mail-only corresponding address can hold up desk processing.

## Files to upload — ChemRxiv

ChemRxiv hosts the article as a PDF, so the main file is the built PDF, not the
source archive.

| Form field | File | Notes |
| --- | --- | --- |
| Main manuscript | `paper/main.pdf` | The two-column build. Rebuild with `make -C paper pdf` if any number changed; the figures and tables in it are generated, so a stale PDF and a fresh `SUBMISSION.md` can disagree. |
| Supplementary | `submission/Additional_file_1.pdf` | Supplementary notes and summary tables. |
| Supplementary | `submission/Additional_file_2.csv` | Per-cell audit matrix (558 rows). |
| Supplementary | `submission/Additional_file_3.csv` | Across-seed variance (886 rows). |
| Supplementary | `submission/Additional_file_4.csv` | Head-to-head benchmark (520 rows). |

The four additional files are the same in both submissions; only the main file
differs. Do **not** upload the `.md` files in `paper/supplementary/` — that
bundle is the repository's own copy of the generated reports, not a
journal-additional-file set.

## Files to upload — Journal of Cheminformatics *(journal only)*

The journal's form takes an **editable** manuscript file — a Word document, or
LaTeX with figures zipped, which the publisher compiles. **A PDF is not
accepted as the manuscript file there.** Build everything with
`make -C paper submission-files`; it writes to `paper/submission/`.

| Form field | File | Notes |
| --- | --- | --- |
| Manuscript file | `molsanity_latex_sources.zip` | LaTeX sources + figures, flat, no subfolders. Builds under **pdfLaTeX**, which the submission system uses; `main.tex` and Additional file 1 pick their font path with `iftex`, so the same source also builds under XeLaTeX. The builder compiles the staged archive under every engine installed on the build machine, refuses to write the zip if any of them fails, and — where two were available — refuses it if they disagree on page count by more than one. It prints the name of any engine it could not check rather than implying it passed. The archive shipped here was verified under pdfLaTeX; **XeLaTeX was not installed on the build machine and is therefore untested for this archive.** |
| Supplementary material | `Additional_file_1.pdf` | Supplementary notes and summary tables. |
| Supplementary material | `Additional_file_2.csv` | Per-cell audit matrix (558 rows). |
| Supplementary material | `Additional_file_3.csv` | Across-seed variance (886 rows). |
| Supplementary material | `Additional_file_4.csv` | Head-to-head benchmark (520 rows). |

Each is under BMC's 20 MB per-file limit. The manuscript declares all four in
an "Additional files" list and cites them in order in the text, which is what
BMC's technical check looks for.

## Category

Theoretical and Computational Chemistry — machine learning / cheminformatics.

## Keywords

explainable AI; feature attribution; graph neural networks; molecular property
prediction; scaffold split; distribution shift; model reliability;
faithfulness; benchmark; reproducibility

## Licence

CC BY 4.0 — matches the licence Journal of Cheminformatics publishes under, so
the preprint and the journal version do not end up under different terms.

## Abstract (plain text)

Feature attributions justify molecular GNN predictions to chemists but are
rarely audited for reliability: existing frameworks ask whether an explanation
is faithful to the model, not whether it recovers the chemistry or where it
stops being trustworthy. MolSanity audits attributions rather than proposing
one, scoring every (dataset × backbone × attributor × split) cell on six axes
including coherence, faithfulness, ground-truth localisation, stability and
calibration under scaffold shift. Whether faithfulness tracks correctness
depends on which metric is asked: across 4 metrics on 47 ground-truth cells,
our occlusion operator shows nothing surviving leave-one-arm-out (-0.124 under
shift) while Fidelity+ and GraphFramEx's characterisation score reach +0.450
and +0.375 (p=0.002, p=0.009) and survive every refit. Attributor rankings
also need not agree between backbones. Over the 5 unaffected attributors, the
GINE and graph-transformer orderings correlate at -0.400 and -0.900 on MUTAG,
its two backbones within 0.018 test AUC, and at +0.900 and +0.700 on
MolMotifHard, where GINE is further ahead (0.990-0.997 against 0.918-0.953)
and near ceiling, and at +0.600 against -0.359 on MolMotif, whose two seeds
disagree in sign. The benchmarks disagree: the ranking is not a property of
the attributor alone and cannot be read off one backbone or seed. Nothing
shows architecture caused it; nothing reaches p<0.05 by exact permutation,
where only |rho|=1.000 can at n=5. A faithfulness-only ranking misses the
ground-truth-best attributor in 26 of 30 tests, no less often in distribution
than under shift. All of this scores where an attribution points, not its
direction: a mask cannot express a sign. Crippen logP, whose signed per-atom
contributions sum exactly to the label, makes sign checkable: the edge over
each molecule's own constant-sign baseline is positive in 1 of 16 cells
(median -0.111), on occlusion-faithful models at R^2 0.621-0.815, and in 0 of
16 on a graph transformer at R^2 0.499-0.820. Magnitude survives, sign does
not. Whether localisation predicts direction is backbone-dependent: rho=0.012
on GINE against 0.485 (p=0.057) on the transformer, 16 dependent cells each,
neither significant. Limits: 186 of 1260 factorial cells; homogeneity power
0.12-0.34 on 5 arms; an unaudited arm's prediction interval -0.917-+0.924. All
figures regenerate from committed artifacts.

## Collection *(journal only)*

ChemRxiv has no collection field — it files the deposit under the category
above. For the journal: **AI and XAI in Drug Discovery.** The paper is an
explainability-evaluation study on molecular property models, which is squarely
the collection's scope; "Diversifying cheminformatics" is a community/EDI
collection and does not fit.

## Cover letter *(journal only)* — paste-ready

> Dear Editors,
>
> Please consider our manuscript, "MolSanity: A Reliability Audit for Feature
> Attributions on Molecular Graph Neural Networks", for publication in the
> Journal of Cheminformatics, as part of the AI and XAI in Drug Discovery
> collection.
>
> Feature attributions are routinely shown to chemists as evidence for a
> model's prediction, and the frameworks used to evaluate them ask whether an
> explanation is faithful to the model rather than whether it identifies the
> chemistry that determines the property. Those are different questions, and
> our results indicate they do not answer one another. MolSanity audits every
> (dataset, backbone, attributor, split) cell on six axes and benchmarks
> against the field-standard metrics computed on the same molecules, wrapping
> the canonical implementations (Captum, PyTorch Geometric, RDKit, DIG,
> GraphXAI) rather than proposing another attribution method.
>
> Across 30 selection tests spanning five molecular ground-truth arms, a
> faithfulness-only ranking picks an attributor other than the ground-truth-best
> one in 26 -- and no less often in distribution than under scaffold shift.
> Pooled over 47 cells the faithfulness-correctness rank correlation is not
> distinguishable from zero in either regime, while per arm under shift it
> ranges from -0.564 to +0.786 under an identical protocol. The practical
> conclusion is that attribution reliability is a property of the specific
> cell rather than of the attribution method, which is not how the field
> currently reports it.
>
> We would draw the editors' attention to one aspect of the study. An earlier
> version of this analysis, restricted to three arms, found a significant
> collapse in that correlation under scaffold shift (-0.356, p = 0.042). Adding
> two externally authored rationale benchmarks removed the effect. We report
> the five-arm result, state the superseded one alongside it, and treat the
> disagreement as a finding about how narrowly such claims generalise. The
> manuscript reports negative and null results at the same length as positive
> ones throughout.
>
> Every number, figure and table in the manuscript is generated from committed
> artifacts by released code; none is transcribed by hand. The repository
> (https://github.com/Kar488/molsanity, MIT licence) contains the pipeline,
> configurations, trained checkpoints, per-molecule audit records and the run
> manifest, and a single command regenerates the manuscript from them.
>
> A preprint of an earlier version is available on ChemRxiv. The work is not
> under consideration elsewhere, all authors have approved the submission, and
> we declare no competing interests.
>
> Yours sincerely,
> Karthik Iyer and Nasser Sabar
> Department of Computer Science and Information Technology, La Trobe
> University, Melbourne, Australia
> 22557016@students.latrobe.edu.au

Before sending, check three things in the letter: the ChemRxiv DOI (add it
once issued), the funding statement, and whether any of the sweep ran outside
Google Colab.

## Acknowledgements (paste-ready)

Matches §10 of the manuscript word for word. For the preprint this text is
already in the PDF and needs no pasting; the journal form replaces the
in-manuscript statement with whatever is pasted there, so a divergence between
the two is a discrepancy a copy-editor has to resolve.

> This work was carried out at La Trobe University. It builds directly on
> open-source software and released benchmarks: PyTorch Geometric, Captum,
> RDKit, DIG and GraphXAI, and the MUTAG, MoleculeNet and Therapeutics Data
> Commons collections. MolSanity wraps the canonical implementations of the
> attribution methods it audits rather than reimplementing them, and would not
> be possible without the authors of those packages releasing them openly.
> Compute for the reported sweep was provided by Google Colab.
>
> **Generative AI disclosure.** An AI coding assistant was used during software
> development and manuscript preparation. It was not used to generate, select
> or interpret results: every number, figure and table is computed by the
> released code from the committed artifacts. The authors designed the study,
> verified the analyses and take full responsibility for the content.

Three things to check before pasting:

1. **Funding.** The draft claims none. If any grant, scholarship or internal
   support applies, name it — an undeclared funder is a correction later.
2. **Compute.** It says Google Colab; amend if any of the sweep ran elsewhere.
3. **The AI disclosure is the one real decision.** Springer Nature and ChemRxiv
   both require disclosure of generative-AI assistance in preparing a
   manuscript, and neither permits AI authorship. Given how this project was
   built, the honest choice is to declare it, and declaring it costs nothing —
   the reproducibility argument in §9 is stronger for it, not weaker, because
   every number regenerates from code rather than resting on anyone's typing.
   Delete the paragraph only if you are certain your reading of the policy
   differs.

## Data availability *(journal only)* — paste-ready

ChemRxiv has no data-availability field; the manuscript's own statement stands
for the preprint. For the journal: a bare repository URL is not a data
availability statement — BMC publishes this text, and it should say what is
available, where, and under what terms.

> All code, configurations, trained model checkpoints, per-combination results,
> per-molecule audit records and the run manifest (seed, library versions,
> hardware and the per-combination outcome ledger) generated during this study
> are available in the MolSanity repository,
> https://github.com/Kar488/molsanity, released under the MIT licence. A single
> command regenerates every figure, table and quoted statistic in this article
> from those artefacts. The per-cell audit matrix, the across-seed variance
> register and the head-to-head benchmark are additionally provided as
> Additional files 2, 3 and 4.
>
> This study analyses only publicly available datasets and generated no new
> experimental data. MUTAG was obtained through TUDataset
> (https://chrsmrrs.github.io/datasets/); BBBP, BACE, ClinTox, SIDER, Tox21,
> ESOL, FreeSolv and Lipophilicity through MoleculeNet
> (https://moleculenet.org/); DILI and hERG through the Therapeutics Data
> Commons (https://tdcommons.ai/); and the Benzene and FluorideCarbonyl
> attribution benchmarks of Sanchez-Lengeling et al. (NeurIPS 2020) through
> GraphXAI (https://github.com/mims-harvard/GraphXAI). BA-2Motifs and ShapeGGen
> are synthetic benchmarks obtained through PyTorch Geometric and GraphXAI
> respectively; SynthMotifs and SynthMotifsXL are generated by the released
> code. MolMotif and MolMotifHard are derived from the MoleculeNet BBBP and
> Tox21 molecules respectively by the released code, which reproduces them from
> those sources. No dataset used here is access-restricted.

## Author contributions *(journal only)* — paste-ready

> K.I. conceived the study, designed and implemented the MolSanity framework
> and audit pipeline, ran the experiments, produced all figures and tables, and
> wrote the manuscript. N.S. supervised the work, advised on study design and
> interpretation, and critically reviewed and revised the manuscript. All
> authors read and approved the final manuscript.

If N.S.'s involvement was review and approval only, drop "supervised the work,
advised on study design and interpretation, and" — overstating a contribution
is the kind of thing that surfaces badly later, and review plus approval still
meets the BMC authorship criteria.

## Declarations

- **Conflict of interest**: none.
- **Funding**: none to declare (amend if La Trobe support applies).
- **Data and code**: https://github.com/Kar488/molsanity, MIT licence.
- **Generative AI**: disclose per the venue's policy if AI assistance was used
  in preparing the manuscript; both ChemRxiv and Springer Nature ask.

## Notes on the form

- The uploader tries to auto-extract title, authors and abstract from the PDF.
  Two-column PDFs extract badly — check every field against this file rather
  than trusting the extraction.
- Every co-author gets a confirmation email and must accept before the preprint
  posts. Make sure the address on file for Nasser Sabar is current.
- The abstract above deliberately spells out "Section 5.2" rather than using a
  section-number cross-reference, and uses "x" for the multiplication sign and
  plain hyphens for dashes, because the abstract box is plain text.
