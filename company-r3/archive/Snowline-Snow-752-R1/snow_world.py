import math
import numpy as np
F=752
FOCAL=1280*42/36
TARGET=np.array([0.,0.,235.])
ANGLES=[0,-45,45]
TAGS=['E','SE','NE']
SEED=7522912
def unit(p):
    return p/np.maximum(np.linalg.norm(p,axis=-1,keepdims=True),1e-9)
def pose(angle):
    a=np.deg2rad(angle)
    radial=np.array([np.cos(a),np.sin(a),0.])
    return TARGET+400*radial,np.stack([[-np.sin(a),np.cos(a),0.],[0.,0.,1.],radial],1)
def project(p,angle):
    eye,basis=pose(angle)
    x,y,z=((p-eye)@basis).T
    return np.stack([640-FOCAL*x/z,360+FOCAL*y/z,-z],1)
def inside(p,m=0):
    x,y,d=p.T
    return (x>=-m)&(x<1280+m)&(y>=-m)&(y<720+m)&(d>1.)
def weather(f):
    t=(f-1.)/30.; cycles=np.floor(t/6.); local=t-6.*cycles
    area=cycles*(4*.116*4/3); gust=np.zeros_like(t)
    for c in (.85,2.25,3.75,5.15):
        x=np.clip((local-c+.116)/.232,0,1)
        area+=.116*4/3*x*x*(3-2*x);gust+=4*x*(1-x)
    a=3.65*(t-6.25)
    return (np.stack([area,2.05*np.sin(a)+.77*np.sin(6.4*t),2.62*np.sin(a-1.05)+.55*np.cos(5.2*t)],1),
            np.stack([gust,7.4825*np.cos(a)+4.928*np.cos(6.4*t),9.563*np.cos(a-1.05)-2.86*np.sin(5.2*t)],1))
def field():
    rng=np.random.default_rng(SEED)
    # Fixed world annuli about the tower. Only positions in metres, no camera inputs.
    sectors=[]
    for j,(lo,hi,n,sector) in enumerate([(4,14,57500,72),(14,42,156000,72),(42,110,90500,72),(110,250,7200,72),(250,400,2450,180)]):
        d=400-np.sqrt(rng.uniform((400-hi)**2,(400-lo)**2,n))
        theta=rng.uniform(-np.deg2rad(sector),np.deg2rad(sector),n)
        xy=(400-d)*np.array([np.cos(theta),np.sin(theta)])
        z=rng.uniform(-1,1,n)*(.35*d+1)
        sectors.append(np.stack([*xy,z+235,np.full(n,j),d],1))
    data=np.concatenate(sectors);n=len(data);p=data[:,:3].copy();d=data[:,4];band=data[:,3].astype('i')
    axis=unit(np.array([math.cos(math.radians(-75)),math.sin(math.radians(-75)),-.15]))
    U=unit(np.cross(axis,[0.,0.,1.]));V=np.cross(axis,U)
    sec=(F-1)/30.; k=weather(np.array([F],float))[1][0]
    a,b,c=p@axis,p@U,p@V
    seed=rng.random(n);speed=rng.integers(12,20,n)*2.
    lateral=.095*np.sin(.051*b+.023*a+sec)+rng.uniform(-.065,.065,n)
    lift=.098*np.sin(.052*c-.035*a+1.9*sec)+rng.uniform(-.072,.072,n)
    stream=unit(axis+lateral[:,None]*U+lift[:,None]*V)
    env=.46+.29*np.sin(.71*b+.3*c)+.25*np.cos(.53*c-.23*b)
    rr=np.clip((seed-.75)/.24,0,1);rare=rr*rr*(3.-2.*rr)
    amp=(.041+.11*env)*(.39+seed*.45)+rare*(.14+.26*env)
    phi=math.tau*np.mod(seed*17.61803398875+.347,1.)
    u=(np.cos(phi)[:,None]*U+np.sin(phi)[:,None]*V)*(1.21*amp[:,None]);v=np.cross(axis,u)*.91
    q=1.19*a+.54*b+.82*c-2.47*sec;r=.72*a+.75*b-.425*c+1.75*sec
    gain=.85+.27*np.sin(.047*a+.062*c)+.14*rng.random(n)
    s=speed+(46.-speed)*k[0]
    p+=u*np.sin(q)[:,None]+v*np.sin(r)[:,None]
    vel=stream*s[:,None]+(k[1]*U+k[2]*V)*gain[:,None]+u*(np.cos(q)*(1.19*s-2.47))[:,None]+v*(np.cos(r)*(.72*s+1.75))[:,None]
    # Apparent snow aggregates use world radii and a common distribution of exposure times.
    width=(.0030+.00048*d**.96)*(.57+1.07*rng.random(n)**1.5)
    expo=.0013+.0051*rng.random(n)**1.5
    alpha=np.clip((.46+.37*rng.random(n))*(.97-.20*(d<15)),.14,.85)
    return dict(p=p,vel=vel,width=width,expo=expo,alpha=alpha,band=band,id=np.arange(752000001,752000001+n,dtype='i'),key=rng.random(n))
if __name__=='__main__':
    f=field()
    for angle in ANGLES:
        z=project(f['p'],angle);m=inside(z)
        print(angle,m.sum(),np.bincount(f['band'][m]),np.histogram(z[m,2],[0,15,42,110,250,400,1000])[0],np.percentile(FOCAL*f['width'][m]/z[m,2],[5,50,95]))
    print('wind',weather(np.array([F],float))[1],np.mean(f['vel'],axis=0))