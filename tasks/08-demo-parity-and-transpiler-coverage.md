# Demo feature-parity + transpiler coverage + Wayland

**Status:** largely done (2026-06-30, autonomous). Wayland wired; all 4 demos
generated + a runner; the **overview demo runs end-to-end** from auto-generated
code; transpiler coverage substantially up (overview 79%→86%). calculator/
node_editor/style generate but don't yet run (box analysis / global struct /
switch+local-enums needed — documented below).
**Depends on:** 06, 07 (the generator + transpiler)

## Results (2026-06-30)

**Wayland** — done. Makefile `WAYLAND_FLAGS_FOR_CONTAINER` now sets
`PYGLFW_LIBRARY=/usr/lib64/libglfw.so.3` + `XDG_SESSION_TYPE=wayland` + conditional
`--device /dev/dri`; Dockerfile installs `libwayland-egl`/`libwayland-client`/
`libxkbcommon` (mechanism lifted from modelviewprojection).

**Transpiler coverage** (tools/gen_demo.py) — added:
- **Out-param widgets**: `nk_checkbox_label(ctx,"x",&v)` → `(_changed, v) =
  nuklear.checkbox_label("x", v)` (table OUTPARAM; statement + if-condition hoist).
- **Childless-UNEXPOSED atoms**: clang represents a bare lvalue (`check` in
  `&check`) as a childless UNEXPOSED node — render from source text. (Big win; the
  `&v` out-args depended on it.)
- **Robust unary-op detection** via regex on node text (was a fragile prefix scan).
- **Flag bare `ctx`** references (`ctx->style…` has no Python equivalent).
- **Function params**: non-ctx params become `def fn(nuklear, p=0):`.

**Two API changes in nuklear.py that unblocked the generated demos** (both
backward-compatible — the hand-port demo still runs):
- **Enums are now `IntEnum`** — members are ints, so flag-`|` works and a member
  can be passed where an int is expected; methods' `.value` still works. (Also
  fixed a latent `EditFlags.DEFAULT = 0,` tuple bug.)
- **`NuklearContext.__getattr__` fallback** — any bound `nk_<name>` not given an
  explicit wrapper is auto-exposed as `nuklear.<name>(*args)` → `_nuklearc.nk_<name>
  (self.ctx, *args)`. Exposes the full ~230-fn surface without hand-writing wrappers.

**Runner + integration**: `src/pynuklear/demo/run.py` (GLFW host loop) runs any
generated demo: `python -m pynuklear.demo.run <name>`. `tools/gen_all_demos.sh` +
`make gen-demos` regenerate them; `make demo DEMO=overview` runs one in-container.
Example `.c` files vendored (public domain) under `tools/gen_demo_samples/`.

### Per-demo parity status (validated headless, Xvfb+llvmpipe)
**All four now open a window without crashing** (2026-07-01). A later robustness
pass made the transpiler *flag* (skip) any statement that reads a variable whose
declaration was itself flagged (pointer/array/struct/global) -- so a demo degrades
gracefully (skips that widget) instead of NameError-crashing. This lowered the
transliteration % (it now means "actually works" rather than "rendered"), but every
demo runs.

| demo | transliterated | runs? | notes |
|------|----------------|-------|-------|
| overview    | 77% | **YES, fully functional** | 248 widget calls; only genuinely-unbound fns (checkbox_flags_label, knob, …) + the mouse-`in->` section are skipped |
| calculator  | 76% | **opens** | buttons/layout show; the pointer/buffer arithmetic (`*current`, `buffer`) is skipped, so it doesn't compute yet — needs box-analysis |
| node_editor | 31% | **opens** | window shows; the graph logic (file-level `static struct nodeEditor`) is skipped |
| style (set_style) | 3% | **opens** | it's a style-*setter* (no window content of its own); the `switch`/`ctx->style.*=…` body is skipped |

Also fixed this pass: enum constants resolve generically (the demo's own `enum theme`
→ its int value), `nk_labelf` renders as Python `%`-formatting, and the Wayland
image needed `libwayland-cursor` + `libdecor` (added to the Dockerfile).

## Update 2026-07-01 — calculator calculates + tree-expand fixed + version skew

