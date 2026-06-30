# Wheel build + PyPI upload as make targets (geometricalgebra-style)

**Status:** proposed — not started (needs go-ahead before implementation)
**Created:** 2026-06-30
**Depends on:** 02 (needs the image + Makefile + pyproject.toml), 01 (builds the nanobind extension)
**Related:** 05 (cross-platform wheels come from CI, not from these local targets)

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

- [ ] Add `dist` target: `python -m build` inside the container → `$(DIST_DIR)`.
      Decide whether to run `auditwheel repair` for a manylinux-compliant tag (needed
      if we ever upload the Linux wheel from here rather than from CI).
- [ ] Add `upload`, `upload-test`, `release` targets copied from gacalc's mechanics
      (twine, token auth, `~/.pypirc` mount, version-tag guard).
- [ ] Ensure the image (task 02) has `build` + `twine` (gacalc puts them in a `dev`
      extra in pyproject and installs it in the Dockerfile).
- [ ] `make dist` then `twine check dist/*` passes; rehearse end-to-end against
      **TestPyPI** with `upload-test` before any real upload.
- [ ] Decide the division of labor with task 05: simplest is **CI publishes all
      wheels (incl. Linux) + the sdist**, and these local targets are for testing /
      manual fallback. Document that choice here.

## Notes / decisions

- A 403 from PyPI/TestPyPI is almost always account-side (unverified email, or a
  token for the wrong index) — re-run with `VERBOSE=1`. (Same gotcha gacalc documents.)
- `twine` only needs the built artifacts + a token; no compiler — `upload` can stay
  a lean container step.

## Open questions

- Upload the locally-built Linux wheel from here, or leave **all** publishing to CI
  (task 05) and keep these targets for TestPyPI rehearsal + sdist only?
