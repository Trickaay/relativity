"""SDL3 descriptor-layout rewrite of compiler-emitted GLSL (pure text, no GPU)."""
import json
import re

import pytest

import _showcase_paths as paths
from galaxy_sandbox.kernel_layout import (BindingSpec, KernelLayoutError, sdl3_vulkan_layout,
                                          uniform_format)

KICK_GLSL = """#version 450

layout(local_size_x = 64) in;

layout(std430, binding = 0) buffer Vel { vec4 vel[]; };
layout(std430, binding = 1) readonly buffer Acc { vec4 acc[]; };

layout(binding = 2) uniform UBO {
    int n;
    float dt;
} ubo;

void main() { }
"""
KICK_BINDINGS = [BindingSpec("vel", 0, "readwrite", "Vel"), BindingSpec("acc", 1, "readonly", "Acc")]
KICK_PARAMS = [("n", "i32"), ("dt", "f32")]


def test_readonly_goes_to_set0_readwrite_to_set1_uniform_to_set2():
    glsl, refl = sdl3_vulkan_layout(KICK_GLSL, KICK_BINDINGS, KICK_PARAMS, name="kick")
    assert "layout(set = 0, binding = 0, std430) readonly buffer Acc {" in glsl
    assert "layout(set = 1, binding = 0, std430) buffer Vel {" in glsl
    assert "layout(set = 2, binding = 0, std140) uniform UBO {" in glsl
    assert refl["readonly_storage_buffers"] == ["acc"]
    assert refl["readwrite_storage_buffers"] == ["vel"]
    assert refl["uniform_format"] == "<if" and refl["uniform_size"] == 16


def test_body_is_untouched():
    glsl, _ = sdl3_vulkan_layout(KICK_GLSL, KICK_BINDINGS, KICK_PARAMS)
    strip = lambda s: [l for l in s.splitlines() if not l.startswith("layout(")]
    assert strip(glsl) == strip(KICK_GLSL)


@pytest.mark.parametrize("bindings, message", [
    ([BindingSpec("vel", 0, "readwrite", "Vel")], "no metadata"),
    ([BindingSpec("vel", 0, "readwrite", "Vel"), BindingSpec("acc", 1, "readwrite", "Acc")], "readonly"),
    ([BindingSpec("vel", 0, "readwrite", "Velocity"), BindingSpec("acc", 1, "readonly", "Acc")], "block"),
    (KICK_BINDINGS + [BindingSpec("extra", 3, "readonly", "Extra")], "absent in GLSL"),
    ([BindingSpec("vel", 0, "readwrite", "Vel"), BindingSpec("acc", 0, "readonly", "Acc")], "duplicate"),
])
def test_metadata_disagreement_is_a_typed_error(bindings, message):
    with pytest.raises(KernelLayoutError, match=message):
        sdl3_vulkan_layout(KICK_GLSL, bindings, KICK_PARAMS)


def test_missing_uniform_block_and_vector_uniforms_are_rejected():
    no_ubo = re.sub(r"layout\(binding = 2\) uniform UBO \{.*?\} ubo;", "", KICK_GLSL, flags=re.S)
    with pytest.raises(KernelLayoutError, match="one uniform block"):
        sdl3_vulkan_layout(no_ubo, KICK_BINDINGS, KICK_PARAMS)
    with pytest.raises(KernelLayoutError, match="non-scalar"):
        uniform_format([("n", "i32"), ("v", "vec3")])


def test_committed_kernels_match_their_reflection():
    """Every compiled .comp declares exactly the sets its kernels.json entry promises."""
    compiled = paths.SHOWCASE / "compiled"
    reflection = json.loads((compiled / "kernels.json").read_text(encoding="utf-8"))
    assert set(reflection) == {"accel", "kick", "drift"}
    for name, refl in reflection.items():
        text = (compiled / f"{name}.comp").read_text(encoding="utf-8")
        ro = re.findall(r"layout\(set = 0, binding = (\d+), std430\) readonly buffer", text)
        rw = re.findall(r"layout\(set = 1, binding = (\d+), std430\) buffer", text)
        assert len(ro) == len(refl["readonly_storage_buffers"])
        assert len(rw) == len(refl["readwrite_storage_buffers"])
        assert sorted(map(int, ro)) == list(range(len(ro)))
        assert sorted(map(int, rw)) == list(range(len(rw)))
        assert "layout(set = 2, binding = 0, std140) uniform UBO" in text
