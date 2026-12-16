#version 450
// Bloom input: 4-tap downsample of the HDR image with a soft-knee threshold.
layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 frag_color;
layout(set = 2, binding = 0) uniform sampler2D hdr;
layout(set = 3, binding = 0, std140) uniform Bright { vec4 p; } u;  // threshold, knee, texel x, texel y
void main() {
    vec2 o = u.p.zw;
    vec3 c = 0.25 * (texture(hdr, v_uv + vec2(-o.x, -o.y)).rgb + texture(hdr, v_uv + vec2(o.x, -o.y)).rgb
                   + texture(hdr, v_uv + vec2(-o.x, o.y)).rgb + texture(hdr, v_uv + vec2(o.x, o.y)).rgb);
    float l = max(c.r, max(c.g, c.b));
    float soft = clamp(l - u.p.x + u.p.y, 0.0, 2.0 * u.p.y);
    soft = soft * soft / (4.0 * u.p.y + 1e-5);
    float w = max(soft, l - u.p.x) / max(l, 1e-5);
    frag_color = vec4(c * w, 1.0);
}
