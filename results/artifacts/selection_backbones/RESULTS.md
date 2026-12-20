# Merged sweep — provenance, not results

This directory is not a run. It is the audit trees of several runs
copied into one place so that `scripts/land_arm.py` can check them
against `selection_backbones.yaml` as a single arm. No number here was computed
by this merge; every record is a byte copy of the one the original
process wrote.

- Config: `selection_backbones.yaml` (240 cell directories planned, seeds [0, 1, 2])
- Cell directories merged: 240
- Records: 720

## Which process produced which cells

| Source run | Cell directories |
| --- | --- |
| `bb_gcn` | 60 |
| `bb_gat` | 60 |
| `bb_attentivefp` | 60 |
| `bb_mpnn` | 24 |
| `bb_mpnn_benzene` | 12 |
| `bb_mpnn_fluoride` | 12 |
| `bb_mpnn_mmhard` | 12 |

## Ledger

The runs' ledgers are concatenated into `artifacts/ledger.json`, each
row tagged with the `source_run` that wrote it. Failed cells reported
by the merged ledger: **0**.
