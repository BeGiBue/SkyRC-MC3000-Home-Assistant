#!/usr/bin/env bash
# The final check before the command which creates the tag and release.
set -eu
if [[ "${CHECK_RESULT:-}" != success ]]; then
    echo "Keine Veröffentlichung ohne erfolgreiche Prüfungen." >&2
    exit 1
fi
exec "$@"
