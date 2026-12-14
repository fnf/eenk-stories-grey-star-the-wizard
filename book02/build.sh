#!/bin/sh
# Thin wrapper: delegate to the shared build orchestrator for book 02.
exec "${PYTHON:-python}" "$(dirname "$0")/../tools/build.py" --book 02 "$@"
