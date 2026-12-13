#!/bin/sh
# Thin wrapper: delegate to the shared build orchestrator for book 01.
exec "${PYTHON:-python}" "$(dirname "$0")/../tools/build.py" --book 01 "$@"
