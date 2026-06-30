# Auto-generate the bindings by parsing the C API with clang

**Status:** proposed — not started (needs go-ahead before implementation)
**Created:** 2026-06-30
**Depends on:** 01 (the generator emits nanobind bindings — it must target the final binding style)
**Blocks:** 07 (the sample-program generator reuses this tool's parsed API model)
**Note:** "after those are done" per Bill — this is the last group of work, started once 01–05 land.

## Goal

Write a program that **automatically generates pyNuklear's bindings** by parsing
the Nuklear C API with clang (libclang's Python bindings, or a clang-based
tool), instead of maintaining ~1980 lines of hand-written bindings. It should
extract functions, structs, enums, and constants from the C headers and emit the
nanobind binding code (and any thin Python wrapper layer).

This mirrors a pattern Bill already uses in `geometricalgebra` (`tools/gen_specialized.py`
generates source that is gitignored and regenerated in the build) — here the
generated artifact is the binding layer.

## Why clang and not regex/hand-maintenance

Nuklear's API is large and the hand-written bindings are perpetually behind (the
`TODO` lists "finish creating enums for nuklear's constants" and incomplete
coverage). A real C parser (libclang walking the AST / `clang.cindex`) gives
accurate signatures, struct layouts, enum values, and doc comments, and stays in
sync when the vendored `nuklear.h` is updated.

## Plan

- [ ] Choose the tool: `clang.cindex` (libclang Python) is the natural fit and is
      `pip`/dnf-installable. Add it to the dev image (task 02).
- [ ] Parse `contrib/nuklear/nuklear.h` (and the `nkWrapper_*` shims) into an API
      model: functions (name, params, types, return), structs (`Color`/`Vec2`/…),
      enums + values, and `#define` constant groups.
- [ ] Map C types → nanobind/C++ (and the Python-facing types): primitives, the
      bound structs, pointers/handles (`nk_context*`), callbacks, and Nuklear's
      `nk_size`/`nk_byte`/etc. typedefs.
- [ ] Emit the nanobind binding translation unit (the C++ from task 01) and any
      Python shim — including reproducing the `NuklearContext` method layout and the
      widget-id strategy chosen in task 01.
- [ ] Handle the cases that need special treatment: the `*_hashed` widget-id
      functions, functions taking addresses of inner struct fields (the `nkWrapper_*`
      shims today), variadic/format functions, and out-params.
- [ ] Make the generator **deterministic** (stable ordering) and add a
      `check-generated` make target like gacalc's (regenerate twice, `cmp`) so CI can
      assert it's reproducible.
- [ ] Decide tracking policy: generate-at-build-time (gitignored, like gacalc's
      `g*.py`) vs commit the generated bindings. Build-time regen keeps it honest;
      committing eases packaging. Record the choice.
- [ ] Validate: the generated bindings pass the demo / `overview.py` as the
      acceptance test, matching the hand-written bindings' behavior.

## Notes / decisions

- This is genuinely hard: C→Python binding generation has many edge cases (the
  widget-id frame hack, callbacks, unions in `nk_command`/`nk_style_item`, the
  builder structs). Plan for an allow/deny list and per-symbol overrides for the
  cases the generator can't infer.
- A partial generator that covers the bulk and leaves a small hand-written override
  file is a perfectly good outcome — don't let perfect block useful.
- Updating vendored Nuklear becomes "bump the header, regenerate" — call that out as
  the payoff.

## Open questions

- libclang version pinning — the AST and `cindex` API drift across clang releases;
  pin it in the image.
- Generate the C++ nanobind layer, the Python shim, or both?
- Commit the generated bindings or regenerate at build time?
