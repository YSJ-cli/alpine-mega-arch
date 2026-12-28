"""Snowline 02. Edit shared data in memory. Call apply(scene) once before the runtime patches."""
import math
from math import cos, sin, pi, sqrt, hypot
from collections import defaultdict

VERSION = '02.1.0'
_TAG = '_snowline02'


class _Parts:
    """Right-handed local frames. Profiles run from the lower cap to the upper one."""
    def __init__(self):
        self.v, self.f, self.mi, self.sm = [], [], [], []

    def face(self, indices, material=0, smooth=False):
        self.f.append(tuple(indices))
        self.mi.append(material)
        self.sm.append(bool(smooth))

    def turn(self, section, count, material=0, phase=0., basis=None, center=(0,0,0),
             smooth=True, closed=False, flat=()):
        start = len(self.v)
        circle = [(cos(phase+2*pi*i/count),sin(phase+2*pi*i/count)) for i in range(count)]
        for radius, z in section:
            for x,y in circle:
                a,b = x*radius,y*radius
                if basis:
                    u,v,w = basis
                    co = tuple(center[k]+u[k]*a+v[k]*b+w[k]*z for k in range(3))
                else:
                    co = (center[0]+a,center[1]+b,center[2]+z)
                self.v.append(co)
        for j in range(len(section) if closed else len(section)-1):
            lower = start+j*count
            upper = start+((j+1)%len(section))*count
            for i in range(count):
                ii = (i+1)%count
                self.face((lower+i,lower+ii,upper+ii,upper+i),material,smooth and j not in flat)
        if not closed:
            self.face(range(start+count-1,start-1,-1),material)
            self.face(range(len(self.v)-count,len(self.v)),material)

    def fill(self, mesh):
        mesh.from_pydata(self.v,[],self.f,shade_flat=False)
        mesh.polygons.foreach_set('material_index',self.mi)
        mesh.polygons.foreach_set('use_smooth',self.sm)
        mesh.update()


def _edge(r,lo,hi,w,d):
    # Quarter circles at the two rims, flat end faces. Hold the original outside radius.
    a = 1.-sqrt(.5)
    return [(r-w,lo),(r-a*w,lo+a*d),(r,lo+d),
            (r,hi-d),(r-a*w,hi-a*d),(r-w,hi)]


def _editable(m):
    return not (m.library or m.shape_keys or m.animation_data or m.uv_layers or
                m.has_custom_normals or any(not a.is_internal and a.name not in
                {'position','sharp_face','sharp_edge','material_index'} for a in m.attributes))



def _put(m, parts, stats, kind):
    if m.get(_TAG) or not _editable(m):
        raise ValueError('Unexpected data on '+m.name)
    old = (len(m.vertices),len(m.polygons))
    m.clear_geometry()
    parts.fill(m)
    m[_TAG] = VERSION
    item = stats['meshes'].setdefault(kind,dict(count=0,v0=0,v1=0,f0=0,f1=0))
    for k,inc in zip(('count','v0','v1','f0','f1'),(1,old[0],len(parts.v),old[1],len(parts.f))):
        item[k] += inc


def _hex(p,r,z0,z1,**kw):
    # Forged head. Preserve six wrench flats, with a small lead-in at both ends.
    a=min(.115*r,(z1-z0)*.2)
    p.turn([(r-a,z0),(r,z0+a),(r,z1-a),(r-a,z1)],6,smooth=False,**kw)


def _annulus(p,inner,r,lo,hi,b,segments,**kw):
    sec=[(inner+b,lo),(r-b,lo),(r,lo+b),(r,hi-b),(r-b,hi),
         (inner+b,hi),(inner,hi-b),(inner,lo+b)]
    p.turn(sec,segments,closed=True,flat=(0,4),**kw)


def _stud(p,x,y,base,unit,mi=0):
    # Washer, nut, exposed end. Scale in a frame where the head diameter is 2 units.
    c=(x,y,base)
    _annulus(p,.46*unit,1.18*unit,-.025*unit,.225*unit,.042*unit,24,center=c,material=mi)
    _hex(p,unit,.215*unit,.95*unit,center=c,material=mi,phase=pi/6)
    p.turn(_edge(.53*unit,-.09*unit,1.19*unit,.05*unit,.045*unit),16,mi,center=c)


