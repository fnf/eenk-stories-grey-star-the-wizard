#!/bin/bash
# Download Grey Star source materials from Project Aon into the local
# Materials directory (gitignored; never committed). Thin wrapper around
# tools/download_materials.py (stdlib-only Python; see TOOLCHAIN.md).
#
# Usage: ./download_books.sh [START [END]] [--book NN ...] [--force]
# Examples: ./download_books.sh        (all 4 books)
#           ./download_books.sh 1 1    (book 1 only)
#           ./download_books.sh --book 01 --force
#           ./download_books.sh --book 01 --covers-only
set -u
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "${PYTHON:-python}" "$SCRIPT_DIR/tools/download_materials.py" "$@"
