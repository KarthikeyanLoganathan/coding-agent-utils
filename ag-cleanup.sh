#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python3 "$SCRIPT_DIR/antigravity-cleanup/scripts/cleanup-local.py" --purge-all-local --apply