- **Box analysis + static persistence DONE** → **calculator is 100% transliterated
  and actually calculates.** `static` locals persist in the function's `__dict__`
  (`_st`), scalars boxed as 1-element lists so `double *current=&a` aliases them;
  added C-integer division (`//`), char↔int (`ord`), `&arr[i]`→char, pointer
  identity (`is`/`is not`), and the `snprintf`/`edit_string`/`atof` display.
- **Tree-expand bug FIXED** (Bill: "expanding parts of the tree errors out"). The
  inner tree code only runs when a tree is open, so headless-minimized tests missed
  it. Root cause was the **version skew**: the vendored examples are nuklear **4.x**
  but the vendored `contrib/nuklear/nuklear.h` is **1.32.0**, so symbols like
  `NK_SYMBOL_TRIANGLE_UP_OUTLINE`/`nk_knob`/`nk_checkbox_flags_label` are undefined →
  clang error-recovery drops args (`button_symbol()` with no arg). Fixes, all
  general: flag any statement overlapping a **parse error**; flag calls to
  **unbound** functions; flag **unresolved NK_** constants; map `<limits.h>` macros
  (INT_MAX…) + strip int suffixes. Trees-expanded overview now runs clean.
- **"Only the vendored nuklear" + version alignment — DONE** (Bill chose "get
  1.32.0 examples"). Re-vendored `tools/gen_demo_samples/{overview,calculator,
  node_editor,style}.c` from the **1.32.0-era commit `f7833d0`** (2017-12) of the
  external Nuklear history — a one-time read-only extraction. They now MATCH the
  vendored `contrib/nuklear/nuklear.h` (1.32.0): the nuklear API resolves with zero
  version-skew symbols (calculator: 0 unsupported). gen_demo's parse wrapper gained
  `<time.h>`/`<assert.h>` + the demos' own `LEN`/`MIN`/`MAX` macros; `nk_labelf` now
  only applies Python `%` when the conversion-specifier count matches the args
  (a 1.32.0 demo passes a value to a spec-less "Progressbar" format). The general
  robustness (parse-error / unbound / unresolved-NK flagging) stays as a safety net.

## Update 2026-07-01 (2) — combo dropdowns were EMPTY; array/struct modelling

Bill: "the combo box drop downs don't work" → clarified "the dropdown shows, but
nothing is in them." Root cause: the combo **item** widgets read `static`
**arrays** (`weapons[]`, `check_values[]`, `position[]`, `selected[]`) and
`static struct nk_color` locals, all of which the transpiler flagged
`# UNSUPPORTED` ("… not modelled") — so the combo popup opened but every item was
skipped. Extended `tools/gen_demo.py` to model them, all verified end-to-end:

- **Static/local scalar & string arrays → Python lists** (`_list_init`, kind
  `list`). Zero-padded to the declared length (`int a[5]` → `[0,0,0,0,0]`); an
  init-list `{…}` transpiles its elements. Fixed a subtle bug: for `int a[5]` the
  **array-size literal `5` is itself a child expression**, so "last expression" is
  the size, not the initializer — now find the INIT_LIST/STRING child explicitly
  (`_array_init_node`). Local `const char *names[]` / `float ratios[]` are modelled
  too (previously mis-handled as a single string, then not even flagged → NameError).
- **`static struct nk_color c = {…}` → a persisted instance** (`nk.Color(…)`, kind
  `struct`; fields are `def_rw`/mutable, so `c.r = …` works). `STRUCT_TYPE_MAP`.
- **Scope-unique static keys.** overview.c has five different `static int
  selected[...]` (sizes 4/16/16/32/4). The old name-keyed model kept only the last
  → the 16-elem grid loop would `IndexError` a 4-elem list. Now each decl gets a
  scope-unique pykey (`selected`, `selected_2`, …) resolved at each reference via
  the referenced decl's **USR** (`static_key_by_usr`); bare-text atoms fall back
  by name.
- **`nk_combo` / `nk_layout_row` drop the C count arg** — both Python wrappers
  derive it from the list (`nk_combo(ctx,items,count,…)` → `combo(items,…)`).
