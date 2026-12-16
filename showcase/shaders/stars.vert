#version 450
// One camera-facing quad per body, pulled straight from the simulation's
// storage buffers (no CPU copy of positions). Hand-written render shader: the
// physics lives in kernels/gravity.rfrk.
layout(set = 0, binding = 0, std430) readonly buffer Bodies { vec4 bodies[]; };
layout(set = 0, binding = 1, std430) readonly buffer Vel { vec4 vel[]; };
layout(set = 1, binding = 0, std140) uniform View {
    mat4 view_proj;
    vec4 cam_pos;    // xyz camera position, w = projection y-scale
    vec4 viewport;   // width, height, min sprite px, max sprite px
    vec4 style;      // colour mode, brightness, show dark matter, world radius
    vec4 extra;      // speed scale, time, -, -
} u;
layout(location = 0) out vec2 v_uv;
layout(location = 1) out vec3 v_color;

const vec2 CORNERS[6] = vec2[](vec2(-1, -1), vec2(1, -1), vec2(1, 1),
                               vec2(-1, -1), vec2(1, 1), vec2(-1, 1));

// Smooth red -> white -> blue ramp over stellar temperatures (approximate
// Planck locus, as in the repo's accretion_disk.frag).
vec3 blackbody(float kelvin) {
    float t = clamp((kelvin - 2000.0) / 14000.0, 0.0, 1.0);
    vec3 cool = vec3(1.0, 0.38, 0.10);
    vec3 warm = vec3(1.0, 0.74, 0.40);
    vec3 white = vec3(0.92, 0.90, 1.0);
    vec3 hot = vec3(0.42, 0.58, 1.0);
    if (t < 0.25) return mix(cool, warm, t / 0.25);
    if (t < 0.5) return mix(warm, white, (t - 0.25) / 0.25);
    return mix(white, hot, (t - 0.5) / 0.5);
}

void main() {
    uint i = uint(gl_InstanceIndex);
    vec4 b = bodies[i];
    vec4 v = vel[i];
    float kind = floor(v.w);
    float t = fract(v.w);
    vec3 col; float flux; float radius;
    if (kind < 0.5)      { col = blackbody(mix(3200.0, 15000.0, t)); flux = 1.0; radius = 1.0; }
    else if (kind < 1.5) { col = blackbody(mix(2600.0, 5600.0, t));  flux = 0.9; radius = 1.0; }
    else if (kind < 2.5) { col = mix(vec3(1.0, 0.22, 0.42), vec3(0.85, 0.30, 0.95), t); flux = 1.3; radius = 3.0; }
    else if (kind < 3.5) { col = vec3(1.0, 0.72, 0.42); flux = 40.0; radius = 5.0; }
    else if (kind < 4.5) { col = mix(vec3(0.55, 0.75, 1.0), vec3(1.0, 0.8, 0.55), t); flux = 60.0; radius = 2.6; }
    else if (kind < 5.5) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); v_uv = vec2(0); v_color = vec3(0); return; }
    else if (kind < 6.5) {
        if (u.style.z < 0.5) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); v_uv = vec2(0); v_color = vec3(0); return; }
        col = vec3(0.55, 0.32, 1.0); flux = 0.45; radius = 1.6;
    } else               { col = blackbody(5800.0); flux = 90.0; radius = 7.0; }

    float speed = length(v.xyz) / max(u.extra.x, 1e-6);
    if (u.style.x > 0.5 && u.style.x < 1.5) {
        // speed: cold blue -> green -> hot orange-white
        float s = clamp(speed, 0.0, 1.5) / 1.5;
        col = s < 0.5 ? mix(vec3(0.15, 0.35, 1.0), vec3(0.2, 1.0, 0.6), s * 2.0)
                      : mix(vec3(0.2, 1.0, 0.6), vec3(1.0, 0.75, 0.35), s * 2.0 - 1.0);
    } else if (u.style.x > 1.5) {
        // Doppler: line-of-sight velocity relative to the camera. Approaching
        // bodies shift blue and brighten; receding ones shift red and dim.
        float vlos = dot(v.xyz, normalize(b.xyz - u.cam_pos.xyz)) / max(u.extra.x, 1e-6);
        float k = clamp(vlos, -1.0, 1.0);
        col = k < 0.0 ? mix(col, vec3(0.35, 0.55, 1.0), -k) : mix(col, vec3(1.0, 0.25, 0.12), k);
        flux *= clamp(pow(1.0 - 0.45 * k, 3.0), 0.15, 4.0);
    }

    vec4 clip = u.view_proj * vec4(b.xyz, 1.0);
    if (clip.w <= 0.01) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); v_uv = vec2(0); v_color = vec3(0); return; }
    float r_world = u.style.w * radius;
    float px = r_world * u.cam_pos.w / clip.w * u.viewport.y * 0.5;
    float size = clamp(px, u.viewport.z * min(radius, 2.0), u.viewport.w);
    // Flux-conserving: a sprite grown to the minimum size spreads the same light.
    float base = u.viewport.z;
    float intensity = u.style.y * flux * (base * base) / (size * size);

    vec2 corner = CORNERS[gl_VertexIndex % 6];
    v_uv = corner;
    v_color = col * intensity;
    gl_Position = clip + vec4(corner * size * 2.0 / u.viewport.xy * clip.w, 0.0, 0.0);
}
