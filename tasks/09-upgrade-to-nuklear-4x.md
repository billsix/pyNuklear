# Upgrade the vendored Nuklear to 4.x (header + demos)

**Status:** proposed — **do LAST** (Bill: "at some point I will want the newer
nuklear vendored, and the demos ... but it'll be the last step")
**Created:** 2026-07-01
**Depends on:** everything else (01–08). This touches the header, the bindings,
the GLFW backend, and every demo, so it should land only once the rest is stable.

## Goal

Replace the vendored **nuklear 1.32.0** (old vurtun-era single header) with the
modern **Immediate-Mode-UI/Nuklear 4.x** (the fork lives at `/foo/opt/Nuklear`,
currently ~4.12.7), and re-vendor that version's demo examples — so pyNuklear
tracks current Nuklear instead of a 2017 release.

## Why this is deliberately last

Tasks 01–08 are all built against 1.32.0:
- `contrib/nuklear/nuklear.h` (1.32.0) is what `gen_bindings.py` parses and what
  `csrc/nuklear_impl.c` compiles.
- `tools/gen_demo_samples/*.c` were just re-vendored to the **1.32.0-era commit
  `f7833d0`** so they match the header (task 08). This upgrade re-vendors them
  again, from 4.x.
- The 1.32.0 examples reference only 1.32.0 symbols; the transpiler's version-skew
  robustness (flag parse-errors / unbound fns / unresolved `NK_`) was added exactly
  so a header/example mismatch degrades gracefully — that safety net stays useful
  during this upgrade.

## What the upgrade involves (scope)

1. **Vendor the 4.x single header** into `contrib/nuklear/nuklear.h` (+ the matching
   `nuklear_glfw_gl3.h` / gl2 / `gl3w.h` if they changed). Confirm the same
   `NK_INCLUDE_*` config still applies (`nuklear_impl.c` + `nuklear_ext.cpp`).
2. **Regenerate the bindings**: `make generate` (gen_bindings.py parses the new
   header). 4.x adds functions (`nk_knob_*`, `nk_checkbox_flags_label`,
   `nk_checkbox_label_align`, the `*_OUTLINE` symbols, comboboxes, …) — these will
   auto-bind, so previously-flagged demo widgets should light up. Watch for:
   - struct-layout changes (the hand-bound `Color`/`Vec2`/`Rect`/… in
     `nuklear_ext.cpp` must still match — check field names/types);
   - signature changes to any of the ~11 curated OVERRIDES (out-param widgets,
     `edit_string`, `combo`, `layout_row`) and the `nkWrapper_*` shims;
   - `nkWrapper_*` in `nuklearWrappers.h` still compiling against the new struct
     internals (they poke `ctx->style.*`, `ctx->input`, `f->width`, …).
3. **Update the Python enums / API** in `src/pynuklear/nuklear.py` if 4.x renamed
   or renumbered any enum the hand-written layer hardcodes (most are stable).
4. **Re-vendor the 4.x demos** into `tools/gen_demo_samples/*.c` (from
   `/foo/opt/Nuklear/demo/common/{overview,calculator,node_editor,style}.c`), then
   `make gen-demos` and verify each runs (`python -m pynuklear.demo.run <name>`,
   trees expanded). The 4.x overview uses more widgets — expect higher coverage.
5. **Rebuild + full re-verify**: the extension, the hand-port demo, all four
   generated demos, and the headless tree-expand test. Update README/CLAUDE version
   facts (they currently say 1.32.0 in several places) and `pyproject.toml` if
   relevant.

## Payoff

- Modern Nuklear (bug fixes, more widgets).
- The currently-unbound widgets (`checkbox_flags_label`, `knob`, `checkbox_label_align`,
  triangle-outline symbols) get auto-bound → the generated overview demo shows them
  instead of skipping them.
- Header and examples are the same modern version (no skew).

## Risks / notes

- Biggest risk is struct-layout / API drift between 1.32.0 and 4.x breaking the
  curated struct bindings or the `nkWrapper_*` shims. Diff the relevant struct
  definitions first.
- This is a genuine version bump of a vendored dependency — treat the demo suite +
  the headless runs as the regression gate before considering it done.
- The README currently steers users to pyimgui (project deprecated); a version bump
  doesn't change that, but is worth a mention if the framing shifts.
