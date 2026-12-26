"""Local R21.1 cliff dressing. All distances in metres, z relative to boot sole."""
import math
import bpy
import numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from math import sin,cos,pi
D=bpy.data
O=D.objects
CENTER=V((-1229,-650,406))
W=V((.741797,-.670625,0)).normalized()
ACROSS=V((-W.y,W.x,0))
R=V((.55,-.835,0)).normalized()
U=V((-R.y,R.x,0))
Z=V((0,0,1))
ADVANCE_M=2.56
STEP=U*ADVANCE_M+Z*.137
RIDGE='R21 / OTS Sastrugi Ridge'
CRAGS='R21 / OTS Ridge Crags'
DRIFT='R21 / OTS Ridge Spindrift'
GROUP='R21 / OTS Foreground Ridge'
SNOW='MX / R21 Sastrugi Snow'


def cut_proxies():
    result={}
    for o in bpy.context.scene.objects:
        if not o.name.startswith(('stone · orb','snow · orb')):continue
        mod=o.modifiers['Field assembly']
        tree=mod.node_group
        sid=next(x.identifier for x in tree.interface.items_tree if x.name=='Section')
        source=getattr(mod.properties.inputs,sid).value
        assert source.name in [f"Profile / ('orb', '{k}', (1, 1, 1), 0.0)" for k in ('stone','snow')]
        dists=[(o.matrix_world@v.co-CENTER).length for v in o.data.vertices]
        inside=sum(d<24 for d in dists)
        if not inside:continue
        assert all(abs(s-1)<1e-5 for s in o.matrix_world.to_scale())
        # Localise the group, preserving the common assembler and every point's attributes.
        tree=mod.node_group=tree.copy()
        tree.name='R21 / OTS mask / '+o.name
        assert getattr(mod.properties.inputs,sid).value==source
        def new(kind,x,y):
            n=tree.nodes.new(kind);n.location=x,y;return n
        inp=next(n for n in tree.nodes if n.type=='INSTANCE_ON_POINTS').inputs['Points']
        original=inp.links[0].from_socket
        pos=new('GeometryNodeInputPosition',-840,540)
        dist=new('ShaderNodeVectorMath',-635,540);dist.operation='DISTANCE'
        dist.inputs[1].default_value=o.matrix_world.inverted()@CENTER
        less=new('ShaderNodeMath',-415,540);less.operation='LESS_THAN';less.inputs[1].default_value=24
        cut=new('GeometryNodeDeleteGeometry',-175,445);cut.domain='POINT';cut.label='R21.1 / 24 m near field'
        link=tree.links.new
        link(pos.outputs[0],dist.inputs[0]);link(dist.outputs['Value'],less.inputs[0]);link(less.outputs[0],cut.inputs['Selection'])
        link(original,cut.inputs['Geometry']);link(cut.outputs[0],inp)
        result[o.name]=dict(profile=source.name,total=len(dists),culled=inside,kept=len(dists)-inside)
    assert sum(k['culled'] for k in result.values())==59
    return result


