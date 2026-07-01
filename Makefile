.DEFAULT_GOAL := help

CONTAINER_CMD = podman
CONTAINER_NAME = pynuklear

TMUX_FILE := $(HOME)/.tmux.conf
TMUX_REAL_PATH := $(shell readlink -f $(TMUX_FILE))
TMUX_MOUNT := $(shell if [ -f $(TMUX_REAL_PATH) ]; then echo "-v $(TMUX_REAL_PATH):/root/.tmux.conf:Z" ; fi)

GITCONFIG_FILE := $(HOME)/.gitconfig
GITCONFIG_REAL_PATH := $(shell readlink -f $(GITCONFIG_FILE))
GITCONFIG_MOUNT := $(shell if [ -f $(GITCONFIG_REAL_PATH) ]; then echo "-v $(GITCONFIG_REAL_PATH):/root/.gitconfig:Z" ; fi)

GNUPG_FILE := $(HOME)/.gnupg
GNUPG_REAL_PATH := $(shell readlink -f $(GNUPG_FILE))
GNUPG_MOUNT := $(shell if [ -d $(GNUPG_REAL_PATH) ]; then echo "-v $(GNUPG_REAL_PATH):/root/.gnupg:Z" ; fi)

# Mount ~/.pypirc (read-only) into the upload targets when it exists, so twine
# reads your saved PyPI/TestPyPI tokens and uploads without prompting.
PYPIRC_FILE := $(HOME)/.pypirc
PYPIRC_REAL_PATH := $(shell readlink -f $(PYPIRC_FILE))
PYPIRC_MOUNT := $(shell if [ -f $(PYPIRC_REAL_PATH) ]; then echo "-v $(PYPIRC_REAL_PATH):/root/.pypirc:ro,z" ; fi)

DIST_DIR ?= $(CURDIR)/dist
VERSION := $(shell python3 -c "import tomllib; print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])")

# `make upload VERBOSE=1` (or upload-test / release) appends --verbose to twine,
# which prints the server's exact reason for e.g. a 403.
VERBOSE ?=
TWINE_VERBOSE := $(if $(VERBOSE),--verbose)

FILES_TO_MOUNT = -v $(shell pwd):/pyNuklear/:Z \
		-v ./entrypoint/shell.sh:/shell.sh:Z \
		-v ./entrypoint/demo.sh:/demo.sh:Z \
		-v ./entrypoint/format.sh:/format.sh:Z \
                $(TMUX_MOUNT) \
                $(GNUPG_MOUNT) \
                $(GITCONFIG_MOUNT)

# Display passthrough so `make demo` can open a window on the host. X11 path uses
# the host's $DISPLAY + the X socket; Wayland path forwards the Wayland socket.
X_FLAGS_FOR_CONTAINER = -e DISPLAY=$(DISPLAY) \
	-v /tmp/.X11-unix:/tmp/.X11-unix \
	--security-opt label=type:container_runtime_t

# GPU render node for hardware GL (Wayland EGL / X11); skipped if /dev/dri absent.
DRI_DEVICE := $(shell [ -d /dev/dri ] && echo "--device /dev/dri")

# Wayland for the GUI demo (mechanism from modelviewprojection): the PyPI `glfw`
# wheel bundles a Wayland-*only* libglfw, so point it at the SYSTEM Fedora libglfw
# (a DUAL X11+Wayland build from the `glfw` rpm, pulled in by glfw-devel) via
# PYGLFW_LIBRARY; GLFW then picks Wayland at runtime from WAYLAND_DISPLAY.
# Needs libwayland-egl/libwayland-client/libxkbcommon in the image (Dockerfile).
WAYLAND_FLAGS_FOR_CONTAINER = -e "XDG_SESSION_TYPE=wayland" \
                              -e "WAYLAND_DISPLAY=${WAYLAND_DISPLAY}" \
                              -e "XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR}" \
                              -e "PYGLFW_LIBRARY=/usr/lib64/libglfw.so.3" \
                              -v "${XDG_RUNTIME_DIR}:${XDG_RUNTIME_DIR}" \
                              $(DRI_DEVICE)

.PHONY: all
all: image shell ## Build the image and go into the shell

.PHONY: image
image: ## Build the OCI image
	$(CONTAINER_CMD) build -t $(CONTAINER_NAME) .

