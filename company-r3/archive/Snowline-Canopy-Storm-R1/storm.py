"""Deterministic body-space microstorm. No scene state, images, handlers or external jobs."""
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
if __package__:
    from .flight import FPS,Flight,project,unit,mag,dot
    from .surface import Glass
else:
    from flight import FPS,Flight,project,unit,mag,dot
    from surface import Glass

@dataclass(frozen=True)
class Settings:
    left_extra:float=.25          # requested mean excess across the two view halves
    right_rate:float=138.        # baseline impacts / m² / frame
    oblique:float=1.             # 0 for no local right/down direction art control
    wet_fraction:float=.096
    speed_scale:float=1.         # controlled numerical experiments only
    seed:int=292903
    def __post_init__(self):
        if not (0<=self.left_extra<=.5 and 0<=self.oblique<=1 and 1<=self.right_rate<600 and 0<=self.wet_fraction<=1 and 0<self.speed_scale<=3):raise ValueError('storm settings')

@dataclass
class Events:
    id:np.ndarray
    time:np.ndarray
    st:np.ndarray
    p:np.ndarray
    n:np.ndarray
    wind:np.ndarray
    far:np.ndarray
    near:np.ndarray
    radius:np.ndarray
    pulse:np.ndarray
    wet:np.ndarray
    r:np.ndarray
    left:np.ndarray
    def select(self,i):
        return type(self)(*(x[i] for x in vars(self).values()))
    def __len__(self):return len(self.id)
    @staticmethod
    def join(groups):
        return Events(*(np.concatenate(v) for v in zip(*(vars(g).values() for g in groups))))

class Storm:
    def __init__(self,shot,settings=Settings()):
        self.flight=Flight(shot)
        self.glass=Glass()
        self.cfg=settings
        self.first,self.last=self.flight.first,self.flight.last
        self.events=lru_cache(9)(self._events)
    def _events(self,f):
        # Bin (f-1,f]. A stratified proposal covers the entire physical surface every frame.
        f=int(f)
        cfg=self.cfg
        g=self.glass
        rng=np.random.default_rng(np.random.SeedSequence([cfg.seed,f,int(self.flight.shot)]))
        m=int(np.ceil(g.total*cfg.right_rate*1.92))
        a=rng.random((m,16))
        st=g.sample((np.arange(m)+a[:,0])/m,a[:,1],a[:,2])
        p,n,k=g.eval(st)
        time=f-a[:,3]
        eye,Q=self.flight.camera(time)
        ray=unit(p-eye)
        right,up=Q[:,:,0],Q[:,:,1]
        # Smooth signed lateral angle. Camera at birth only. Never re-weight an existing ID.
        left=.5-.5*np.tanh(dot(ray,right)/.135)
        wind=self.flight.at(time,p,24.+2*np.floor(8*a[:,4]),cfg.speed_scale)
        speed=mag(wind)
        raw=-unit(wind)
        incidence=dot(raw,n)
        # A dense, art-directed collection floor even in separated flow, not ballistic flux.
        # Pulses fluctuate in BODY coordinates, with no vertical density ramp.
        s=(time-1)/FPS
        wave=np.sin(7.*p[:,0]+12.*p[:,1]+5.*s)+.66*np.sin(16.*p[:,0]-9.*p[:,1]-17.*s+.7)
        pulse=np.clip((wave-.52)/1.07,0,1)**1.7
        rate=(1.+cfg.left_extra*(1.24*left-.12))*(1+.072*wave)
        rate*=1.+.028*np.tanh((speed-207.)/40.)+.018*(incidence-.35)
        prob=g.total*cfg.right_rate*rate/m
        if prob.max()>1:raise ArithmeticError('proposal envelope')
        keep=a[:,5]<prob
        # Last local segment aims diagonally toward pilot-right. The ray bounds perspective
        # reversal. This control is intentionally separate from wind and NEVER drives water.
        side=.18+.22*a[:,6]
        tilt=.075+.17*a[:,7]
        bend=-side[:,None]*right+tilt[:,None]*up
        angle=dot(ray,n)
        bound=np.minimum(1.,np.maximum(0.,angle-.115)/np.maximum(.0001,-dot(n,bend)))
        artistic=unit(ray+bend*bound[:,None])
        def exterior(u,minimum):
            return unit(u+np.maximum(minimum-dot(u,n),0.)[:,None]*n)
        # Only leeward/grazing paths need this exterior approach proxy. A straight far
        # extension is clipped for those contacts. Store the raw wind separately.
        far=exterior(raw,.12)
        near=exterior(unit((1-cfg.oblique)*far+cfg.oblique*artistic),.11)
        radius=np.clip(.00235*np.sqrt(-np.log(np.maximum(a[:,8],1e-10))),.00082,.0056)
        radius*=1+.23*pulse+.045*(left-.5)
        wet=a[:,9]<cfg.wet_fraction*(1.+cfg.left_extra*.32*left)
        uid=f*100000+np.arange(m,dtype=np.int64)
        return Events(uid,time,st,p,n,wind,far,near,radius,pulse,wet,a,left).select(keep)
    def window(self,f):
        # 10.3 m from contact max. Fixed kinematic endpoint extension is used at cuts.
        groups=[self.events(i) for i in range(int(np.floor(f))-4,int(np.floor(f))+5)]
        return Events.join(groups)
    def approach(self,e,seconds):
        # Reverse arc parameter d, analytic integral of an exponential local turn.
        d=np.maximum(seconds,0)*mag(e.wind)
        reach=.76+.45*e.r[:,10]
        s=-reach*np.expm1(-d/reach)
        return e.p+d[:,None]*e.far+s[:,None]*(e.near-e.far)
    def extent(self,e):
        # Local re-entrained particles do not acquire a fictitious 10 m upwind history.
        c=dot(-unit(e.wind),e.n)
        return .24+10.06*np.clip((c-.025)/.22,0,1)**2
    def powder(self,e,seconds,arm):
        # Contact time and root belong to the parent ID. Branches decelerate and spread.
        tau=seconds/(.025+.034*e.r[:,12])
        w=np.clip(tau,0,1)
        phase=6.283185*e.r[:,13]+arm*2.39996
        direction=unit(-e.near+dot(e.near,e.n)[:,None]*e.n)
        aside=np.cross(e.n,direction)
        spread=(1-np.exp(-3.45*w))*(.011+.032*e.r[:,11])*(1+.19*e.left)
        dx=spread*(.61+.66*np.cos(phase))
        dy=spread*(.85*np.sin(phase))
        dz=spread*(.69+.25*np.sin(phase*3))*(1.-.43*w)
        return e.p+direction*dx[:,None]+aside*dy[:,None]+e.n*dz[:,None]
