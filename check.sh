#!/bin/bash

cd -- "$(dirname -- "$0")" || exit 1

if [ ! -x venv/bin/python3 ] || ! ./venv/bin/python3 -c 'import mypy' 2>/dev/null; then
    echo "Set up the development environment with: ./develop.sh" >&2
    exit 1
fi

# The game launcher imports modules directly from src.
exec ./venv/bin/python3 -m mypy src/main.py --no-namespace-packages --ignore-missing-imports "$@"
