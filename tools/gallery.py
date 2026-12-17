"""Convert the archived storage-buffer models to a WebGL 2 MRT pass."""
from pathlib import Path
import re

HERE = Path(__file__).resolve().parents[1] / 'gallery'
ES = '#version 300 es\nprecision highp float;\nprecision highp int;\n'
READ = '''uniform highp sampler2D points, speed, fieldBank;
vec4 getRow(highp sampler2D bank,int i){return texelFetch(bank,ivec2(i%128,i/128),0);}
'''
WRITE = '''uniform int n,mode,tick;
uniform uint seed;
layout(location=0) out vec4 nextP;
layout(location=1) out vec4 nextV;
layout(location=2) out vec4 nextA;
'''


def text(name):
    return (HERE / name).read_text(encoding='utf8')


def readers(src):
    for key, bank in [('p','points'),('v','speed'),('a','fieldBank')]:
        src = re.sub(r'\b'+key+r'\[([^\]]+)\]',r'getRow('+bank+r',\1)',src)
    return src


def kernel(key):
    src = text(key+'.comp')
    if key == 'dynamics':
        src = src[src.index('const float tau'):]
        for old,new in [('q[i]','nextP'),('w[i]','nextV'),('b[i]','nextA')]:
            src = src.replace(old,new)
        src = src.replace('int(gl_GlobalInvocationID.x); if(i>=n)return;', 'int(gl_FragCoord.x)+128*int(gl_FragCoord.y); if(i>=n)discard;')
        # The only nested subscript is the evolving law matrix.
        src = src.replace('a[kind*5+int(p[j].w)]','getRow(fieldBank,kind*5+int(p[j].w))')
        src = readers(src)
    else:
        src = src[src.index('void main()'):]
        src = src.replace('gl_GlobalInvocationID.x','uint(gl_FragCoord.x)+128u*uint(gl_FragCoord.y)')
        src = src.replace('if (i >= uint(ubo.n)) return;', '''if (i >= uint(n)) discard;
    nextV = getRow(speed,int(i));
    nextA = getRow(fieldBank,int(i));''')
        for old,new in [('points','points'),('positions','points'),('laws','fieldBank'),('velocities','speed')]:
            src = re.sub(r'\b'+old+r'\[(.+?)\]',r'getRow('+new+r',int(\1))',src)
        # The law lookup includes positions[j].w converted above.
        for old,new in [('ubo.n','n'),('ubo.kinds','5u'),('ubo.extent','100.0'),('ubo.gain','0.21'),
                        ('ubo.friction','0.23'),('ubo.repel','1.85'),('ubo.dt','0.5'),
                        ('posout[i]','nextP'),('velout[i]','nextV'),('updated[i]','nextP')]:
            src = src.replace(old,new)
    if 'ubo.' in src or 'InvocationID' in src:
        raise ValueError(key)
    return ES+READ+WRITE+src


def shaders():
    src = text('particles.vert')
    src = src[src.index('layout(location=0)'):]
    src = src.replace('gl_InstanceIndex','gl_InstanceID').replace('gl_VertexIndex','gl_VertexID')
    vertex = ES+READ+'uniform vec4 camera,style,viewport,extra;\n'+readers(re.sub(r'layout\(location=.\) |u\.', '',src))
    fragment = ES+re.sub(r'layout\(location=.\) ', '',text('particles.frag').split('\n',1)[1])
    disk = text('accretion_disk.frag')
    ramp = disk[disk.index('vec3 blackbody'):disk.index('void main()')]
    color = disk[disk.index('    float t = mix(ubo'):disk.index('    frag_color = vec4(color')]
    accretion = text('disk.glsl').replace('__RAMP__',ramp).replace('__DISK__',color.replace('ubo.',''))
    return dict(disk=accretion, sprites=fragment, develop=text('develop.glsl'),
                **{name:kernel(name) for name in ['particle3d','lenia','dynamics']}), vertex
