"""SL06, persistent world-space R2 snow. Assembly only. No file saves/handlers."""
import bpy, math, json
import numpy as np
from pathlib import Path
from mathutils import Vector, Quaternion, Euler, Matrix

NAME='SL06 · 世界风雪 R2'
SEED=220301
CUT=(1,181,241,601,691,781,931,1081,1180,1319,1393,1579,1633,2083)
OLD=tuple('Wind / snow exposure '+key for key in 'S01 S02 S05 S06 T05 T06 T08 T09 T12'.split())+(
 'PV / Spindrift / S03','PV / Spindrift / S04','R22.3 / S01 Body Crosswind',
 'R22.3 / S01 Body Impact Spray','实装雪场 640','实装雪场 662','实装雪场 752')

def unit(v):return v/np.maximum(1.e-10,np.linalg.norm(v,axis=-1,keepdims=True))

def wind_axis():
    file=Path(__file__).resolve().parent.parent/'wind'/'axis.json'
    h=np.array(json.loads(file.read_text(encoding='utf-8-sig'))['axis'] if file.exists() else [.741797,-.670625,0],float)
    if h.shape!=(3,) or not np.isfinite(h).all() or np.linalg.norm(h[:2])<1.e-6:raise ValueError('wind axis')
    h[2]=0; h=unit(h)
    return h,('wind/axis.json' if file.exists() else 'R2 fallback')

def curves(o):
    ad=o.animation_data
    if ad and ad.action:
        b=ad.action.layers[0].strips[0].channelbag(ad.action_slot)
        if b:return {(f.data_path,f.array_index):f.evaluate for f in b.fcurves}
    return {}

def pose(o):
    # Read baked camera/rig actions to place seed volumes. Never change the playhead.
    fc=curves(o); parent=pose(o.parent) if o.parent else None
    inv=o.matrix_parent_inverse.copy(); quat=o.rotation_mode=='QUATERNION'
    def channel(key):
        src=tuple(getattr(o,key)); funcs=[fc.get((key,i)) for i in range(len(src))]
        return lambda t:tuple(fn(t) if fn else x for fn,x in zip(funcs,src))
    loc=channel('location');rot=channel('rotation_quaternion' if quat else 'rotation_euler')
    def evaluate(t):
        q=Quaternion(rot(t)).normalized() if quat else Euler(rot(t)).to_quaternion()
        m=Matrix.LocRotScale(Vector(loc(t)),q,None)
        return parent(t) @ inv @ m if parent else m
    return evaluate

def weather(f):
    # Integrated R2 pulses, continuous through cuts, plus slower crosswind and lift.
    t=(f-1.)/30.; cycles=np.floor(t/6.); local=t-6.*cycles
    area=cycles*(4*.116*4/3); gust=np.zeros_like(t)
    for c in (.85,2.25,3.75,5.15):
        x=np.clip((local-c+.116)/.232,0,1)
        area+=.116*4/3*x*x*(3-2*x);gust+=4*x*(1-x)
    a=3.65*(t-6.25)
    return (np.stack([area,2.05*np.sin(a)+.77*np.sin(6.4*t),2.62*np.sin(a-1.05)+.55*np.cos(5.2*t)],1),
            np.stack([gust,7.4825*np.cos(a)+4.928*np.cos(6.4*t),9.563*np.cos(a-1.05)-2.86*np.sin(5.2*t)],1))

def paths(scene):
    cams={m.frame:m.camera for m in scene.timeline_markers if m.camera}
    xyz=np.zeros((2084,3)); R=np.zeros((2084,3,3)); lens=np.zeros(2084)
    vel=xyz.copy();omega=xyz.copy(); shots=np.zeros(2084)
    for i,(start,end) in enumerate(zip(CUT,CUT[1:]),1):
        cam=cams[start]; read=pose(cam); fl=curves(cam.data).get(('lens',0),lambda t:cam.data.lens)
        for f in range(start,end):
            m=read(f);xyz[f]=m.translation;R[f]=m.to_quaternion().to_matrix()
            lens[f]=fl(f)/cam.data.sensor_width;shots[f]=i
        ix=slice(start,end);vel[ix]=np.gradient(xyz[ix],axis=0)*30
        spin=np.gradient(R[ix],axis=0) @ R[ix].transpose(0,2,1)*30
        omega[ix]=spin[:,[2,0,1],[1,2,0]]
    for a in (xyz,R,vel,omega,lens,shots):a[0]=a[1];a[-1]=a[-2]
    return xyz,R,lens,vel,omega,shots