class Surface:
    def __init__(self,name,volume=False):
        self.mat=D.materials.new(name);self.mat.use_nodes=True
        self.tree=self.mat.node_tree
        self.tree.nodes.clear()
        self.out=self.add('OutputMaterial');self.out.location=(610,0)
        self.p=self.add('VolumeScatter' if volume else 'BsdfPrincipled');self.p.location=(280,0)
        self.put(self.out.inputs['Volume' if volume else 'Surface'],self.p.outputs[0])
        self.xyz=self.add('TexCoord').outputs['Object']
        self.normal=self.add('NewGeometry').outputs['Normal']
    def put(self,socket,x):
        if isinstance(x,bpy.types.NodeSocket):self.tree.links.new(x,socket)
        else:socket.default_value=x
    def add(self,name,inputs=(),**kw):
        n=self.tree.nodes.new('ShaderNode'+name)
        for key,value in kw.items():setattr(n,key,value)
        for key,v in (inputs.items() if isinstance(inputs,dict) else enumerate(inputs)):self.put(n.inputs[key],v)
        i=len(self.tree.nodes)-1
        n.location=(-1700+215*(i//5),950-430*(i%5))
        return n
    def set(self,**kw):
        for k,v in kw.items():self.put(self.p.inputs[k.replace('_',' ')],v)
    def math(self,op,a,b):return self.add('Math',[a,b],operation=op).outputs[0]
    def mul(self,a,b):return self.math('MULTIPLY',a,b)
    def plus(self,a,b):return self.math('ADD',a,b)
    def dot(self,a,b):return self.add('VectorMath',[a,b],operation='DOT_PRODUCT').outputs['Value']
    def mix(self,f,a,b):return self.add('MixRGB',[f,a,b]).outputs[0]
    def ramp(self,x,a,b,u=0,v=1):return self.add('MapRange',[x,a,b,u,v],clamp=True,interpolation_type='SMOOTHSTEP').outputs[0]
    def noise(self,x,s,d=4):return self.add('TexNoise',{'Vector':x,'Scale':s,'Detail':d,'Roughness':.63}).outputs['Fac']
    def bump(self,h,s,d,normal=None):
        inp={'Strength':s,'Distance':d,'Height':h}
        if normal is not None:inp['Normal']=normal
        return self.add('Bump',inp).outputs[0]
    def wind(self,x,a,b,c):
        return self.add('CombineXYZ',[self.dot(x,W*a),self.dot(x,ACROSS*b),self.dot(x,Z*c)]).outputs[0]


def snow_material():
    s=Surface(SNOW)
    s.p.subsurface_method='BURLEY'
    macro=s.noise(s.wind(s.xyz,.36,2.1,1.6),1.4,5)
    crust=s.noise(s.wind(s.xyz,.72,1.45,1.3),22,3)
    grains=s.add('TexVoronoi',{'Vector':s.xyz,'Scale':260}).outputs['Distance']
    spec=s.ramp(grains,.09,.39,1,0)
    ice=s.ramp(s.plus(macro,s.mul(crust,.35)),.36,.88)
    base=s.mix(ice,(.41,.57,.74,1),(.92,.956,.994,1))
    n=s.bump(macro,.46,.044)
    n=s.bump(crust,.34,.0065,n)
    n=s.bump(grains,.21,.00055,n)
    s.set(Base_Color=base,IOR=1.31,Subsurface_Weight=.72,Subsurface_Radius=(.35,.68,1.),Subsurface_Scale=.06,
          Roughness=s.ramp(spec,0,1,.72,.24),Coat_Weight=s.mul(spec,.40),Coat_Roughness=.17,Normal=n)
    return s.mat


def mist_material():
    s=Surface('MX / R21 Spindrift',True)
    motion=s.add('VectorMath',[s.xyz,(0,0,0)],operation='SUBTRACT')
    offset=motion.inputs[1]
    for f in (600,730):
        offset.default_value=W*((f-666)*3.8/24)
        offset.keyframe_insert('default_value',frame=f)
    for layer in s.tree.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for k in fc.keyframe_points:k.interpolation='LINEAR'
    wisps=s.noise(s.wind(motion.outputs[0],.24,1.75,4.6),1.47)
    s.set(Color=(.78,.89,1,1),Anisotropy=.34,Density=s.ramp(wisps,.39,.68,0,.026))
    return s.mat


def mesh(c,name,verts,faces,mat,origin,smooth=False):
    me=D.meshes.new(name)
    me.from_pydata(verts,[],faces);me.update();me.materials.append(mat)
    if smooth:me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),dtype=bool))
    o=O.new(name,me);o.location=origin;c.objects.link(o)
    return o


def randfield(x,y,seed):
    tab=np.random.default_rng(seed).uniform(-1.,1.,(257,257))
    i=np.floor(x).astype(int);j=np.floor(y).astype(int)
    a=x-i;b=y-j
    a*=a*(3.-2*a);b*=b*(3.-2*b)
    def row(k):return (1-a)*tab[i%257,k%257]+a*tab[(i+1)%257,k%257]
    return row(j)*(1-b)+row(j+1)*b


