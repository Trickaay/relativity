#version 450
// Separable 9-tap Gaussian (linear-sampling offsets), direction in u.d.xy.
layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 frag_color;
layout(set = 2, binding = 0) uniform sampler2D src;
layout(set = 3, binding = 0, std140) uniform Blur { vec4 d; } u;
void main() {
    vec2 s = u.d.xy;
    vec3 c = texture(src, v_uv).rgb * 0.2270270270;
    c += (texture(src, v_uv + s * 1.3846153846).rgb + texture(src, v_uv - s * 1.3846153846).rgb) * 0.3162162162;
    c += (texture(src, v_uv + s * 3.2307692308).rgb + texture(src, v_uv - s * 3.2307692308).rgb) * 0.0702702703;
    frag_color = vec4(c, 1.0);
}