.PHONY: shell
shell: image ## Get a shell into an ephemeral container made from the image
	$(CONTAINER_CMD) run -it --rm \
		--entrypoint /bin/bash \
		$(FILES_TO_MOUNT) \
		$(X_FLAGS_FOR_CONTAINER) \
		$(WAYLAND_FLAGS_FOR_CONTAINER) \
		$(CONTAINER_NAME) \
		/shell.sh

.PHONY: demo
demo: image ## Build + run a demo (needs a host display). `make demo DEMO=overview` runs a generated one.
	$(CONTAINER_CMD) run -it --rm \
		--entrypoint /bin/bash \
		$(FILES_TO_MOUNT) \
		$(X_FLAGS_FOR_CONTAINER) \
		$(WAYLAND_FLAGS_FOR_CONTAINER) \
		-e PYNUKLEAR_DEMO=$(DEMO) \
		$(CONTAINER_NAME) \
		/demo.sh

.PHONY: gen-demos
gen-demos: image ## (container) regenerate all demos under src/pynuklear/demo/generated/
	$(CONTAINER_CMD) run --rm \
		--entrypoint /bin/bash \
		$(FILES_TO_MOUNT) \
		$(CONTAINER_NAME) \
		-c 'cd /pyNuklear && bash tools/gen_all_demos.sh'

.PHONY: generate
generate: image ## (container) regenerate csrc/nuklear_ext_generated.inc from nuklear.h (libclang)
	$(CONTAINER_CMD) run --rm \
		--entrypoint /bin/bash \
		$(FILES_TO_MOUNT) \
		$(CONTAINER_NAME) \
		-c 'cd /pyNuklear && python3 tools/gen_bindings.py'

.PHONY: check-generated
check-generated: image ## (container) assert the generated bindings are up to date with nuklear.h
	$(CONTAINER_CMD) run --rm \
		--entrypoint /bin/bash \
		$(FILES_TO_MOUNT) \
		$(CONTAINER_NAME) \
		-c 'set -e; cd /pyNuklear; cp csrc/nuklear_ext_generated.inc /tmp/before.inc; \
		    python3 tools/gen_bindings.py; \
		    if diff -u /tmp/before.inc csrc/nuklear_ext_generated.inc; then \
		        echo "generated bindings are up to date"; \
		    else \
		        cp /tmp/before.inc csrc/nuklear_ext_generated.inc; \
		        echo "ERROR: csrc/nuklear_ext_generated.inc is stale -- run make generate"; exit 1; \
		    fi'

# Defaults to the vendored public-domain calculator.c so `make gen-demo` works
# out of the box; override for other examples:
#   make gen-demo SRC=/path/to/nuklear/demo/common/overview.c FUNC=overview
SRC ?= $(CURDIR)/tools/gen_demo_samples/calculator.c
FUNC ?= calculator

.PHONY: gen-demo
gen-demo: ## (container) transpile a Nuklear C example -> Python (defaults to the vendored calculator.c)
	@test -n "$(SRC)" && test -n "$(FUNC)" || { \
		echo "usage: make gen-demo SRC=/abs/path/to/example.c FUNC=function_name"; \
		exit 1; }
	$(MAKE) image
	$(CONTAINER_CMD) run --rm \
		--entrypoint /bin/bash \
		$(FILES_TO_MOUNT) \
		-v $(dir $(abspath $(SRC))):/examples:ro,Z \
		$(CONTAINER_NAME) \
		-c 'cd /pyNuklear && python3 tools/gen_demo.py /examples/$(notdir $(SRC)) $(FUNC)'

.PHONY: format
format: image ## (container) ruff check --fix + ruff format over the Python source
	$(CONTAINER_CMD) run --rm \
		--entrypoint /bin/bash \
		$(FILES_TO_MOUNT) \
		$(CONTAINER_NAME) \
		/format.sh

.PHONY: image-export
image-export: ## export the OCI image to a timestamped tar in the repo root
	$(CONTAINER_CMD) save $(CONTAINER_NAME) -o $(CONTAINER_NAME)-$(shell date +%m-%d-%Y_%H-%M-%S).tar

.PHONY: image-import
image-import: ## import an OCI image tar: make image-import FILE=foo.tar
	$(CONTAINER_CMD) load -i $(FILE)

