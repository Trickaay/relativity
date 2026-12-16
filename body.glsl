#version 300 es
precision highp float;
uniform sampler2D land;
uniform vec2 center;
uniform mat3 toWorld;
uniform vec3 pole;
uniform float radius,angle;
uniform vec3 light;
uniform int id;
out vec4 color;
__MATERIAL__
float hash(vec3 p){
    p=fract(p*.1031);
    p+=dot(p,p.yxz+33.33);
    return fract((p.x+p.y)*p.z);
}
float noise(vec3 p){
    vec3 a=floor(p),f=fract(p);
    f=f*f*(3.-2.*f);
    vec2 o=vec2(1.,0.);
    return mix(mix(mix(hash(a),hash(a+o.xyy),f.x),mix(hash(a+o.yxy),hash(a+o.xxy),f.x),f.y),
       mix(mix(hash(a+o.yyx),hash(a+o.xyx),f.x),mix(hash(a+o.yxx),hash(a+1.),f.x),f.y),f.z);
}
float fbm(vec3 p){
    float a=.52,v=0.;
    for(int j=0;j<6;j++){
        v+=a*noise(p);
        p=p.yzx*2.13+vec3(7.,13.,21.);
        a*=.51;
    }
    return v;
}
mat2 rot(float a){return mat2(cos(a),sin(a),-sin(a),cos(a));}
float opacity(float r){
    float bands=.79+.105*sin(224.*r)+.07*sin(529.*r)+.045*sin(1150.*r);
    float body=smoothstep(1.14,1.26,r)*(1.-smoothstep(2.26,2.28,r));
    body*=.31+.69*smoothstep(1.45,1.56,r);
    body*=.095+.905*smoothstep(.019,.029,abs(r-1.965));
    body*=1.-.44*smoothstep(2.01,2.13,r);
    return body*bands;
}
void main(){
    vec2 p=(gl_FragCoord.xy-center)/radius;
    float d=length(p);
    vec3 axis=transpose(toWorld)*pole;
    float z=-dot(p,axis.xy)/(abs(axis.z)<0.00001?0.00001:axis.z);
    vec3 pos=vec3(p,z);
    float ring=id==6?opacity(length(pos)):0.;
    if (d>1.32&&ring==0.&&id!=0)discard;
    vec3 rgb=vec3(0.);
    float alpha=0.;
    if(d<1.){
        vec3 n=vec3(p,sqrt(max(0.,1.-d*d)));
        vec3 side=normalize(cross(pole,vec3(0,0,1)));
        vec3 world=toWorld*n;
        vec3 v=vec3(dot(world,side),dot(world,pole),dot(world,cross(side,pole)));
        v.xz=rot(angle)*v.xz;
        float f=fbm(v*6.),a=fbm(v*27.+2.*f);
        vec3 base=vec3(.75,.7,.65),haze=vec3(.0);
        if(id==0){
            rgb=mix(vec3(1.,.29,.03),vec3(1.9,1.25,.55),.36*f+.88*a)*(.86+.28*n.z);
        }else{
            if(id==5||id==6){
                float t=(a-.5)*.8+(f-.5)*1.25;
                vec3 hi=id==5?vec3(1.16,1.06,.90):vec3(1.09,.99,.82);
                vec3 lo=id==5?vec3(.52,.25,.12):vec3(.67,.47,.30);
                base=belts(v.y,hi,lo,t)+vec3(.11*t);
                if(id==5){
                    float spot=length((v-vec3(.2,-.30,.93))*vec3(4.6,10.,3.));
                    base=mix(base,vec3(.85,.33,.15)+.13*sin(spot*11.),1.-smoothstep(.75,1.12,spot+t*.3));
                }
                if(id==6&&abs(dot(light,axis))>.001){
                    float h=-dot(n,axis)/dot(light,axis);
                    if(h>0.)base*=1.-.87*opacity(length(n+h*light));
                }
                haze=vec3(.31,.26,.18);
            }else if(id==3){
                vec2 uv=vec2(.5+atan(v.x,v.z)/6.283185,.5-asin(clamp(v.y,-1.,1.))/3.141593);
                float coast=texture(land,uv).r;
                vec3 soil=mix(vec3(.11,.31,.16),vec3(.84,.63,.38),smoothstep(.22,.68,f+(.45-abs(v.y))*.29));
                float spec=pow(max(0.,dot(reflect(-light,n),vec3(0,0,1))),32.);
                base=mix(vec3(.016,.14,.35)+vec3(.044,.19,.28)*a+spec*.65,soil,coast);
                float cloud=fbm(v*7.+vec3(a,.13*f,.21*angle));
                base=mix(base,vec3(.95,.985,1.),max(smoothstep(.44,.75,.73*cloud+.47*a)*.86,smoothstep(.89,.986,abs(v.y)+.07*f)));
                haze=vec3(.21,.58,1.05);
            }else if(id==7||id==8){
                base=belts(v.y,id==7?vec3(.64,.94,.98):vec3(.29,.59,.98),id==7?vec3(.34,.73,.79):vec3(.08,.23,.74),f)+a*.07;
                haze=vec3(.13,.42,.73);
            }else if(id==2){
                base=mix(vec3(.67,.39,.19),vec3(1.2,1.,.65),fbm(v*4.+f));
                haze=vec3(.69,.42,.23);
            }else{
                float rock=.21+.8*f+.31*a;
                base=rock*(id==4?vec3(1.09,.5,.26):vec3(.84,.81,.77));
                if(id==4){
                    base=mix(base,vec3(.95),smoothstep(.91,.98,abs(v.y)+.04*a));
                    haze=vec3(.46,.23,.12);
                }
                vec3 crater=v*10.;
                float cr=length(fract(crater)-.5);
                base*=.76+.25*smoothstep(.21,.33,cr)+.19*exp(-abs(cr-.31)*49.);
            }
            rgb=tint(n,light,base,haze);
        }
        alpha=1.;
    }else{
        if(id==0){
            rgb=vec3(1.3,.63,.18);
            alpha=.8*exp(-5.*(d-1.))+.19*exp(-1.22*(d-1.));
        }else if(id!=1&&id!=9){
            rgb=id==3?vec3(.26,.65,1.):id==4?vec3(.78,.42,.22):vec3(.86,.82,.76);
            alpha=.56*exp(-65.*(d-1.))*(.27+.73*max(0.,dot(light.xy,p)));
        }
    }
    if(ring>0.&&(d>=1.||z>0.)){
        float r=length(pos);
        float shade=dot(pos,light)<0.?smoothstep(.96,1.025,length(cross(pos,light))):1.;
        vec3 grain=mix(vec3(.56,.47,.36),vec3(1.07,.97,.8),.55+.23*sin(r*45.)+.15*sin(r*95.)+.08*sin(r*612.));
        vec3 rings=grain*(.075+shade*(.48+.41*sqrt(abs(dot(axis,light)))));
        float combined=ring+alpha*(1.-ring);
        rgb=(rgb*alpha*(1.-ring)+rings*ring)/max(.001,combined);
        alpha=combined;
    }
    color=vec4(rgb,alpha);
}
