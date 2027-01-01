#!/usr/bin/env bash
# Open a session to respond to a prompt in. See scripts/write.py --help.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/lib.sh"
run_py write.py "$@"
