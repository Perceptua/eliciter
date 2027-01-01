#!/usr/bin/env bash
# Search all of indexia for older notes. See scripts/notes.py --help.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"
run_py notes.py "$@"
