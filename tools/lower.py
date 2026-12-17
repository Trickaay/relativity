"""Build the small WebGL 2 adapter from VisiLang SDK GLSL. Fail closed on layout drift."""
from pathlib import Path
import hashlib,json,re,sys
from flight_host import generate

ROOT=Path(__file__).resolve().parents[1]
COMPILER='6caadd8836c5f7023b4ebb05490528a9b4d156d0'
SLOTS={'accel':(['bodies'],'acc'),'kick':(['vel','acc'],'vel'),'drift':(['bodies','vel'],'bodies')}


def sha(x):
    return hashlib.sha256(x).hexdigest()


def fingerprint(folder):
    files=sorted(p for p in folder.rglob('*.py') if p.is_file())
    hashes={p.relative_to(folder).as_posix():sha(p.read_bytes().replace(b'\r\n',b'\n')) for p in files}
    return sha(json.dumps(hashes,sort_keys=True).encode())


def web(name,src):
    if name=='flight_force':
        functions=src[src.index('vec3 attraction('):src.index('layout(location')]
        main=src[src.index('void main()'):].replace('ubo.','')
        return ('#version 300 es\nprecision highp float;\nuniform vec3 r, moon, sun, mu;\n'
                'out vec4 FragColor;\n'+functions+main)
    if name=='sample':
        return src[src.index('vec3 tint('):src.index('layout(location')].strip()
    reads,dest=SLOTS[name]
    s=src[src.index('void main()'):]
    s=s.replace('uint i = gl_GlobalInvocationID.x;', 'int i = int(gl_FragCoord.x);')
    s=s.replace('if (i >= uint(ubo.n)) return;', 'if (i >= n) discard;')
    s=s.replace('ubo.','').replace(dest+'[i] =','result =')
    uniforms='uniform int n;\nuniform float dt,eps2,g;\n'
    for buf in reads:
        uniforms+='uniform highp sampler2D '+buf+';\n'
        s=re.sub(buf+r'\[([ij])\]',r'texelFetch('+buf+r',ivec2(\1,0),0)',s)
    if 'result =' not in s or 'gl_Global' in s or '[' in s:
        raise ValueError(name)
    return '#version 300 es\nprecision highp float;\n'+uniforms+'out vec4 result;\n'+s


def lower(path,out):
    if fingerprint(path/'relativity_kernel_dsl')!='a8fceb781e468568f5d88dba305d53a3a71209f879f89f0de6934aa2e9d8d6c3':
        raise ValueError('Compiler sources differ from '+COMPILER)
    sys.path.insert(0,str(path.resolve()))
    from relativity_kernel_dsl import sdk
    if not Path(sdk.__file__).resolve().is_relative_to(path.resolve()):
        raise ValueError('SDK')
    out.mkdir()
    manifest={'revision':COMPILER,'sdk_sha256':sha(Path(sdk.__file__).read_bytes()),'files':{}}
    programs={}
    for name in ['gravity','material','orion']:
        src=ROOT/'engine'/f'{name}.rfrk'
        artifact=sdk.compile_source(src.read_text(encoding='utf8'),source_id=src.name)
        manifest['files'][src.name]=sha(src.read_bytes())
        (out/(name+'.ir')).write_bytes(artifact.canonical_ir.encode())
        if name=='orion':
            (out/'force.js').write_bytes(generate(artifact.canonical_ir).encode())
        for stage in artifact.shaders:
            (out/(stage.name+'.glsl')).write_bytes(stage.glsl_source.encode())
            programs[stage.name]=web(stage.name,stage.glsl_source)
    if set(programs)!=set(SLOTS)|{'sample','flight_force'}:
        raise ValueError('stages')
    (out/'programs.json').write_bytes((json.dumps(programs,indent=2)+'\n').encode())
    for f in out.iterdir():
        manifest['files'][f.name]=sha(f.read_bytes())
    (out/'build.json').write_bytes((json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode())


if __name__=='__main__':
    lower(*map(Path,sys.argv[1:]))