def recipe(i):
    # z range, half-life frames, live candidates, width @1280, opacity
    if i==2:return [(345,475,64,1050,.92,.45),(125,290,64,1240,1.16,.59),
        (35,99,17,1070,1.53,.61),(11,34,6,370,2.3,.47),(5,14,3.1,26,4.1,.28)]
    if i==1:return [(26,62,25,650,.83,.45),(8,24,11,530,1.2,.57),(3,8.2,5,215,1.86,.47),
        (1.55,3.9,2.3,49,2.35,.26),(.84,2.1,1.7,9,5.9,.22),(1.6,3.3,4.3,67,1.4,.43)]
    if i in (3,13):return [(112,235,13,390,1.02,.44),(48,111,7,245,1.41,.48),
        (23,52,4,98,2.05,.41),(15,26,2.8,21,2.65,.28)]
    k=.64 if i==7 else 1.;d=1.7 if i==7 else 1.
    b={4:1.22,5:1.22,6:1.15,7:1.12,8:.84,9:.83,10:.79,11:.72,12:.48}[i]
    return [(37*d,102*d,29*k,540*b,.88,.43),(13*d,36*d,16*k,410*b,1.26,.55),
        (5*d,14*d,7*k,186*b,1.79,.49),(2.3*d,6*d,3.7*k,47*b,2.32,.32),(1.2*d,3.8*d,2.3*k,6*b,4.88,.21)]

