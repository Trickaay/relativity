#version 300 es
precision highp float;
uniform sampler2D land;
uniform vec2 center;
uniform mat3 toWorld;
uniform vec3 pole;
uniform float opacityScale,focal,angle,auScale,solarRadius,blockRadius,air,relief;
uniform vec3 observer,star,blocker;
uniform mat3 rayFrame;
uniform int id;
uniform bool travel;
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
// Apparent disc overlap. The observer can be a surface point or a spacecraft.
float overlap(float d,float a,float b){
    if(d>=a+b)return 1.;
    if(d<=abs(a-b))return max(0.,1.-b*b/(a*a));
    float x=(d*d+a*a-b*b)/(2.*d);
    float y=sqrt(max(0.,a*a-x*x));
    float area=a*a*atan(y,x)+b*b*atan(y,d-x)-d*y;
    return clamp(1.-area/(3.141592654*a*a),0.,1.);
}
// This form reduced small-angle error in the Windows WebGL comparison.
float angularRadius(float ratio){
    return atan(ratio,sqrt(max(0.,1.-ratio*ratio)));
}
float visibility(vec3 receiver){
    if(blockRadius<=0.)return 1.;
    vec3 u=star-receiver,v=blocker-receiver;
    float ds=length(u),db=length(v);
    if(db>=ds||dot(u,v)<=0.)return 1.;
    u/=ds;v/=db;
    return overlap(atan(length(cross(u,v)),dot(u,v)),
        angularRadius(solarRadius/ds),angularRadius(blockRadius/db));
}
float hit(vec3 cp,vec3 rd,float along,float r){
    float h=r*r-dot(cp,cp);
    if(h<0.)return -1.;
    return along-sqrt(h);
}
mat3 geography(){
    vec3 side=normalize(cross(pole,vec3(0,0,1)));
    vec3 face=cross(side,pole);
    return mat3(side*cos(angle)+face*sin(angle),pole,face*cos(angle)-side*sin(angle));
}
vec2 coords(vec3 v){
    return vec2(.5+atan(v.x,v.z)/6.283185,.5-asin(clamp(v.y,-1.,1.))/3.141593);
}
float terrain(vec3 v){
    float n=noise(330.*v);
    float ridge=1.-abs(2.*noise(v*116.+n*.36)-1.);
    float rock=.14*n+ridge*ridge*.45+.12*noise(v*1100.)+.06*noise(v*3450.);
    if(id==3)return rock*smoothstep(.1,.9,textureLod(land,coords(v),0.).r);
    float n2=noise(v*2900.);
    float spur=1.-abs(2.*noise(v*1150.+n2*.18)-1.);
    vec3 cell=floor(v*950.);
    float bowl=length(fract(v*950.)-.5);
    float size=.16+.14*hash(cell);
    float crater=.16*smoothstep(.0,size,bowl)+.15*exp(-pow(abs(bowl-size)*17.,2.));
    return clamp(.44*rock+.22*spur*spur+.10*n2+crater,.0,.97);
}
void main(){
    vec2 p=(gl_FragCoord.xy-center)/focal;
    vec3 rd=rayFrame*normalize(vec3(p,-1.));
    float along=-dot(observer,rd);
    vec3 cp=observer+along*rd;
    float t=hit(cp,rd,along,1.);
    mat3 toGeo=transpose(geography())*toWorld;
    if(relief>0.){
        float start=hit(cp,rd,along,1.+relief);
        if(start>0.){
            float end=t>0.?t:along;
            float z=start,prev=start;
            for(int j=0;j<60;j++){
                vec3 pos=observer+rd*z;
                float gap=length(pos)-1.-relief*terrain(toGeo*normalize(pos));
                if(gap<.0000004){
                    float lo=prev,hi=z;
                    for(int k=0;k<4;k++){
                        float mid=(lo+hi)*.5;
                        vec3 probe=observer+rd*mid;
                        if(length(probe)-1.<=relief*terrain(toGeo*normalize(probe)))hi=mid;
                        else lo=mid;
                    }
                    t=hi;break;
                }
                prev=z;
                z+=max(.000004,gap/(.64+max(0.,-dot(rd,pos))));
                if(z>end)break;
            }
        }
    }
    vec3 axis=transpose(toWorld)*pole;
    float denom=dot(rd,axis);
    float tr=abs(denom)<.00001?-1.:-dot(observer,axis)/denom;
    vec3 ringPos=observer+rd*tr;
    float ring=id==6&&tr>0.&&(t<=0.||tr<t)?opacity(length(ringPos)):0.;
    vec3 rgb=vec3(0.);
    float alpha=0.;
    vec3 point=observer+rd*max(t,0.);
    vec3 light=normalize(star-point);
    float clear=visibility(point);
    float rangeAU=length(star-point)*auScale;
    float flux=relative_flux(rangeAU,clear);
    // Approximate eye adaptation across the planetary distance range.
    float exposure=pow(relative_flux(rangeAU,1.),-.41);
    if(t>0.){
        vec3 n=normalize(point);
        vec3 v=toGeo*n;
        float f=fbm(v*6.),a=fbm(v*27.+2.*f);
        vec3 base=vec3(.75,.7,.65),haze=vec3(.0);
        if(id==0){
            rgb=mix(vec3(1.,.29,.03),vec3(1.9,1.25,.55),.36*f+.88*a)*(.86+.28*dot(-rd,n));
        }else{
            if(id==5||id==6){
                float t0=(a-.5)*.8+(f-.5)*1.25;
                vec3 hi=id==5?vec3(1.16,1.06,.90):vec3(1.09,.99,.82);
                vec3 lo=id==5?vec3(.52,.25,.12):vec3(.67,.47,.30);
                base=belts(v.y,hi,lo,t0)+vec3(.11*t0);
                if(id==5){
                    float spot=length((v-vec3(.2,-.30,.93))*vec3(4.6,10.,3.));
                    base=mix(base,vec3(.85,.33,.15)+.13*sin(spot*11.),1.-smoothstep(.75,1.12,spot+t0*.3));
                }
                if(id==6&&abs(dot(light,axis))>.001){
                    float h=-dot(n,axis)/dot(light,axis);
                    if(h>0.)base*=1.-.87*opacity(length(n+h*light));
                }
            }else if(id==3){
                float coast=textureLod(land,coords(v),clamp(log2(t*490./focal),0.,8.)).r;
                vec3 soil=mix(vec3(.11,.31,.16),vec3(.84,.63,.38),smoothstep(.22,.68,f+(.45-abs(v.y))*.29));
                float spec=pow(max(0.,dot(reflect(-light,n),-rd)),48.);
                base=mix(vec3(.016,.14,.35)+vec3(.044,.19,.28)*a+spec*.65,soil,coast);
                float cloud=fbm(v*7.+vec3(a,.13*f,.21*angle));
                float clouds=smoothstep(.44,.75,.73*cloud+.47*a)*.86;
                base=mix(base,vec3(.95,.985,1.),max(clouds*smoothstep(.0006,.002,length(observer)-1.),smoothstep(.89,.986,abs(v.y)+.07*f)));
            }else if(id==7||id==8){
                base=belts(v.y,id==7?vec3(.64,.94,.98):vec3(.29,.59,.98),id==7?vec3(.34,.73,.79):vec3(.08,.23,.74),f)+a*.07;
            }else if(id==2){
                base=mix(vec3(.67,.39,.19),vec3(1.2,1.,.65),fbm(v*4.+f));
            }else{
                float rock=.21+.8*f+.31*a;
                base=rock*(id==4?vec3(1.09,.5,.26):vec3(.84,.81,.77));
                if(id==4)base=mix(base,vec3(.95),smoothstep(.91,.98,abs(v.y)+.04*a));
                float cr=length(fract(v*10.)-.5);
                base*=.76+.25*smoothstep(.21,.33,cr)+.19*exp(-abs(cr-.31)*49.);
            }
            if(relief>0.){
                vec3 sunDir=toGeo*light;
                float dh=terrain(normalize(v+.000022*sunDir))-terrain(normalize(v-.000022*sunDir));
                float fine=fbm(v*48500.);
                float ridge=abs(noise(v*10560.)-.5);
                float close=smoothstep(0.,.00012,relief);
                float grain=.49+.69*fine+.5*ridge+noise(v*260000.)*.18;
                base*=mix(1.,clamp(grain-dh*5.4,.16,1.85),close);
                if(id==3){
                    float sea=1.-textureLod(land,coords(v),0.).r;
                    float swell=fbm(v*vec3(40000.,73000.,22000.)+fine*.75);
                    float crest=smoothstep(.62,.79,swell);
                    vec3 ocean=mix(vec3(.023,.15,.24),vec3(.16,.59,.67),swell*swell)+.49*crest;
                    base=mix(base,ocean,close*sea);
                }
            }
            vec3 lit=tint(n,light,base,haze);
            rgb=base*.041+max(vec3(0.),lit-base*.041)*exposure*sqrt(flux);
            if(id==9)rgb+=vec3(.019,.027,.043)*(1.-max(0.,dot(n,light)));
        }
        alpha=1.;
    }else if(id==0&&along>0.){
        float d=length(cp);
        rgb=vec3(1.3,.63,.18);
        alpha=.8*exp(-5.*(d-1.))+.19*exp(-1.22*(d-1.));
    }else if(id!=0&&!travel){
        vec3 toSun=normalize(star-observer);
        float ar=solarRadius/length(star-observer);
        float diff=length(rd-toSun)/ar;
        float halo=visibility(observer);
        if(length(observer)>1.)halo*=overlap(atan(length(cross(toSun,observer)),-dot(toSun,observer)),angularRadius(ar),angularRadius(1./length(observer)));
        rgb=vec3(1.4,1.1,.83);
        alpha=(1.-smoothstep(.94,1.04,diff))+.85*exp(-diff*.18)*halo;
    }
    if(air>0.){
        float top=1.+air*7.;
        float edge=top*top-dot(cp,cp);
        if(edge>0.){
            float start=max(0.,along-sqrt(edge));
            float end=t>0.?t:along+sqrt(edge);
            if(end>start){
                float depth=0.,lit=0.;
                for(int j=0;j<10;j++){
                    vec3 q=observer+rd*mix(start,end,(float(j)+.5)/10.);
                    float scatter=air_density(length(q)-1.,air);
                    float mu=dot(normalize(q),normalize(star-q));
                    depth+=scatter;
                    lit+=scatter*smoothstep(-.14,.28,mu);
                }
                float cover=1.-exp(-depth*(end-start)*.014/air);
                float sunlit=lit/max(depth,.00001);
                vec3 blue=id==3?vec3(.25,.58,1.):id==4?vec3(.92,.5,.27):id==2?vec3(.96,.76,.43):id>=7?vec3(.37,.62,.98):vec3(.87,.8,.67);
                vec3 twilight=mix(vec3(1.,.32,.11),blue,smoothstep(0.,.8,sunlit));
                vec3 sky=twilight*(.04+sunlit*clear)*(.86+.38*cover);
                if(id==3&&t<=0.&&length(observer)<1.001){
                    float cloudDist=1.001*1.001-dot(cp,cp);
                    vec3 cloudPos=toGeo*(observer+rd*(along+sqrt(max(cloudDist,0.))));
                    float shape=fbm(cloudPos*135.+vec3(.33*angle,0.,0.));
                    float cloud=shape*.62+.38*fbm(cloudPos*540.+shape);
                    float veil=(1.-smoothstep(1.00045,1.001,length(observer)))*smoothstep(.37,.65,cloud);
                    sky=mix(sky,vec3(.83,.92,1.)*(.04+sunlit*clear),veil);
                    cover=mix(cover,1.,max(veil,sunlit*.85)*(1.-smoothstep(1.0005,1.001,length(observer))));
                }
                float combined=cover+alpha*(1.-cover);
                rgb=(sky*cover+rgb*alpha*(1.-cover))/max(.00001,combined);
                alpha=combined;
            }
        }
    }
    if(ring>0.){
        float r=length(ringPos);
        float shade=dot(ringPos,light)<0.?smoothstep(.96,1.025,length(cross(ringPos,light))):1.;
        vec3 grain=mix(vec3(.56,.47,.36),vec3(1.07,.97,.8),.55+.23*sin(r*45.)+.15*sin(r*95.)+.08*sin(r*612.));
        vec3 rings=grain*(.075+shade*(.48+.41*sqrt(abs(dot(axis,light)))));
        float combined=ring+alpha*(1.-ring);
        rgb=(rgb*alpha*(1.-ring)+rings*ring)/max(.001,combined);
        alpha=combined;
    }
    color=vec4(rgb,opacityScale*clamp(alpha,0.,1.));
}
