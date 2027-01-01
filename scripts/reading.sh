#!/usr/bin/env bash
# Your reading list: add, update, list. See scripts/reading.py --help.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"
run_py reading.py "$@"