def cohort(i,j,spec,path,basis,serial):
    lo,hi,span,live,width,opacity=spec; start,end=CUT[i-1:i+1]
    xyz,R,focal=path[:3]; axis,U,V=basis; long=i==2 and j<2
    rng=np.random.default_rng(SEED+3571*j+7919*i)
    n=int(live) if long else math.ceil(live*(end-start+2*span)/(2*span))
    def rand():return rng.random(n)
    group=rng.integers(0,max(8,n//14),n)
    def common():return rng.random(int(group.max()+1))[group]
    packet=rand()<.64
    def mix(x,y):return np.where(packet,x,y)
    t0=start-span+(end-start+2*span)*mix(common(),rand())+mix(rng.normal(0,span*.16,n),0.)
    if long:t0[:]=210.
    ref=np.clip(np.rint(t0),start,end-1).astype(int)
    z=lo+(hi-lo)*np.clip(mix(common()+rng.normal(0,.082,n),rand()),0,1)
    x=mix(common()*1.17-.585+rng.normal(0,.069,n),rand()*1.24-.62)
    y=mix(common()*.69-.345+rng.normal(0,.036,n)-.09*x,rand()*.71-.355)
    if j==4:x=np.where(abs(x)<.16,x+np.where(x<0,-.23,.23),x)
    ray=np.stack((x/focal[ref],y/focal[ref],-np.ones(n)),1)
    p=xyz[ref]+np.einsum('ijk,ik->ij',R[ref],ray)*z[:,None]
    if j==5:p=np.array([-1233.16,-652.89,407.18])+rng.normal(size=(n,3))*[.54,.49,.34]
    seed=rand();speed=24.+2.*rng.integers(0,8,n)
    stream=axis+(.22*(common()-.5)+.18*(rand()-.5))[:,None]*U
    stream+=(.32*(common()-.5)+.12*(rand()-.5))[:,None]*V
    if j==4:stream=.45*stream+.96*R[ref,:,2]
    if j==5:speed*=.27
    stream=unit(stream)
    # R2 snow.py gust and snow_motion_r2.rotate / grade, stable before culling.
    a,b,c=p@axis,p@U,p@V
    env=.46+.29*np.sin(.71*b+.3*c)+.25*np.cos(.53*c-.23*b)
    r=np.clip((seed-.75)/.24,0,1);rare=r*r*(3.-2.*r)
    amp=(.041+.11*env)*(.39+seed*.45)+rare*(.14+.26*env)
    phi=math.tau*np.mod(seed*17.61803398875+.347,1.)
    u=(np.cos(phi)[:,None]*U+np.sin(phi)[:,None]*V)*(1.21*amp[:,None]);v=np.cross(axis,u)*.91
    sec=(t0-1)/30.; q=1.19*a+.54*b+.82*c-2.47*sec;r=.72*a+.75*b-.425*c+1.75*sec
    g=np.mod(seed*71.5278+.113,1.)
    scale=(1.07+.44*g**1.8 if j==4 else .71+1.33*g**2.25 if j==3 else .50+1.32*g**1.9)
    radius=width*.5*scale*(.72+.60*rand())*z/(1280*focal[ref])
    if j==5:radius=.0007+.0018*rand()**2
    alpha=np.clip(opacity*(.59+.68*rand())*mix(.86+.35*common(),.73),.05,.86)
    expo=.0010+.0054*rand()**1.6
    if j==5:expo*=.65
    if i in (3,13):expo*=.51
    if i==2 and j==0:expo*=1.65
    size=np.stack([radius,expo,alpha],1);clock=np.stack([t0,span*(.76+.48*rand()),speed],1)
    orbit=np.stack([q%math.tau,r%math.tau,.6+.65*common()],1)
    def col(x):return np.full(n,x,dtype=np.int32)
    p-=stream*((ref-t0)*speed/30.)[:,None]
    return {'position':p,'sl_clock':clock,'sl_flow':stream,'sl_u':u,'sl_v':v,'sl_spin':orbit,
            'sl_origin':weather(t0)[0],'sl_size':size,'sl_layer':col(j),'sl_shot':col(i),
            'sl_id':np.arange(serial,serial+n,dtype=np.int32)}


def mesh_data(path,basis):
    blocks=[];count=0;totals=[]
    for i in range(1,14):
        start=count
        for j,spec in enumerate(recipe(i)):
            row=cohort(i,j,spec,path,basis,count+1)
            count+=len(row['position']);blocks.append(row)
        totals.append(count-start)
    # The first 2084 non-rendering rows are the shutter/field lookup table.
    # They feed Sample Index only and never become particles.
    eye,R,lens,vel,omega,shots=path;shift,rate=weather(np.arange(2084,dtype=float))
    head=dict(position=eye,sl_u=vel,sl_v=omega,sl_origin=shift,sl_flow=rate,
              sl_spin=np.stack([shots,lens,np.where(np.isin(shots,[3,13]),13.,.62)],1))
    mesh=bpy.data.meshes.new(NAME);mesh.vertices.add(2084+count)
    for key in blocks[0]:
        vector=blocks[0][key].ndim==2
        data=np.concatenate([head.get(key,np.zeros((2084,3) if vector else 2084))]+[row[key] for row in blocks])
        if key=='position':mesh.vertices.foreach_set('co',data.astype('f').ravel())
        else:
            a=mesh.attributes.new(key,'FLOAT_VECTOR' if vector else 'INT','POINT')
            a.data.foreach_set('vector' if vector else 'value',data.astype('f' if vector else 'i').ravel())
    mesh.update();return mesh,totals


def shader():
    m=bpy.data.materials.new(NAME);m.use_nodes=True
    if hasattr(m.cycles,'emission_sampling'):m.cycles.emission_sampling='NONE'
    t=m.node_tree;t.nodes.clear()
    def n(kind,x,y):
        a=t.nodes.new('ShaderNode'+kind);a.location=(x,y);return a
    def link(a,b,i):t.links.new(a,b.inputs[i])
    uv=n('Attribute',-940,320);uv.attribute_name='sl_uv'
    a=n('Attribute',-530,80);a.attribute_name='sl_alpha'
    dist=n('VectorMath',-745,320);dist.operation='DOT_PRODUCT';link(uv.outputs['Vector'],dist,0);link(uv.outputs['Vector'],dist,1)
    soft=n('Math',-540,320);soft.operation='SUBTRACT';soft.use_clamp=True;soft.inputs[0].default_value=1;link(dist.outputs['Value'],soft,1)
    fac=n('Math',-320,310);fac.operation='MULTIPLY';link(a.outputs['Fac'],fac,0);link(soft.outputs[0],fac,1)
    clear=n('BsdfTransparent',-255,45);light=n('Emission',-255,-110)
    light.inputs[0].default_value=(.64,.8,1.,1.);light.inputs[1].default_value=1.6
    mix=n('MixShader',0,180);link(fac.outputs[0],mix,0);link(clear.outputs[0],mix,1);link(light.outputs[0],mix,2)
    link(mix.outputs[0],n('OutputMaterial',220,180),0)
    return m


def graph(basis,material):
    # Fields are evaluated on the surviving seed points, before realising the
    # flake quads. Their centre never reads camera translation or rotation.
    tree=bpy.data.node_groups.new(NAME,'GeometryNodeTree');tree.is_modifier=True
    for io in ('INPUT','OUTPUT'):tree.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    levels={};rows={}
    def node(kind,**args):
        n=tree.nodes.new(kind)
        for k,v in args.items():setattr(n,k,v)
        return n
    def put(n,idx,v):
        if isinstance(v,bpy.types.NodeSocket):tree.links.new(v,n.inputs[idx])
        else:n.inputs[idx].default_value=v
    def calc(op,*args):
        n=node('ShaderNodeMath',operation=op)
        for k,x in enumerate(args):put(n,k,x)
        return n.outputs[0]
    def vec(op,a,b=None):
        n=node('ShaderNodeVectorMath',operation=op);put(n,0,a)
        if b is not None:put(n,3 if op=='SCALE' else 1,b)
        return n.outputs['Value' if op in ('LENGTH','DOT_PRODUCT','DISTANCE') else 'Vector']
    def attr(name,dtype='FLOAT_VECTOR'):
        n=node('GeometryNodeInputNamedAttribute',data_type=dtype);put(n,0,name);return n.outputs['Attribute']
    def split(a):
        n=node('ShaderNodeSeparateXYZ');put(n,0,a);return tuple(n.outputs)
    def write(geo,name,x,dtype='FLOAT_VECTOR'):
        n=node('GeometryNodeStoreNamedAttribute',data_type=dtype,domain='POINT')
        for k,v in [('Geometry',geo),('Name',name),('Value',x)]:put(n,k,v)
        return n.outputs[0]
    def sub(a,b):return calc('SUBTRACT',a,b)
    def mul(a,b):return calc('MULTIPLY',a,b)
    def add(a,b):return calc('ADD',a,b)
    def div(a,b):return calc('DIVIDE',a,b)
    def mx(a,b):return calc('MAXIMUM',a,b)
    def mn(a,b):return calc('MINIMUM',a,b)
    def clip(x):return mn(1.,mx(0.,x))
    def plus(a,b):return vec('ADD',a,b)
    def minus(a,b):return vec('SUBTRACT',a,b)
    def scale(a,b):return vec('SCALE',a,b)
    def norm(a):return vec('NORMALIZE',a)
    def cross(a,b):return vec('CROSS_PRODUCT',a,b)
    def length(a):return vec('LENGTH',a)
    def cos(a):return calc('COSINE',a)
    def sin(a):return calc('SINE',a)
    def remove(geo,sel):
        n=node('GeometryNodeDeleteGeometry',domain='POINT');put(n,0,geo);put(n,1,sel);return n.outputs[0]
    geo=node('NodeGroupInput').outputs[0];pos=node('GeometryNodeInputPosition').outputs[0]
    time=node('GeometryNodeInputSceneTime').outputs['Frame'];f=calc('ROUND',time)
    def table(x):
        n=node('GeometryNodeSampleIndex',data_type='FLOAT_VECTOR',domain='POINT',clamp=True)
        put(n,'Geometry',geo);put(n,'Value',x);put(n,'Index',f);return n.outputs['Value']
    axis,U,V=basis
    timing=attr('sl_clock');origin=attr('sl_origin');flow=attr('sl_flow');spin=attr('sl_spin')
    u=attr('sl_u');v=attr('sl_v');eye=table(pos);vel=table(u);omega=table(v)
    shot,lens,clear=split(table(spin));t0,life,speed=split(timing);q,r,gain=split(spin)
    radius,expo,alpha=split(attr('sl_size'))
    age=sub(time,t0);absage=calc('ABSOLUTE',age);dt=div(age,30.)
    outside=calc('GREATER_THAN',calc('ABSOLUTE',sub(shot,attr('sl_shot','INT'))),.1)
    active=remove(geo,mx(outside,calc('GREATER_THAN',absage,life)))
    # Integral and its derivative use the same clock including shutter subframes.
    rate=table(flow);diff=plus(minus(table(origin),origin),scale(rate,div(sub(time,f),30.)))
    area,lateral,lift=split(diff);gust,dc,dh=split(rate)
    boost=sub(46.,speed);travel=add(mul(dt,speed),mul(boost,area));s=add(speed,mul(boost,gust))
    a=add(q,sub(mul(1.19,travel),mul(2.47,dt)));b=add(r,add(mul(.72,travel),mul(1.75,dt)))
    def motion(d,x,y,j,k):return plus(plus(scale(flow,d),scale(plus(scale(U,x),scale(V,y)),gain)),plus(scale(u,j),scale(v,k)))
    center=plus(pos,motion(travel,lateral,lift,sin(a),sin(b)))
    velocity=motion(s,dc,dh,mul(cos(a),sub(mul(1.19,s),2.47)),mul(cos(b),add(mul(.72,s),1.75)))
    ray=minus(center,eye);depth=length(ray);view=norm(ray)
    # Optical path enters only apparent short exposure and clearance, never advection.
    rel=minus(minus(velocity,vel),cross(omega,ray));side=norm(cross(view,rel));direction=cross(side,view)
    transverse=length(cross(view,rel));pixel=div(depth,mul(1280.,lens))
    width=mn(radius,mul(pixel,5.8));half=mx(mul(1.14,width),mn(mul(.5,mul(transverse,expo)),mn(mul(10.,width),mul(14.,pixel))))
    # Reject near-camera samples and the entire foreground cone of the S01 hood.
    hood=minus((-1233.16235,-652.89471,407.81418),eye)
    before=calc('LESS_THAN',depth,add(length(hood),.28));is_one=calc('LESS_THAN',shot,1.5)
    along=vec('DOT_PRODUCT',view,norm(hood));miss=length(cross(hood,view))
    avoid=mul(mul(before,is_one),mul(calc('GREATER_THAN',along,0.),calc('LESS_THAN',miss,.39)))
    gap=sub(sub(depth,clear),add(half,width))
    active=remove(active,mx(avoid,calc('LESS_THAN',gap,0.)))
    fade=mul(clip(mul(3.8,sub(1.,div(absage,life)))),clip(div(gap,mul(.34,clear))))
    active=write(active,'sl_alpha',mul(alpha,fade),'FLOAT')
    active=write(active,'sl_along',scale(direction,half));active=write(active,'sl_side',scale(side,width))
    n=node('GeometryNodeSetPosition');put(n,0,active);put(n,'Position',center);active=n.outputs[0]
    grid=node('GeometryNodeMeshGrid');put(grid,'Size X',2.);put(grid,'Size Y',2.);put(grid,'Vertices X',2);put(grid,'Vertices Y',2)
    proto=write(grid.outputs[0],'sl_uv',pos)
    inst=node('GeometryNodeInstanceOnPoints');put(inst,'Points',active);put(inst,'Instance',proto);put(inst,'Scale',(0.,0.,0.))
    real=node('GeometryNodeRealizeInstances');put(real,0,inst.outputs[0]);x,y,_=split(attr('sl_uv'))
    offset=plus(scale(attr('sl_along'),x),scale(attr('sl_side'),y))
    move=node('GeometryNodeSetPosition');put(move,0,real.outputs[0]);put(move,'Offset',offset)
    mat=node('GeometryNodeSetMaterial');put(mat,0,move.outputs[0]);put(mat,'Material',material)
    out=node('NodeGroupOutput');put(out,0,mat.outputs[0])
    for n in tree.nodes:
        lvl=1+max((levels.get(link.from_node,0) for socket in n.inputs for link in socket.links),default=-1)
        levels[n]=lvl;n.location=(lvl*195,-rows.get(lvl,0)*280);rows[lvl]=rows.get(lvl,0)+1
    return tree


def apply(scene):
    h,source=wind_axis(); axis=unit(h+[0.,0.,-.15]); U=unit(np.cross(axis,[0.,0.,1.]));V=np.cross(axis,U)
    old=scene.objects.get(NAME)
    if old is not None:
        if not old.get('sl06_manifest'):raise ValueError('SL06 name already in use')
        report=json.loads(old['sl06_manifest'])
        if not np.allclose(h,report['axis']):raise ValueError('Wind changed: apply on original scene')
        return report
    path=paths(scene);basis=(axis,U,V)
    mesh,counts=mesh_data(path,basis);mat=shader();tree=graph(basis,mat)
    mesh.materials.append(mat)
    ob=bpy.data.objects.new(NAME,mesh);scene.collection.objects.link(ob)
    for key in ('visible_shadow','visible_diffuse','visible_glossy','visible_volume_scatter','use_motion_blur'):
        if hasattr(ob,key):setattr(ob,key,False)
    ob.visible_transmission=True
    if hasattr(ob.cycles,'use_motion_blur'):ob.cycles.use_motion_blur=False
    mod=ob.modifiers.new(NAME,'NODES');mod.node_group=tree
    retired=[]
    for key in OLD:
        x=scene.objects.get(key)
        if x is None:continue
        x.animation_data_clear();x.hide_render=True;x.hide_viewport=True;x.visible_camera=False;x.visible_transmission=False
        retired.append(key)
    report=dict(object=ob.name,axis=h.tolist(),source=source,wind=axis.tolist(),seed=SEED,
                seeds=sum(counts),shots=counts,nodes=len(tree.nodes),retired=retired)
    ob['sl06_manifest']=json.dumps(report,ensure_ascii=False)
    return report
