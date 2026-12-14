#!/bin/sh
# Thin wrapper: delegate to the shared build orchestrator for book 04.
exec "${PYTHON:-python}" "$(dirname "$0")/../tools/build.py" --book 04 "$@"
