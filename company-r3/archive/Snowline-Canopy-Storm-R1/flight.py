"""Rig kinematics in SI units. R maps body column vectors to world; Q maps camera into body."""
from pathlib import Path
import numpy as np
FPS=30.
CUTS={'03':(241,600),'13':(1633,2082)}
FOCAL=np.array([17.8/36,17.8/36*16/9])
DATA=Path(__file__).with_name('canopy.npz')
def dot(a,b): return (a*b).sum(axis=-1)
def mag(a): return np.sqrt(dot(a,a))
def unit(a): return a/np.maximum(mag(a)[...,None],1.e-14)
def mv(m,v): return np.einsum('...ij,...j->...i',m,v)
def inv(m,v): return np.einsum('...ji,...j->...i',m,v)
def mix(a,f):
    x=np.clip(np.asarray(f),0,len(a)-1)
    i=np.minimum(x.astype(int),len(a)-2)
    return a[i]+(a[i+1]-a[i])*(x-i).reshape(x.shape+(1,)*(a.ndim-1))
def frames(q):
    w,x,y,z=np.moveaxis(unit(q),-1,0)
    return np.stack([1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),
                     2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),
                     2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)],-1).reshape(q.shape[:-1]+(3,3))
def continuous(q):
    v=unit(q)
    v[1:]*=np.cumprod(np.where(dot(v[1:],v[:-1])<0,-1,1))[:,None]
    return v
def derivative(a):return np.gradient(a,axis=0,edge_order=2)*FPS
def project(p,eye,Q):
    x=inv(Q,p-eye)
    depth=-x[...,2]
    return .5+x[...,:2]*FOCAL/np.maximum(depth[...,None],1e-7),depth
def in_view(uv,d):return (d>.012)&(np.abs(uv-.5)<.5).all(-1)

class Flight:
    def __init__(self,shot):
        self.first,self.last=CUTS[shot]
        self.shot=shot
        with np.load(DATA,allow_pickle=False) as d:
            self.pos=d['pos'+shot]
            self.q=continuous(d['quat'+shot])
            self.eye=d['eye'+shot]
            self.view=continuous(d['view'+shot])
            self.axis=unit(d['h']+np.array([0.,0.,-.15]))
        self.U=unit(np.cross(self.axis,[0,0,1]))
        self.V=np.cross(self.axis,self.U)
        self.R=frames(self.q)
        self.Q=frames(self.view)
        self.velocity=derivative(self.pos)
        skew=self.R.transpose(0,2,1)@derivative(self.R)
        skew=(skew-skew.transpose(0,2,1))*.5
        self.omega=skew[:,[2,0,1],[1,2,0]]
    def weather(self,f,speed=31.):
        # Ensemble reference: SL06 rate table. Mean band and unit gust gain, no seed spin.
        t=(np.rint(np.asarray(f))-1.)/FPS
        pulse=np.zeros_like(t)
        for c in (.85,2.25,3.75,5.15):
            x=np.clip((t%6-c+.116)/.232,0,1)
            pulse+=4*x*(1-x)
        a=3.65*(t-6.25)
        du=7.4825*np.cos(a)+4.928*np.cos(6.4*t)
        dv=9.563*np.cos(a-1.05)-2.86*np.sin(5.2*t)
        return (speed+(46.-speed)*pulse)[...,None]*self.axis+du[...,None]*self.U+dv[...,None]*self.V
    def air(self,f,speed=31.,scale=1.):
        t=np.asarray(f)-self.first
        R=frames(mix(self.q,t))
        return inv(R,self.weather(f,speed)-scale*mix(self.velocity,t)),mix(self.omega,t),inv(R,np.array([0.,0.,-9.80665]))
    def at(self,f,p,speed=31.,scale=1.):
        u,w,g=self.air(f,speed,scale)
        return u-np.cross(w,p)
    def camera(self,f):
        t=np.asarray(f)-self.first
        return mix(self.eye,t),frames(mix(self.view,t))
