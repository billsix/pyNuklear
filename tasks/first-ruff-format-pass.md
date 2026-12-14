# Put the repository through the ruff gate for the first time

**Status:** in progress (go-ahead: William Emerison Six <billsix@gmail.com>, 2026-12-14;
branch `first-ruff-format-pass`). Created 2026-12-14.
**Priority:** 4
**Difficulty:** 3

## BLUF

`entrypoint/format.sh` ran from `/` until 2026-12-14
(`tasks/archive/2026/12/14/format-script-runs-from-repo-root.md`), so its ruff steps
never applied to this repository. Run in the repository, they rewrite 9 files and
report findings that `--fix` cannot repair, so `make format` exits nonzero. Done means
`make format` exits 0 on a clean checkout and the demo still runs.

## Context

Measured 2026-12-14 with the image's ruff 0.15.20 (installed unpinned, from the
Dockerfile's pip step and the `dev` extra; there is no `[tool.ruff]` config, so the
defaults apply, plus `--line-length=80` in `format.sh`):

- `ruff format` rewrites `src/pynuklear/demo/overview.py` (about 1,340 changed lines),
  `tools/gen_demo.py`, `src/pynuklear/nuklear.py`, `demo/glfw_opengl3/demo.py`,
  `glfw3.py`, `tools/gen_bindings.py`, `matrixstack.py`, `demoTriangle.py`, `demo/run.py`.
- `ruff check`: 9 F401 (unused import), 6 F405 and 4 F403 (star imports), 4 E703
  (stray semicolons), 2 E402, 1 F841.

**Gotcha:** `demo/glfw_opengl3/demo.py` star-imports `pynuklear.demo.overview` and
`demoTriangle`, and uses names that arrive through them (`glfwSetWindowShouldClose`,
`op`, `prop`, `background`). The F401 auto-fix deletes "unused" imports in
`overview.py`, `demoTriangle.py`, `glfw3.py` and `nuklear.py` that may be what those
star imports re-export. Run `make demo` after the fix, or replace the star imports with
explicit ones first.

## Plan

1. Decide the open question below.
2. Replace the star imports in `demo.py` and the two `__init__.py` files with explicit
   imports (or add a `[tool.ruff.lint]` ignore with the reason), then apply `--fix` and
   fix the rest by hand.
3. Commit the `ruff format` rewrite as its own commit, listed in
   `.git-blame-ignore-revs`.
4. `make format` twice (the second run changes nothing), then `make demo`.

## Decisions

- Open question 1 (William Emerison Six <billsix@gmail.com>, 2026-12-14): yes, the whole
  repository, as one commit listed in `.git-blame-ignore-revs`.

## Open questions (answered)

1. Apply the 80-column `ruff format` rewrite to the whole repository (about 1,600 changed
   lines, mostly `demo/overview.py`)? Recommendation: yes, as one commit listed in
   `.git-blame-ignore-revs`, so `git blame` skips it.
