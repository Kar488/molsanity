#!/usr/bin/env python3
"""Build a claim-to-evidence inventory for every number in the manuscript.

Every numerical claim in the paper is typeset from a generated macro rather
than typed, so the inventory is built by joining three things:

  1. the macros the manuscript actually uses (``body.tex``, ``abstract.tex``),
  2. the generator line in ``paper/figs/make_tables.py`` that defines each one,
  3. the results artifact that generator block reads.

The third is observed, not inferred: ``scripts/trace_claims.py`` runs the
generator under a line tracer with an audit hook on file opens and records, for
every ``add(...)`` that executes, the file the process had most recently
opened. An earlier version of this script guessed the artifact by scanning the
generator's source backwards for a nearby filename literal, and was wrong for
roughly two thirds of the macros, because the generator reaches its data in
several different ways. A macro with no observed artifact is reported rather
than dropped: those would be the places a number could have been hard-coded.

Output: ``paper/CLAIM_INVENTORY.md``.

Usage:  python scripts/claim_inventory.py [--check]

With ``--check`` the script rebuilds the inventory in memory and exits non-zero
if the committed file is stale, so CI can hold it current.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

CLAIM_INVENTORY_VERSION = 3

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "paper" / "figs" / "make_tables.py"
MACROS = ROOT / "paper" / "generated" / "macros.tex"
BODY = ROOT / "paper" / "body.tex"
ABSTRACT = ROOT / "paper" / "abstract.tex"
OUT = ROOT / "paper" / "CLAIM_INVENTORY.md"
SOURCES = ROOT / "paper" / "generated" / "claim_sources.json"

# How far back from an add() call to look for the artifact it came from. The
# generator's blocks are long; 500 lines covers every block measured here
# without reaching into the previous one in the cases checked by hand.
LOOKBACK = 500

ART_RE = re.compile(r'["\'](?:results/)?([A-Za-z0-9_\-]+\.(?:json|md|csv))["\']')
RESULTS_DIR_RE = re.compile(r'"results"\s*(?:,|\)|\s)*\s*/?\s*"([A-Za-z0-9_\-]+\.json)"')
ADD_RE = re.compile(r'^\s*add(?:_flag)?\(\s*["\']([A-Za-z][A-Za-z0-9]*)["\']')
DEF_RE = re.compile(r'^(?:def|    def)\s+([A-Za-z_][A-Za-z0-9_]*)')


def generator_index() -> dict[str, dict]:
    """Load the observed macro-to-artifact map produced by trace_claims.py."""
    if not SOURCES.exists():
        raise SystemExit(
            "paper/generated/claim_sources.json is missing; run "
            "python scripts/trace_claims.py first")
    doc = json.loads(SOURCES.read_text(encoding="utf-8"))
    return doc["sources"]


def artifact_group(path: str) -> str:
    """Collapse a per-cell record path to the stage it belongs to.

    The tracer names the exact file, which for the audit stages is one record
    among hundreds. Grouping on the stage keeps the inventory readable while
    the exact path stays in the row.
    """
    parts = path.split("/")
    if parts[0] == "artifacts" and len(parts) > 2:
        return "/".join(parts[:2]) + "/"
    if parts[0] == "results" and len(parts) > 2:
        return "/".join(parts[:2]) + "/"
    return path


def macro_values() -> dict[str, str]:
    txt = MACROS.read_text(encoding="utf-8")
    return {m.group(1): m.group(2) for m in
            re.finditer(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*?)\}\n", txt)}


def used_macros() -> dict[str, list[str]]:
    """Macros referenced by the manuscript, and where."""
    where: dict[str, list[str]] = defaultdict(list)
    for src, label in ((BODY, "body.tex"), (ABSTRACT, "abstract.tex")):
        if not src.exists():
            continue
        for m in re.finditer(r"\\([A-Za-z]+)\{\}", src.read_text(encoding="utf-8")):
            where[m.group(1)].append(label)
    return where


def artifact_provenance(name: str) -> dict:
    """Pull whatever provenance an artifact records about itself."""
    path = ROOT / name
    if not path.exists() or not name.endswith(".json"):
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(doc, dict):
        return {}
    keep = ("dataset", "datasets", "backbone", "backbones", "attributor",
            "attributors", "split", "splits", "seed", "seeds", "n_eligible",
            "n_cells", "n_molecules", "partition_digest", "version",
            "generated", "generated_at", "schema_version")
    return {k: doc[k] for k in keep if k in doc}


def build() -> str:
    gen = generator_index()
    vals = macro_values()
    used = used_macros()
    doc = json.loads(SOURCES.read_text(encoding="utf-8"))
    block_files = doc.get("block_files", {})

    rows, missing = [], []
    for name in sorted(used):
        if name not in vals:
            continue  # a LaTeX command, not a generated macro
        info = gen.get(name)
        if info is None:
            missing.append((name, vals[name]))
            continue
        rows.append({
            "macro": name,
            "value": vals[name],
            "block": info.get("function"),
            "line": info.get("line"),
            "last_read": info.get("artifact"),
            "direct": bool(info.get("direct")),
            "kind": info.get("kind"),
            "where": sorted(set(used[name])),
        })

    by_block = defaultdict(list)
    for r in rows:
        by_block[r["block"] or "(unattributed)"].append(r)

    n_direct = sum(1 for r in rows if r["direct"])

    L = []
    L.append("# Claim-to-evidence inventory")
    L.append("")
    L.append(f"Generated by `scripts/claim_inventory.py` "
             f"(version {CLAIM_INVENTORY_VERSION}) from "
             f"`paper/generated/claim_sources.json`, which "
             f"`scripts/trace_claims.py` produces by running the macro "
             f"generator under a profiler with an audit hook on file opens. "
             f"Do not edit by hand.")
    L.append("")
    L.append("Every number the manuscript typesets comes from a generated "
             "macro rather than from typed text. This file maps each macro the "
             "manuscript uses to the generator block that emitted it and the "
             "artifacts that block read, so any sentence in the paper can be "
             "traced to the files its numbers came from.")
    L.append("")
    L.append("**How precise the attribution is.** The generator caches its "
             "loaders, so most macros are emitted some time after the read "
             "that fed them. Two attributions are therefore given. The block "
             "and its artifact list are exact: those files were opened while "
             "that block was on the stack. The per-macro `last read` column is "
             "the file most recently opened when the macro was emitted, which "
             f"is the macro's own source for the {n_direct} macros marked "
             "direct and is weaker evidence for the rest. Nothing here is a "
             "claim that a specific number came from a specific line of a "
             "specific file; it is a claim about which files the computation "
             "touched.")
    L.append("")
    L.append(f"- Macros the manuscript uses: **{len(rows)}**")
    L.append(f"- Attributed to a generator block: "
             f"**{sum(1 for r in rows if r['block'])}**")
    L.append(f"- Of those, read an artifact directly: **{n_direct}**")
    L.append(f"- Used but never emitted by the traced run: **{len(missing)}**")
    L.append(f"- Generated but unused: {len(vals) - len(rows) - len(missing)}")
    L.append("")

    if missing:
        L.append("## Used by the manuscript but not emitted by the traced run")
        L.append("")
        L.append("A macro here is defined in `macros.tex` but was not emitted "
                 "when the generator ran for this inventory. That means the "
                 "committed `macros.tex` is ahead of the generator, which is "
                 "the one way a number in the paper could have no live source.")
        L.append("")
        L.append("| macro | value |")
        L.append("| --- | --- |")
        for name, val in missing:
            L.append(f"| `\\{name}` | {val} |")
        L.append("")

    L.append("## By generator block")
    L.append("")
    for block in sorted(by_block):
        items = by_block[block]
        files = block_files.get(block, [])
        L.append(f"### `{block}()` — {len(items)} macros used by the manuscript")
        L.append("")
        if files:
            L.append("Artifacts this block read:")
            L.append("")
            for f in files:
                prov = artifact_provenance(f)
                if prov:
                    bits = "; ".join(f"{k}={json.dumps(v)[:80]}"
                                     for k, v in list(prov.items())[:6])
                    L.append(f"- `{f}` ({bits})")
                else:
                    L.append(f"- `{f}`")
            L.append("")
        else:
            L.append("This block opened no artifact directly; its macros are "
                     "computed from data loaded by other blocks or from values "
                     "already emitted.")
            L.append("")
        L.append("| macro | value | last read when emitted | direct | used in |")
        L.append("| --- | --- | --- | --- | --- |")
        for r in sorted(items, key=lambda r: r["macro"]):
            L.append(f"| `\\{r['macro']}` | {r['value']} | "
                     f"`{r['last_read'] or 'none'}` | "
                     f"{'yes' if r['direct'] else 'inherited'} | "
                     f"{', '.join(r['where'])} |")
        L.append("")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = build()
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("CLAIM_INVENTORY.md is stale; run scripts/claim_inventory.py")
            return 1
        print("CLAIM_INVENTORY.md is current.")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
