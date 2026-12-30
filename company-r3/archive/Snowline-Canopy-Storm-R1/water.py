"""Coalescing drops on the body mesh. All time arguments use absolute frames."""
from dataclasses import dataclass,fields
from collections import deque
import numpy as np
if __package__:
    from .flight import FPS,mag,dot,unit
else:
    from flight import FPS,mag,dot,unit
try:
    from scipy.spatial import cKDTree
except ImportError:
    cKDTree=None

def neighbours(p,reach):
    if cKDTree is not None:
        return cKDTree(p).query_pairs(reach,output_type='ndarray')
    # Standalone fallback for a NumPy-only DCC. Same pairs, same final sort.
    cells={};pairs=[]
    delta=np.array(np.meshgrid(*([[-1,0,1]]*3))).reshape(3,-1).T
    for i,q in enumerate(np.floor(p/reach).astype(int)):
        for key in map(tuple,q+delta):
            for j in cells.get(key,()):
                if np.dot(p[i]-p[j],p[i]-p[j])<=reach*reach:pairs.append((j,i))
        cells.setdefault(tuple(q),[]).append(i)
    return np.asarray(pairs,dtype=int).reshape(-1,2)

@dataclass
class Drops:
    id:np.ndarray
    born:np.ndarray
    st:np.ndarray
    v:np.ndarray
    volume:np.ndarray
    pin:np.ndarray
    end:np.ndarray
    count:np.ndarray
    def take(self,mask):
        return Drops(*(v[mask] for v in vars(self).values()))
    def add(self,b):
        for name,x in vars(self).items():
            setattr(self,name,np.concatenate([x,getattr(b,name)]))
    @property
    def radius(self):return np.cbrt(self.volume)
    def __len__(self):return len(self.id)

@dataclass
class Traces:
    id:np.ndarray
    start:np.ndarray
    end:np.ndarray
    a:np.ndarray
    b:np.ndarray
    width:np.ndarray
    def take(self,m):return Traces(*(x[m] for x in vars(self).values()))
    @staticmethod
    def join(seq):
        return Traces(*(np.concatenate(x) for x in zip(*(vars(v).values() for v in seq))))

def make_drops(e,flight,scale):
    r=(.00123+.85*e.radius)*(.88+.39*e.r[:,10])*(1.+.025*e.left)
    pin=.65+.76*e.r[:,11]
    wind=flight.at(e.time,e.p,scale=scale)
    vt=wind-dot(wind,e.n)[:,None]*e.n
    dry=(.38+.25*e.r[:,14])*(.87+.13*pin)/(1.+.38*(mag(vt)/210.-1.)+.22*(mag(wind)/210.-1.))
    return Drops(e.id,e.time,e.st.copy(),e.p*0,r**3,pin,e.time+FPS*dry,np.ones(len(e),dtype=np.int32))

def slip(wind,G,n,r,pin,count,age):
    tangent=wind-dot(wind,n)[:,None]*n
    gravity=G-dot(G,n)[:,None]*n
    # Reduced-order film model, not an airspeed copy. Shear ~ |U| |Ut|;
    # radius and coalescence lower the sliding threshold. Saturated mobility.
    shear=mag(wind)*mag(tangent)/210.**2
    threshold=.105*pin*np.clip(.0031/r,.35,2.)/np.sqrt(count)
    release=np.maximum(0,shear-threshold)
    mobility=(.78+.24*np.clip(r/.0033,.3,2.0))*(1+.13*np.log(count))/pin
    u=unit(tangent)*(.89*mobility*np.tanh(1.06*release))[:,None]
    u+=.013*gravity*(.4+.6*np.minimum(release,1.))[:,None]/pin[:,None]
    return u*(1-np.exp(-np.maximum(0,age)/.042))[:,None],shear

