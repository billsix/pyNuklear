# Containerize pyNuklear with the geometricalgebra-style template

**Status:** proposed — not started (needs go-ahead before implementation)
**Created:** 2026-06-30
**Depends on:** 01 (build backend / C++ toolchain decision feeds the Dockerfile)
**Blocks:** 03 (the wheel/PyPI make targets run inside this image)

## Goal

Bring pyNuklear up to Bill's container-per-project template, modeled closely on
`/foo/opt/geometricalgebra`: a Fedora-44 + Podman ephemeral-container dev
environment driven by a `Makefile` whose targets `podman run --rm` the project's
image with scripts from `entrypoint/`. pyNuklear currently has **none** of this
(no Dockerfile, Makefile, or entrypoint/) — it's an older plain-`setup.py` package.

## Reference

`geometricalgebra`'s `Dockerfile`, `Makefile`, and `entrypoint/` are the template.
Read them first. Note the relevant divergence: gacalc is **pure Python**, pyNuklear
builds a **binary C/C++ extension** (GLFW + OpenGL + nanobind), so the image must
carry a build toolchain gacalc doesn't need.

## Plan

- [ ] `Dockerfile`: `FROM registry.fedoraproject.org/fedora:44`, the dnf-cache
      idiom (`--mount=type=cache` on libdnf5 + dnf, `keepcache=True`, `dnf upgrade -y`),
      then install the build toolchain: `gcc-c++`/`clang`, `cmake`, `glfw-devel`,
      Mesa GL dev packages, `python3`/`python3-devel`, `uv`, `ruff`, `ty`, and
      nanobind. Create the `/venv` and editable-install the package.
- [ ] `entrypoint/shell.sh` — cd into `/pyNuklear`, activate venv, editable install,
      `exec bash`.
- [ ] `entrypoint/format.sh` — `ruff check --fix` + `ruff format` (and `ty check`
      if we adopt type checking). Mirror gacalc's, minus the generated-module step.
- [ ] `Makefile` header: `.DEFAULT_GOAL := help`, `CONTAINER_CMD = podman`,
      `CONTAINER_NAME = pynuklear`. `FILES_TO_MOUNT` mounts the repo at
      `/pyNuklear/:Z` plus the entrypoint scripts and the conditional
      `TMUX_MOUNT`/`GITCONFIG_MOUNT`/`GNUPG_MOUNT` idioms.
- [ ] Targets: `all` → `image` → `shell`, `format`, `image-export`/`image-import`,
      and a `help` target with the standard `grep … awk` one-liner. Every real
      target gets a `## description`.
- [ ] **GUI passthrough:** unlike gacalc, the demo opens an OpenGL window, so the
      `X_FLAGS_FOR_CONTAINER` / `WAYLAND_FLAGS_FOR_CONTAINER` blocks matter here —
      wire them into a `make demo` (or `make run`) target so the demo can actually
      display. (Caveat: GPU/display passthrough from a nested container is the most
      likely thing to not "just work"; budget time to debug it.)
- [ ] Migrate `setup.py` → `pyproject.toml` (GA reads its version from pyproject;
      task 03's `release` target needs that). Coordinate the `[build-system]` with
      the backend chosen in task 01.
- [ ] `.dockerignore` and `.gitignore` updates (build dirs, `dist/`, `*.so`, etc.).

## Notes / decisions

- This image is also the build environment for task 03 (`make dist`/`upload`).
- Nested-podman runs need `--cgroups=disabled` on the inner `podman run` (standing
  arrangement — add transiently when running a containerized target here).
- Conformance check to run at the end: `Dockerfile`+`Makefile`+`entrypoint/shell.sh`
  present, Fedora-44 + dnf-cache idiom, `CONTAINER_NAME` matches dir, repo mounted
  at `/pyNuklear/:Z`, `help` target with `##` docs, entrypoint scripts reference
  the *right* project paths (no copy-paste drift from gacalc).

## Open questions

- Drop OpenGL2 support to simplify the image, or keep it?
- Type-check with `ty` like gacalc, or skip for now?