- **C implicit float→int narrowing** (`_narrow`). The demo literally passes
  `100.0f` to `nk_property_int`'s `int max`; C truncates silently, nanobind
  rejects a Python float. Honor clang's implicit cast: int-typed conversion over a
  float operand → `int(…)`.
- **`sprintf(buf,fmt,…)`** now transpiles (combo/label headers were blank), with
  C→Python format normalization (`%lu`/`%zu` length modifiers stripped, `%i`/`%u`
  → `%d`) shared with the existing `snprintf` path (`_sprintf_rhs`).

Coverage: overview **77% → 89%**, node_editor 31% → 34%, calculator still 100%.
**Verification (Xvfb+llvmpipe):** all four demos run closed (exit 0) AND a
"force-open" harness (stub every `*_begin`→True and matching `*_end`→no-op, so the
item bodies execute inline without unbalancing Nuklear's popup stack) runs the
overview item bodies for 3 frames with **no errors** — this is what caught the
`layout_row`/`property_int`/`names` bugs, which only run when a container is open.

Note on "hover doesn't work": in the real `make demo` path `PYGLFW_LIBRARY=
/usr/lib64/libglfw.so.3` forces one shared libglfw for both pyglfw and the C
extension, so mouse motion/hover is fed normally (the same input path that opens
combos on click). The empty-dropdown fix was the substantive issue.

## Remaining follow-up
- node_editor: file-level `static struct nodeEditor` graph state (opens, logic skipped).
- style: `switch` → if/elif (opens; it's a style-setter anyway).
- overview: the color-picker HSV branch (`nk_color_hsva_bv`/`nk_hsva_bv` unbound +
  a local `nk_byte tmp[4]`), the chart `for`-loop, and the `time`/`localtime`
  clock combo remain skipped.

## Goal (Bill's asks, 2026-06-30)

1. **Force Wayland for the demo** the way `modelviewprojection` does, so `make demo`
   shows a window on his Fedora/Wayland host.
2. **Generate ALL the Nuklear example demos** (calculator, overview, node_editor,
   style, …) as runnable Python — as close to feature parity with the C demos as
   possible.
3. **Improve `tools/gen_demo.py`** to support the constructs currently flagged
   `# UNSUPPORTED`, pushing coverage up.

## Plan / status

### 1. Wayland (from modelviewprojection)
- Mechanism: `PYGLFW_LIBRARY=/usr/lib64/libglfw.so.3` (system DUAL X11+Wayland
  libglfw — the PyPI `glfw` wheel bundles a Wayland-*only* build) +
  `XDG_SESSION_TYPE=wayland` + `WAYLAND_DISPLAY`/`XDG_RUNTIME_DIR` mount +
  conditional `--device /dev/dri`. Image needs `libwayland-egl`/`libwayland-client`/
  `libxkbcommon`.
- [ ] Update Makefile `WAYLAND_FLAGS_FOR_CONTAINER` + add `DRI_DEVICE`.
- [ ] Add the wayland runtime libs to the Dockerfile.

### 2. Transpiler coverage (tools/gen_demo.py)
Currently flagged → target support:
- [ ] **Out-param widgets** (`nk_checkbox_label(ctx,"x",&v)` → `(chg, v) =
      nuklear.checkbox_label("x", v)`) — the biggest overview.c win.
- [ ] **switch** → if/elif chains.
- [ ] **char buffer + snprintf/atof** → Python str + `%`-format / float().
- [ ] **Pointer box-analysis** (address-taken locals → 1-elem list) for calculator.
- [ ] struct-field assignment (`ctx->style…`) — hard; likely stays flagged.

### 3. Generate + integrate all demos
- [ ] Generate each example into `src/pynuklear/demo/generated/`.
- [ ] A runner so any demo is launchable; integrate with the GLFW loop.
- [ ] Validate each runs headless (Xvfb+llvmpipe) or document parity gap.

## Notes / decisions (answering my own questions, per Bill)

- Keep the working `overview.py` hand-port; generated demos live alongside.
- Out-param functions need a curated table in the transpiler (mirrors gen_bindings
  OVERRIDES + the pyNuklear method return shapes).
- "Feature parity as close as possible" = generate them all + run what transpiles
  cleanly; honestly report per-demo status.
