# Containerize pyNuklear with the geometricalgebra-style template

**Status:** complete
**Completed:** 2026-06-30

Dockerfile + Makefile + entrypoint/ added, modeled on
geometricalgebra; image builds nested and `import pynuklear` + the bind-mount
editable-install (`make shell`) path both verified. `make demo` unverified here
(needs a host display, same as task 01's GUI run).
**Created:** 2026-06-30
**Depends on:** 01 (build backend / C++ toolchain decision feeds the Dockerfile)
**Blocks:** 03 (the wheel/PyPI make targets run inside this image)

## What was built (2026-06-30)

- `Dockerfile` — Fedora-44 + dnf-cache idiom; installs the C/C++ toolchain
  (gcc-c++, cmake, ninja), `glfw-devel`, Mesa GL (+ `mesa-dri-drivers` software
  rasterizer so the demo can run without a GPU), python3-devel, ruff, ty, uv;
  creates `/venv` and `uv pip install`s the build + runtime deps
  (scikit-build-core, nanobind, build, twine, numpy, glfw, PyOpenGL); builds the
  extension once at image-build time to fail fast. No `ENTRYPOINT` — Makefile
  targets supply `--entrypoint /bin/bash` + the script they want.
- `entrypoint/shell.sh` — activate venv, editable-install against the live
  bind-mounted tree, `exec bash`. `entrypoint/demo.sh` — same, then run the demo.
  `entrypoint/format.sh` — ruff check --fix + ruff format.
- `Makefile` — header (`CONTAINER_NAME = pynuklear`), `FILES_TO_MOUNT` (repo at
  `/pyNuklear/:Z` + the entrypoint scripts + TMUX/GITCONFIG/GNUPG mounts), X11 +
  Wayland passthrough blocks, and targets `all`/`image`/`shell`/`demo`/`format`/
  `image-export`/`image-import`/`help` (each `## `-documented).
- `.dockerignore`; `.gitignore` now excludes `pynuklear-*.tar`.

Verified nested: `make help`, `make image` (9 steps, extension compiles), import
inside the image, and the bind-mount editable-install path. Inner image rmi'd
afterward (RAM-backed store).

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

- [x] `Dockerfile`: Fedora-44 + dnf-cache idiom; build toolchain (gcc-c++, cmake,
      ninja), `glfw-devel`, Mesa GL (+ `mesa-dri-drivers`), python3-devel, uv, ruff,
      ty; `/venv` with build + runtime deps; build-time extension compile.
- [x] `entrypoint/shell.sh` — venv + editable install + `exec bash`. (Also added
      `entrypoint/demo.sh` for the demo target.)
- [x] `entrypoint/format.sh` — `ruff check --fix` + `ruff format` (ty deferred; see
      open questions).
- [x] `Makefile` header + `FILES_TO_MOUNT` (repo at `/pyNuklear/:Z`, entrypoint
      scripts, TMUX/GITCONFIG/GNUPG mounts).
- [x] Targets: `all`/`image`/`shell`/`format`/`image-export`/`image-import`/`help`,
      each `## `-documented.
- [x] **GUI passthrough:** X11 + Wayland blocks wired into a `make demo` target.
      (Not exercised here — no host display in the sandbox; the demo itself is
      proven via task 01's headless Xvfb run.)
- [x] `setup.py` → `pyproject.toml` — already done in task 01.
- [x] `.dockerignore` added; `.gitignore` excludes `pynuklear-*.tar`.

## Notes / decisions

- This image is also the build environment for task 03 (`make dist`/`upload`).
- Nested-podman runs need `--cgroups=disabled` on the inner `podman run` (standing
  arrangement — add transiently when running a containerized target here). NOT in
  the committed Makefile (it targets the user's normal host). `make image`
  (podman build) ran fine nested without it.
- Conformance check to run at the end: `Dockerfile`+`Makefile`+`entrypoint/shell.sh`
  present, Fedora-44 + dnf-cache idiom, `CONTAINER_NAME` matches dir, repo mounted
  at `/pyNuklear/:Z`, `help` target with `##` docs, entrypoint scripts reference
  the *right* project paths (no copy-paste drift from gacalc).

## Open questions

- Drop OpenGL2 support to simplify the image, or keep it?
- Type-check with `ty` like gacalc, or skip for now?
