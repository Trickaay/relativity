#version 450
// Fullscreen triangle from gl_VertexIndex (no vertex buffer). v_uv is (0,0) at
// the top-left of the target, matching gl_FragCoord in SDL3_GPU.
layout(location = 0) out vec2 v_uv;
void main() {
    vec2 uv = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2);
    v_uv = vec2(uv.x, 1.0 - uv.y);
    gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
}
