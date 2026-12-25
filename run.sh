#!/bin/bash
# Run clipper.py with the Python from a local venv, if present,
# otherwise with python3 from PATH.
cd "$(dirname "$0")"
if [ -x ".venv/bin/python" ]; then
  exec .venv/bin/python clipper.py "$@"
else
  exec python3 clipper.py "$@"
fi
