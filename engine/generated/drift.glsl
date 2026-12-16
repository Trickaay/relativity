#version 450

layout(local_size_x = 64) in;

layout(std430, binding = 0) buffer Bodies { vec4 bodies[]; };
layout(std430, binding = 1) readonly buffer Vel { vec4 vel[]; };

layout(binding = 2) uniform UBO {
    int n;
    float dt;
} ubo;

void main() {
    uint i = gl_GlobalInvocationID.x;
    if (i >= uint(ubo.n)) return;
    vec3 p = (bodies[i].xyz + (vel[i].xyz * ubo.dt));
    bodies[i] = vec4(p.x, p.y, p.z, bodies[i].w);
}