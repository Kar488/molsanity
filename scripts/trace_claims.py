#!/usr/bin/env python3
"""Trace the macro generator to learn which artifact each macro really reads.

``scripts/claim_inventory.py`` first tried to recover this by scanning the
generator's source backwards from each ``add(...)`` call for a nearby filename
literal. That guessed wrong on two thirds of the macros, because the generator
reaches its data in several different ways: some blocks read
``results/<name>.json`` directly, others walk ``results/artifacts/<stage>/``
record trees, and others go through helper functions several frames up.

This script does not guess. It runs the generator under a line tracer with an
audit hook on file opens, so for every ``add(...)`` that executes it records
the file the process had most recently opened. That is the artifact the macro
was computed from, observed rather than inferred.

Output: ``paper/generated/claim_sources.json``, consumed by claim_inventory.py.

Usage:  python scripts/trace_claims.py
"""
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

TRACE_CLAIMS_VERSION = 4

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "paper" / "figs" / "make_tables.py"
OUT = ROOT / "paper" / "generated" / "claim_sources.json"

ADD_RE = re.compile(r'^\s*add(?:_flag)?\(\s*["\']([A-Za-z][A-Za-z0-9]*)["\']')

# State shared between the audit hook and the tracer.
_last_open: list[str] = []
_pending: list[str] = []   # files opened since the previous macro was emitted
_by_function: dict[str, set] = {}   # generator block -> every file it opened
_sources: dict[str, dict] = {}
_gen_lines: list[str] = []
_reads: set[str] = set()


def _rel(p: str) -> str | None:
    """Keep only files inside the repository that could be evidence."""
    try:
        path = Path(p).resolve()
    except Exception:
        return None
    try:
        r = path.relative_to(ROOT)
    except ValueError:
        return None
    s = r.as_posix()
    if s.startswith(("results/", "artifacts/", "data/", "logs/")):
        return s
    return None


def _audit(event: str, args) -> None:
    if event != "open":
        return
    p = args[0]
    if not isinstance(p, (str, bytes)):
        return
    if isinstance(p, bytes):
        try:
            p = p.decode()
        except Exception:
            return
    rel = _rel(p)
    if rel:
        _last_open.append(rel)
        _pending.append(rel)
        _reads.add(rel)
        # Attribute the read to the nearest generator block on the stack. The
        # generator caches its loaders, so most macros are emitted long after
        # the read that fed them and a "last file opened" attribution says
        # little. The block that did the reading is the unit that holds.
        try:
            f = sys._getframe(1)
        except ValueError:
            f = None
        while f is not None:
            if f.f_code.co_filename == str(GEN):
                _by_function.setdefault(f.f_code.co_name, set()).add(rel)
                break
            f = f.f_back


def _tracer(frame, event, arg):
    """Record every macro the generator emits, by name, as it is emitted.

    Matching the generator's source text was not enough: several blocks build
    macro names dynamically (``add(f"bbInd{key}", ...)``), so the name is only
    knowable at run time. This hooks the ``add`` and ``add_flag`` frames
    instead and reads the name out of their locals, which covers the computed
    names and the literal ones with the same code path.
    """
    if event != "call":
        return None
    code = frame.f_code
    if code.co_name not in ("add", "add_flag"):
        return None
    if code.co_filename != str(GEN):
        return None
    local = frame.f_locals
    name = local.get("cmd") if code.co_name == "add" else local.get("name")
    if not isinstance(name, str) or name in _sources:
        return None
    caller = frame.f_back
    fresh = sorted(set(_pending))
    _sources[name] = {
        "line": caller.f_lineno if caller else code.co_firstlineno,
        # The artifact this macro is attributed to. When files were opened
        # since the previous macro was emitted, the macro is attributed to the
        # last of them and "direct" is true. When none were, the macro was
        # computed from data already in memory and inherits the nearest
        # preceding read, which is weaker evidence and is labelled as such.
        "artifact": _last_open[-1] if _last_open else None,
        "direct": bool(fresh),
        "opened_since_previous_macro": fresh[:8],
        "function": caller.f_code.co_name if caller else None,
        "kind": code.co_name,
    }
    _pending.clear()
    return None


def main() -> int:
    global _gen_lines
    _gen_lines = GEN.read_text(encoding="utf-8").splitlines()

    sys.addaudithook(_audit)

    code = compile(GEN.read_text(encoding="utf-8"), str(GEN), "exec")
    g = {"__name__": "__main__", "__file__": str(GEN)}
    sys.path.insert(0, str(GEN.parent))
    cwd = Path.cwd()
    buf, real = io.StringIO(), sys.stdout
    sys.stdout = buf
    sys.setprofile(_tracer)
    try:
        exec(code, g)
    finally:
        sys.setprofile(None)
        sys.stdout = real

    traced = sum(1 for v in _sources.values() if v["artifact"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Give every macro the read-set of the block that emitted it.
    for name, rec in _sources.items():
        fn = rec.get("function")
        files = sorted(_by_function.get(fn, ()))
        rec["block_files"] = files[:24]
        rec["n_block_files"] = len(files)
    OUT.write_text(json.dumps({
        "trace_claims_version": TRACE_CLAIMS_VERSION,
        "n_macros_seen": len(_sources),
        "n_with_artifact": traced,
        "files_read": sorted(_reads),
        "block_files": {k: sorted(v)[:24] for k, v in sorted(_by_function.items())},
        "sources": _sources,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"traced {len(_sources)} macros, {traced} with an observed artifact, "
          f"over {len(_reads)} files read")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
