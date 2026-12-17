"""Import a frozen Earth-centred JPL Horizons encounter from raw JSON responses."""
from pathlib import Path
from datetime import datetime, timedelta
from urllib.parse import urlencode
from math import isfinite,dist,hypot
import hashlib,json,re,sys

ROOT=Path(__file__).resolve().parents[1]
START='2026-04-02 02:02'
END='2026-04-10 23:50'
EXTRA='2026-04-11 05:50'
TARGETS=[('orion',-1024,2,END),('moon',301,12,EXTRA),('sun',10,12,EXTRA)]

def url(obj,minutes,end):
    fields=dict(COMMAND=obj,CENTER='500@399',EPHEM_TYPE='VECTORS',START_TIME=START,
                STOP_TIME=end,STEP_SIZE=f'{minutes} m',REF_PLANE='ECLIPTIC',OUT_UNITS='KM-S',
                VEC_TABLE=2,VEC_CORR='NONE',CSV_FORMAT='YES')
    return 'https://ssd.jpl.nasa.gov/api/horizons.api?'+urlencode(dict(format='json',**{k:f"'{v}'" for k,v in fields.items()}))

if __name__=='__main__' and sys.argv[1:]==['--urls']:
    for name,obj,minutes,end in TARGETS:print(name+'|'+url(obj,minutes,end))
    sys.exit()

def convert(raw_dir):
    series={'start':START,'end':END,'extra':EXTRA}
    records={}
    for name,obj,minutes,end in TARGETS:
        raw=(raw_dir/(name+'.json')).read_bytes()
        text=json.loads(raw)['result']
        head,data=text.split('$$SOE')
        fields=dict(re.findall(r'^([A-Za-z -]+?) *: (.+)$',head,re.M))
        if f'({obj})' not in fields['Target body name'] or '(399)' not in fields['Center body name']:
            raise ValueError(name)
        required=['JDTDB','BODY CENTER','Ecliptic of J2000.0','GEOMETRIC cartesian states','KM-S']
        if not all(s in head for s in required):
            raise ValueError('format')
        values=[]
        for i,line in enumerate(data.split('$$EOE')[0].strip().splitlines()):
            c=line.split(',')
            t=datetime.strptime(c[1].strip(),'A.D. %Y-%b-%d %H:%M:%S.%f')
            row=list(map(float,c[2:8]))
            if t!=datetime.fromisoformat(START)+timedelta(minutes=i*minutes) or len(row)!=6 or not all(map(isfinite,row)):
                raise ValueError((name,i))
            values.append(row)
        if t!=datetime.fromisoformat(end):raise ValueError('endpoint')
        series[name]=values
        records[name]=dict(url=url(obj,minutes,end),sha256=hashlib.sha256(raw).hexdigest(),
            name=fields['Target body name'],center=fields['Center body name'],samples=len(values),minutes=minutes)
    # Trapezoidal displacement residual can also flag rapid genuine motion near Earth.
    series['flags']=[i for i,(a,b) in enumerate(zip(series['orion'],series['orion'][1:]))
        if dist([a[k]+60*(a[k+3]+b[k+3]) for k in range(3)],b[:3])>1.0]
    return series,records

if __name__=='__main__':
    series,records=convert(Path(sys.argv[1]))
    for key,obj in [('artemis',series),('artemis_sources',records)]:
        path=ROOT/'engine'/(key+'.json')
        if '--create' in sys.argv:
            with path.open('xb') as f:
                f.write((json.dumps(obj,indent=2 if key.endswith('sources') else None)+'\n').encode())
        if json.loads(path.read_bytes())!=obj:raise ValueError(key)
    print({k:v['samples'] for k,v in records.items()},len(series['flags']),'flagged intervals')
