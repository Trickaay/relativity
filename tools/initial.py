"""Approximate J2000 ecliptic starting state. AU, day, solar GM ratios."""
from pathlib import Path
import math,csv

ROOT=Path(__file__).resolve().parents[1]
AU=149597870.7
MU=[132712440041.279419,22031.868551,324858.592,398600.435507,42828.375816,
    126712764.1,37940584.8418,5794556.4,6836527.10058,4902.800118]
G=MU[0]*86400**2/AU**3
NAMES='Sun Mercury Venus Earth Mars Jupiter Saturn Uranus Neptune Moon'.split()
RADIUS=[696000,2441,6052,6378,3396,71492,60268,25559,24764,1737]
DT=.25
EPS2=1.e-12


def rotate(v,w,i,o):
    def rz(x,y,a):
        return x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a)
    x,y=rz(*v,w)
    a,b=rz(x,y*math.cos(i),o)
    return [a,b,y*math.sin(i)]


def data():
    with (ROOT/'engine/elements.csv').open() as f:
        elements=list(csv.reader(f))[::2]
    bodies=[[0.,0.,0.,1.]]
    vel=[[0.,0.,0.,0.]]
    paths=[[]]
    for j,row in enumerate(elements,1):
        a,e=map(float,row[:2])
        i,l,p,node=map(math.radians,map(float,row[2:]))
        def xyz(x,y):
            return rotate((a*x,a*y*math.sqrt(1-e*e)),p-node,i,node)
        E=l-p
        for _ in range(12):
            E-=(E-e*math.sin(E)-l+p)/(1-e*math.cos(E))
        mass=MU[j]/MU[0]
        mu=mass+(MU[9]/MU[0] if j==3 else 0)
        rate=math.sqrt(G*(1+mu)/a**3)/(1-e*math.cos(E))
        bodies.append(xyz(math.cos(E)-e,math.sin(E))+[mass])
        vel.append(xyz(-math.sin(E)*rate,math.cos(E)*rate)+[float(j)])
        paths.append([[round(q,8) for q in xyz(math.cos(u/96*math.pi)-e,math.sin(u/96*math.pi))]
                      for u in range(193)])
    # Split the Earth-Moon barycentre with an illustrative circular lunar phase.
    r=384400/AU
    speed=math.sqrt(G*(MU[3]+MU[9])/MU[0]/r)
    for arr,delta,w in ((bodies,[r,0,0],MU[9]/MU[0]),(vel,[0,speed,0],9.)):
        for i in range(3):
            arr[3][i]-=delta[i]*MU[9]/(MU[3]+MU[9])
        arr.append([arr[3][i]+delta[i] for i in range(3)]+[w])
        for i in range(3):
            centre=sum(v[i]*mass for v,mass in zip(arr,MU))/sum(MU)
            for v in arr:
                v[i]-=centre
    return dict(names=NAMES,radii=RADIUS,bodies=bodies,vel=vel,paths=paths,eps2=EPS2,g=G,dt=DT,au=AU)
