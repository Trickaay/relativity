#version 450
// Final image: procedural sky, screen-space black-hole lensing, bloom, ACES.
//
// The lensing is a point-lens deflection applied in screen space (theta_E^2/r),
// with an opaque shadow disc. It is a visual approximation, not a ray-traced
// metric: it bends whatever the HDR image and the sky show behind each hole.
layout(location = 0) in vec2 v_uv;
layout(location = 0) out vec4 frag_color;
layout(set = 2, binding = 0) uniform sampler2D hdr;
layout(set = 2, binding = 1) uniform sampler2D bloom_narrow;
layout(set = 2, binding = 2) uniform sampler2D bloom_wide;
layout(set = 3, binding = 0, std140) uniform Composite {
    mat4 inv_view_proj;
    vec4 tone;       // exposure, bloom strength, vignette, time
    vec4 sky;        // star brightness, nebula brightness, grain, lens count
    vec4 viewport;   // width, height, 1/width, 1/height
    vec4 lenses[8];  // x px, y px, theta_E px, shadow px
} u;

float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}
float noise3(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000 = hash13(i), n100 = hash13(i + vec3(1, 0, 0));
    float n010 = hash13(i + vec3(0, 1, 0)), n110 = hash13(i + vec3(1, 1, 0));
    float n001 = hash13(i + vec3(0, 0, 1)), n101 = hash13(i + vec3(1, 0, 1));
    float n011 = hash13(i + vec3(0, 1, 1)), n111 = hash13(i + vec3(1, 1, 1));
    return mix(mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y),
               mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y), f.z);
}
float fbm(vec3 p) {
    float a = 0.5, s = 0.0;
    for (int k = 0; k < 5; k++) { s += a * noise3(p); p = p * 2.03 + 7.1; a *= 0.5; }
    return s;
}
vec3 stars_layer(vec3 d, float scale, float density) {
    vec3 p = d * scale;
    vec3 cell = floor(p);
    float h = hash13(cell);
    if (h > density) return vec3(0.0);
    vec3 star = cell + 0.5 + 0.35 * (vec3(hash13(cell + 11.0), hash13(cell + 23.0), hash13(cell + 37.0)) - 0.5);
    float dist = length(p - star);
    float b = exp(-dist * dist * scale * 0.9) * (0.4 + 2.6 * hash13(cell + 5.0));
    vec3 tint = mix(vec3(1.0, 0.75, 0.55), vec3(0.65, 0.8, 1.0), hash13(cell + 3.0));
    return tint * b;
}
vec3 sky(vec2 ndc) {
    vec4 far = u.inv_view_proj * vec4(ndc, 1.0, 1.0);
    vec4 near = u.inv_view_proj * vec4(ndc, 0.0, 1.0);
    vec3 d = normalize(far.xyz / far.w - near.xyz / near.w);
    vec3 c = stars_layer(d, 260.0, 0.06) + stars_layer(d, 120.0, 0.03) * 1.4 + stars_layer(d, 520.0, 0.08) * 0.6;
    c *= u.sky.x;
    float n = fbm(d * 2.2 + 3.0);
    float m = fbm(d * 4.5 - 1.7);
    vec3 neb = mix(vec3(0.10, 0.05, 0.22), vec3(0.02, 0.16, 0.22), m) * smoothstep(0.45, 0.85, n);
    neb += vec3(0.25, 0.08, 0.12) * pow(smoothstep(0.55, 0.95, m * n * 1.6), 2.0);
    return c + neb * u.sky.y;
}
float aces(float x) {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}
// Tone-map luminance, keep hue: per-channel ACES turns every dense core white.
// Only the brightest values drift towards white, as film does.
vec3 tonemap(vec3 c) {
    float L = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float Lt = aces(L);
    vec3 m = c * (Lt / max(L, 1e-5));
    float over = max(max(m.r, max(m.g, m.b)) - 1.0, 0.0);
    return clamp(mix(m, vec3(Lt), clamp(over * 0.6, 0.0, 1.0)), 0.0, 1.0);
}

void main() {
    vec2 px = v_uv * u.viewport.xy;
    vec2 src = px;
    float shadow = 1.0;
    float ring = 0.0;
    int count = int(u.sky.w);
    for (int k = 0; k < 8; k++) {
        if (k >= count) break;
        vec4 L = u.lenses[k];
        vec2 dlt = px - L.xy;
        float r = max(length(dlt), 1e-3);
        src -= dlt / r * (L.z * L.z / r);
        shadow *= smoothstep(L.w * 0.92, L.w * 1.04, r);
        ring += exp(-pow((r - L.w * 1.12) / max(L.w * 0.08, 0.6), 2.0)) * 0.6;
    }
    vec2 suv = src * u.viewport.zw;
    vec3 col = vec3(0.0);
    if (all(greaterThanEqual(suv, vec2(0.0))) && all(lessThanEqual(suv, vec2(1.0)))) {
        col = texture(hdr, suv).rgb
            + (texture(bloom_narrow, suv).rgb * 0.55 + texture(bloom_wide, suv).rgb * 0.9) * u.tone.y;
    }
    vec2 ndc = vec2(suv.x * 2.0 - 1.0, 1.0 - suv.y * 2.0);
    col += sky(ndc);
    col += vec3(1.0, 0.78, 0.5) * ring * (0.4 + 0.6 * clamp(u.tone.y, 0.0, 1.0));
    col *= shadow;

    col = tonemap(col * u.tone.x);
    vec2 q = v_uv - 0.5;
    col *= mix(1.0, smoothstep(0.85, 0.2, length(q)), u.tone.z);
    col = pow(col, vec3(1.0 / 2.2));
    col += (hash13(vec3(px, u.tone.w * 60.0)) - 0.5) * u.sky.z / 255.0;
    frag_color = vec4(col, 1.0);
}
