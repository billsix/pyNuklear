#!/bin/env bash
# Run ruff (lint --fix + format) over the Python source. Invoked inside the
# container by `make format`, with the source bind-mounted so fixes land on the
# host.
export VIRTUAL_ENV_DISABLE_PROMPT=1
source /venv/bin/activate
ruff check . --fix
ruff format --line-length=80
