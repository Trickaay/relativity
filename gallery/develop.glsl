#version 300 es
precision highp float;
out vec4 outColor;
uniform sampler2D imageBank;
uniform vec2 size;
uniform float fade;
void main(){
    if(fade>0.){outColor=vec4(0.,0.,0.,fade);return;}
    vec2 uv=gl_FragCoord.xy/size;
    vec3 c=texture(imageBank,uv).rgb;
    vec3 mist=vec3(0.);
    for(int i=0;i<8;i++){
        float a=float(i)*.785398;
        vec2 d=vec2(cos(a),sin(a))/size;
        mist+=texture(imageBank,uv+4.*d).rgb+.6*texture(imageBank,uv+10.*d).rgb;
    }
    outColor=vec4(vec3(.008,.016,.039)+pow(c+.026*mist,vec3(.72)),1.);
}
