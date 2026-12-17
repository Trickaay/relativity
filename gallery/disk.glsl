#version 300 es
precision highp float;
out vec4 outColor;
uniform vec2 size;
uniform float time, tilt, temperature, zoom;
const float innerRadius=.20, outerRadius=.95, doppler=.86, brightness=1.55;
__RAMP__
float hash(vec2 p){
    vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return fract((q.x+q.y)*q.z);
}
float noise(vec2 q){
    vec2 i=floor(q),f=fract(q);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
void main(){
    vec2 p=(gl_FragCoord.xy-.5*size)/min(size.x,size.y)*1.54/zoom;
    p=mat2(.983,.184,-.184,.983)*p;
    float d=length(p);
    // Stylised secondary image. The radial palette and falloff come from RFR.
    vec2 uv=vec2(p.x,p.y/tilt);
    float r=length(uv);
    float h=abs(d-.205);
    float arc=exp(-h*23.)*(.65+.35*sign(p.y))*(1.-tilt);
    r=mix(r,.21+1.5*h,arc);
__DISK__
    float angle=atan(uv.y,uv.x)+time*.19/pow(max(.2,r),1.48);
    vec2 flow=vec2(cos(angle),sin(angle));
    float strands=noise(vec2(3.*flow.x+flow.y,54.*r+flow.y))+
                  .55*noise(vec2(7.*flow.y,142.*r+flow.x))+.3*noise(vec2(flow.x*13.,365.*r));
    float band=smoothstep(.177,.213,r)*(1.-smoothstep(.69,outerRadius,r));
    vec3 light=color*glow*band*(.24+strands*strands*1.6);
    light+=vec3(1.,.52,.18)*(.66*arc+exp(-abs(d-.194)*265.)*1.4);
    light+=vec3(.31,.10,.035)*exp(-abs(d-.23)*6.);
    float a=1.-smoothstep(.78,1.0,d);
    outColor=vec4(1.-exp(-light*smoothstep(.171,.193,d)),a);
}
