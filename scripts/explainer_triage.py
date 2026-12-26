"""Triage the modern explainers review asked about, by probing rather than asserting.

Review named five methods -- CF-GNNExplainer, RCExplainer, GSAT, GFlowExplainer
and MAGE -- and asked that compatible reproducible implementations be selected
and exclusions justified scientifically. "Justified scientifically" rules out the
honest-sounding non-answer ("no maintained implementation exists"), so this
script records what was actually checked: whether a package of that name is on
PyPI, whether the canonical source is fetchable, whether a graph-classification
entry point exists, whether the module imports, and what blocks it if not.

Two findings are worth stating before the table, because they change the shape of
the answer.

**Four of the five are implemented in GraphFramEx**, which this paper already
benchmarks against in its related-work matrix. ``explainer/`` there carries
``rcexplainer.py``, ``gsat.py``, ``gflowexplainer.py``, ``cfgnnexplainer.py`` and
``graphcfe.py``, each with an ``explain_*_graph`` entry point. Wrapping those is
consistent with this project's rule against reimplementing published methods;
writing our own CF-GNNExplainer would violate it.

**The PyPI name "gsat" is not GSAT.** It is "General Small RNA-seq Analysis
Tool", by a different author, for sequencing data. Installing it on the strength
of the name would have produced a comparison against an unrelated package, and
the failure would have been silent because the import would have succeeded. The
script records package identity, not just availability, for exactly this reason.

What the probe cannot settle is scientific compatibility, which is a judgement
about what each method explains. Those judgements are recorded in
``results/EXPLAINER_TRIAGE.md`` beside the probe output, with the evidence each
rests on, so a reader can disagree with the judgement without re-running
anything.

Usage::

    python scripts/explainer_triage.py --graphframex /path/to/graphframex \
                                       --json results/explainer_triage.json
"""

from __future__ import annotations

import argparse
import importlib
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

EXPLAINER_TRIAGE_VERSION = 1

#: method -> (PyPI name to probe, canonical source repo, GraphFramEx module)
CANDIDATES = {
    "CF-GNNExplainer": ("cf-gnnexplainer",
                        "https://github.com/a-lucic/cf-gnnexplainer.git",
                        "explainer.cfgnnexplainer"),
    "RCExplainer": ("rcexplainer", None, "explainer.rcexplainer"),
    "GSAT": ("gsat", "https://github.com/Graph-COM/GSAT.git", "explainer.gsat"),
    "GFlowExplainer": ("gflowexplainer", None, "explainer.gflowexplainer"),
    "MAGE": ("mage-gnn", "https://github.com/ZhaoningYu1996/MAGE.git", None),
    # Present in GraphFramEx and in the same family, so probed even though review
    # did not name it: a counterfactual explainer that does run here is more
    # useful to a reader than four that do not.
    "GraphCFE": (None, None, "explainer.graphcfe"),
}


def pypi_identity(name: str) -> dict:
    """Whether the name is taken on PyPI, and by what.

    Availability alone is the wrong question: a name can be taken by unrelated
    software, which is the case for "gsat".
    """
    if not name:
        return {"checked": False}
    try:
        d = json.load(urllib.request.urlopen(
            f"https://pypi.org/pypi/{name}/json", timeout=30))
    except urllib.error.HTTPError as exc:
        return {"checked": True, "on_pypi": False, "http": exc.code}
    except Exception as exc:
        return {"checked": True, "error": f"{type(exc).__name__}: {exc}"}
    info = d["info"]
    return {"checked": True, "on_pypi": True, "version": info["version"],
            "summary": (info.get("summary") or "")[:120],
            "author": info.get("author"),
            "homepage": info.get("home_page")}


def repo_reachable(url: str | None) -> dict:
    if not url:
        return {"checked": False}
    try:
        r = subprocess.run(["git", "ls-remote", "--heads", url],
                           capture_output=True, timeout=120)
        return {"checked": True, "reachable": r.returncode == 0}
    except Exception as exc:
        return {"checked": True, "reachable": False,
                "error": f"{type(exc).__name__}: {exc}"}


