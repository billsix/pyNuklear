# Stop mounting the host's `~/.gnupg` (done 2026-12-14)

The `Makefile` bind-mounted the host's `~/.gnupg` into the container, putting the
maintainer's private signing keys within reach of any coding agent running inside. The
mount was removed: `GNUPG_FILE`, `GNUPG_REAL_PATH`, `GNUPG_MOUNT` and the
`$(GNUPG_MOUNT)` entry of the mount list are gone.

Decision (William Emerison Six <billsix@gmail.com>, 2026-12-14): no signing key and no push credential enters a container. The
maintainer signs and pushes from the host; agents commit unsigned. The sandbox made the
same change in github.com/billsix/runClaudeInContainer
`tasks/archive/2026/12/14/no-signing-keys-in-containers.md`.

Consequence: a commit made inside the container can no longer be GPG-signed. Commit
from the host to sign, or pass `--no-gpg-sign`.

Verification: `make -n` of the shell target shows no `gnupg`.

The format gate (`make format`) failed before and after this change:
`entrypoint/format.sh` runs `ruff check .` without changing into the repository, so it
runs from the container root over the whole filesystem, hits `Permission denied` and
rewrites tracked sources through the bind mount. Those rewrites were reverted.
