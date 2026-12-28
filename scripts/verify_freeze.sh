#!/usr/bin/env bash
# Build the manuscript from a clean shallow clone of the release tag.
#
# This exists because the working tree is a bad witness. Twice now the paper
# built here and failed from a fresh checkout: once because the macro generator
# read a value out of gitignored data/, and once because a paragraph used a
# macro that only the other release tag's block emits, which a shallow clone
# does not carry. Neither was visible to the test suite, because both inputs
# were sitting in the working tree.
#
# The clone is deliberately shallow and limited to the tag. That is what a
# reviewer fetching the archive gets, and it is the condition under which both
# failures appeared.
#
# Usage:
#   scripts/verify_freeze.sh [tag] [workdir]
#
# Exits non-zero if the clone, the build, or the reference check fails.

set -euo pipefail

TAG="${1:-v2.0.0-jcim-revision}"
WORK="${2:-${TMPDIR:-/tmp}/molsanity-freeze-$$}"
REMOTE="https://github.com/Kar488/molsanity.git"

echo "verifying $TAG in $WORK"
rm -rf "$WORK"
mkdir -p "$WORK"

git clone --quiet --branch "$TAG" --depth 1 "$REMOTE" "$WORK/repo"
cd "$WORK/repo"

echo "  HEAD: $(git rev-parse HEAD)"

if ! make paper > "$WORK/build.log" 2>&1; then
    echo "FAIL: the manuscript does not build from a clean checkout of $TAG"
    grep -E "^! " "$WORK"/repo/paper/*.log 2>/dev/null | head -10 || true
    echo "  full log: $WORK/build.log"
    exit 1
fi

fail=0
for doc in main si; do
    log="paper/$doc.log"
    [ -f "$log" ] || { echo "FAIL: $log was not produced"; fail=1; continue; }
    # The pattern matters: LaTeX writes "Reference `x' on page N undefined",
    # and a pattern without the backtick and page number matches nothing, which
    # is how 95 broken references once reported as zero.
    n=$(grep -cE "Reference \`[^']+' on page [0-9]+ undefined|LaTeX Warning: Reference \`[^']+' undefined" "$log" || true)
    pages=$(pdfinfo "paper/$doc.pdf" 2>/dev/null | awk '/^Pages:/{print $2}')
    echo "  $doc.pdf: ${pages:-?} pages, $n undefined references"
    [ "$n" = "0" ] || fail=1
done

if [ "$fail" != "0" ]; then
    echo "FAIL: the build from $TAG has unresolved references"
    exit 1
fi

# Compiling is not the same as reproducing. Both clean-checkout failures this
# check was written for compiled fine at some point and still differed from the
# authors' build, because a paragraph was measured from local git state. So
# compare the text, not just the exit code.
#
# The comparison is on extracted text with whitespace collapsed: the PDF bytes
# differ on every build because the toolchain embeds a timestamp, and that is
# not a difference anybody cares about.
HERE_REPO="${HERE_REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
text_fail=0
for doc in main si; do
    mine="$HERE_REPO/paper/$doc.pdf"
    theirs="paper/$doc.pdf"
    # A missing or unreadable input used to be skipped, which turned the
    # whole comparison into a no-op that still printed a pass. Treat every
    # one of them as a failure instead: there is no case here where not
    # comparing is a good outcome.
    if [ ! -f "$mine" ]; then
        echo "  $doc.pdf: FAIL, no local build to compare against"
        echo "    build the manuscript locally first, then re-run this check"
        text_fail=1
        continue
    fi
    if ! pdftotext "$mine" "$WORK/$doc.local.txt"; then
        echo "  $doc.pdf: FAIL, could not extract text from the local build"
        text_fail=1
        continue
    fi
    if ! pdftotext "$theirs" "$WORK/$doc.frozen.txt"; then
        echo "  $doc.pdf: FAIL, could not extract text from the frozen build"
        text_fail=1
        continue
    fi
    if [ ! -s "$WORK/$doc.local.txt" ] || [ ! -s "$WORK/$doc.frozen.txt" ]; then
        echo "  $doc.pdf: FAIL, extracted text is empty"
        text_fail=1
        continue
    fi
    for f in "$WORK/$doc.local.txt" "$WORK/$doc.frozen.txt"; do
        tr -s '[:space:]' ' ' < "$f" > "$f.norm"
    done
    if cmp -s "$WORK/$doc.local.txt.norm" "$WORK/$doc.frozen.txt.norm"; then
        echo "  $doc.pdf: text identical to the local build"
    else
        echo "  $doc.pdf: TEXT DIFFERS from the local build"
        diff <(tr ' ' '\n' < "$WORK/$doc.local.txt.norm") \
             <(tr ' ' '\n' < "$WORK/$doc.frozen.txt.norm") \
            | head -20 || true
        text_fail=1
    fi
done

if [ "$text_fail" != "0" ]; then
    echo "FAIL: $TAG compiles but does not reproduce the local build"
    exit 1
fi

echo "OK: $TAG builds clean and reproduces the local build"
