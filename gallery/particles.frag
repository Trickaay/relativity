#version 450
layout(location=0) in vec2 uv;
layout(location=1) in vec3 color;
layout(location=0) out vec4 outColor;
void main(){
 float d=dot(uv,uv);
 float core=exp(-22.*d),halo=exp(-5.*d);
 outColor=vec4(color*(core*1.8+.14*halo)+vec3(.052*core*core)*max(color.r,max(color.g,color.b)),1.);
}
