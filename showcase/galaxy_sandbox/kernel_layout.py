"""Map compiler-emitted GLSL onto SDL3_GPU's SPIR-V descriptor-set convention.

The Relativity/VisiLang compiler emits Vulkan-style GLSL with flat binding
numbers (``layout(std430, binding = k)``) and one ``uniform UBO`` block after the
storage buffers. SDL3_GPU's SPIR-V compute convention is fixed by the API:

* set 0 - read-only storage buffers, in slot order
* set 1 - read-write storage buffers, in slot order
* set 2 - uniform buffers

This module rewrites only those layout qualifiers. It cross-checks every buffer
line against the binding metadata the compiler returned, so a mismatch between
the GLSL text and the metadata is a typed error rather than a silent mis-bind.
The shader body is never touched.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass

_BUFFER_RE = re.compile(
    r"^layout\(std430, binding = (\d+)\) (readonly )?buffer (\w+) \{", re.M)
_UNIFORM_RE = re.compile(r"^layout\(binding = (\d+)\) uniform (\w+) \{", re.M)
_SCALAR_FORMATS = {"i32": "i", "u32": "I", "f32": "f"}


class KernelLayoutError(ValueError):
    """The compiler's GLSL and its binding metadata disagree, or use an
    unsupported shape (non-scalar uniforms, no uniform block, ...)."""


@dataclass(frozen=True)
class BindingSpec:
    name: str          # field name in the .rfrk source
    binding: int       # flat binding number the compiler emitted
    mode: str          # "readonly" | "readwrite"
    struct_name: str   # GLSL block name


def uniform_format(params) -> tuple[str, int]:
    """std140 packing for a block of 4-byte scalars: tightly packed, padded to 16."""
    fmt = "<"
    for name, typ in params:
        if typ not in _SCALAR_FORMATS:
            raise KernelLayoutError(f"uniform {name!r} has non-scalar type {typ!r}")
        fmt += _SCALAR_FORMATS[typ]
    size = struct.calcsize(fmt)
    return fmt, (size + 15) // 16 * 16


def sdl3_vulkan_layout(glsl: str, bindings, uniform_params, *, name: str = "?"):
    """Return ``(glsl, reflection)`` with SDL3 set/binding qualifiers.

    ``bindings`` is a sequence of :class:`BindingSpec`; ``uniform_params`` is a
    sequence of ``(name, type)`` pairs in declaration order.
    """
    specs = sorted(bindings, key=lambda b: b.binding)
    by_binding = {b.binding: b for b in specs}
    if len(by_binding) != len(specs):
        raise KernelLayoutError(f"{name}: duplicate binding numbers in metadata")

    readonly = [b for b in specs if b.mode == "readonly"]
    readwrite = [b for b in specs if b.mode == "readwrite"]
    if len(readonly) + len(readwrite) != len(specs):
        raise KernelLayoutError(f"{name}: unknown binding mode in metadata")
    slot = {b.binding: ("0", i) for i, b in enumerate(readonly)}
    slot.update({b.binding: ("1", i) for i, b in enumerate(readwrite)})

    seen: set[int] = set()

    def buffer_sub(match: re.Match) -> str:
        binding, ro, block = int(match.group(1)), bool(match.group(2)), match.group(3)
        spec = by_binding.get(binding)
        if spec is None:
            raise KernelLayoutError(f"{name}: GLSL binding {binding} has no metadata")
        if binding in seen:
            raise KernelLayoutError(f"{name}: GLSL binding {binding} declared twice")
        if block != spec.struct_name:
            raise KernelLayoutError(
                f"{name}: binding {binding} block {block!r} != metadata {spec.struct_name!r}")
        if ro != (spec.mode == "readonly"):
            raise KernelLayoutError(
                f"{name}: binding {binding} readonly={ro} but metadata says {spec.mode}")
        seen.add(binding)
        set_no, index = slot[binding]
        return (f"layout(set = {set_no}, binding = {index}, std430) "
                f"{'readonly ' if ro else ''}buffer {block} {{")

    out = _BUFFER_RE.sub(buffer_sub, glsl)
    missing = set(by_binding) - seen
    if missing:
        raise KernelLayoutError(f"{name}: metadata bindings {sorted(missing)} absent in GLSL")

    uniforms = _UNIFORM_RE.findall(out)
    if len(uniforms) != 1:
        raise KernelLayoutError(f"{name}: expected one uniform block, found {len(uniforms)}")
    out = _UNIFORM_RE.sub(
        lambda m: f"layout(set = 2, binding = 0, std140) uniform {m.group(2)} {{", out)
    if re.search(r"layout\((?!set = )[^)]*\bbinding\b", out):
        raise KernelLayoutError(f"{name}: unrewritten binding qualifier remains")

    fmt, size = uniform_format(uniform_params)
    reflection = {
        "name": name,
        "readonly_storage_buffers": [b.name for b in readonly],
        "readwrite_storage_buffers": [b.name for b in readwrite],
        "uniform_fields": [list(p) for p in uniform_params],
        "uniform_format": fmt,
        "uniform_size": size,
    }
    return out, reflection