# Table of reusable stock, identified from the evaluated assemblies. Entries include the
# source vertex count per end, target resolution, radial roll and axial roll in local units.
_RODS = {
    "MX / Steel / Weathering plate / Profile / ('rod20', 'st":(20,112,.010,.034),
    "MX / Steel / Exposed satin edges / Profile / ('rod20', 'br":(20,96,.007,.003),
    "MX / Steel / Gunmetal saddles / Profile / ('rod16', 'ir":(16,96,.009,.017),
    "MX / Steel / Zinc and blasted steel / Profile / ('rod16', 'as":(16,96,.008,.042),
    "MX / Steel / Weathering plate / Profile / ('rod14', 'st":(14,64,.012,.003),
    "MX / Steel / Weathering plate / Profile / ('rod10', 'st":(10,48,.014,.0018),
    "MX / Steel / Gunmetal saddles / Profile / ('rod10', 'pi":(10,48,.009,.0007),
    "MX / Steel / Gunmetal saddles / Profile / ('rod10', 'Bu":(10,40,.014,.012),
    "MX / Steel / Blackened inserts / Profile / ('rod10', 'da":(10,32,.008,.0006),
    "MX / Steel / Blackened inserts / Profile / ('rod12', 'da":(12,32,.015,.008),
    "Profile / ('rod10', 'pipe', (1, 1, 1), 0.0).001":(10,64,.011,.000065),
    "Profile / ('rod10', 'pipe', (1, 1, 1), 0.0).003":(10,40,.012,.00008),
    "Profile / ('rod14', 'pipe', (1, 1, 1), 0.0)":(14,64,.008,.00016),
    "Profile / ('rod10', 'Pewter', (1, 1, 1), 0.0)":(10,48,.008,.0001),
    "Profile / ('rod16', 'rust', (1, 1, 1), 0.0)":(16,96,.008,.041),
    "Profile / ('rod10', 'rust', (1, 1, 1), 0.0)":(10,64,.013,.067),
    "Profile / ('rod12', 'rust', (1, 1, 1), 0.0).001":(12,48,.012,.065),
    "Profile / ('rod12', 'dark', (1, 1, 1), 0.0).001":(12,32,.015,.004),
}


def _pin(p,seg):
    # The evaluated cheeks end at 8.06 m and the retainers start at 9.52 m on both
    # sides. A 9.47 m half shaft alone leaves daylight. Turn a stepped contact land
    # to 9.525 m and keep the nominal 6.34 m shaft OD on the load-bearing run.
    prof=[(3.17,7.98),(3.45,8.03),(3.45,8.20),(3.43,8.245),(3.36,8.275),
          (3.20,8.275),(3.17,8.312),(3.17,8.46),(3.12,8.49),(3.12,8.535),
          (3.17,8.565),(3.17,9.39),(3.15,9.43),(3.08,9.47),(2.37,9.47),
          (2.34,9.49),(2.34,9.525)]
    prof=[(r/6.34,z/18.94) for r,z in prof]
    p.turn([(r,-z) for r,z in reversed(prof)]+prof,seg,flat=(2,11,21,30))