# ---------------------------------------------------------------------------
# Packaging / release  (mirrors geometricalgebra's dist/upload/release flow)
#
# IMPORTANT -- pyNuklear ships a BINARY extension, unlike the pure-Python gacalc:
#   * `make dist` builds the sdist plus a wheel tagged for THIS machine's Python
#     and platform (e.g. cp314-...-linux_x86_64). That wheel is fine for local
#     `pip install dist/*.whl` testing, but PyPI/TestPyPI REJECT plain
#     linux_<arch> wheels -- only manylinux/musllinux wheels are accepted.
#   * So from a dev host, the PyPI-uploadable artifact here is the SDIST. The
#     per-platform binary wheels (Linux manylinux, macOS, Windows) are produced
#     and published by CI via cibuildwheel -- see tasks/05-github-actions-wheels.md.
#   * `upload`/`release` below therefore upload ONLY the sdist ($(DIST_DIR)/*.tar.gz).
#     Use `upload-test` first to rehearse against TestPyPI.
#
# Auth uses an API token (TWINE_USERNAME=__token__), resolved in order: (1) your
# ~/.pypirc -- mounted read-only when present (PYPIRC_MOUNT); (2) `export
# TWINE_PASSWORD=pypi-...` on the host (passed through); (3) pasted at the prompt.
# A 403 is almost always account-side (unverified email, or a token for the wrong
# index) -- re-run with VERBOSE=1 for the server's exact reason.
# ---------------------------------------------------------------------------
.PHONY: dist
dist: image ## Build sdist + (local) wheel INSIDE the container -> $(DIST_DIR)
	mkdir -p $(DIST_DIR)
	rm -f $(DIST_DIR)/*.whl $(DIST_DIR)/*.tar.gz   # drop stale builds
	$(CONTAINER_CMD) run --rm \
		-v $(CURDIR):/pyNuklear:Z \
		-v $(DIST_DIR):/dist:Z \
		--entrypoint /bin/bash \
		$(CONTAINER_NAME) \
		-c 'set -e; source /venv/bin/activate; cd /pyNuklear; \
		    python tools/gen_bindings.py; \
		    python -m build --no-isolation --outdir /dist'

.PHONY: upload
upload: dist ## (container) twine check + token upload of the SDIST to PyPI
	$(CONTAINER_CMD) run --rm -it \
		-v $(DIST_DIR):/dist:Z \
		$(PYPIRC_MOUNT) \
		-e TWINE_USERNAME=__token__ \
		-e TWINE_PASSWORD \
		--entrypoint /bin/bash \
		$(CONTAINER_NAME) \
		-c 'source /venv/bin/activate; twine check /dist/*.tar.gz && twine upload $(TWINE_VERBOSE) /dist/*.tar.gz'

.PHONY: upload-test
upload-test: dist ## (container) upload the SDIST to TestPyPI to rehearse the flow
	$(CONTAINER_CMD) run --rm -it \
		-v $(DIST_DIR):/dist:Z \
		$(PYPIRC_MOUNT) \
		-e TWINE_USERNAME=__token__ \
		-e TWINE_PASSWORD \
		--entrypoint /bin/bash \
		$(CONTAINER_NAME) \
		-c 'source /venv/bin/activate; twine check /dist/*.tar.gz && twine upload $(TWINE_VERBOSE) --repository testpypi /dist/*.tar.gz'

.PHONY: release
release: dist ## (host) version-tag guard + (container) sdist upload + (host) git tag
	@git rev-parse "v$(VERSION)" >/dev/null 2>&1 \
		&& { echo "tag v$(VERSION) already exists -- bump version in pyproject.toml"; exit 1; } \
		|| true
	$(CONTAINER_CMD) run --rm -it \
		-v $(DIST_DIR):/dist:Z \
		$(PYPIRC_MOUNT) \
		-e TWINE_USERNAME=__token__ \
		-e TWINE_PASSWORD \
		--entrypoint /bin/bash \
		$(CONTAINER_NAME) \
		-c 'source /venv/bin/activate; twine check /dist/*.tar.gz && twine upload $(TWINE_VERBOSE) /dist/*.tar.gz'
	git tag "v$(VERSION)"
	@echo "Released $(VERSION). Push the tag with:  git push origin v$(VERSION)"

.PHONY: help
help:
	@grep --extended-regexp '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-30s\033[0m %s\n", $$1, $$2}'
