#version 450
layout(set=0,binding=0,std430) readonly buffer P {vec4 p[];};
layout(set=0,binding=1,std430) readonly buffer V {vec4 v[];};
layout(set=1,binding=0,std140) uniform Style {
 mat4 transform;vec4 camera;vec4 viewport;vec4 style;vec4 extra;
} u;
layout(location=0) out vec2 uv;
layout(location=1) out vec3 color;
const vec2 corners[6]=vec2[](vec2(-1,-1),vec2(1,-1),vec2(1,1),vec2(-1,-1),vec2(1,1),vec2(-1,1));
const vec3 palette[5]=vec3[](vec3(.015,.9,.8),vec3(.98,.04,.12),vec3(.09,.19,1.),vec3(1.,.5,.02),vec3(.65,.055,1.));
vec3 hue(float a){return pow(.5+.5*cos(a+vec3(0.,-2.0944,2.0944)),vec3(2.4));}
void main(){
 int i=gl_InstanceIndex,m=int(u.style.x);
 vec4 x=p[i], vel=v[i];int k=int(x.w);
 vec2 xy=2.*x.xy-1.;float aspect=u.viewport.y/u.viewport.x;
 float r=u.viewport.y*u.style.w/640.;
 vec3 c=palette[k%5];
 float t=u.extra.y;
 if(m==0){xy=x.xy/50.-1.;}
 if(m==1){
    xy=x.xy*vec2(aspect,1.)/23.;
    c=mix(vec3(.045,.11,.9),vec3(1.,.19,.03),.5+.5*sin(4.*atan(x.y,x.x)+length(x.xy)*.62-t*.006));
 }
 if(m==2){
    c=k<4?vec3(.02,.19,.24):k<8?vec3(.015,.76,.52):k<14?vec3(.25,.97,.06):k<22?vec3(.99,.56,.025):vec3(1.,.04,.04);
    r*=k<4?.64:1.;
 }
 if(m==3){
    xy=x.xy*vec2(aspect,1.)*.74;
    c=hue(vel.w+.65);
 }
 if(m==4)c=mix(vec3(.02,.46,1.),vec3(1.,.09,.006),smoothstep(.22,.78,x.x));
 if(m==5){
    c=mix(vec3(.01,.065,.55),vec3(.0,.8,1.),smoothstep(.002,.01,length(vel.xy)));
    if(i%8==0)c=vec3(1.,.36,.035);
 }
 if(m==6)c=k==0?vec3(.99,.08,.34):k==1?vec3(.035,.51,.99):vec3(.7,.97,.035);
 if(m==7){
    c=vel.x*vec3(.04,.28,1.)+vel.y*vec3(1.,.02,.16)+vel.z*vec3(.01,.98,.42);
    c=pow(c,vec3(1.5));
    r*=.72+.4*max(vel.x,max(vel.y,vel.z));
 }
 if(m==8)c=palette[(k+2)%5];
 if(m==9){
    float a=t*.004+u.extra.x;
    vec3 y=x.xyz;y.xz=mat2(cos(a),sin(a),-sin(a),cos(a))*y.xz;
    float b=u.camera.x;
    y.yz=mat2(cos(b),sin(b),-sin(b),cos(b))*y.yz;
    xy=y.xy*vec2(aspect,1.)*.86/(1.-.24*y.z);
    c=k==0?mix(vec3(.012,.06,.43),vec3(.018,.94,.86),smoothstep(-.92,.93,y.y)):vec3(1.,.115,.024);
    c*=.14+1.15*smoothstep(-1.,.92,y.z);
    r*=.85+.36*y.z;
 }
 uv=corners[gl_VertexIndex%6]; color=c*u.style.y;
 gl_Position=vec4(xy*u.camera.w+uv*r*2./u.viewport.xy,0.,1.);
}