def _stock(objects, stats):
    for name,(n,segments,w,b) in _RODS.items():
        o=objects.get(name)
        if not o or o.data.get(_TAG):continue
        m=o.data
        if (len(m.vertices)!=2*n or len(m.polygons)!=n+2 or len(m.materials)!=1 or
            any(abs(hypot(x.co.x,x.co.y)-.5)>1e-5 or abs(abs(x.co.z)-.5)>1e-5 for x in m.vertices)):
            raise ValueError('Unexpected unit profile '+name)
        p=_Parts()
        if n==20 and 'Exposed satin' in name:
            _pin(p,segments)
        else:
            p.turn(_edge(.5,-.5,.5,w,b),segments)
        if n==20 and 'Weathering' in name:
            # Raised keeper and 12 captive hexes on the outward face of each cheek.
            _annulus(p,.324,.474,.493,.524,.006,96)
            for i in range(12):
                t=(i+.5)*pi/6
                x,y=.401*cos(t),.401*sin(t)
                # Compensate for the 11.24 / 2.93 instance aspect ratio.
                first=len(p.v);_stud(p,x,y,.524,.025)
                for j in range(first,len(p.v)):
                    a,c,z=p.v[j];p.v[j]=(a,c,.524+(z-.524)*11.24/2.93)
        if n==10 and "'rust'" in name:
            # Positive Z points out on all 32 retaining bosses.
            _annulus(p,.31,.432,.48,.564,.013,56)
            _hex(p,.256,.483,.712,phase=pi/6)
        _put(m,p,stats,'rods')
        stats['rod_segments'][name]=[n,segments]

    for o in objects:
        name=o.name
        if not name.startswith(('T237 stock /','MX section / Steel /','MX / Steel /')) or o.type!='MESH':continue
        m=o.data
        if m.get(_TAG) or len(m.materials)!=1: continue
        nv,nf=len(m.vertices),len(m.polygons)
        p=_Parts()
        if name.startswith('T237 stock /') and (nv,nf)==(336,314):
            # Replace the 24-sided solid cable plugs with bored ferrules. Both cable
            # diameters use the same four seats. Their original shoulders are retained.
            r=max(max(abs(v.co.x),abs(v.co.y)) for v in m.vertices)
            z=max(v.co.z for v in m.vertices)
            ri=.963 if r>1.0 and not name.endswith('channels.006') else .816
            if 'split castings' in name:
                section=[(ri-.025,-z),(r-.027,-z),(r-.006,-z+.012),(r,-z+.037),
                         (r,-.59),(r-.016,-.576),(r-.016,-.55),(r,-.535),
                         (r,.535),(r-.016,.55),(r-.016,.576),(r,.59),
                         (r,z-.037),(r-.006,z-.012),(r-.027,z),(ri-.025,z)]
                p.turn(section,64,closed=True,flat=(0,14))
            else:
                # Pressure ring at +/-1.36 m formerly stopped about 0.106 m shy
                # of its adjacent sleeve. Supply the inset pilot on both ends.
                if 'pressure plates' in name:
                    lo=ri-.024;inner=ri+.018
                    prof=[(lo,-z-.111),(inner,-z-.111),(inner,-z),(r-.014,-z),
                          (r,-z+.014),(r,z-.014),(r-.014,z),(inner,z),(inner,z+.111),(lo,z+.111)]
                    p.turn(prof,64,closed=True,flat=(0,2,6,8))
                else:_annulus(p,ri-.025,r,-z,z,.016,64)
            _put(m,p,stats,'bored_ferrules')
        elif (nv,nf) in ((96,82),(60,52),(224,210)):
            r=max(max(abs(v.co.x),abs(v.co.y)) for v in m.vertices);z=max(v.co.z for v in m.vertices)
            b=min(r*.049,z*.32)
            p.turn(_edge(r,-z,z,b,b),40 if r>.24 else 32)
            _put(m,p,stats,'thrust_washers')
        elif name.startswith('MX section / Steel /') and (nv,nf)==(36,32):
            r=max(v.co.y for v in m.vertices);z=max(v.co.z for v in m.vertices)
            _hex(p,r,-z,z*.66,phase=pi/2)
            p.turn(_edge(.54*r,z*.64,z,.04*r,.07*z),24)
            _put(m,p,stats,'hex_keepers')
        elif name.startswith('MX / Steel /') and "('orb'," in name and (nv,nf)==(42,80):
            # Rivet domes also occur on distant rails. Use one modest shared meridian grid.
            _dome(p)
            _put(m,p,stats,'rivet_domes')


def _dome(p):
    n=16
    for j in range(1,8):
        r,z=sin(pi*j/8),-cos(pi*j/8)
        for i in range(n):p.v.append((r*cos(2*pi*i/n),r*sin(2*pi*i/n),z))
    p.v.extend([(0,0,-1),(0,0,1)])
    for i in range(n):
        k=(i+1)%n
        p.face((7*n,k,i),smooth=True)
        p.face((7*n+1,i+6*n,k+6*n),smooth=True)
        for j in range(6):p.face((i+j*n,k+j*n,k+(j+1)*n,i+(j+1)*n),smooth=True)



def _block(p,center,half,b,material=0):
    """Machined rectangle with clipped edges and a narrow bevel on the two faces."""
    cx,cy,cz=center;a,h,z=half
    s=len(p.v)
    for t,off in [(-z,b*.55),(-z+b*.55,0.),(z-b*.55,0.),(z,b*.55)]:
        x,y=a-off,h-off;k=b-.5*off
        for u,v in [(x-k,y),(-x+k,y),(-x,y-k),(-x,-y+k),(-x+k,-y),(x-k,-y),(x,-y+k),(x,y-k)]:
            p.v.append((u+cx,v+cy,t+cz))
    for row in range(3):
        for j in range(8):
            i=s+8*row+j;k=s+8*row+(j+1)%8
            p.face((i,k,k+8,i+8),material)
    p.face(range(s+7,s-1,-1),material);p.face(range(s+24,s+32),material)


