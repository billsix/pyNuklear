# The repository passes the ruff gate (done 2026-12-14)

`entrypoint/format.sh` ran from `/` until 2026-12-14
(`tasks/archive/2026/12/14/format-script-runs-from-repo-root.md`), so its ruff steps
had never applied to this repository. Decision (William Emerison Six
<billsix@gmail.com>, 2026-12-14): format the whole repository at 80 columns, as one
commit that `git blame` skips. `make format` now exits 0, and a second run leaves all 13
files unchanged.

## What changed

- **Lint fixes** (commit "Fix the ruff check findings"):
  - `demo/glfw_opengl3/demo.py` imports `Triangle` and `overview` by name rather than
    by star. Its Escape handler called `glfwSetWindowShouldClose`, which was never
    defined, and now calls `glfw.set_window_should_close`. The widget state `op`,
    `prop` and `background` is set before the frame loop; it was set on the first
    frame by catching the `NameError`.
  - Unused imports removed (`ruff check --fix`), including `glfw` and
    `pynuklear.nuklear` in `glfw3.py`, which uses neither (the package is already
    loaded through `from pynuklear import _nuklearc`). Every unused `as lr` binding in
    `demo/overview.py` dropped. `tools/gen_demo.py`'s libclang imports moved to the
    top.
  - `pyproject.toml` ignores F403 in `__init__.py`: the package's star imports are its
    public re-export.
- **Formatting** (commit "Apply ruff format (80 columns) to the whole repository",
  `36e38fb`): 9 files, no behavior change. It is listed in `.git-blame-ignore-revs`;
  `git config blame.ignoreRevsFile .git-blame-ignore-revs` makes `git blame` skip it.

## Checks

- `tools/gen_bindings.py` and `tools/gen_all_demos.sh` run from the tree before the
  change and from the result produce byte-identical `csrc/nuklear_ext_generated.inc`
  and generated demos.
- Headless (Xvfb + llvmpipe, installed in the throwaway container;
  `PYNUKLEAR_DEMO_MAX_FRAMES=120`, `PYGLFW_LIBRARY=/usr/lib64/libglfw.so.3` so pyglfw
  and the extension share one GLFW): the generated `overview` and `calculator` demos
  exit 0, before and after.
- The hand-written `demo/glfw_opengl3/demo.py` fails headless before and after, the
  same way: PyOpenGL reports no current context in `demoTriangle.prepareToRender`,
  before the frame loop, so its loop changes were not exercised there.
