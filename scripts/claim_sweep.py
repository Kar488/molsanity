"""Extract the manuscript's absolute claims so they can be checked against code.

    python scripts/claim_sweep.py paper/body.tex [--impl]

Four claims in two days were found stated more strongly than the code supports,
every one of them as a side effect of unrelated work (see PROGRESS.md). This is
the systematic version: pull every sentence carrying an absolute quantifier,
and optionally narrow to the ones that also name something the pipeline does,
which is where a claim can be checked rather than argued about.

It finds candidates, not defects. The output is a reading list.
"""
import re, sys, pathlib

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
IMPL_ONLY = "--impl" in sys.argv[1:]
src = pathlib.Path(ARGS[0]).read_text(encoding="utf-8")
# strip comment-only and trailing comments (not \%)
lines = []
for i, ln in enumerate(src.splitlines(), 1):
    s = re.sub(r'(?<!\\)%.*$', '', ln)
    lines.append((i, s))

# Rebuild into sentences, keeping the line number of the sentence start.
buf, start = [], None
sentences = []
for i, s in lines:
    if not s.strip():
        if buf:
            sentences.append((start, " ".join(buf))); buf, start = [], None
        continue
    if start is None:
        start = i
    buf.append(s.strip())
    # split on sentence enders
    joined = " ".join(buf)
    parts = re.split(r'(?<=[.?!])\s+(?=[A-Z\\$])', joined)
    if len(parts) > 1:
        for p in parts[:-1]:
            sentences.append((start, p))
        buf, start = [parts[-1]], i
if buf:
    sentences.append((start, " ".join(buf)))

PATTERNS = [
    (r'\bno\b(?!\s*\.)', 'no'),
    (r'\bnone\b', 'none'),
    (r'\bnever\b', 'never'),
    (r'\bevery\b', 'every'),
    (r'\ball\b', 'all'),
    (r'\balways\b', 'always'),
    (r'\bcannot\b|\bcan not\b', 'cannot'),
    (r'\bensur\w+', 'ensures'),
    (r'\bguarantee\w*', 'guarantees'),
    (r'\bidentical\b', 'identical'),
    (r'\bexactly\b', 'exactly'),
    (r'\bonly\b', 'only'),
    (r'\bpersist\w*', 'persist'),
    (r'\bis stored\b|\bare stored\b|\bis saved\b|\bare saved\b', 'stored'),
    (r'\bimpossible\b', 'impossible'),
    (r'\bprove[sdn]?\b|\bproof\b', 'prove'),
    (r'\bentire\w*|\bwhole\b', 'entire'),
    (r'\beach of the\b', 'each-of'),
]
out = []
for ln, s in sentences:
    t = s.strip()
    if not t or t.startswith('\\') and len(t) < 40:
        continue
    hits = sorted({name for pat, name in PATTERNS if re.search(pat, t, re.I)})
    if hits:
        out.append((ln, hits, t))

# Claims that merely argue about the literature cannot be checked against this
# repository. These nouns mark the ones that can.
IMPL = re.compile(
    r'\b(record|records|seed|seeds|split|splits|checkpoint|cache|cached|mask|'
    r'masks|attribution|attributions|p-value|\$p\$|family|logged|log|stored|'
    r'store|manifest|artifact|artifacts|code|config|run|runs|re-?run|pipeline|'
    r'script|implementation|repository|released|persist|serialis|serializ|test|'
    r'tests|correction|FDR)\b', re.I)

if IMPL_ONLY:
    out = [(ln, hits, t) for ln, hits, t in out if IMPL.search(t)]

print(f"{len(sentences)} sentences, {len(out)} claims"
      + (' naming something the pipeline does' if IMPL_ONLY else ' with absolute quantifiers'))
for ln, hits, t in out:
    print(f"\n--- L{ln} [{','.join(hits)}]\n{t}")