class Water:
    substeps=4
    preroll=34
    def __init__(self,storm):
        self.storm=storm
        self.glass=storm.glass
        self.frame=None
        self.history=deque()
        self.drops=None
        self.merges=0
        self.mass_error=0.
        self.exits=0
        self.last_pairs=[]
    def coalesce(self,f):
        d=self.drops
        p=self.glass.eval(d.st)[0]
        r=d.radius
        pairs=neighbours(p,min(.024,2*r.max()))
        if len(pairs)==0:return
        a,b=pairs.T
        dist=mag(p[a]-p[b])
        ok=(dist<.94*(r[a]+r[b]))&(np.maximum(d.born[a],d.born[b])<f-.33)
        if not ok.any():return
        a,b=a[ok],b[ok]
        order=np.lexsort((b,a,dist[ok]))
        # One merge per bead per frame, closest first. Keep the larger bead's ID.
        busy=set();links=[]
        for i,j in zip(a[order],b[order]):
            if i in busy or j in busy:continue
            busy.update((i,j))
            links.append((i,j) if r[i]>=r[j] else (j,i))
        i,j=np.array(links).T
        mass=d.volume.sum()
        total=d.volume[i]+d.volume[j]
        w=d.volume[j]/total
        # Anchor the survivor, carry momentum and volume, keep both old trails.
        d.v[i]+=(d.v[j]-d.v[i])*w[:,None]
        d.pin[i]=np.maximum(.57,(d.pin[i]+(d.pin[j]-d.pin[i])*w)*.91)
        d.count[i]+=d.count[j]
        d.volume[i]=total
        d.end[i]=np.minimum(np.maximum(d.end[i],d.end[j])+1.55,d.born[i]+25)
        self.last_pairs=list(zip(d.id[i].tolist(),d.id[j].tolist()))
        keep=np.ones(len(p),bool);keep[j]=False
        self.drops=d.take(keep)
        self.mass_error=max(self.mass_error,abs(self.drops.volume.sum()/mass-1))
        self.merges+=len(i)
    def step(self,f):
        s=self.storm
        e=s.events(f)
        new=make_drops(e.select(e.wet),s.flight,s.cfg.speed_scale)
        if self.drops is None:self.drops=new
        else:self.drops.add(new)
        self.last_pairs=[]
        pieces=[]
        for step in range(self.substeps):
            t=f-1.+(step+1)/self.substeps
            d=self.drops
            if not len(d):continue
            dt=np.clip(t-d.born,0,1./self.substeps)/FPS
            age=(t-d.born)/FPS-.5*dt
            u,w,G=s.flight.air(t-.5/self.substeps,scale=s.cfg.speed_scale)
            p,n,k=self.glass.eval(d.st)
            wind=u-np.cross(w,p)
            target,shear=slip(wind,G,n,d.radius,d.pin,d.count,age)
            d.v+=(target-d.v)*(-np.expm1(-dt/.024))[:,None]
            d.v-=dot(d.v,n)[:,None]*n
            st=d.st+self.glass.delta(k,d.v*dt[:,None],d.st)
            inside=(st>0).all(1)&(st<[66.,52.]).all(1)
            self.exits+=int((~inside).sum())
            active=inside&(d.end>t)
            moving=(dt>0)&active&(age>.014)&(mag(d.v)>.014)
            # Trail adhesion and drying vary with local slip, shear and merged volume.
            width=(.00043+.32*d.radius)*np.minimum(1.,np.maximum(0,age)/.07)
            dry=np.clip((.146+.050*d.pin+.019*np.log(d.count))/(.62+.37*shear+.22*mag(d.v)),.055,.38)
            pieces.append(Traces(d.id[moving],np.full(moving.sum(),t),(t+FPS*dry)[moving],
                                 d.st[moving],st[moving],width[moving]))
            d.st=st
            self.drops=d.take(active)
        if len(self.drops):self.coalesce(f)
        self.frame=f
        if pieces:self.history.append(Traces.join(pieces))
        while self.history and np.max(self.history[0].end,initial=0.)<=f:self.history.popleft()
    def advance(self,f):
        if int(f)!=f or not self.storm.first<=f<=self.storm.last:raise ValueError('integer frame outside cockpit cut')
        if self.frame is None or self.frame>f:
            self.__init__(self.storm)
            # Replay from this shot's own preroll for deterministic arbitrary seeks.
            self.frame=self.storm.first-self.preroll-1
        for j in range(self.frame+1,int(f)+1):self.step(j)
        return self.drops
    def traces(self):
        f=self.frame
        if not self.history:
            z=np.empty(0);return Traces(z.astype('i8'),z,z,z.reshape(0,2),z.reshape(0,2),z)
        all_t=Traces.join(self.history)
        return all_t.take(all_t.end>f)
