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

echo "OK: $TAG builds clean"