def module_imports(gfx_code: Path | None, module: str | None,
                   use_shim: bool) -> dict:
    """Try the import inside GraphFramEx's own code directory.

    Probed twice over the run: once bare, and once with this project's
    ``scatter_max``/``scatter_add`` shim registered. The distinction matters to a
    reader, because "blocked" and "blocked until a 60-line dependency shim is
    installed" are different claims, and only the first would justify an
    exclusion.
    """
    if not module or gfx_code is None:
        return {"checked": False}
    if not gfx_code.is_dir():
        return {"checked": True, "imports": False,
                "blocker": f"{gfx_code} is not a directory"}
    # The shim persists in sys.modules once installed, so a later "bare" probe
    # would silently inherit it from an earlier shimmed one and report a method
    # as importing without help when it does not. Withdraw it for the bare pass
    # and restore it after, keeping a genuine torch_scatter untouched.
    stashed = None
    if use_shim:
        from molsanity.compat.scatter_max import install
        install()
    else:
        mod = sys.modules.get("torch_scatter")
        if getattr(mod, "__molsanity_shim__", False):
            stashed = sys.modules.pop("torch_scatter")
    sys.path.insert(0, str(gfx_code))
    try:
        # Drop any cached partial import from the bare pass, or the second probe
        # would report the first pass's failure.
        for name in [n for n in sys.modules if n.startswith("explainer")]:
            sys.modules.pop(name, None)
        importlib.import_module(module)
        return {"checked": True, "imports": True, "with_shim": use_shim}
    except Exception as exc:
        return {"checked": True, "imports": False, "with_shim": use_shim,
                "blocker": f"{type(exc).__name__}: {exc}"}
    finally:
        sys.path.remove(str(gfx_code))
        if stashed is not None:
            sys.modules["torch_scatter"] = stashed


def graph_entry_point(gfx_code: Path | None, module: str | None) -> dict:
    """Whether GraphFramEx exposes a graph-classification entry point."""
    if not module or gfx_code is None:
        return {"checked": False}
    stem = module.rsplit(".", 1)[-1]
    src = gfx_code / "explainer" / "graph_explainer.py"
    if not src.exists():
        return {"checked": True, "found": False, "note": "no graph_explainer.py"}
    text = src.read_text(encoding="utf-8", errors="replace")
    return {"checked": True,
            "found": f"def explain_{stem}_graph(" in text,
            "symbol": f"explain_{stem}_graph"}


def required_model_api(gfx_code: Path | None) -> list[str]:
    """Model methods GraphFramEx's explainers call, which an adapter must add."""
    import re
    if gfx_code is None:
        return []
    found: set[str] = set()
    for p in sorted((gfx_code / "explainer").glob("*.py")):
        for m in re.finditer(r"model\.(get_graph_rep|get_emb|edge_emb|get_pred)\b",
                             p.read_text(encoding="utf-8", errors="replace")):
            found.add(m.group(1))
    return sorted(found)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--graphframex", type=Path, default=None,
                    help="path to a graphframex checkout (its 'code' dir is used)")
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args(argv)

    gfx_code = None
    if args.graphframex:
        gfx_code = (args.graphframex / "code" if (args.graphframex / "code").is_dir()
                    else args.graphframex)

    report = {"version": EXPLAINER_TRIAGE_VERSION,
              "graphframex_checkout": str(gfx_code) if gfx_code else None,
              "required_model_api": required_model_api(gfx_code),
              "methods": {}}

    for method, (pypi, repo, module) in CANDIDATES.items():
        row = {
            "pypi": pypi_identity(pypi),
            "source_repo": repo,
            "source_reachable": repo_reachable(repo),
            "graphframex_module": module,
            "graph_entry_point": graph_entry_point(gfx_code, module),
            "imports_bare": module_imports(gfx_code, module, use_shim=False),
            "imports_with_shim": module_imports(gfx_code, module, use_shim=True),
        }
        report["methods"][method] = row
        bare, shim = row["imports_bare"], row["imports_with_shim"]
        print(f"{method:<16} pypi={row['pypi'].get('on_pypi')} "
              f"gfx_entry={row['graph_entry_point'].get('found')} "
              f"bare={bare.get('imports')} shim={shim.get('imports')} "
              f"{('blocker=' + shim['blocker'][:70]) if shim.get('blocker') else ''}",
              file=sys.stderr)

    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n",
                             encoding="utf-8")
        print(f"wrote {args.json}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
