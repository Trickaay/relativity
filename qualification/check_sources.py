"""Verify a geometric, body-centred replay from saved JPL Horizons API replies."""
from pathlib import Path
from datetime import datetime, timedelta
from math import dist, isfinite, hypot
import json,hashlib,re
import sys

ROOT=Path(__file__).resolve().parents[1]
RAW=Path(sys.argv[1])


windows=[
('Artemis II',-1024,301,'2026-04-06 17:00','2026-04-07 05:00'),
('Juno',-61,599,'2016-08-27 10:00','2016-08-27 14:00'),
('Cassini',-82,699,'2004-07-01 00:00','2004-07-01 08:00'),
('Voyager 2',-32,899,'1989-08-24 23:00','1989-08-25 09:00')]

def fetch(obj,center,start,end,step,file):
    from urllib.parse import urlencode
    base='https://ssd.jpl.nasa.gov/api/horizons.api?'
    args=dict(COMMAND=obj,CENTER='500@'+str(center),EPHEM_TYPE='VECTORS',START_TIME=start,
              STOP_TIME=end,STEP_SIZE=step,REF_PLANE='ECLIPTIC',OUT_UNITS='KM-S',
              VEC_TABLE=2,VEC_CORR='NONE',CSV_FORMAT='YES')
    return base+urlencode(dict(format='json',**{k:f"'{v}'" for k,v in args.items()}))

def series(title,obj,center,start,stop,dt):
    file=RAW/f'{center}_{obj}.json'
    url=fetch(obj,center,start,stop,f'{dt} m',file)
    raw=file.read_bytes()
    text=json.loads(raw)['result']
    head,tail=text.split('$$SOE')
    lines=tail.split('$$EOE')[0].strip().splitlines()
    fields=dict(re.findall(r'^([A-Za-z -]+?) *: (.+)$',head,re.M))
    target=fields['Target body name']
    assert title in target and f'({obj})' in target and f'({center})' in fields['Center body name']
    for k,v in [('Center-site name','BODY CENTER'),('Reference frame','Ecliptic of J2000.0'),
                ('Output type','GEOMETRIC cartesian states'),('Output units','KM-S')]:
        assert fields[k].strip()==v
    assert 'JDTDB' in head
    data=[]
    for i,line in enumerate(lines):
        cells=line.split(',')
        t=datetime.strptime(cells[1].strip(),'A.D. %Y-%b-%d %H:%M:%S.%f')
        assert t==datetime.fromisoformat(start)+timedelta(minutes=i*dt)
        row=list(map(float,cells[2:8]))
        assert len(row)==6 and all(map(isfinite,row))
        data.append(row)
    assert t==datetime.fromisoformat(stop)
    err=max(dist(b[:3],[(a[k]+c[k])/2+dt*15*(a[k+3]-c[k+3]) for k in range(3)])
            for a,b,c in zip(data,data[1:],data[2:]))
    return data,dict(url=url,sha256=hashlib.sha256(raw).hexdigest(),target=target,
        center=fields['Center body name'],samples=len(data),minutes=dt,midpointMaxKm=err)

out=[]; sources=[]
for (title,cmd,center,start,end),id in zip(windows,[9,5,6,8]):
    orbit,o=series(title,cmd,center,start,end,2)
    sun,s=series('Sun',10,center,start,end,30)
    nearest=min(range(len(orbit)),key=lambda i:hypot(*orbit[i][:3]))
    print(title,nearest,o['midpointMaxKm'],s['midpointMaxKm'])
    out.append(dict(title=title,id=id,start=start,end=end,nearest=nearest,orbit=orbit,sun=sun))
    sources.append(dict(title=title,craft=o,sun=s))
for name,val in [('encounters',out),('sources',sources)]:
    p=(ROOT/'engine')/(name+'.json')
    if json.loads(p.read_bytes())!=val: raise ValueError(p)
