"""Body-space triangle packets for the exterior only. No scene dependencies."""
from dataclasses import dataclass
import numpy as np
if __package__:
    from .flight import FPS,dot,mag,unit,project,in_view
    from .storm import Storm,Settings
    from .water import Water
else:
    from flight import FPS,dot,mag,unit,project,in_view
    from storm import Storm,Settings
    from water import Water

@dataclass
class Packet:
    kind:str
    vertices:np.ndarray      # (primitives, points, 3), rig local metres
    faces:np.ndarray         # local topology of one primitive
    alpha:np.ndarray         # per vertex
    ids:np.ndarray           # parent per primitive
    def mesh(self):
        n,m=self.vertices.shape[:2]
        faces=(self.faces[None]+m*np.arange(n,dtype=np.int32)[:,None,None]).reshape(-1,3)
        return self.vertices.reshape(-1,3),faces,self.alpha.ravel(),np.repeat(self.ids,m)
    def keep(self,ok):
        return Packet(self.kind,self.vertices[ok],self.faces,self.alpha[ok],self.ids[ok])

def safe(g,packet):
    # Guard against the tight tip and the nonconvex aft shell. Cull unsafe free fragments;
    # no offsetting into the cockpit. Each packet is independent, no changes to the glass.
    out=packet.vertices
    if not len(out):return packet
    points=out.reshape(-1,3)
    dist=np.concatenate([g.signed_xy(part) for part in np.array_split(points,1+len(points)//12000)])
    ok=~np.any(dist.reshape(out.shape[:2])<.000001,axis=1)
    return packet.keep(ok)

def ring(g,kind,ids,st,radius,alpha,height,direction,ratio=1.,sides=8):
    p,n,k=g.eval(st)
    axis=unit(direction-dot(n,direction)[:,None]*n)
    side=np.cross(n,axis)
    theta=(np.arange(sides)*2*np.pi/sides)[None,:]
    # Small flake-to-flake variations on a real contact patch, no screen-space sprites.
    scale=1 if kind=='bead' else 1+.16*np.sin(theta*3+ids[:,None]*.38)+.095*np.cos(theta*5+ids[:,None]*.8)
    delta=(axis[:,None]*np.cos(theta)[:,:,None]*ratio+side[:,None]*np.sin(theta)[:,:,None])*(radius[:,None]*scale)[...,None]
    edge_st=st[:,None]+g.delta(np.repeat(k,sides),delta.reshape(-1,3),np.repeat(st,sides,axis=0)).reshape(-1,sides,2)
    edge_st=np.clip(edge_st,[.00001,.00001],[65.99999,51.99999])
    ep,en,_=g.eval(edge_st.reshape(-1,2))
    ep=(ep+en*.00036).reshape(-1,sides,3)
    center=p+n*(.00036+height)[:,None]
    fan=np.array([[0,j+1,1+(j+1)%sides] for j in range(sides)],np.int32)
    if kind=='bead':
        # Faceted curved meniscus. Keep a raised shoulder for refraction.
        mid=.35*center[:,None]+.65*ep+.36*height[:,None,None]*n[:,None]
        verts=np.concatenate((center[:,None],mid,ep),axis=1)
        bands=np.array([[j+1,sides+j+1,sides+(j+1)%sides+1] for j in range(sides)]
                      +[[j+1,sides+(j+1)%sides+1,(j+1)%sides+1] for j in range(sides)],np.int32)
        fan=np.vstack((fan,bands))
        opacity=alpha[:,None]*np.r_[1.,np.full(sides,.92),np.full(sides,.57)]
    else:
        verts=np.concatenate((center[:,None],ep),axis=1)
        opacity=alpha[:,None]*np.r_[1.,np.full(sides,.22)]
    return Packet(kind,verts,fan,opacity,ids)

def sheets(w):
    d=w.drops
    g=w.glass
    f=w.frame
    age=(f-d.born)/FPS
    grow=np.clip((age-.006)/.051,.02,1)
    fade=np.clip((d.end-f)/3,0,1)
    r=d.radius*np.sqrt(grow)
    along=np.where((mag(d.v)>.01)[:,None],d.v,np.array([1.,0,0]))
    beads=ring(g,'bead',d.id,d.st,r,.84*grow*fade,r*.68,along,1.08)
    t=w.traces()
    # Trail strips taper in opacity and are re-evaluated from immutable surface coordinates.
    a,na,ka=g.eval(t.a);b,nb,kb=g.eval(t.b)
    da=unit(np.cross(na,b-a))*t.width[:,None]
    db=unit(np.cross(nb,b-a))*t.width[:,None]
    ia=g.delta(ka,da,t.a)
    ib=g.delta(kb,db,t.b)
    uv=np.stack((t.a-ia,t.b-ib,t.b+ib,t.a+ia),axis=1)
    uv=np.clip(uv,[.00001,.00001],[65.99999,51.99999])
    p,n,_=g.eval(uv.reshape(-1,2))
    vertices=(p+n*.00036).reshape(-1,4,3)
    remaining=(t.end-f)/(t.end-t.start)
    strength=.39*np.minimum(1,1.8*remaining)**.85
    trail=Packet('trail',vertices,np.array([[0,1,2],[0,2,3]],np.int32),strength[:,None]*np.array([.85,1.,.87,.68]),t.id)
    return [beads,trail]

def flake_shape(e,age):
    # Local, moving squalls occlude portions of the physical shell.
    melt=.052+.061*e.r[:,15]+.027*e.pulse
    x=np.clip(age/melt,0,1)
    size=(.0017+1.7*e.radius)*(1+.97*e.pulse)*(.85+.35*np.sin(3.14*x))*(1-.24*x)
    alpha=(.74+.17*e.pulse+.068*e.left)*(1-x*x)
    return size,alpha

def streak(kind,ids,points,width,alpha,eye,contact=None):
    count=points.shape[1]
    v=np.gradient(points,axis=1)
    side=unit(np.cross(v,points-eye))
    shape=.18+.82*np.sin(np.linspace(0,np.pi,count))**.65
    offset=side*(width[:,None]*shape)[...,None]
    if contact is not None:
        # The shutter can end exactly at contact. Taper both edges onto the lifted
        # root so the safety test keeps the incoming stroke through touchdown.
        root,normal=contact
        gap=dot(points-root[:,None],normal[:,None])
        offset*=np.minimum(1.,np.maximum(0.,gap)/np.maximum(.000001,np.abs(dot(offset,normal[:,None]))))[:,:,None]
        points=points+.00036*normal[:,None]
    vertices=np.stack((points-offset,points+offset),axis=2).reshape(-1,2*count,3)
    faces=np.array([[i,i+2,i+3] for i in range(0,2*count-2,2)]+[[i,i+3,i+1] for i in range(0,2*count-2,2)],np.int32)
    return Packet(kind,vertices,faces,alpha[:,None]*np.repeat(np.sqrt(shape),2),ids)

def transients(s,f):
    g=s.glass
    eye,Q=s.flight.camera(f)
    # Exposure samples stay on their own side of the collision. Impact is not a new seed.
    e=s.window(f)
    age=(f-e.time)/FPS
    result=[]
    m=(age>=0)&(age<.141)
    a=e.select(m)
    radius,alpha=flake_shape(a,age[m])
    keep=alpha>.004
    a=a.select(keep)
    result.append(ring(g,'impact',a.id,a.st,radius[keep],alpha[keep],radius[keep]*.19,-a.near,1.15,7))
    speed=mag(e.wind)
    # Record the last brief bright segment over the shot-specific shutter.
    shutter=(.255 if s.flight.shot=='03' else .21)/FPS
    start=np.maximum(0.,-age-.5*shutter)
    end=np.minimum(s.extent(e)/speed,-age+.5*shutter)
    m=end>start+.00001
    a=e.select(m)
    lo=start[m];hi=np.minimum(end[m],lo+(.00064+.00095*a.r[:,11]))
    pts=np.stack([s.approach(a,t) for t in np.linspace(hi,lo,6)],axis=1)
    dist=lo*speed[m]
    power=(.19+.25*a.left+.25*a.pulse)*np.minimum(1.,(hi-lo)/.0007)
    power*=np.exp(-dist/.24)*np.clip((s.extent(a)-dist)/.14,0,1)
    result.append(safe(g,streak('arrival',a.id,pts,a.radius,power,eye,(a.p,a.n))))
    for arm in range(3):
        life=.025+.034*e.r[:,12]
        m=(age>0)&(age<life)&(e.r[:,10]<(1.,.5+.31*e.left,.24+.32*e.left)[arm])
        a=e.select(m)
        frac=age[m]/life[m]
        hi=age[m]
        lo=np.maximum(hi-.0052,0.)
        pts=np.stack([s.powder(a,t,arm) for t in np.linspace(lo,hi,4)],axis=1)
        power=(.51+.18*a.left+.16*a.pulse)*(1-frac**1.7)
        result.append(safe(g,streak('powder',a.id,pts,a.radius*(.51+.44*frac),power,eye,(a.p,a.n))))
    return result

class Component:
    def __init__(self,shot,settings=Settings()):
        self.storm=Storm(shot,settings)
        self.water=Water(self.storm)
    def sample(self,frame):
        self.water.advance(frame)
        return transients(self.storm,frame)+sheets(self.water)
