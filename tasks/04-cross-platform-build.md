# Make the extension build on macOS and Windows (not just Linux)

**Status:** proposed — not started (needs go-ahead before implementation)
**Created:** 2026-06-30
**Depends on:** 01 (the thing being built is the nanobind extension)
**Blocks:** 05 (CI can only build wheels for platforms the extension actually compiles on)

## Goal

Make pyNuklear's binary extension build and run on **macOS** and **Windows**, in
addition to Linux. This is the engineering prerequisite for cross-platform wheels;
the CI wiring that produces and publishes those wheels is task 05. The existing
`TODO` already calls out "get a build working on windows" as unfinished — this is
that, plus macOS, done properly against the nanobind build.

This may end up split into separate macOS and Windows tasks once the work starts —
they share a goal but the obstacles differ. Kept as one for now.

## Why it's non-trivial

The current build assumes a Linux box: `setup.py` hardcodes `/usr/include`,
`/usr/lib`, and `libraries=['glfw']`, and the GL3 backend pulls OpenGL headers the
platform way. None of that is portable. nanobind needs a C++17 compiler on each OS.

## Plan

### Shared
- [ ] Replace the hardcoded `/usr/include`/`/usr/lib`/`-lglfw` paths with a portable
      build (CMake from task 01 should handle this) that finds GLFW and OpenGL per
      platform.
- [ ] Decide how GLFW is provided per platform: vendored/built-from-source, fetched
      via CMake `FetchContent`, or a package manager. A self-contained build (GLFW
      compiled in) is friendliest for wheel-building (task 05) since end users won't
      have GLFW installed.
- [ ] Decide how the GL loader is handled (`gl3w.h`/`glcorearb.h` are already
      vendored in `contrib/nuklear/`) — confirm it works on all three OSes or swap
      for glad.

### macOS
- [ ] Build against Apple's OpenGL (deprecated but present) or decide on a path.
      Handle the `-framework OpenGL`/Cocoa linkage GLFW needs on macOS.
- [ ] Verify Apple Silicon (arm64) and Intel (x86_64); decide universal2 vs separate.

### Windows
- [ ] Get it compiling under **MSVC** (the platform default for PyPI wheels).
      Nuklear and the backend are C; expect signedness/`NK_API`/`__declspec` and
      `opengl32.lib` linkage issues.
- [ ] Sort out where GLFW comes from on Windows (no system package) — argues for the
      FetchContent/vendored approach above.

## Notes / decisions

- A "build it statically into the wheel" strategy (GLFW + GL loader compiled in)
  simplifies task 05 enormously — no per-runner system deps, repaired wheels are
  self-contained. Strongly consider committing to this early.
- Local verification on macOS/Windows is hard from this Linux container — most of
  the real validation will happen on CI runners (task 05). Expect to iterate there.

## Open questions

- Vendor/build GLFW into the extension, or depend on a system GLFW? (Leaning vendor.)
- macOS: universal2 wheel, or separate arm64 + x86_64?
- Keep the OpenGL2 backend cross-platform too, or GL3-only?
