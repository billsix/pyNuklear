# gen_demo.py sample output

These files are produced by `tools/gen_demo.py`, the libclang-based C→Python
transliterator (task 07). Each is generated from a Nuklear upstream example and
drives the generated pyNuklear bindings:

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
