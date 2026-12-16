#version 450
layout(location = 0) in vec2 v_uv;
layout(location = 1) in vec3 v_color;
layout(location = 0) out vec4 frag_color;
void main() {
    float r2 = dot(v_uv, v_uv);
    if (r2 > 1.0) discard;
    float core = exp(-r2 * 5.0);
    float halo = exp(-r2 * 1.8) * 0.3;
    frag_color = vec4(v_color * (core + halo), 1.0);
}
