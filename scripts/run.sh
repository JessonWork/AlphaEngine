#!/bin/bash
cd "$(dirname "$0")/.."
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi
python3 -m signalx.cli
