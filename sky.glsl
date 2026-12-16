#version 300 es
precision highp float;
out vec4 color;
uniform vec2 size;
uniform vec2 look;
float hash(vec2 p){
    vec3 r=fract(p.xyx*vec3(.1031,.1030,.0973));
    r+=dot(r,r.yzx+33.33);
    return fract((r.x+r.y)*r.z);
}
float noise(vec2 p){
    vec2 f=fract(p),i=floor(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
float mist(vec2 p){
    float a=.5,s=0.;
    for(int i=0;i<6;i++){
        s+=a*noise(p);
        a*=.54;
        p=mat2(1.6,1.2,-1.2,1.6)*p+7.;
    }
    return s;
}
vec3 stars(vec2 pixel,float scale,float fraction){
    vec2 p=pixel/scale,cell=floor(p);
    float r=hash(cell+1.75);
    if(r>fraction)return vec3(0);
    vec2 dx=(fract(p)-.15-.7*vec2(hash(cell),hash(cell+ .59)))*scale;
    float d=dot(dx,dx),a=hash(cell+2.1);
    return mix(vec3(.52,.71,1.),vec3(1.,.79,.59),a)*
       (exp(-d/(.38+1.11*a))+.09*exp(-d*.049))*pow(hash(cell+.73),2.)*1.6;
}
void main(){
    vec2 p=(gl_FragCoord.xy-.5*size)/size.y;
    vec2 q=p+look;
    float dust=mist(q*4.3);
    float y=q.y-.48*q.x-.09+.21*(dust-.52);
    float haze=exp(-y*y*12.)*pow(mist(q*6.+dust*.5),3.);
    vec3 sky=vec3(.008,.016,.036)+vec3(.012,.02,.05)*dust;
    sky+=mix(vec3(.20,.30,.46),vec3(.37,.25,.19),mist(q*7.))*haze;
    vec2 px=q*970.;
    sky+=stars(px,15.,.25)*.72+stars(px,38.,.33)+stars(px,5.4,.053+haze*.74)*.28;
    color=vec4(sky,1);
}
