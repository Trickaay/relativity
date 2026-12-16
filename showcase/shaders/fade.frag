#version 450
// Trails: blended with src=ZERO, dst=ONE_MINUS_SRC_ALPHA, so the HDR target is
// multiplied by (1 - fade) instead of being cleared.
layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 frag_color;
layout(set = 3, binding = 0, std140) uniform Fade { vec4 f; } u;
void main() { frag_color = vec4(0.0, 0.0, 0.0, u.f.x); }
