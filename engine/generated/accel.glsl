#version 450

layout(local_size_x = 64) in;

layout(std430, binding = 0) readonly buffer Bodies { vec4 bodies[]; };
layout(std430, binding = 1) buffer Acc { vec4 acc[]; };

layout(binding = 2) uniform UBO {
    int n;
    float eps2;
    float g;
} ubo;

void main() {
    uint i = gl_GlobalInvocationID.x;
    if (i >= uint(ubo.n)) return;
    vec3 pi = bodies[i].xyz;
    vec3 a = vec3(0.0, 0.0, 0.0);
    float phi = 0.0;
    for (int j = 0; j < int(ubo.n); j++) {
        vec3 d = (bodies[j].xyz - pi);
        float r2 = (dot(d, d) + ubo.eps2);
        float inv_r = (1.0 / sqrt(r2));
        float gm = (ubo.g * bodies[j].w);
        a = (a + (d * (((gm * inv_r) * inv_r) * inv_r)));
        if ((j != i)) {
            phi = (phi - (gm * inv_r));
        }
    }
    acc[i] = vec4(a.x, a.y, a.z, phi);
}