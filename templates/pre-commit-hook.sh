#!/usr/bin/env sh
set -eu
export PYTHONDONTWRITEBYTECODE=1
python3 -B -m factory_verify --fast || python -B -m factory_verify --fast
