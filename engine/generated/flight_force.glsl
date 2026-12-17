#version 450



layout(binding = 0) uniform UBO {
    vec3 r;
    vec3 moon;
    vec3 sun;
    vec3 mu;
} ubo;

vec3 attraction(vec3 delta, float gm) {
    float rr = dot(delta, delta);
    return (delta * (gm / (rr * sqrt(rr))));
}

vec3 differential(vec3 r, vec3 source, float gm) {
    return (attraction((source - r), gm) - attraction(source, gm));
}

vec3 orion_force(vec3 r, vec3 moon, vec3 sun, vec3 mu) {
    vec3 earth = attraction(r, (-mu.x));
    vec3 lunar = differential(r, moon, mu.y);
    vec3 solar = differential(r, sun, mu.z);
    return ((earth + lunar) + solar);
}

layout(location = 0) out vec4 FragColor;

void main() {
    vec2 frag_coord = gl_FragCoord.xy;
    vec3 out_color = vec3(0.0);
    out_color = orion_force(ubo.r, ubo.moon, ubo.sun, ubo.mu);
    FragColor = vec4(out_color, 1.0);
}