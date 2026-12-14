# `entrypoint/format.sh` must run from the repository root

**Status:** in progress (go-ahead: William Emerison Six <billsix@gmail.com>, 2026-12-14;
branch `fix-format-script-cwd`)
**Priority:** 2
**Difficulty:** 1

## BLUF

`make format` runs `/format.sh` in a container whose working directory is `/`, and the
script runs `ruff check . --fix` and `ruff format` without changing into the repository.
Ruff then walks the whole container filesystem from `/`, finds no project config there,
and rewrites the bind-mounted repository with default settings (9 tracked files on
2026-12-14, reverted by hand). Done means the script changes into the repository first,
still runs on the host from the repo root, and fails if either ruff step fails.

## Context

- The Makefile mounts the repository at `/pyNuklear` and the script at `/format.sh`
  (`FILES_TO_MOUNT`, the `format` target).
- The shared rule "Write format/check scripts to run BOTH in the container AND on the
  host" (github.com/billsix/runClaudeInContainer `CLAUDE.md`) asks for a guarded
  `[ -d /pyNuklear ] && cd /pyNuklear` and a guarded `source /venv/bin/activate`. The
  rule "A multi-step check script must propagate every step's failure" asks for
  `status=0; cmd || status=1; … exit $status`.
- Found during the 2026-12-14 gnupg batch
  (`tasks/archive/2026/12/14/remove-gnupg-mount.md`).
