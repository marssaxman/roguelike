#!/bin/bash
set -e

cd -- "$(dirname -- "$0")"

if [ ! -x venv/bin/python3 ]; then
    python3 -m venv venv
fi

exec ./venv/bin/python3 -m pip install -r requirements.txt -r requirements-dev.txt
