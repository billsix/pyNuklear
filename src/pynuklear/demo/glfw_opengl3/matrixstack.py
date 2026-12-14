# Copyright (c) 2017-2018 William Emerison Six
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""A tiny, numpy-only matrix stack.

This is a self-contained stand-in for the subset of the `pyMatrixStack` API that
the pyNuklear demos use, so the demos have no third-party matrix dependency --
they only need numpy (already a dependency).

Conventions (standard right-handed OpenGL math):
  * matrices are 4x4 numpy float32 arrays in row-major (math) order, applied to
    column vectors as ``M @ p``;
  * transform helpers POST-multiply the current top of a stack
    (``top = top @ op``), so calls read in the order they are applied;
  * ``getCurrentMatrix(MatrixStack.modelviewprojection)`` returns
    ``projection @ view @ model``.

Because the arrays are row-major, upload them with
``glUniformMatrix4fv(loc, 1, GL_TRUE, ...)`` (transpose=GL_TRUE), exactly as the
demos already do.
"""

import contextlib
import math
from enum import Enum

import numpy as np


class MatrixStack(Enum):
    model = 0
    view = 1
    projection = 2
    # synthetic, composed on demand by getCurrentMatrix()
    modelviewprojection = 3


def _identity():
    return np.identity(4, dtype=np.float32)


# Each real stack holds at least one matrix; the last element is the "current"
# (top) matrix that the transform helpers modify.
_stacks = {
    MatrixStack.model: [_identity()],
    MatrixStack.view: [_identity()],
    MatrixStack.projection: [_identity()],
}


def _top(stack):
    return _stacks[stack][-1]


def _set_top(stack, matrix):
    _stacks[stack][-1] = matrix


def setToIdentityMatrix(stack):
    _set_top(stack, _identity())


def translate(stack, x, y, z):
    t = np.array(
        [
            [1.0, 0.0, 0.0, x],
            [0.0, 1.0, 0.0, y],
            [0.0, 0.0, 1.0, z],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )
    _set_top(stack, _top(stack) @ t)


def rotateX(stack, angleInRadians):
    c, s = math.cos(angleInRadians), math.sin(angleInRadians)
    r = np.array(
        [
            [1.0, 0.0, 0.0, 0.0],
            [0.0, c, -s, 0.0],
            [0.0, s, c, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )
    _set_top(stack, _top(stack) @ r)


def rotateY(stack, angleInRadians):
    c, s = math.cos(angleInRadians), math.sin(angleInRadians)
    r = np.array(
        [
            [c, 0.0, s, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [-s, 0.0, c, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )
    _set_top(stack, _top(stack) @ r)


def rotateZ(stack, angleInRadians):
    c, s = math.cos(angleInRadians), math.sin(angleInRadians)
    r = np.array(
        [
            [c, -s, 0.0, 0.0],
            [s, c, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )
    _set_top(stack, _top(stack) @ r)


def perspective(fov, aspectRatio, nearZ, farZ):
    """Set the projection stack to a standard OpenGL perspective matrix.

    fov is the vertical field of view in degrees.
    """
    f = 1.0 / math.tan(math.radians(fov) / 2.0)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspectRatio
    m[1, 1] = f
    m[2, 2] = (farZ + nearZ) / (nearZ - farZ)
    m[2, 3] = (2.0 * farZ * nearZ) / (nearZ - farZ)
    m[3, 2] = -1.0
    _set_top(MatrixStack.projection, m)


@contextlib.contextmanager
def push_matrix(stack):
    """Save the current top of `stack`, restoring it when the block exits."""
    _stacks[stack].append(_top(stack).copy())
    try:
        yield
    finally:
        _stacks[stack].pop()


def getCurrentMatrix(which):
    if which is MatrixStack.modelviewprojection:
        return (
            _top(MatrixStack.projection)
            @ _top(MatrixStack.view)
            @ _top(MatrixStack.model)
        )
    return _top(which)
