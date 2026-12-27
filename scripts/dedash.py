"""Replace em dashes in the manuscript prose with ordinary punctuation.

    python scripts/dedash.py --report      # show every change, write nothing
    python scripts/dedash.py --apply       # rewrite the files

An em dash is a stylistic tic rather than a necessity: every one of them can be
carried by a comma, a colon, a semicolon or a pair of parentheses, and the
choice depends on the construction. This script makes that choice per
occurrence rather than substituting one character for another everywhere, and
prints what it did so the result can be read before it is kept.

Rules, in order:

* A sentence with an even number of dashes is treated as parenthetical. If the
  material between them contains a comma, it is wrapped in parentheses, since a
  third level of comma would bury it; otherwise the pair becomes a pair of
  commas.
* A lone dash followed by a coordinating conjunction or a relative pronoun
  becomes a comma, which is what the conjunction wants anyway.
* Any other lone dash introduces an elaboration of the clause before it, and
  becomes a colon.

LaTeX comments are left alone: they are the technical record, not the paper.
En dashes (``--``) are left alone: they are ranges and compound modifiers such
as ``molecule--model``, and are correct.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FILES = ("paper/body.tex", "paper/si_body.tex")

#: After one of these, a comma is the natural mark.
CONJ = {"but", "and", "or", "so", "yet", "while", "whereas", "which",
        "whose", "where", "not", "though", "although",
        # A dash before a prepositional phrase is standing in for a comma, not
        # for a colon: the phrase continues the clause rather than explaining
        # it. Without these, "they do not --- in either regime" became
        # "they do not: in either regime", which is not English.
        "in", "on", "at", "with", "for", "from", "by", "against", "under",
        "over", "to", "as", "than", "about", "between", "within", "across",
        "once", "even", "including", "typically", "often", "usually"}

#: A dash inside one of these should not be touched.
VERBATIM = re.compile(r"\\begin\{(verbatim|lstlisting)\}.*?\\end\{\1\}",
                      re.S)


def _mask_untouchable(text: str) -> tuple[str, dict]:
    """Blank out comments and verbatim blocks so the rules cannot reach them."""
    store: dict[str, str] = {}

    def keep(m: re.Match) -> str:
        token = f"\x00{len(store)}\x00"
        store[token] = m.group(0)
        return token

    text = VERBATIM.sub(keep, text)
    # A comment runs from an unescaped % to the end of the line.
    text = re.sub(r"(?<!\\)%[^\n]*", keep, text)
    return text, store


def _restore(text: str, store: dict) -> str:
    for token, original in store.items():
        text = text.replace(token, original)
    return text


def _split_sentences(text: str) -> list[str]:
    """Split on sentence end, keeping the separator with the sentence.

    Abbreviations are rare in this manuscript and a wrong split only means a
    dash is classified as lone rather than paired, which is a safe direction:
    it becomes a colon instead of a parenthesis.
    """
    return re.split(r"(?<=[.!?])(?=[\s])", text)


def _rewrite_sentence(s: str) -> tuple[str, list[tuple[str, str]]]:
    changes: list[tuple[str, str]] = []
    n = s.count("---")
    if not n:
        return s, changes

    if n >= 2 and n % 2 == 0:
        parts = s.split("---")
        out = parts[0]
        for i in range(1, len(parts), 2):
            inner = parts[i]
            tail = parts[i + 1] if i + 1 < len(parts) else ""
            # Parentheses inside parentheses are worse than a long comma
            # chain, so material that already carries its own parenthesis
            # falls back to commas.
            if "," in inner and "(" not in inner:
                # No comma is added after the closing parenthesis. Adding
                # one broke every sentence whose tail continued the same
                # clause ("one cell (a ... combination), as the unit").
                out = out.rstrip() + " (" + inner.strip() + ")"
                out += tail if tail.startswith(" ") else " " + tail.lstrip()
            else:
                out = out.rstrip() + ", " + inner.strip() + ","
                out += tail if tail.startswith(" ") else " " + tail.lstrip()
            changes.append(("paired", inner.strip()[:70]))
        return out, changes

    # One or more lone dashes.
    def one(m: re.Match) -> str:
        follow = m.group(2)
        word = re.sub(r"[^A-Za-z]", "", follow.split()[0]) if follow.split() \
            else ""
        if word.lower() in CONJ:
            changes.append(("comma", follow[:60]))
            return "," + m.group(1) + follow
        changes.append(("colon", follow[:60]))
        return ":" + m.group(1) + follow

    s = re.sub(r"\s*---(\s+)(\S.*?)(?=$)", one, s, flags=re.S)
    return s, changes


def rewrite(text: str) -> tuple[str, list[tuple[str, str]]]:
    masked, store = _mask_untouchable(text)
    out, changes = [], []
    for sentence in _split_sentences(masked):
        new, ch = _rewrite_sentence(sentence)
        out.append(new)
        changes.extend(ch)
    return _restore("".join(out), store), changes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args(argv)

    total = 0
    for rel in FILES:
        path = REPO / rel
        before = path.read_text(encoding="utf-8")
        after, changes = rewrite(before)
        left = sum(l.split("%")[0].count("---")
                   for l in after.split("\n")
                   if not l.lstrip().startswith("%"))
        print(f"{rel}: {len(changes)} changes, {left} dashes left in prose",
              file=sys.stderr)
        total += len(changes)
        if args.report:
            for kind, ctx in changes:
                print(f"  [{kind}] {re.sub(r'[ \t\n]+', ' ', ctx)}")
        if args.apply:
            path.write_text(after, encoding="utf-8")
    print(f"{total} changes", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
