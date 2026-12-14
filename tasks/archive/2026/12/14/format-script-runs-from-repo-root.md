# `entrypoint/format.sh` runs from the repository root (done 2026-12-14)

`make format` runs `/format.sh` in a container whose working directory is `/`, and the
script ran `ruff check . --fix` and `ruff format` without changing into the repository.
Ruff walked the whole container filesystem from `/`, found no project config, and
rewrote the bind-mounted source with default settings (9 tracked files during the
2026-12-14 gnupg batch, `tasks/archive/2026/12/14/remove-gnupg-mount.md`; reverted by
hand). Go-ahead: William Emerison Six <billsix@gmail.com>, 2026-12-14.

The script now:

- changes into the mount first, guarded (`[ -d /pyNuklear ] && cd /pyNuklear`), so it
  also runs on the host from the repository root;
- guards `source /venv/bin/activate` the same way;
- runs both ruff steps and exits nonzero if either failed
  (`status=0; cmd || status=1; … exit $status`), where before the exit status was the
  last command's alone.

Checked with `make -o image format` against the existing image: ruff now reads the
repository's files from `/pyNuklear`. That run showed the repository has never been
through this gate. `ruff format --line-length=80` rewrites 9 files (about 1,600 lines),
and `ruff check` reports 26 findings, 13 of which `--fix` cannot repair. Those rewrites
were reverted, so `make format` now exits nonzero, reporting a red baseline it used to
hide. Formatting the repository is its own decision: `tasks/archive/2026/12/14/first-ruff-format-pass.md`.