def ease(x):
    v=np.clip(x,0.,1.)
    return v*v*(3.-2*v)


def surface(c,root):
    # Nonuniform axes concentrate centimetre samples on the lip and the footprints.
    def axis(a,b,d,e):return np.r_[np.linspace(a,b,66,endpoint=False),np.linspace(b,d,507,endpoint=False),np.linspace(d,e,67)]
    ax=axis(-17,-5.8,4.9,17);ay=axis(-11,-3.,7.2,17)
    x,y=np.meshgrid(ax,ay)
    dx=x*R.x+y*U.x;dy=x*R.y+y*U.y
    land=O['Traverse / wind cornice']
    base=BVHTree.FromObject(land,bpy.context.evaluated_depsgraph_get())
    origin=root.matrix_world.translation.copy()-STEP
    datum=land.matrix_world.inverted()@origin
    assert land.matrix_world.to_3x3().is_identity
    def ground(a,b):
        q=base.ray_cast((datum.x+a,datum.y+b,datum.z+60),-Z,150)[0]
        return q.z-datum.z
    bed=np.fromiter((ground(a,b) for a,b in zip(dx.flat,dy.flat)),float,count=x.size).reshape(x.shape)
    u=dx*W.x+dy*W.y;v=dx*ACROSS.x+dy*ACROSS.y
    shear=randfield(u*.44,v*.76,20)
    q=v+.21*shear+.08*randfield(u*.86,v*2.25,19)+.026*randfield(u*2,v*4.5,4)
    cover=.19+.071*randfield(u*.44,q*1.16,8)+.038*randfield(u*.8,q*2.7,84)
    # Each eroded crust layer has a shallow windward ramp and a fractured steep face.
    for i,(period,amp) in enumerate(((1.37,.17),(.69,.094),(.317,.045),(.154,.017))):
        phase=(q/period+.24*randfield(u*.33/period,v*.5/period,44+i)+i*.17)%1
        blade=np.minimum(phase/.83,(1-phase)/.17)
        strength=ease(.57+.78*randfield(u*.53/period,v*.86/period,62+i))
        cover+=amp*strength*(blade**1.8-.8*np.exp(-((phase-.965)/.067)**2))
    cover+=.009*randfield(u*8,q*20,41)+.005*randfield(u*19,q*37,82)
    cover+=.044*np.floor(3.4*randfield(u*.27,q*1.15,88))*.46
    # Build a thin cornice along the 406 m contour, leaving the original plunge intact.
    lip=ease((y-1.35)/2.8)*ease((7.8-y)/2.1)*ease((bed+1.1)/.88)
    cover+=lip*(.12+.092*shear+.055*randfield(u*1.22,q*2,38))
    cover+=lip*.052*ease((q+.1*shear-3.8)*8)
    fade=ease(np.minimum.reduce([x+17,17-x,y+11,17-y])/3.3)*ease((bed+5)/3.5)
    z=bed+np.maximum(.013,cover)*fade-.38*(1-fade)**3
    # A concave notch ahead of the tread and a swept, raised wind lip on its
    # left flank. Release the central tower and cables all the way to the valley.
    brink=3.025-.20*x+.055*shear+.034*randfield(u*2,q*3,114)
    notch=ease((y-brink)/.36)*ease((x+.46)/.44)*ease((4-x)/1.2)*ease((9-y)/1.4)
    z=bed+(z-bed)*(1-.96*notch)
    flank=ease((x+.93)/.92)*ease((1.35-x)/1.12)*ease((y-3.18)/1.7)*ease((6.-y)/.97)
    blade=.48+.044*shear+.035*randfield(u*.32,q*4,16)+.02*randfield(u*1.55,q*12,21)-.094*x
    z+=flank*np.maximum(0,blade-z)
    # Boot soles and the alternating compressed track follow the actual actor's stance.
    right,forward=[root.matrix_world.to_3x3().col[j] for j in (0,1)]
    a=right.x*(dx-STEP.x)+right.y*(dy-STEP.y)
    b=forward.x*(dx-STEP.x)+forward.y*(dy-STEP.y)
    z=STEP.z+.003+(z-STEP.z-.003)*ease((np.hypot(a,b)-.39)/.73)
    for n in range(8):
        s=(-1)**n
        heel=b+.49+n*.53
        rx=(a-.114*s+.113*n+.005*n*n-.09*s*heel)/.091
        ry=(heel-.043)/.179
        d=(rx**4+ry**4)**.25
        z+=.014*np.exp(-((d-1.04)/.18)**2)-(.045+.006*np.cos(heel*178))*ease((1.03-d)/.31)
    xyz=np.stack((dx,dy,z),axis=-1).reshape(-1,3)
    n=len(ax);idx=np.arange(x.size).reshape(x.shape)
    a=idx[:-1,:-1].ravel();faces=np.stack([a,a+1,a+1+n,a+n],axis=1)
    obj=mesh(c,RIDGE,xyz.tolist(),faces.tolist(),snow_material(),origin,True)
    # Every open boundary sample must terminate below the existing rock, even at the corners.
    edge=np.r_[idx[0,:],idx[-1,:],idx[1:-1,0],idx[1:-1,-1]]
    buried=float((bed-z).flat[edge].min());assert buried>.30
    def height(u,v):
        i=np.searchsorted(ax,u)-1;j=np.searchsorted(ay,v)-1
        fx=(u-ax[i])/(ax[i+1]-ax[i]);fy=(v-ay[j])/(ay[j+1]-ay[j])
        return float((1-fy)*((1-fx)*z[j,i]+fx*z[j,i+1])+fy*((1-fx)*z[j+1,i]+fx*z[j+1,i+1]))
    return height,dict(vertices=len(xyz),grid=[len(ax),len(ay)],area_m=[34,28],boundary_samples=len(edge),buried_m=buried,prints=8)


