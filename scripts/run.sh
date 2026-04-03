#!/bin/bash
cd "$(dirname "$0")/.."
if [ -f .env ]; then
  set -a
  source .env 2>/dev/null || export $(grep -v '^#' .env | xargs)
  set +a
fi
export PYTHONPATH="${PYTHONPATH}:${PWD}"
python3 -m core.cli