def _band(p,rad,sign,join,dr):
    # Each half has a turned edge, flat split and hidden bore. In the two stations
    # where upper and lower strands converge the two halves form a single saddle.
    profile=[(-.014,-.192),(.054,-.192),(.073,-.182),(.083,-.16),(.083,.16),
             (.073,.182),(.054,.192),(-.014,.192)]
    s=len(p.v);L=len(profile);N=32
    for k in range(-int(bool(join)),N+1+int(bool(join))):
        for delta,z in profile:
            if k<0 or k>N:
                x=(rad+delta+dr)*sign*(1 if k<0 else -1)
                y=-sign*join[0];z-=sign*join[1]
            else:
                t=(.004+(pi-.008)*k/N) if not join else (pi*k/N)
                x=sign*(rad+delta)*cos(t);y=sign*(rad+delta)*sin(t)
            p.v.append((x,y,z))
    for j in range(s,len(p.v)-L,L):
        for i in range(L):
            ii=(i+1)%L
            p.face((j+i,j+L+i,j+L+ii,j+ii),smooth=i not in (0,6))
    p.face(range(s,s+L));p.face(range(len(p.v)-1,len(p.v)-L-1,-1))


def _collars(objects,curves,stats):
    from mathutils import Matrix,Vector
    stations=(19,41,64,85,105)
    for i,curve in enumerate(curves):
        strand=curve.data.splines[0].points
        r=curve.data.bevel_depth
        for j,idx in enumerate(stations):
            number='%04d'%(5*i+j)
            ring,plate,bolt=(objects.get(k+number) for k in ('Cable compression collar ','Cable collar top plate ','Cable collar bolt '))
            if not (ring and plate and bolt) or ring.data.get(_TAG):continue
            if (len(ring.data.polygons),len(plate.data.polygons),len(bolt.data.polygons))!=(224,30,18):
                raise ValueError('Check collar '+number)
            def tangent(points):
                q=points[idx].co.xyz
                return ((q-points[idx-1].co.xyz).normalized()+(points[idx+1].co.xyz-q).normalized()).normalized()
            t=tangent(strand);other=curves[i^2].data;otherpts=other.splines[0].points
            gap=abs(strand[idx].co.z-otherpts[idx].co.z)
            paired=gap<2.04
            if paired:t=(t+tangent(otherpts)).normalized()
            u=Vector((0,0,1)).cross(t).normalized();v=t.cross(u).normalized()
            # Origins and Z drivers are retained. The original collar bolt anchor is
            # exactly 900 mm off axis, irrespective of the wave phase at invocation.
            center=bolt.matrix_basis.translation-.9*bolt.matrix_basis.to_3x3().col[2]
            if (center.xy-strand[idx].co.xy).length>.002 or abs(center.z-strand[idx].co.z)>.025:
                raise ValueError('Unexpected strand anchor '+number)
            frame=Matrix((u,v,t)).transposed().to_4x4();frame.translation=center
            def bind(o,p,kind):
                a=o.matrix_basis.inverted()@frame
                p.v=[tuple(a@Vector(x)) for x in p.v]
                _put(o.data,p,stats,kind)
            shell,ears,studs=_Parts(),_Parts(),_Parts()
            mid=(r+other.bevel_depth)/2 if paired else r
            for sign in ((1,) if paired and i&2 else (-1,) if paired else (-1,1)):
                join=(gap*v.z/2+.018,gap*t.z/2) if paired else None
                _band(shell,r,sign,join,mid-r)
                y=-sign*gap*v.z/2 if paired else 0.
                z=-sign*gap*t.z/2 if paired else 0.
                # Each ear penetrates the casting by 25 mm. Two ears clamp around
                # a parting line. Bolt axes clear the band and the adjacent cable.
                for side in (-1,1):
                    _block(ears,(side*(mid+.13),y+sign*.059,z),(.076,.055,.148),.017)
                    pos=(side*(mid+.14),y,z)
                    basis=((1.,0.,0.),(0.,0.,-sign),(0.,sign,0.))
                    _annulus(studs,.022,.052,.112,.127,.002,24,basis=basis,center=pos)
                    _hex(studs,.043,.126,.163,phase=pi/6,basis=basis,center=pos)
                    if sign==1:
                        studs.turn(_edge(.024,-.157,.179,.002,.003),20,basis=basis,center=pos)
            bind(ring,shell,'split_saddles');bind(plate,ears,'clamp_ears');bind(bolt,studs,'clamp_bolts')
            stats['paired_halves' if paired else 'single_clamps']+=1


