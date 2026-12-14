#!/usr/bin/env bash
# Dry run with a failing test and a harmless replacement for gh release create.
set -eu
gate=tools/browser/release_gate.sh
tmp=$(mktemp -d)
trap 'rm -f "$tmp/tag" "$tmp/release"; rmdir "$tmp"' EXIT
if python -c 'assert False, "Absichtlicher Testfehler"' 2>/dev/null; then
    exit 1
else
    result=failure
fi
for state in "$result" skipped cancelled ""; do
    if CHECK_RESULT="$state" bash "$gate" touch "$tmp/tag" "$tmp/release"; then
        exit 1
    fi
    [[ ! -e "$tmp/tag" && ! -e "$tmp/release" ]]
done
CHECK_RESULT=success bash "$gate" touch "$tmp/tag" "$tmp/release"
[[ -f "$tmp/tag" && -f "$tmp/release" ]]
echo "Freigabeprüfung bestanden, keine Veröffentlichung ausgeführt."
