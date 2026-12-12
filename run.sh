#!/bin/bash

cd -- "$(dirname -- "$0")" || exit 1

if [ ! -x venv/bin/python3 ]; then
    echo "Python virtual environment does not exist!" >&2
    echo "Please execute build.sh before running." >&2
    exit 1
fi

PYTHONPATH="$PWD" exec ./venv/bin/python3 src/main.py "$@"