def _anchors(scene,stats):
    for o in scene.objects:
        if o.hide_render or not o.name.startswith(('Tower anchor bolt','Front contact cheek bolt','Front contact gusset bolt','Visible haunch bolt')):continue
        m=o.data
        if m.get(_TAG) or len(m.polygons) not in (18,54):continue
        p=_Parts()
        if o.name.startswith('Tower'):
            # Both anchor plates face out. Their faces are 110 mm behind the bolt origin.
            axial=1 if o.location.x>0 else -1
            basis=((1,0,0),(0,axial,0),(0,0,axial));seat=-.11;length=.17
        else:
            basis=((1,0,0),(0,0,1),(0,-1,0))
            seat=-.15 if 'cheek' in o.name else -.14 if 'gusset' in o.name else -.05
            length=.15 if 'cheek' in o.name else .14 if 'gusset' in o.name else .20
        _annulus(p,.079,.17,seat-.006,seat+.046,.008,40,basis=basis)
        _hex(p,.147,seat+.044,length-.04,phase=pi/6,basis=basis)
        reach=1.28 if 'gusset' in o.name else .73 if 'cheek' in o.name else .32
        p.turn(_edge(.082,seat-reach,length,.008,.009),32,basis=basis)
        _put(m,p,stats,'anchor_fasteners')


def _bridge(scene,stats):
    import bpy
    objects=bpy.data.objects
    curves=[scene.objects.get('Locked coil strand'+('.%03d'%i if i else '')) for i in range(32)]
    if not all(curves):return
    if not all(o.type=='CURVE' and len(o.data.splines)==1 and len(o.data.splines[0].points)==126
               and abs(o.data.bevel_depth-(.816 if j&2 else .963))<1e-5 for j,o in enumerate(curves)):
        raise ValueError('Cable stock differs from Snowline master')
    _stock(objects,stats)
    for obj in curves:
        curve=obj.data
        if curve.get(_TAG):continue
        # Blender round bevel is 4+2*resolution. POLY splines are keyed (15 mm wave).
        # Retain every keyed station and the fixed contact points on the hangers.
        curve.bevel_resolution=30
        curve[_TAG]=VERSION
        stats['cables']+=1
    _collars(objects,curves,stats)
    _anchors(scene,stats)




# Unit 313. Work in existing axle, door and chassis local coordinates. Joined solids in
# the following seven stock meshes have no UV maps. All supplied maps are box projected.
_AXLES=(4.47,1.45,-3.05,-4.49)
_FRAME='02   /   ladder frame and suspension'


