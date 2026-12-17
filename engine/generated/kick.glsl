#version 450

layout(local_size_x = 64) in;

layout(std430, binding = 0) buffer Vel { vec4 vel[]; };
layout(std430, binding = 1) readonly buffer Acc { vec4 acc[]; };

layout(binding = 2) uniform UBO {
    int n;
    float dt;
} ubo;

void main() {
    uint i = gl_GlobalInvocationID.x;
    if (i >= uint(ubo.n)) return;
    vec3 v = (vel[i].xyz + (acc[i].xyz * ubo.dt));
    vel[i] = vec4(v.x, v.y, v.z, vel[i].w);
}