def mist(c,height,origin):
    # One closed shell follows the brink. Feather its height at all four edges.
    n,m=105,54
    verts=[];faces=[]
    for top in (0,1):
        for j in range(m):
            for i in range(n):
                u=i/(n-1);v=j/(m-1)
                x=u*10-6;y=2.4+v*3.4-.28*x
                depth=.018+.63*(sin(pi*u)*sin(pi*v))**.56
                verts.append(tuple(R*x+U*y+Z*(height(x,y)+.05+depth*top)))
    for j in range(m-1):
        for i in range(n-1):
            k=i+j*n;face=(k,k+1,k+n+1,k+n)
            faces.extend([face[::-1],tuple(a+n*m for a in face)])
    idx=np.arange(m*n).reshape((m,n))
    edge=np.r_[idx[0,:-1],idx[:-1,-1],idx[-1,:0:-1],idx[:0:-1,0]]
    for a,b in zip(edge,np.roll(edge,-1)):faces.append((a,b,b+m*n,a+m*n))
    ob=mesh(c,DRIFT,verts,faces,mist_material(),origin)
    ob.visible_shadow=False
    ob.hide_viewport=True


def build(c,root):
    proxies=cut_proxies()
    height,info=surface(c,root)
    origin=root.matrix_world.translation.copy()-STEP
    # Keep the sight line to the pier clear across the entire camera move.
    mist(c,height,origin)
    bpy.context.view_layer.update()
    return dict(advance_m=ADVANCE_M,step_world=list(STEP),stance=list(root.matrix_world.translation),proxies=proxies,center=list(CENTER),radius=24,surface=info,crags=[],wind=list(W),drift_m=[.05,.698],peak_density=.026)


def feet_check(feet):
    obj=O[RIDGE]
    tree=BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())
    contact=[]
    for foot in feet:
        tr=obj.matrix_world.inverted()@foot.matrix_world
        samples=[]
        for x in (-.064,0,.064):
            for y in (-.092,.048,.188):
                pt=tr@V((x,y,0))
                q=tree.ray_cast(pt+Z*.3,-Z,.6)[0]
                samples.append(q.z-pt.z)
        assert min(samples)>0 and max(samples)<.012,samples
        contact.append(dict(boot=foot.name,tests=len(samples),inset_m=[min(samples),max(samples)]))
    return contact


