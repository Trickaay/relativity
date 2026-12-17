"""Assemble a self-contained browser demo with no network access."""
from pathlib import Path
from initial import data
import json,hashlib

ROOT=Path(__file__).resolve().parents[1]


def build():
    src=(ROOT/'view.html').read_text(encoding='utf8')
    files=['transfer.js','tools/flight_host.py','engine/orion.rfrk','engine/artemis.json','engine/artemis_sources.json','engine/gravity.rfrk','engine/material.rfrk','engine/elements.csv','engine/land.b64',
           'engine/encounters.json','engine/sources.json','sky.glsl','body.glsl','sim.js','view.html','tools/initial.py','tools/lower.py','tools/bundle.py']
    gen=ROOT/'engine/generated'
    manifest=json.loads((gen/'build.json').read_bytes())
    for key,h in manifest['files'].items():
        p=ROOT/'engine'/key if key.endswith('.rfrk') else gen/key
        if hashlib.sha256(p.read_bytes()).hexdigest()!=h:
            raise ValueError(key)
    d=data()
    d.update(artemis=json.loads((ROOT/'engine/artemis.json').read_bytes()),encounters=json.loads((ROOT/'engine/encounters.json').read_bytes()),kernels=json.loads((gen/'programs.json').read_bytes()),land=(ROOT/'engine/land.b64').read_text().strip(),
             sky=(ROOT/'sky.glsl').read_text(),body=(ROOT/'body.glsl').read_text(),build=manifest,
             source=(ROOT/'engine/gravity.rfrk').read_text(encoding='utf8'))
    js='\n'.join(p.read_text(encoding='utf8') for p in (gen/'force.js',ROOT/'transfer.js',ROOT/'sim.js'))
    page=src.replace('__STATE__',json.dumps(d,separators=(',',':'))).replace('__SIM__',js)
    (ROOT/'index.html').write_bytes(page.encode())
    files+=['engine/generated/'+p.name for p in gen.iterdir() if p.is_file()]+['index.html']
    checks={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in sorted(files)}
    (ROOT/'RELEASE.json').write_bytes((json.dumps(checks,indent=2)+'\n').encode())
    print(checks['index.html'])


if __name__=='__main__':build()
