# Stop mounting the host's `~/.gnupg`

**Status:** in progress (overnight batch, authorized by William Emerison Six <billsix@gmail.com>, 2026-12-14)
**Priority:** 3
**Difficulty:** 1

## BLUF

The `Makefile` bind-mounts the host's `~/.gnupg` into the container, which puts the
maintainer's private signing keys within reach of any coding agent running inside.
Remove the mount. Done means no target mounts `~/.gnupg` and the format gate passes.

## Context

Decision (William Emerison Six <billsix@gmail.com>, 2026-12-14): no signing key and no push credential enters a container. The
maintainer signs and pushes from the host; agents commit unsigned. The sandbox made the
same change in github.com/billsix/runClaudeInContainer
`tasks/archive/2026/12/14/no-signing-keys-in-containers.md`.

## Plan

1. Delete `GNUPG_FILE`, `GNUPG_REAL_PATH`, `GNUPG_MOUNT` and the `$(GNUPG_MOUNT)` mount
   from the `Makefile`.
2. Fix any doc that says `~/.gnupg` is mounted.
3. Check `make -n` output has no `gnupg`; run the format gate.
