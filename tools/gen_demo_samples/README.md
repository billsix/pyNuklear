# gen_demo.py samples

`calculator.c` here is a **vendored, public-domain** copy of Nuklear's
`demo/common/calculator.c` — the default input for `make gen-demo` and a fixture
for the transpiler. The `*.gen.py` files are its (gitignored) output.

The `*.gen.py` files are produced by `tools/gen_demo.py`, the libclang-based
C→Python transliterator (task 07), and drive the generated pyNuklear bindings:

| sample | source (upstream Nuklear) | transliterated |
|--------|---------------------------|----------------|
| `calculator.gen.py` | `demo/common/calculator.c` (`calculator`) | ~78% |
| `overview.gen.py`   | `demo/common/overview.c` (`overview`)     | ~79% |

Lines marked `# UNSUPPORTED` use C constructs outside the transpiler's subset
(pointer aliasing/out-params, char buffers, `switch`, `sprintf`, struct-field
assignment) and need a short hand pass to finish a runnable demo — the tool never
emits silently-wrong Python (fail-loud). Regenerate with:

```sh
python tools/gen_demo.py <nuklear>/demo/common/overview.c overview -o overview.gen.py
# or, in-container:  make gen-demo SRC=<...>/overview.c FUNC=overview
```
