"""Static capillary beads on the pilot-facing optical surface. Metres in HUD space."""
import json
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bridge import ROOT,check,host

GAP=.000135
SECTORS=24
RINGS=8
CENTER=1.224
# Millimetres in the physical plane. Primary beads and nearby smaller satellites.
SEEDS=[
 (10,8,3.85), (16,14,1.30), (-16,24,2.72), (-23,22,1.06), (-8,-11,1.67),
 (30,-19,3.24), (25,-25,1.02),(-28,-28,2.25), (1,30,1.18),
 (46,48,3.68),(48,40,1.66),(-59,-2,3.25),(-54,-8,1.08), (53,-44,2.33),
 (-42,62,2.68), (9,-55,3.38),(-89,73,3.40), (77,-77,2.95),
 (105,16,2.13),(-69,-66,3.26),(17,98,2.63)]
CLOUDS=[(17,9,25,29),(-42,41,22,20),(44,-56,19,25),(-70,-37,36,26),
        (-97,72,15,22),(92,38,20,39),(10,98,32,14)]
def mesh_data(me):
    v,f=host.mesh_arrays(me)
    a=np.empty(len(me.polygons),'i4')
    me.polygons.foreach_get('material_index',a)
    j=np.empty(len(me.loop_triangles),'i4')
    me.loop_triangles.foreach_get('polygon_index',j)
    t=v[f]
    n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    front=f[(a[j]==0)&(n[:,0]<0)]
    check(len(v)==8450 and len(front)==8192 and np.count_nonzero(a[j]==0)==16384,'HUD topology')
    return v,front,f[a[j]!=0]

def bvh(v,f):
    return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)

def layout():
    # Frozen local positions of R1 through-rays, not screen coordinates. Never recompute per view.
    sites=np.array(json.loads((ROOT/'aperture.json').read_text('utf8')))
    check(sites.ndim==2 and sites.shape[1]==5 and len(sites)>50 and np.isfinite(sites).all(),'R1 guards')
    # Include even the lowest-opacity traced events.
    avoid=(sites[:,1:3]-[0.,CENTER])*1000
    rng=np.random.default_rng(277103)
    drops=[]
    def add(y,z,r):
        k=rng.uniform(.96,1.28)
        limit=r*max(k,1)*1.14
        if abs(y)+limit>122 or abs(z)+limit>106 or np.hypot(y/138,z/128)>1.01:return False
        if np.min(np.linalg.norm(avoid-[y,z],axis=1)-.72*sites[:,3])<limit+1.45:return False
        if any(np.hypot(y-a,z-b)<limit+rr*max(1,h)*1.14+.86 for a,b,rr,h,*_ in drops):return False
        drops.append((y,z,r,k,rng.normal(0,.34),rng.uniform(0,6.283),rng.uniform(.51,.77)))
        return True
    for y,z,r in SEEDS:
        for j in range(60):
            if add(*(np.array([y,z])+(rng.normal(size=2)*min(j,8) if j else 0)),r):break
    for j in range(800):
        if len(drops)>=106:break
        if rng.random()<.50:
            y,z,u,w=CLOUDS[rng.integers(len(CLOUDS))]
            y,z=rng.normal((y,z),(u,w))
        else:y,z=rng.uniform([-120,-105],[120,105])
        add(y,z,.79+1.96*rng.random()**2.4)
    return drops

def generate(me):
    v,f,rim=mesh_data(me)
    surface=bvh(v,f)
    drops=layout()
    check(len(drops)==106,'site count')
    points=[];tri=[];back=[];normals=[];heights=[];ids=[]
    def anchor(y,z):
        p,n,i,t=surface.ray_cast(Vector((5.18,y,z)),Vector((1,0,0)),.25)
        check(i is not None and n.x<-.85,'front contact')
        return np.array(p),np.array(n)
    angle=np.arange(SECTORS)*(2*np.pi/SECTORS)
    for di,(y,z,r,k,roll,phase,height) in enumerate(drops):
        p,n=anchor(y*.001,CENTER+z*.001)
        # Physical tangent frame. Outward normals point towards the pilot (-X).
        u=np.cross(n,[0,0,1]);u/=np.linalg.norm(u)
        w=np.cross(u,n)
        a=u*np.cos(roll)+w*np.sin(roll)
        b=w*np.cos(roll)-u*np.sin(roll)
        irregular=1+.036*np.cos(3*angle+phase)+.017*np.sin(5*angle-phase)
        rr=.001*r
        dx=np.cos(angle)*irregular*(1-.066*np.sin(angle))
        dz=k*np.sin(angle)*irregular
        offsets=rr*(dx[:,None]*a+dz[:,None]*b)
        def vertex(q,h):
            pt,nn=anchor(q[1],q[2])
            points.append(pt+(GAP+h)*n)
            heights.append(h)
            normals.append(n)
            ids.append(di)
            return len(points)-1
        def face(i,j,h,underside):
            tri.append((i,j,h) if underside else (i,h,j))
            back.append(underside)
        top_edge=None
        for underside in (False,True):
            pole=vertex(p,0 if underside else rr*height)
            prev=None
            for ring in range(1,RINGS+1):
                t=ring/RINGS
                rho=np.sin(t*1.14)/np.sin(1.14)
                sag=(np.cos(t*1.14)-np.cos(1.14))/(1-np.cos(1.14))
                if underside and ring==RINGS:
                    row=top_edge
                else:
                    row=[vertex(p+rho*offsets[i],0 if underside else rr*height*sag*(1-.085*rho*dz[i]))
                         for i in range(SECTORS)]
                    if ring==RINGS:top_edge=row
                for j in range(SECTORS):
                    h=(j+1)%SECTORS
                    if prev is None:face(pole,row[j],row[h],underside)
                    else:
                        face(prev[j],row[j],row[h],underside)
                        face(prev[j],row[h],prev[h],underside)
                prev=row
    return dict(vertices=np.array(points,'f'),triangles=np.array(tri,'i4'),underside=np.array(back,bool),
        contact_normal=np.array(normals,'f'),depth=np.array(heights,'f'),bead_id=np.array(ids,'i4'))