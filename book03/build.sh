#!/bin/sh
# Thin wrapper: delegate to the shared build orchestrator for book 03.
exec "${PYTHON:-python}" "$(dirname "$0")/../tools/build.py" --book 03 "$@"