def frame_coverage(scene):
    # Project actual vertices through the evaluated camera. Record the first
    # snow and rock silhouette pixels in 16-pixel columns, after the shoulder.
    result={}
    for f in (642,672,702):
        scene.frame_set(f)
        cam=O['S01 / OTS Explorer']
        columns=np.full(64,576,dtype=int)
        crags=0
        for obj in D.collections[GROUP].objects:
            if obj.name!=RIDGE and not obj.name.startswith(CRAGS):continue
            mat=np.array(cam.matrix_world.inverted()@obj.matrix_world)
            pts=np.empty(len(obj.data.vertices)*3,dtype='f')
            obj.data.vertices.foreach_get('co',pts)
            co=pts.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]
            co=co[co[:,2]<-.055]
            x,y=(co[:,:2]/(-co[:,2:3])*(1024*cam.data.lens/cam.data.sensor_width)).T
            x=512+x;y=288-y
            view=(x>=320)&(x<1024)&(y<576)&(y>0)
            if obj.name==RIDGE:np.minimum.at(columns,(x[view]//16).astype(int),y[view].astype(int))
            else:crags+=int(view.sum())
        row=dict(max_snow_px=int(576-min(columns)),tower_snow_px=int(576-min(columns[37:60])),crag_vertices=crags,columns_px=(576-columns[20:]).tolist())
        print('OTS BRINK',f,row,flush=True)
        result[str(f)]=row
    return result


def verify(info,scene):
    from bpy_extras.object_utils import world_to_camera_view
    assert not info['crags'] and not any(o.name.startswith(CRAGS) for o in O)
    scene.frame_set(718)
    assert scene.camera.name.startswith('M06')
    deps=bpy.context.evaluated_depsgraph_get()
    expected={name:[] for name in info['proxies']}
    for name,row in info['proxies'].items():
        o=O[name]
        expected[name]=[o.matrix_world@v.co for v in o.data.vertices if (o.matrix_world@v.co-CENTER).length>=24]
        assert len(expected[name])==row['kept']
    for ob in deps.object_instances:
        if ob.is_instance and ob.parent and ob.parent.name in expected:
            points=expected[ob.parent.name]
            i=next(i for i,p in enumerate(points) if (ob.matrix_world.translation-p).length<.002)
            points.pop(i)
    assert not any(expected.values())
    assert not O[DRIFT].visible_shadow
    obj=O[RIDGE]
    assert len(obj.data.vertices)==info['surface']['vertices']
    land=O['Traverse / wind cornice']
    rock=BVHTree.FromObject(land,deps)
    tr=land.matrix_world.inverted()@obj.matrix_world
    nx,ny=info['surface']['grid']
    idx=np.arange(nx*ny).reshape(ny,nx)
    edge=np.r_[idx[0,:],idx[-1,:],idx[1:-1,0],idx[1:-1,-1]]
    visible=0;depth=[]
    for i in edge:
        v=obj.data.vertices[int(i)].co
        proj=world_to_camera_view(scene,scene.camera,obj.matrix_world@v)
        if 0<=proj.x<=1 and 0<=proj.y<=1 and proj.z>0:visible+=1
        pt=tr@v
        q=rock.ray_cast(pt+Z*2,-Z,4)[0]
        depth.append(q.z-pt.z)
    assert min(depth)>.3
    print('M06 boundary inset',min(depth),visible,len(edge),flush=True)
    s=next(n for n in D.materials[SNOW].node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    assert abs(s.inputs['Subsurface Weight'].default_value-.72)<.0001
    assert abs(s.inputs['Subsurface Scale'].default_value-.06)<.0001
    return dict(camera=scene.camera.name,frame=718,edge_samples=len(edge),in_frustum=visible,min_inset_m=min(depth),outside_instances_preserved=True)
