# Wheel build + PyPI upload as make targets (geometricalgebra-style)

**Status:** complete
**Completed:** 2026-06-30

`dist`/`upload`/`upload-test`/`release` targets added (GA-style);
`python -m build` produces an sdist + an abi3 wheel, sdist is self-rebuildable,
wheel installs + imports in a clean venv, `twine check` passes on both.
**Created:** 2026-06-30
**Depends on:** 02 (needs the image + Makefile + pyproject.toml), 01 (builds the nanobind extension)
**Related:** 05 (cross-platform wheels come from CI, not from these local targets)

## What was built / verified (2026-06-30)

- Makefile targets: `dist` (sdist + local wheel into `$(DIST_DIR)` via `python -m
  build --no-isolation` inside the container), `upload`/`upload-test`/`release`
  (twine, `TWINE_USERNAME=__token__`, `~/.pypirc` read-only mount, `VERBOSE`→
  `--verbose`, `release` has the `v$(VERSION)` git-tag guard). `VERSION` read from
  `pyproject.toml` via tomllib. A big comment block documents the binary-wheel
  caveat below.
- **Binary-wheel reality (the key decision):** the wheel builds as
  `cp312-abi3-linux_x86_64` (one abi3 wheel for Python ≥3.12, thanks to
  `STABLE_ABI`). PyPI/TestPyPI **reject** plain `linux_<arch>` wheels — only
  manylinux/musllinux. So `upload`/`upload-test`/`release` upload **only the
  sdist** (`*.tar.gz`); the per-platform binary wheels (manylinux/macOS/Windows)
  are published by CI in task 05. The local wheel is for `pip install dist/*.whl`
  testing.
- Verified (in-sandbox, same toolchain as the image): `python -m build` →
  `pynuklear-0.0.6.tar.gz` + `...-cp312-abi3-linux_x86_64.whl`; the sdist contains
  `csrc/` + `contrib/nuklear/*.h` + `CMakeLists.txt` (rebuildable from source); the
  wheel installs into a fresh venv and imports; `twine check` PASSED on both.

## Goal

Mirror `geometricalgebra`'s release flow: `make dist` to build a wheel + sdist
inside the container, and `make upload` (+ `upload-test`, `release`) to publish to
PyPI via twine — "the same way" gacalc does it.

## Reference

gacalc's `Makefile` `dist` / `upload` / `upload-test` / `release` targets are the
template. Copy their mechanics:

- `DIST_DIR ?= $(CURDIR)/dist`; `VERSION` read from `pyproject.toml` via a
  `python -c "import tomllib; …"` one-liner.
- `dist`: build inside the container with `python -m build … --outdir /dist`,
  bind-mounting `$(DIST_DIR)`; clear stale `*.whl`/`*.tar.gz` first.
- `upload`/`upload-test`/`release`: interactive (`-it`) `twine upload`,
  `TWINE_USERNAME=__token__`, `TWINE_PASSWORD` passthrough, the read-only
  `~/.pypirc` mount idiom (`PYPIRC_MOUNT`), and the `VERBOSE`→`--verbose` switch.
- `release`: host-side `git tag v$(VERSION)` guard (refuse if the tag exists),
  upload, then `git tag` (git stays on the host — Bill commits/tags outside the
  container).

## The crucial divergence from gacalc — read before copying

gacalc is **pure Python**: one `py3-none-any` wheel works everywhere, so `make dist`
producing the uploadable artifact is the whole story. pyNuklear builds a **binary
extension** (nanobind + GLFW + OpenGL), so:

- `make dist` in this container produces **only a Linux wheel for that one Python
  version/ABI** (e.g. `cp313-cp313-manylinux…` after auditwheel), plus the sdist.
- It does **not** produce macOS or Windows wheels. Those come from CI (task 05).
- So scope this task to: **local Linux wheel + sdist + the twine upload mechanics**,
  and treat it as the building block CI reuses. Don't try to make `make dist`
  produce all-platform wheels — that's task 05's job via cibuildwheel.

## Plan

- [x] Add `dist` target: `python -m build` inside the container → `$(DIST_DIR)`.
      Decided **against** `auditwheel repair` here — manylinux belongs to CI (task
      05); local dist stays the plain wheel + sdist.
- [x] Add `upload`, `upload-test`, `release` targets (twine, token auth, `~/.pypirc`
      mount, version-tag guard) — they upload the **sdist** (see binary-wheel note).
- [x] Image (task 02) already has `build` + `twine` in `/venv`.
- [x] `python -m build` + `twine check` verified passing; `upload-test` rehearses
      against TestPyPI (not exercised here — needs a TestPyPI token).
- [x] Division of labor decided & documented: **CI publishes the binary wheels**
      (task 05); these local targets handle the sdist + local-wheel testing.

## Notes / decisions

- A 403 from PyPI/TestPyPI is almost always account-side (unverified email, or a
  token for the wrong index) — re-run with `VERBOSE=1`. (Same gotcha gacalc documents.)
- `twine` only needs the built artifacts + a token; no compiler — `upload` can stay
  a lean container step.

## Open questions

- Upload the locally-built Linux wheel from here, or leave **all** publishing to CI
  (task 05) and keep these targets for TestPyPI rehearsal + sdist only?
