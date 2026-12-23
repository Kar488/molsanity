# In-flight checkpoint of the Pre-registration 5 sweep

`cells.tar.gz` holds the per-cell JSON records of the site-of-metabolism
validation sweep as they are computed. It exists because the sweep takes about
fifteen hours in a container that does not outlive the session, and because
`CLAUDE.md` requires checkpointing computed attributions and per-molecule audit
records rather than trusting a scratch directory.

It is **not a result**. The pre-registered test is computed by
`scripts/som_test.py` over the complete set of arms, and no number from a
partial sweep belongs in `RESULTS.md`. A partial archive is here so that losing
the container costs the remaining cells and not the finished ones.

    scripts/som_checkpoint.sh save      # refresh it
    scripts/som_checkpoint.sh restore   # unpack into /home/user/som_run

Failed cells are excluded on purpose: a cell that failed should be retried on
resume, not restored as though it had been decided.