def _solids(m):
    """Separate connected hard parts of a joined mesh without Blender edit operators."""
    from mathutils import Vector
    points=[v.co.copy() for v in m.vertices]
    parent=list(range(len(points)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for edge in m.edges:
        a,b=edge.vertices
        parent[root(b)]=root(a)
    vs=defaultdict(list);fs=defaultdict(list)
    for i in range(len(points)):vs[root(i)].append(i)
    for face in m.polygons:fs[root(face.vertices[0])].append(face)
    for key,ids in vs.items():
        faces=fs[key];vert=[points[j] for j in ids];mat=faces[0].material_index
        remap={j:i for i,j in enumerate(ids)}
        def keep(p):
            start=len(p.v);p.v.extend(tuple(x) for x in vert)
            for f in faces:p.face([start+remap[j] for j in f.vertices],f.material_index,f.use_smooth)
        n=len(ids)//2
        if n<=4 or len(faces)!=n+2 or sum(len(f.vertices)==n for f in faces)!=2:
            yield mat,0,None,0,0,None,keep;continue
        # Here both rings are contiguous in vertex storage, even on inclined shocks.
        # Short pins can be only 6 mm long, several metres from the mesh origin.
        # Accumulate in doubles, check plane residuals in metres, then orthogonalise.
        def mean(ring):
            return Vector(tuple(math.fsum(v[k] for v in ring)/n for k in range(3)))
        a=mean(vert[:n]);b=mean(vert[n:]);axis=(b-a).normalized()
        spokes=[x-(a if j<n else b) for j,x in enumerate(vert)]
        radial=spokes[0]-axis*spokes[0].dot(axis)
        r=radial.length;u=radial.normalized();v=axis.cross(u)
        if (r<1e-6 or (b-a).length<1e-6 or
                any(abs(x.dot(axis))>3e-6 or abs(x.length-r)>2e-5 for x in spokes)):
            raise ValueError('Unexpected mechanical stock '+m.name)
        yield mat,n,(a+b)/2,r,(b-a).length/2,(u,v,axis),keep


def _cross(sign):
    return ((1,0,0),(0,0,-sign),(0,sign,0))


def _arch(p,x,y,inner,outer,half):
    # Replace twelve overlapping boxes by a continuous rolled arc. Existing bevel and
    # weighted-normal modifiers finish its lips, while the original flaps stay in place.
    start=len(p.v);steps=64
    for j in range(steps+1):
        t=pi*j/steps
        for r,ax in ((inner,-half),(outer,-half),(outer,half),(inner,half)):
            p.v.append((x+r*cos(t),y-ax,.555+r*sin(t)))
    for a in range(start,start+steps*4,4):
        for k in range(4):
            b=a+k;c=a+(k+1)%4
            p.face((b,b+4,c+4,c),smooth=k in (1,3))
    p.face(range(start,start+4));p.face(range(start+steps*4+3,start+steps*4-1,-1))


def _fenders(p,m,trim):
    removed=0
    for mat,n,c,r,h,basis,keep in _solids(m):
        if mat:keep(p)
        else:removed+=1
    if removed!=96:raise ValueError('Unknown fender layout')
    for x in _AXLES:
        for side in (-1,1):
            if trim:_arch(p,x,side*1.302,.626,.686,.013)
            else:_arch(p,x,side*1.047,.611,.667,.253)


def _plain(p,mat,n,c,r,h,basis):
    p.turn([(r,-h),(r,h)],n,mat,basis=basis,center=c)


def _chassis(p,m):
    for mat,n,c,r,h,basis,keep in _solids(m):
        if not n:keep(p);continue
        if n==12:
            # Rubber bump stop between the leaf pack and the frame. End lands stay seated.
            prof=[(.091,-h),(.102,-h+.006),(.104,-h+.016),(.104,-h+.031),
                  (.098,-h+.037),(.093,-h+.043),(.093,-.055),(.102,-.037),
                  (.104,-.021),(.099,-.011),(.090,-.006),(.090,.006),
                  (.099,.011),(.104,.021),(.102,.037),(.093,.055),(.093,h-.043),
                  (.098,h-.037),(.104,h-.031),(.104,h-.016),(.102,h-.006),(.091,h)]
            p.turn(prof,48,mat,basis=basis,center=c)
        elif n==36:
            # Turn the two reservoir end knuckles with their circumferential weld seats.
            cap=[(r, h-.071),(r+.002,h-.067),(r+.002,h-.060),(r,h-.055),
                 (r-.001,h-.033),(r-.007,h-.019),(r-.018,h-.008),(r-.032,h-.002),(r-.05,h)]
            p.turn([(rad,-z) for rad,z in reversed(cap)]+cap,96,mat,basis=basis,center=c)
        elif n==32:
            _annulus(p,r-.012,r,-h,h,.0025,96,basis=basis,center=c,material=mat)
        else:
            b=min(.008,.045*r,.24*h)
            p.turn(_edge(r,-h,h,b,b),64 if n in (16,24) else 48,mat,basis=basis,center=c)
    # Side-guard vertical carriers actually meet the welded rectangle rails at 466 and
    # 619 mm. The returns tie back to the frame above the cylindrical tanks.
    for side in (-1,1):
        axis=_cross(side)
        for x in (-2.08,-.9245,.5535):
            _block(p,(x,side*1.265,.773),(.031,.019,.344),.006,0)
            _block(p,(x,side*.946,1.115),(.031,.328,.023),.006,0)
            _block(p,(x,side*.639,1.025),(.064,.016,.113),.005,4)
            for z in (.466,.619):
                _annulus(p,.009,.022,-.004,.004,.001,24,center=(x,side*1.294,z),basis=axis,material=4)
                _hex(p,.016,-.003,.012,center=(x,side*1.300,z),basis=axis,material=5)
        for x in _AXLES:
            # Frame-to-fender outriggers and zinc mounting plates terminate in the arch.
            for dx in (-.437,.437):
                _block(p,(x+dx,side*.713,.997),(.029,.105,.024),.005,0)
                _block(p,(x+dx,side*.639,.974),(.065,.014,.06),.005,4)
                for z in (.943,1.005):
                    _hex(p,.014,-.005,.011,center=(x+dx+.039,side*.655,z),basis=axis,material=5)


def _wheels(p,m):
    for mat,n,c,r,h,basis,keep in _solids(m):
        if n==6 or not n:
            keep(p);continue
        if n==24:
            # Seat each lug on an actual washer around its shank.
            _annulus(p,.0105,r,-h,h,.0009,36,center=c,basis=basis,material=mat)
        elif n==16 and mat==3:
            p.turn([(r,-.040),(r,h-.001),(.0095,h)],32,mat,center=c,basis=basis)
        elif n==64:
            _plain(p,mat,96 if r>.075 else 64,c,r,h,basis)
        else:_plain(p,mat,32,c,r,h,basis)
    for side in (-1,1):
        axis=_cross(side)
        # Oil cover, gasket land, recessed plug and a hex service cap. Keep the same
        # driven axle mesh. The service plug extends 6 mm beyond the stock hub.
        _annulus(p,.036,.046,1.299,1.303,.0009,64,basis=axis,material=5)
        _annulus(p,.013,.024,1.302,1.305,.0006,40,basis=axis,material=1)
        _hex(p,.014,1.301,1.310,phase=pi/6,basis=axis,material=2)
        _annulus(p,.088,.095,1.255,1.259,.0008,80,basis=axis,material=5)
        # Sealed metal insert on the existing valve stem.
        _hex(p,.007,1.214,1.223,center=(.236713,0,.10008),basis=axis,material=4)
        _annulus(p,.005,.009,1.138,1.145,.001,24,center=(.236713,0,.10008),basis=axis,material=1)



def _suspension(p,m):
    for mat,n,c,r,h,basis,keep in _solids(m):
        if n in (0,6):keep(p);continue
        if n==8:
            # The 104 small countersunk fender screws have an octagonal, flat drive.
            # Retain those flats. The round seat is separate and embedded in the lip.
            keep(p)
            _annulus(p,.0076,.010,-.002,.003,.00045,16,center=c,basis=basis,material=2)
        elif mat==0 and n==16:
            # Compression sleeve and dust seal on the damper body.
            _plain(p,mat,48,c,r,h,basis)
            _annulus(p,r-.004,r+.004,-h+.003,-h+.020,.002,40,center=c,basis=basis,material=5)
            _annulus(p,r-.004,r+.003,-h+.030,-h+.043,.002,40,center=c,basis=basis,material=2)
        else:_plain(p,mat,64 if n==32 else 32,c,r,h,basis)
    for x in _AXLES:
        for side in (-1,1):
            # 16 transverse pivot pins run through the lower axle lug and upper frame
            # bracket. Pin heads sit inboard of the tyre sidewall.
            basis=_cross(side)
            _block(p,(x-.177,side*.667,.56),(.145,.061,.037),.012,0)
            _block(p,(x+.075,side*.660,1.006),(.064,.048,.078),.012,1)
            for dx,z in ((-.277,.560),(.075,1.047)):
                center=(x+dx,0,z)
                p.turn([(.052,.699),(.052,.779)],40,0,center=center,basis=basis)
                _annulus(p,.022,.042,.776,.789,.002,32,center=center,basis=basis,material=5)
                p.turn([(.023,.657),(.023,.795)],32,4,center=center,basis=basis)
                _hex(p,.029,.788,.808,phase=pi/6,center=center,basis=basis,material=3)
            # Clamp the three leaves to the axle rather than terminating the two
            # upright legs in the steel. Bridge both ends with a seated top strap.
            _block(p,(x,side*.690,.747),(.182,.049,.009),.006,1)
            for dx in (-.15,.15):
                center=(x+dx,side*.69,0)
                p.turn([(.012,.721),(.012,.790)],24,2,center=center)
                _annulus(p,.0115,.024,.754,.761,.001,24,center=center,material=4)
                _hex(p,.019,.760,.783,center=center,phase=pi/6,material=3)


def _locks(p,m):
    for mat,n,c,r,h,basis,keep in _solids(m):
        if not n:keep(p);continue
        _plain(p,mat,48 if h>.02 else 36,c,r,h,basis)
        if mat==4 and abs(h-.086)<1e-4:
            # Hinge thrust shims occupy the two 4 mm joints, around the retained pin.
            for k in (-1,1):
                _annulus(p,.0136,.023,k*.026-.0021,k*.026+.0021,.00055,32,center=c,basis=basis,material=2)
        if mat==1 and abs(h-.027)<1e-4:
            for k in (-1,1):
                _annulus(p,.017,.026,k*.0295-.003,k*.0295+.003,.0007,36,center=c,basis=basis,material=2)
    # Retained handle pivot and keeper loops. Rivets on the original door face stay
    # clear of the grip. Hardware is joined to the same driven door-lock object.
    out=((-0.,1.,0.),(0.,0.,-1.),(-1.,0.,0.))
    for side in (-1,1):
        for yy,keeper in ((.245,.422),(.925,.748)):
            center=(0,side*yy,2.032)
            p.turn([(.010,5.778),(.010,5.819)],24,4,basis=out,center=center)
            _annulus(p,.009,.017,5.815,5.821,.001,32,basis=out,center=center,material=2)
            _hex(p,.013,5.820,5.829,center=center,basis=out,material=1)
            _block(p,(-5.791,side*keeper,2.061),(.031,.019,.007),.003,1)
            # The stock keeper already has its lower return. Cap the rod ends
            # on the outside of the two castings, facing opposite directions.
            for z in (1.554-.036,3.833+.036):
                _annulus(p,.018,.026,z-.005,z+.005,.001,32,center=(-5.763,side*yy,0),material=2)


def _fasteners(p,m):
    for mat,n,c,r,h,basis,keep in _solids(m):
        if n==16 and mat==0:
            _plain(p,mat,32,c,r,h,basis)
        elif n==6 and mat==1:
            # Preserve all six flats and their individual angular orientation. Only
            # the exposed end of each latch fastener gets a narrow forged chamfer.
            s=1 if basis[2].x<0 else -1
            prof=[(r,-h),(r,h-.0012),(r-.0012,h)]
            if s<0:prof=[(rr,-z) for rr,z in reversed(prof)]
            p.turn(prof,6,mat,center=c,basis=basis,smooth=False)
        else:keep(p)


def _vehicle(scene,stats):
    targets=[('R4 | Ten studs and oil hub',4480,2468,'axle_hubs',_wheels),
             ('R4 | Damper | saddle | flaps',4848,2880,'shock_pivots',_suspension),
             ('R4 | Lock gear | 36 mm rods and pivots',6352,3564,'door_locks',_locks),
             ('R4 | Captive nuts and fasteners',6224,3824,'door_fasteners',_fasteners),
             (_FRAME+'.001',2080,1244,'axles_and_tanks',_chassis),
             (_FRAME+'.003',832,624,'mudguards',lambda p,m:_fenders(p,m,False)),
             (_FRAME+'.004',800,600,'arch_lips',lambda p,m:_fenders(p,m,True))]
    if not scene.objects.get(targets[0][0]):return
    todo=[]
    for name,nv,nf,kind,make in targets:
        o=scene.objects.get(name)
        if not o or o.type!='MESH' or not o.parent or (o.parent.name!='Unit 313' and not o.parent.name.startswith('Axle 313 /')):
            raise ValueError('Unexpected Unit 313 rig '+name)
        m=o.data
        if m.get(_TAG):continue
        if (len(m.vertices)!=nv or len(m.polygons)!=nf or not _editable(m)
                or not o.material_slots[0].name.startswith('R4 | ')):
            raise ValueError('Unexpected Unit 313 mesh '+name)
        p=_Parts();make(p,m)
        if max(p.mi)>=len(m.materials):raise ValueError('Missing Unit 313 slot '+name)
        todo.append((kind,p,m))
    for kind,p,m in todo:
        _put(m,p,stats,kind)



def apply(scene):
    """Update this open Snowline master or the independent Unit 313 scene, without I/O."""
    stats=dict(version=VERSION,meshes={},rod_segments={},cables=0,paired_halves=0,single_clamps=0)
    _bridge(scene,stats)
    _vehicle(scene,stats)
    return stats


