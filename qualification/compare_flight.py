"""Independent fifth-order Dormand-Prince coast in km and seconds. No JS runtime."""
from pathlib import Path
import json,math,sys

ROOT=Path(__file__).resolve().parents[1]
data=json.loads((ROOT/'engine/artemis.json').read_bytes())
earth,moon,sun=398600.435507,4902.800118,132712440041.279419


def at(track,time,step=720):
    i=min(int(time//step),len(track)-2)
    u=time/step-i
    a,b=track[i:i+2]
    return [a[j]*(1+2*u)*(1-u)**2 + b[j]*u*u*(3-2*u)
            +step*(u*(1-u)**2*a[j+3]-u*u*(1-u)*b[j+3]) for j in range(3)]


def acceleration(t,p):
    out=[-earth*x/math.hypot(*p)**3 for x in p]
    for name,gm in [('moon',moon),('sun',sun)]:
        q=at(data[name],t)
        d=[x-y for x,y in zip(q,p)]
        f,g=gm/math.hypot(*d)**3,gm/math.hypot(*q)**3
        out=[v+f*x-g*y for v,x,y in zip(out,d,q)]
    return out


def coast(start,end,state):
    # Butcher tableau for the fifth order estimate, evaluated at fixed 12 s steps.
    table=[(0,[]),(1/5,[1/5]),(3/10,[3/40,9/40]),(4/5,[44/45,-56/15,32/9]),
           (8/9,[19372/6561,-25360/2187,64448/6561,-212/729]),
           (1,[9017/3168,-355/33,46732/5247,49/176,-5103/18656]),
           (1,[35/384,0,500/1113,125/192,-2187/6784,11/84])]
    t=start
    while t<end:
        h=min(12.,end-t)
        k=[]
        for c,row in table:
            x=[state[j]+h*sum(v*a[j] for a,v in zip(k,row)) for j in range(6)]
            if len(row)<6:k.append(x[3:]+acceleration(t+c*h,x[:3]))
        state=x
        t+=h
    return state


def check(ok,name):
    if not ok:raise ValueError(name)


def validate(browser):
    errors=[]
    for item in browser['probes']:
        t=item['t']
        source=data['orion'][int(t/120)]
        expected=acceleration(t,source[:3])
        residual=math.dist(expected,item['gpu'])/math.hypot(*expected)
        check(residual<.0001,'GPU acceleration')
        check(math.dist(expected,item['wide'])/math.hypot(*expected)<1e-10,'wide acceleration')
        errors.append(residual)
    check(len(errors)>=10,'probe count')
    results=[]
    for case in browser['coasts']:
        ref=coast(case['t'],case['end'],case['initial'])
        error=math.dist(ref[:3],case['final'][:3])
        velocity=math.dist(ref[3:],case['final'][3:])
        limit=.01 if case['end']-case['t']<=21600 else 1.
        check(error<limit and velocity<1e-5,'coast comparison')
        results.append(dict(t=case['t'],end=case['end'],positionKm=error,velocityKmS=velocity))
    check(any(c['end']-c['t']==259200 for c in results),'72 hour case')
    return dict(maxRelativeForceError=max(errors),coasts=results)


if __name__=='__main__':
    result=json.loads(Path(sys.argv[1]).read_bytes())
    verified=validate(result)
    result['probes'][0]['gpu']=[0.,0.,0.]
    try:validate(result)
    except ValueError as error:
        if str(error)!='GPU acceleration':raise
        verified['mutationRejected']=True
    else:raise ValueError('missing rejection')
    print(json.dumps(verified,indent=2))
