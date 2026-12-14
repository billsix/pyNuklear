#!/bin/env bash
# Run ruff (lint --fix + format) over the Python source. Invoked inside the
# container by `make format`, with the source bind-mounted so fixes land on the
# host. Also runs on the host from the repository root.
#
# The container starts in /, so the script changes into the mounted repository
# first: run from /, ruff would walk the whole filesystem, find no project
# config, and rewrite the mounted source with default settings.
export VIRTUAL_ENV_DISABLE_PROMPT=1
[ -f /venv/bin/activate ] && source /venv/bin/activate
[ -d /pyNuklear ] && cd /pyNuklear

# Every step runs, and the script fails if any step failed.
status=0
ruff check . --fix || status=1
ruff format --line-length=80 || status=1
exit $status
