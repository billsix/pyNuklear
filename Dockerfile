FROM registry.fedoraproject.org/fedora:44

RUN --mount=type=cache,target=/var/cache/libdnf5 \
    --mount=type=cache,target=/var/lib/dnf \
    echo "keepcache=True" >> /etc/dnf/dnf.conf && \
    dnf upgrade -y

# Build toolchain (gcc-c++/cmake/ninja for the nanobind extension), GLFW + Mesa
# GL for the renderer and the demo, and the Python tooling. The demo opens an
# OpenGL window, so the image carries the GL/GLX runtime + software rasterizer
# (mesa-dri-drivers) so it works even without a GPU.
RUN --mount=type=cache,target=/var/cache/libdnf5 \
    --mount=type=cache,target=/var/lib/dnf \
    dnf install -y \
                   cmake \
                   gcc \
                   gcc-c++ \
                   git \
                   glfw-devel \
                   libdecor \
                   libwayland-client \
                   libwayland-cursor \
                   libwayland-egl \
                   libxkbcommon \
                   mesa-dri-drivers \
                   mesa-libGL-devel \
                   ninja-build \
                   python3 \
                   python3-clang \
                   python3-devel \
                   python3-pip \
                   ruff \
                   tmux \
                   ty \
                   uv \
                   which

RUN echo "source /venv/bin/activate" >> ~/.bashrc && \
    python3 -m venv --system-site-packages /venv/ && \
    export VIRTUAL_ENV_DISABLE_PROMPT=1 && \
    source /venv/bin/activate && \
    uv pip install --python $(which python) \
        scikit-build-core nanobind build twine ruff \
        numpy glfw PyOpenGL

# Build the extension once at image-build time to cache CMake/compiler output and
# fail the build early if the bindings don't compile. At runtime `make shell`
# bind-mounts the live host tree over /pyNuklear and shell.sh re-runs the
# editable install, so this copy is only used for this build layer.
COPY pyproject.toml CMakeLists.txt README.md /pyNuklear/
COPY csrc    /pyNuklear/csrc
COPY contrib /pyNuklear/contrib
COPY src     /pyNuklear/src
COPY tools   /pyNuklear/tools

RUN export VIRTUAL_ENV_DISABLE_PROMPT=1 && source /venv/bin/activate && \
    cd /pyNuklear && uv pip install --python $(which python) --no-build-isolation -e .

# No ENTRYPOINT: every Makefile target supplies --entrypoint /bin/bash plus the
# entrypoint script it wants (shell.sh / format.sh / demo.sh).
