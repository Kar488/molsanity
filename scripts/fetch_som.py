"""Fetch the AstraZeneca site-of-metabolism annotations, and verify them.

Pre-registration 5 (`results/PREREGISTRATION_som.md`) fixes what this key is
and how it is read. This script only obtains the file and checks it is the one
the pre-registration names; it makes no choices.

The checksum is asserted, not merely recorded. If Zenodo serves different
bytes than the pre-registration quotes, the test described there is not the
test being run, and the right outcome is a loud failure rather than a silent
substitution.
"""
from __future__ import annotations

import argparse
import hashlib
import urllib.request
from pathlib import Path

RECORD = "10.5281/zenodo.15458631"
URL = ("https://zenodo.org/api/records/15458631/files/"
       "AstraZeneca_SoM_annotations_120_Compounds.csv/content")
SHA256 = "18a563674711e4b2e2f0be9dc149261fed2e6e17fda4f1af0cc9901ac7b9f536"
LICENCE = "CC-BY-4.0"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True,
                    help="directory for the downloaded file")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    dest = args.out / "som.csv"

    if dest.is_file():
        got = hashlib.sha256(dest.read_bytes()).hexdigest()
        if got == SHA256:
            print(f"{dest} already present and verified")
            return 0
        print(f"{dest} present but checksum differs; refetching")

    print(f"fetching {RECORD} ({LICENCE})")
    with urllib.request.urlopen(URL, timeout=180) as r:
        blob = r.read()
    got = hashlib.sha256(blob).hexdigest()
    if got != SHA256:
        raise SystemExit(
            f"checksum mismatch.\n  expected {SHA256}\n  got      {got}\n"
            "The pre-registration names a specific file. Different bytes mean "
            "a different test; refusing to continue.")
    dest.write_bytes(blob)
    print(f"wrote {dest} ({len(blob)} bytes), sha256 verified")
    print(f"Cite: AstraZeneca site-of-metabolism data, Zenodo {RECORD}, "
          f"{LICENCE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
