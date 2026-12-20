# Is the occlusion operator awake? Zeroing against deleting

`LIMITATIONS.md` records that occlusion zeroes node *features* and leaves
`edge_index` intact, so on benchmarks whose label is carried by topology it
barely moves the prediction, and every statistic derived from those Deltas is
uninterpretable rather than merely low. The fix recorded as outstanding was
"an occlusion operator that can delete edges".

That operator now exists (`removal="delete"` in
`molsanity/audit/occlusion.py`): it severs a removed node's incident edges as
well as blanking its features, so the node stops passing messages. Neither
operator reindexes the graph, so a removed node still occupies a slot in a
mean-pooled readout — the honest description of `"delete"` is *isolated and
blanked*, not *absent*.

Measured by `scripts/occlusion_operator_probe.py` over 30 molecules per
dataset against the committed GINE checkpoints. The quantity is the mean over
molecules of the total movement in predicted-class probability across all
motif occlusions — the same quantity `LIMITATIONS.md` quotes, so the zeroing
column is directly comparable to the figures already recorded there.

| dataset | n | zeroing | deleting | ratio |
|---|---:|---:|---:|---:|
| `ShapeGGen` | 30 | 0.0189 | 0.0964 | ×5.1 |
| `Benzene` | 30 | 1.1031 | 1.0117 | ×0.9 |
| `FluorideCarbonyl` | 30 | 0.6323 | 1.2882 | ×2.0 |
| `MolMotif` | 30 | 2.0471 | 1.7282 | ×0.8 |
| `MolMotifHard` | 30 | 1.4159 | 0.8084 | ×0.6 |

**ShapeGGen, the structural benchmark, responds five times as much.** 0.0189
is the inert case the limitation describes; 0.0964 is the same molecules and
the same checkpoint with edges severed. The mechanism is confirmed: what was
missing was topology, and supplying it wakes the operator up.

**It mitigates the defect; it does not eliminate it.** At 0.0964 ShapeGGen is
still an order of magnitude below the molecular benchmarks at 0.8–2.0. A
fivefold improvement on a number that was uninterpretable does not by itself
make it interpretable, and nothing here establishes that occlusion statistics
on ShapeGGen may now be read as the molecular ones are. The defensible claim
is that the deleting operator removes the *cause* identified in
`LIMITATIONS.md` and that a residual gap remains unexplained.

**It is not simply a larger perturbation.** On the molecular datasets the
deleting operator moves predictions *less* as often as more — ×0.6 to ×2.0,
in both directions. Had it uniformly increased movement it would be a second
operator measuring a third thing, and the published numbers could not be
compared against it. The mixed direction is what makes it a repair rather than
a replacement.

**BA-2Motifs is blocked here, not resolved.** Its loader downloads
`BA-2motif.pkl` from a GitHub raw URL that returns HTTP 403 in this
environment, so the second of the two inert datasets is untested. It is
recorded as blocked rather than inferred from ShapeGGen's result, per Hard
Rule 4.

**No published number moves because of this.** `removal="zero"` remains the
default, every committed record was computed with it, and a test asserts the
default is unchanged. Producing audit numbers under the deleting operator is
a re-run of the matrix, which has not been done.
