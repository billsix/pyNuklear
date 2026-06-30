# GitHub Actions: build + publish wheels for Linux, macOS, Windows

**Status:** proposed — not started (needs go-ahead before implementation)
**Created:** 2026-06-30
**Depends on:** 04 (extension must compile on each OS), 03 (packaging/pyproject + release conventions)

## Goal

A GitHub Actions workflow that builds binary wheels for **Linux, macOS, and
Windows** across the supported Python versions, builds the sdist, and publishes
them to PyPI — so a release is "tag and push," with CI producing the full matrix of
wheels that a single local `make dist` (task 03) cannot.

## Approach

- [ ] Use **[cibuildwheel](https://cibuildwheel.pypa.io/)** — the standard tool for
      this. One job per OS (ubuntu-latest, macos-latest, windows-latest); cibuildwheel
      handles the Python-version matrix, manylinux containers, and (with task 04's
      self-contained build) repairing wheels via auditwheel/delocate/delvewheel.
- [ ] Separate `build_sdist` job (`python -m build --sdist`).
- [ ] A `publish` job that uploads all collected wheels + sdist to PyPI. Prefer
      **PyPI Trusted Publishing (OIDC)** over a long-lived `PYPI_API_TOKEN` secret —
      no stored credentials. Gate it on tag pushes (`v*`).
- [ ] Configure `[tool.cibuildwheel]` in `pyproject.toml`: which Pythons to build,
      any per-OS `before-build` steps (should be minimal if GLFW is vendored per
      task 04), and the test command (import the module; optionally a headless smoke
      test — full GUI demo won't run on CI).
- [ ] Trigger matrix: build wheels on PRs/pushes for CI confidence; publish only on
      version tags.

## Relationship to the make targets (task 03)

- Local `make dist`/`upload` (task 03) stays useful for **TestPyPI rehearsal**, the
  **sdist**, and local debugging.
- **CI is the source of truth for released binary wheels** — it's the only place
  that produces macOS + Windows artifacts. Document this split so we don't
  double-publish the same files.
- Keep the version-from-`pyproject.toml` + `v$(VERSION)` git-tag convention from
  task 03 so a pushed tag is what drives the CI publish.

## Notes / decisions

- cibuildwheel "just works" only if task 04's build is genuinely self-contained
  (GLFW/GL compiled in). If it depends on system GLFW, every runner needs a
  `before-build` install step and wheel-repair gets fiddly — another reason to
  vendor GLFW.
- CI runners are headless: validate by **importing** the extension and running any
  non-windowing checks; the OpenGL demo can't be exercised there.
- Trusted Publishing must be configured once in the PyPI project settings (point it
  at this repo + workflow) before the publish job will authenticate.

## Open questions

- Trusted Publishing (OIDC) vs API-token secret? (Leaning OIDC.)
- Which Python versions to ship? (nanobind floor is 3.8; pick a sensible set.)
- Publish Linux wheels from CI too (one source of truth), or from `make` (task 03)?
