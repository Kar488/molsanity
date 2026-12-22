# Caco-2 transform decision, recorded before any attribution is scored

`results/PREREGISTRATION_4_DRAFT_endpoint_expansion.md`, step 1, requires that
"the Caco-2 transform is decided by the endpoint's own distribution and recorded
before any attribution is scored." This file is that record. It is committed
before the dataset specs exist, so the git history shows the decision preceded
any result.

Measured from `/home/user/msdata/openadmet/expansion_data_train.csv`, 5,326
rows, by reading the two columns directly:

| | Caco-2 Permeability Papp A>B | Caco-2 Permeability Efflux |
| --- | --- | --- |
| rows with a value | 2157 | 2161 |
| unparseable | 0 | 0 |
| non-positive | 1 | 0 |
| raw min / median / max | 0.02 / 9.82 / 51.41 | 0.26 / 1.38 / 105.6 |
| raw interquartile | 3.05 – 19.49 | 0.94 – 2.89 |
| raw standard deviation | 10.63 | 9.437 |
| log10 min / median / max | −1.699 / 0.992 / 1.711 | −0.585 / 0.140 / 2.024 |
| log10 standard deviation | 0.572 | 0.445 |

## Decision: log10 for both

**Caco-2 Permeability Papp A>B — log10.** The raw values span 0.02 to 51.41,
three and a half decades. On that scale a squared-error objective is dominated
by the most permeable decile and is nearly indifferent to the difference
between 0.02 and 0.2, which is the part of the range a medicinal chemist cares
about most. The log10 spread of 0.572 also puts the target on the same scale as
the three endpoints already in the study (LogD, KSOL and HLM CLint all sit near
0.5–0.6), so the shared `model` and `train` blocks transfer without retuning.

**Caco-2 Permeability Efflux — log10.** An efflux ratio is a ratio of two
measurements and is log-normal by construction; 1.0 means no efflux and the
quantity is symmetric about it only in log space. The raw column makes the case
on its own: median 1.38 against a maximum of 105.6, a standard deviation of
9.437 on a median of 1.38. Untransformed, a handful of strong-efflux compounds
would carry the entire loss.

**Not decided on skewness.** The crude skew statistic is near zero for both
columns on both scales (raw +0.24 and +0.30, log10 −0.26 and +0.32), so it does
not separate the options and is not the reason for either choice. The reasons
are the decade span, the scale match to the existing endpoints, and — for
efflux — that the quantity is a ratio. Recording this so the decision cannot
later be presented as following from a statistic it does not follow from.

**One row is dropped from Papp.** A single non-positive permeability has no
logarithm. It is dropped and counted by the loader, never clipped to a floor, as
the three existing OpenADMET endpoints do.

## What is not decided here

Whether either endpoint is admissible. That is what the GINE probe measures,
and it may return an inversion as MLM CLint did. Both probes run after this
file is committed, and both results are published whatever they say.
