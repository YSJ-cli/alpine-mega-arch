"""Blizzard Edition. Blender 5.3.1 --background --factory-startup --disable-autoexec
--python-exit-code 9 <R19_final or R20_blizzard> -P work/build_r20_blizzard.py -- build|verify
Run the original render_angles_r19.py for production. Regular Python -B for stats/finish.
TEMP, TMP and cache roots must be redirected to D:/alpine-mega-arch/.tmp before launch.
"""
import sys, os, json, math, hashlib, datetime, time, shutil
from pathlib import Path
import numpy as np
ROOT=Path('D:/alpine-mega-arch')
BASE=ROOT/'outputs/Alpine_Transit_30s'
TMP=ROOT/'.tmp'
OUT=BASE/'angles_r20_blizzard'
SRC=BASE/'MX_assets_r19_final.blend'
DST=BASE/'MX_assets_r20_blizzard.blend'
AUDIT=OUT/'r20_blizzard_build_audit.json'
S5=BASE/'angles_r19_step5'
W=(.741797,-.670625,0.)
EV=.08
ENV=.125
RHO=.00385
SKYLIGHT=(.64,.85,1.06)
RIDGE=(.54,.68,.84)
# Regular / defocused clump / MidNear
EMISSION=(1.22,.86,1.28)
OPACITY=(.76,.50,.74)
FEATHER=(1.65,2.35,1.15)
BOKEH_SPEED=.76
BOKEH_FLUX=280
REGULAR_FLUX=380
MID_FLUX=2550
GUST_RATE=.22
GUST_SPEED=1.42
CENTER_WEIGHT=.32
FAR_ALPHA=.66
# Camera-space eddy offsets counter the magnification of the longest lenses.
REG_PIVOT=(1.66,0.,1.71,1.01,.075,.05)
CLUMP_PIVOT=(5.46,1.9,4.46,4.58,2.62,3.03)
MID_FRONT=(.11,.68,.38,.36,.56,0.621)
LAMPS={'Stormlight · 10°':(4.8,(.62,.78,1.)), 'Break / Western ribs':(48000,(.62,.72,.86)),
       'Break / Crown rim':(34000,(.60,.70,.85)), 'Break / Gate return':(43000,(.98,.548,.265)),
       'Break / Ice bounce':(62000,(.443,.776,1.))}
SNOW={'Blowing snow / clearjet':(1.43,.61),'Blowing snow / plumes':(1.63*1.12,.59),
      'Blowing snow / ashdust':(1.45,.60),'Ice / SnowBanner':(1.58*1.12,.61),
      'Ice / Entrained ice':(1.68*1.12,.60),'R8 / Stormlight / Foehn':(1.36,.59),
      'R8 / Stormlight / Front':(1.35,.62)}
HIDE=['frame > 120','abs(frame - 180.5) > 60.0','abs(frame - 300.5) > 60.0',
      'abs(frame - 420.5) > 60.0','abs(frame - 540.5) > 60.0','frame < 601']
FOG='MX / R20 Visibility Blizzard'
NEAR='MX / R20 Pelting Bokeh Flake'
MID='MX / R20 Driving Snow Streak'
if '--' in sys.argv:
    import bpy
    from mathutils import Vector
    sys.path.insert(0,str(ROOT/'work'))
    import build_r19_step5_cam_comp as s5
    import build_r19_step4_lights as s4
    from render_angles_r19 import ANGLE_TABLE,SHUTTER_TABLE,configure_cycles_gpu
    from build_r19_step5_cam_comp import drive
    D,S,O,M=bpy.data,bpy.context.scene,bpy.data.objects,bpy.data.materials
    assert bpy.app.version==(5,3,1) and Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    assert not bpy.context.preferences.filepaths.use_scripts_auto_execute


def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):
    assert p.resolve().is_relative_to(OUT)
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')


def baselines():
    before=read(OUT/'baseline_before.json')
    assert len(before)==8 and {r['Name'] for r in before}=={'MX_assets_'+k+'.blend' for k in (
        'r16','r17_p0fix','r18_atmo_turb','r18_2_clouds','r18_3_clouds_scale','r19_step3_mats_cables',
        'r19_step4_lights','r19_final')}
    rows=[]
    for row in before:
        p=BASE/row['Name']
        assert p.resolve()==p and (not DST.exists() or not DST.samefile(p))
        st=p.stat()
        sec,ns=divmod(st.st_mtime_ns,10**9)
        dt=datetime.datetime.fromtimestamp(sec,datetime.timezone.utc)
        rows.append(dict(Name=p.name,Length=st.st_size,LastWriteTimeUtc=f'{dt:%Y-%m-%dT%H:%M:%S}.{ns//100:07}Z'))
    assert rows==before,rows
    for version,h in [(17,'e1f97b3b01680da6cbc0129033aeaece17a9e17a2c2de6b0db72694b8462f8eb'),
                      (19,'f59fd6c33b9c7a201f69dadbcaf1bcdb6b3e2e165cc063aa822e654db1ab5f00')]:
        assert hashlib.sha256((ROOT/f'work/render_angles_r{version}.py').read_bytes()).hexdigest()==h
    return rows


def collection(name):
    c=D.collections.new('R20 / '+name)
    S.collection.children.link(c)
    return c


def material(name):
    m=M.new(name)
    if not m.node_tree:m.use_nodes=True
    m.node_tree.nodes.clear()
    return m


class Nodes:
    def __init__(self,tree):self.t=tree
    def plug(self,s,v):
        if isinstance(v,bpy.types.NodeSocket):self.t.links.new(v,s)
        else:s.default_value=v
    def new(self,kind,name,x,y,inputs=None,**props):
        n=self.t.nodes.new(kind)
        n.label=n.name='R20_'+name
        n.location=(x*213,y*180)
        for k,v in props.items():setattr(n,k,v)
        for k,v in (inputs or {}).items():self.plug(n.inputs[k],v)
        return n
    def op(self,op,name,x,y,*vs):
        return self.new('ShaderNodeMath',name,x,y,dict(enumerate(vs)),operation=op).outputs[0]
    def vec(self,op,name,x,y,a,b=None):
        ins={0:a}
        if b is not None:ins['Scale' if op=='SCALE' else 1]=b
        n=self.new('ShaderNodeVectorMath',name,x,y,ins,operation=op)
        return n.outputs['Value' if op in ('LENGTH','DOT_PRODUCT','DISTANCE') else 'Vector']
    def fade(self,name,x,y,value,lo,hi,bot=0.,top=1.,smooth=True):
        return self.new('ShaderNodeMapRange',name,x,y,{0:value,1:lo,2:hi,3:bot,4:top},
                        clamp=True,interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR').outputs[0]


def weather():
    assert S.world.name=='Oxygen'
    n=S.world.node_tree.nodes
    sky=n['Sky Texture']
    rot=sky.sun_rotation
    sky.sun_elevation,sky.air_density,sky.aerosol_density,sky.ozone_density=math.radians(5),1.32,1.68,1.44
    def setv(name,i,v):
        sock=n[name].inputs[i]
        assert not sock.is_linked
        sock.default_value=v
    def pair(code,a,b):
        setv('Mix (Legacy).'+code,'Color1',(*a,1))
        setv('Mix (Legacy).'+code,'Color2',(*b,1))
    setv('Math.095',0,.9)
    setv('Mix (Legacy).022',0,.06)
    pair('017',(.30,.42,.60),(.055,.095,.185))
    pair('018',(.20,.27,.38),(.045,.070,.115))
    setv('Background.001','Strength',.78)
    setv('Background','Strength',ENV)
    # Cool and compress only the camera-facing sky, including the warm solar break.
    skygraph=Nodes(S.world.node_tree)
    socket=n['Background.001'].inputs['Color']
    direct=socket.links[0].from_socket
    shoulder=skygraph.vec('MULTIPLY','Overcast shoulder',-5,13,direct,(.72,.63,.57))
    white=skygraph.vec('ADD','Cloud white',-4,13,shoulder,(1.,1.,1.))
    toned=skygraph.vec('DIVIDE','Storm sky',-3,13,direct,white)
    tint=skygraph.vec('MULTIPLY','Cold skylight',-2,13,toned,SKYLIGHT)
    skygraph.plug(socket,tint)
    assert sky.sun_rotation==rot
    n=M['rock'].node_tree.nodes
    setv('Math.080',0,.00046)
    setv('Math.079',0,.00086)
    pair('007',(.14,.22,.34),(.34,.44,.56))
    # The trial identified residual warm light in the rock aerial perspective,
    # downstream of the cold air color, independent of both area lights.
    assert n['Mix (Legacy).008'].blend_type=='ADD'
    setv('Mix (Legacy).008','Color2',(*RIDGE,1.))
    setv('Emission.001','Strength',.85)
    for name,(e,col) in LAMPS.items():
        d=O[name].data
        assert not d.animation_data and d.type in ('SUN','AREA')
        d.energy,d.color=e,col
    S.view_settings.exposure=EV
    banks={}
    for m in M:
        if not m.name.startswith(('R18.2 /','R18.3 /')) or not m.name.endswith(' / Droplets'):continue
        n=m.node_tree.nodes
        x=n['R18_2_SoftSky'].inputs['To Max']
        x.default_value*=.68
        setv('Principled Volume','Emission Color',(.48,.60,.76,1))
        banks[m.name]=x.default_value
    assert len(banks)==5
    for kind in ['Updraft','Inversion','Spindles']:
        n=M['Droplets · '+kind].node_tree.nodes
        setv('Principled Volume','Color',(.78,.85,.94,1.))
    changes={}
    for name,(boost,g) in SNOW.items():
        tr=M[name].node_tree
        n=tr.nodes
        vol=n['Principled Volume']
        assert vol.inputs['Density Attribute'].default_value=='density'
        socket=n['Math.014'].inputs[0] if name.endswith('clearjet') else n['R18_MulBase'].inputs[1]
        old=socket.default_value
        socket.default_value*=boost
        setv('Principled Volume','Anisotropy',g)
        out=n['Material Output'].inputs['Volume']
        # Preserve the R19 muted Front and Foehn routes. Activating both produced
        # a repeatable CUDA volume-shading fault at f666 in the first pass.
        restore=False
        changes[name]=dict(before=old,after=socket.default_value,multiplier=boost,g=g,reconnected=restore,volume_output_linked=out.is_linked)
    unshadowed=[]
    for o in O:
        if o.type=='VOLUME' and o.active_material and o.active_material.name in SNOW:
            o.visible_shadow=False
            unshadowed.append(o.name)
    for mist,rho in [('B07 Contact',.00449),('Tower Base',.00319)]:
        n=M['MX / R18 '+mist+' Mist'].node_tree.nodes
        setv('Math.003',1,rho)
        setv('Principled Volume','Emission Strength',0.)
    m=M['MX / wind snow particles']
    n=m.node_tree.nodes
    setv('Principled BSDF','Base Color',(.88,.93,1,1))
    setv('Principled BSDF','Roughness',.35)
    g=Nodes(m.node_tree)
    dist=g.new('ShaderNodeCameraData','Wind snow range',-4,0).outputs['View Distance']
    g.plug(n['Principled BSDF'].inputs['Alpha'],g.fade('Far crystals',-3,0,dist,2.5,6,0,FAR_ALPHA))
    old=[o for o in O if o.active_material==m]
    assert len(old)==4
    for o in old:o.visible_shadow=o.hide_render=False
    return dict(lamps=LAMPS,skylight=SKYLIGHT,ridge=RIDGE,wind=W,sun_rotation=rot,exposure=EV,ambient=ENV,cloud_peaks=banks,
                blowing=changes,shadow_off=unshadowed,far_fields=[o.name for o in old],far_alpha=FAR_ALPHA)


def visibility():
    c=collection('Blizzard Atmosphere')
    name='R20 / Visibility Blizzard'
    me=D.meshes.new(name)
    me.from_pydata([(x*1100,y*1200,z*320) for x in (-1,1) for y in (-1,1) for z in (-1,1)],[],
                    [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)])
    me.update()
    ob=O.new(name,me)
    c.objects.link(ob)
    ob.location=(0,-140,140)
    ob.visible_shadow=False
    ob.display_type='WIRE'
    m=material(FOG)
    me.materials.append(m)
    g=Nodes(m.node_tree)
    if hasattr(m.cycles,'volume_step_rate'):m.cycles.volume_step_rate=5.
    pos=g.new('ShaderNodeNewGeometry','World',-9,4).outputs['Position']
    # Rotate the wind onto +X, then stretch coherent structures along it.
    mapping=g.new('ShaderNodeMapping','Storm coordinates',-8,4,{0:pos,'Rotation':(0,0,-math.atan2(W[1],W[0]))})
    drive(mapping.inputs['Location'],'default_value','-26.0*(frame-666)/24.0',0)
    coords=g.vec('MULTIPLY','Wind shear',-7,4,mapping.outputs[0],(.0062,.021,.032))
    noise=g.new('ShaderNodeTexNoise','Snow squalls',-6,4,{0:coords,'Scale':1.,'Detail':2.2,'Roughness':.53})
    gust=g.fade('Squall weight',-5,4,noise.outputs['Fac'],.30,.75,.45,1.45,False)
    uvw=g.new('ShaderNodeTexCoord','Box coordinates',-9,1).outputs['Generated']
    center=g.vec('SUBTRACT','Box center',-8,1,uvw,(.5,.5,.5))
    edge=g.vec('ABSOLUTE','Boundary',-7,1,center)
    axes=g.new('ShaderNodeSeparateXYZ','Face pairs',-6,1,{0:edge})
    fades=[g.fade('Soft wall '+k,-5,1-2*j,axes.outputs[k],.12,.499,1,0) for j,k in enumerate('XYZ')]
    xy=g.op('MULTIPLY','East north fade',-4,0,*fades[:2])
    xyz=g.op('MULTIPLY','Six wall fade',-3,-1,xy,fades[2])
    dist=g.new('ShaderNodeCameraData','Visibility distance',-5,-5).outputs['View Distance']
    front=g.fade('Clear foreground',-4,-5,dist,18,48)
    # Confine the storm's dense core to the first air mass. A kilometre-long
    # grazing ray through several independent cloud fields would saturate.
    deep=g.fade('Long sightline relief',-3,-5,dist,58,195,1,.05)
    window=g.op('MULTIPLY','Depth envelope',-2,-3,front,deep)
    support=g.op('MULTIPLY','Visibility support',-1,-1,xyz,window)
    base=g.op('MULTIPLY','Visibility base',-3,3,gust,RHO)
    dock=g.vec('DISTANCE','Apron distance',-5,-7,pos,(-68,-377,82))
    shelter=g.fade('Hangar shelter',-3,-7,dock,95,180,.02,1.)
    support=g.op('MULTIPLY','Lee of apron',-1,-5,support,shelter)
    rho=g.op('MULTIPLY','Snow extinction',0,2,base,support)
    fill=g.op('MULTIPLY','Diffuse sky return',1,-1,rho,.06)
    limit=g.op('MINIMUM','Radiance ceiling',2,-1,fill,.0004)
    vol=g.new('ShaderNodeVolumePrincipled','Cold air',3,2,{'Density Attribute':'','Density':rho,'Color':(.77,.86,1,1),
             'Anisotropy':.64,'Emission Strength':limit,'Emission Color':(.42,.56,.78,1)})
    g.new('ShaderNodeOutputMaterial','Air output',5,2,{'Volume':vol.outputs[0]})
    return dict(name=name,base=RHO,top=460,fade=[18,48],far_relief=[58,195,.05])


def flake_material(near):
    m=material(NEAR if near else MID)
    g=Nodes(m.node_tree)
    view=g.new('ShaderNodeCameraData','Flake range',-7,3).outputs['View Distance']
    inside=g.fade('Near clip',-6,3,view,1.4 if near else 6,1.9 if near else 8)
    outside=g.fade('Layer overlap',-6,1,view,6.4 if near else 25,8 if near else 35,1,0)
    alpha=g.op('MULTIPLY','Depth weight',-5,2,inside,outside)
    lw=g.new('ShaderNodeLayerWeight','Ice rim',-6,-1,{'Blend':.45})
    face=g.op('SUBTRACT','Facing cosine',-5,-1,1.,lw.outputs['Facing'])
    if near:
        band=g.new('ShaderNodeAttribute','Snow band',-9,-6,attribute_name='R20_Bokeh').outputs['Fac']
    def select(name,y,values):
        if not near:return values[2]
        return g.op('MULTIPLY_ADD',name,-6,y,band,values[1]-values[0],values[0])
    feather=g.op('POWER','Frost feather',-4,-1,face,select('Edge exponent',-6,FEATHER))
    alpha=g.op('MULTIPLY','Feathered ice',-3,2,alpha,feather)
    if near:
        pos=g.new('ShaderNodeNewGeometry','Ice position',-7,-3).outputs['Position']
        noise=g.new('ShaderNodeTexNoise','Dendrite breakup',-6,-3,{0:pos,'Scale':45.,'Detail':2.})
        crystal=g.fade('Crystal veil',-4,-3,noise.outputs[0],.22,.74,.28,.88)
        alpha=g.op('MULTIPLY','Crystalline opacity',-2,2,alpha,crystal)
    alpha=g.op('MULTIPLY','Driving ice',-1,2,alpha,select('Opacity cap',-8,OPACITY))
    ice=(.86,.93,1.,1.)
    snow=g.new('ShaderNodeBsdfPrincipled','Lit ice',-1,0,{'Base Color':ice,'Roughness':.58,
               'Specular IOR Level':.13,'Emission Color':(.76,.89,1.,1.),'Emission Strength':select('Snow return',-10,EMISSION)})
    t=g.new('ShaderNodeBsdfTranslucent','Diffused light',0,-3,{'Color':ice})
    bs=g.new('ShaderNodeMixShader','Backlit frost',1,0,{0:.22,1:snow.outputs[0],2:t.outputs[0]})
    trans=g.new('ShaderNodeBsdfTransparent','Clear',1,2)
    layer=g.new('ShaderNodeMixShader','Feathered flake',2,2,{0:alpha,1:trans.outputs[0],2:bs.outputs[0]})
    g.new('ShaderNodeOutputMaterial','Flake output',3,2,{0:layer.outputs[0]})
    if hasattr(m.cycles,'emission_sampling'):m.cycles.emission_sampling='NONE'
    return m


def trajectory(ob,ref,near,half,wake,pivot,regular_pivot):
    # Fixed number of vertices AND faces over time. No deletion, no modulo,
    # no changing instance order. Cycles samples deformation at shutter times.
    tree=D.node_groups.new(ob.name,'GeometryNodeTree')
    for io in ['INPUT','OUTPUT']:tree.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    g=Nodes(tree)
    inp=g.new('NodeGroupInput','Fixed mesh',-9,6)
    clock=g.new('GeometryNodeInputSceneTime','Shutter clock',-10,4).outputs['Frame']
    elapsed=g.op('SUBTRACT','Reference',-9,4,clock,float(ref))
    sec=g.op('DIVIDE','Seconds',-8,4,elapsed,24.)
    def attr(name,x,y,kind='FLOAT_VECTOR'):
        return g.new('GeometryNodeInputNamedAttribute',name,x,y,{'Name':'R20_'+name},data_type=kind).outputs['Attribute']
    start=attr('Center',-8,6)
    v=attr('Velocity',-8,2)
    drift=g.vec('SCALE','Travel',-7,4,v,sec)
    pos=g.vec('ADD','Ballistic center',-6,5,start,drift)
    phase=attr('Phase',-8,0,'FLOAT')
    cycle=g.op('MULTIPLY_ADD','Eddy phase',-7,1,sec,5.5 if wake else 3.2,phase)
    sine=g.op('SINE','Tumble',-6,1,cycle)
    noise=g.op('MULTIPLY_ADD','Gust phase',-7,-2,phase,5.34,cycle)
    flutter=g.op('COSINE','Flurry',-6,-2,noise)
    lateral=g.vec('SCALE','Cross gust',-5,-2,(.093,-.155,.013),flutter)
    jiggle=g.vec('SCALE','Eddy',-5,1,(-.067,.086,.021) if wake else (.080,.114,.015),sine)
    eddies=g.vec('ADD','Stochastic drift',-4,0,jiggle,lateral)
    p=g.vec('ADD','Flight',-4,5,pos,eddies)
    sep=g.new('ShaderNodeSeparateXYZ','Local coordinates',-3,3,{0:p})
    z=g.op('MULTIPLY','Depth',-2,3,sep.outputs[2],-1.)
    # Deflect the lens-side eddy inward. Its effective projection depth is
    # z+pivot. Use the same offset when intersecting the swept frustum.
    if near:
        band=attr('Bokeh',-4,-6,'FLOAT')
        depth=g.op('MULTIPLY_ADD','Band pivot',-4,-8,band,pivot-regular_pivot,regular_pivot)
        Dp=g.op('ADD','Eddy depth',-3,-6,z,depth)
        bend=g.op('DIVIDE','Foreshortening',-2,-6,g.op('MULTIPLY','Inward',-3,-10,depth,-1.),g.op('MAXIMUM','Safe depth',-3,-8,Dp,.01))
        offset=g.vec('MULTIPLY','Lateral offset',-2,-8,p,(1.,1.,0.))
        p=g.vec('ADD','Lens eddy',2,5,p,g.vec('SCALE','Correction',1,-6,offset,bend))
        low=g.op('MULTIPLY_ADD','Band entrance',-2,7,band,-.35,2.30)
        nearcut=g.fade('Lens clearance',-1,3,g.op('SUBTRACT','Clearance',-1,7,z,low),0.,.22)
    else:
        nearcut=g.fade('Lens clearance',-1,3,z,6.,6.4)
    farcut=g.fade('Layer limit',-1,1,z,7.55 if near else 34.,8. if near else 35.,1.,0.)
    gain=g.op('MULTIPLY','Depth selection',0,2,nearcut,farcut)
    if near:
        xy=g.vec('MULTIPLY','Half frame normalization',-2,-1,p,(1/half[0],1/half[1],0))
        length=g.vec('LENGTH','Sensor radius',-1,-1,xy)
        radius=g.op('DIVIDE','NDC radius',0,-1,length,z)
        seed=attr('Priority',-2,-3,'FLOAT')
        regular=g.fade('Three to one edge bias',1,-1,radius,.30,.48,CENTER_WEIGHT,1.)
        rim=g.fade('Soft clump rim',1,-8,radius,.36,.46,0.,.76)
        corner=g.fade('Corner flurry',1,-10,radius,.75,1.13,0.,.24)
        clump=g.op('ADD','Outer ring',2,-8,rim,corner)
        bias=g.op('SUBTRACT','Edge contrast',3,-8,clump,regular)
        edge=g.op('MULTIPLY_ADD','Band edge bias',4,-8,band,bias,regular)
        threshold=g.op('SUBTRACT','Radial rank',2,-1,edge,seed)
        weight=g.fade('Weighted admission',3,-1,threshold,-.02,.02)
        gain=g.op('MULTIPLY','Protect subject',4,2,gain,weight)
    reach=attr('Reach',0,-4,'FLOAT')
    tail=g.op('SUBTRACT','Close flurry',1,-4,reach,z)
    f=g.fade('Pocket fade',2,-4,tail,0,.55 if near else 1.)
    gain=g.op('MULTIPLY','Flurry weight',5,2,gain,f)
    shape=g.new('GeometryNodeInputPosition','Crystal offsets',4,0).outputs[0]
    local=g.vec('SCALE','Ice size',6,2,shape,gain)
    final=g.vec('ADD','Worldline',7,4,p,local)
    out=g.new('GeometryNodeSetPosition','Stable topology',8,6,{'Geometry':inp.outputs[0],'Position':final})
    g.new('NodeGroupOutput','Moving mesh',9,6,{0:out.outputs[0]})
    mod=ob.modifiers.new('R20_Flight','NODES')
    mod.node_group=tree
    ob.cycles.use_motion_blur=ob.cycles.use_deform_motion=True
    ob.cycles.motion_steps=2


def tracks(code,wind,half,ref,near):
    j=int(code)
    start,end=120*j-119,120*j
    first,last=min(start,ref-65)-3,max(end,ref+65)+3
    rng=np.random.default_rng(302455+j*19+int(near))
    a,b=half
    head=j in (2,3)
    pivot=CLUMP_PIVOT[j-1]
    mid_count=round(MID_FLUX*1.12) if j in (3,5) else MID_FLUX
    # Split the MidNear budget across overlapping ranges for short shutters.
    front=round(MID_FRONT[j-1]*mid_count)
    layers=[(2.30,8.,REGULAR_FLUX),(1.95,4.6,BOKEH_FLUX)] if near else [(6.,35.,mid_count-front),(6.,20.,front)]
    chunks=[]
    # Steady-state flux through the swept frustum. Thin by actual / maximum
    # approach speed, including gusts, to avoid overpopulating the slow band.
    for index,(low,high,count) in enumerate(layers):
        if not count:continue
        band=near and index==1
        dt=(last-first)/24.
        offset=(pivot if band else REG_PIVOT[j-1]) if near else 0.
        volume=4*a*b*((high+offset)**3-(low+offset)**3)/3
        vmin,vmax=((26.,36.) if head else (21.,31.)) if near else (24.,44.)
        scale=BOKEH_SPEED if band else 1.
        top=GUST_SPEED if near and not band else scale
        xmax=25. if near else 28.
        ymax=11.
        x0=-a*(high+offset)-.25
        y1=b*(high+offset)+.30
        x1=-x0+high*xmax/vmin
        y0=-y1-high*ymax/vmin
        span=dt+high/(vmin*scale)
        n=int(count/volume*(x1-x0)*(y1-y0)*span*vmax*top)
        gust=(rng.random(n)<GUST_RATE) if near and not band else np.zeros(n,bool)
        mult=scale*np.where(gust,GUST_SPEED,1.)
        if near:
            # Favor smaller transverse speeds on the longest lenses.
            power=(2.8,.50,1.35,1.4,.48,.9)[j-1]
            vx=14.+11.*rng.random(n)**power
            vy=-rng.uniform(4.,11.,n)
            vz=rng.uniform(vmin,vmax,n)
        else:
            vx=17.+11.*rng.random(n)**(1.,.40,.65,.9,.35,.50)[j-1]
            vy=-rng.uniform(4.,11.,n)
            vz=rng.uniform(vmin,np.sqrt(vmax**2-vx**2-vy**2))
        vx*=mult*np.sign(wind[0])
        vy*=mult
        vz*=mult
        vel=np.column_stack((vx,vy,vz))
        impact=rng.uniform((first-ref)/24.,(first-ref)/24.+span,n)
        x=rng.uniform(x0,x1,n)*np.sign(wind[0])
        y=rng.uniform(y0,y1,n)
        lo=np.maximum(low,(impact-(last-ref)/24.)*vz)
        hi=np.minimum(high,(impact-(first-ref)/24.)*vz)
        for coord,v,angle in [(x,vx,a),(y,vy,b)]:
            for sign in [-1.,1.]:
                f=angle+sign*v/vz
                limit=(sign*coord-.30-angle*offset)/np.where(np.abs(f)>1e-9,f,1e-9)
                lo=np.where(f>0,np.maximum(lo,limit),lo)
                hi=np.where(f<0,np.minimum(hi,limit),hi)
        use=(hi>lo)&(rng.random(n)<vz/(vmax*top))
        origin=np.column_stack((x[use],y[use],np.zeros(use.sum())))-vel[use]*impact[use,None]
        chunks.append(np.column_stack((origin,vel[use],np.full(use.sum(),high),gust[use])))
    records=np.vstack(chunks)
    return rng,first,last,pivot,records


def build_layer(c,cam,code,wind,half,ref,near,mat):
    j=int(code)
    rng,first,last,pivot,records=tracks(code,wind,half,ref,near)
    centers,vel,reach,gust=records[:,:3],records[:,3:6],records[:,6],records[:,7]
    bokeh=reach<5.
    n=len(records)
    phase=rng.uniform(0,math.tau,n)
    u=rng.random(n)
    vpf=12 if near else 8
    if near:
        diam=np.where(bokeh,rng.uniform(.022,.052,n),.007+.013*rng.random(n)**.7)
        phi=(1+math.sqrt(5))/2
        unit=np.array([(-1,phi,0),(1,phi,0),(-1,-phi,0),(1,-phi,0),
                       (0,-1,phi),(0,1,phi),(0,-1,-phi),(0,1,-phi),
                       (phi,0,-1),(phi,0,1),(-phi,0,-1),(-phi,0,1)])/math.hypot(1.,phi)
        faces=np.array([(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),
                        (1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
                        (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),
                        (4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)])
        axes=rng.uniform((1.,.78,.65),(1.,1.,.95),(n,1,3))
    else:
        diam=.016+.020*rng.random(n)**(.42 if j in (3,4) else .65)
        theta=np.arange(6)*math.tau/6
        unit=np.vstack((np.stack((np.cos(theta),np.sin(theta),np.zeros(6)),1),[.15,.1,1],[-.08,.15,-1]))
        faces=np.array([[k,(k+1)%6,6] for k in range(6)]+[[(k+1)%6,k,7] for k in range(6)])
        axes=np.array((1.,.87,.78))
    shape=(unit[None,:,:]+np.clip(rng.normal(0,.08,(n,vpf,3)),-.18,.18))*axes
    zaxis=vel+5*rng.normal(size=(n,3))
    zaxis/=np.linalg.norm(zaxis,axis=1)[:,None]
    xaxis=np.cross(zaxis,rng.normal(size=(n,3)))
    xaxis/=np.linalg.norm(xaxis,axis=1)[:,None]
    shape=shape@np.stack((xaxis,np.cross(zaxis,xaxis),zaxis),axis=1)
    shape*=diam[:,None,None]*.5
    # A short distributed stretch instead of pulling a single sharp pole.
    shutter=SHUTTER_TABLE[code]/24.
    fraction=np.where(bokeh,rng.uniform(.02,.05,n),rng.uniform(.05,.11,n)) if near else rng.uniform(.06,.13,n)
    tail=vel*fraction[:,None]*shutter
    shape+=unit[None,:,2,None]*tail[:,None,:]*.5
    shape-=shape.mean(axis=1,keepdims=True)
    fpf=len(faces)
    faces=faces[None,:,:]+np.arange(n)[:,None,None]*vpf
    kind='Near' if near else 'MidNear'
    name=f'R20 / Pelting M{code} / {kind}'
    me=D.meshes.new(name)
    me.vertices.add(n*vpf)
    me.vertices.foreach_set('co',shape.astype('f').ravel())
    me.loops.add(n*fpf*3)
    me.loops.foreach_set('vertex_index',faces.astype('i').ravel())
    me.polygons.add(n*fpf)
    me.polygons.foreach_set('loop_start',np.arange(0,n*fpf*3,3,dtype='i'))
    me.polygons.foreach_set('use_smooth',np.ones(n*fpf,dtype=bool))
    me.update(calc_edges=True)
    for key,arr in [('Center',centers),('Velocity',vel),('Phase',phase),('Priority',u),('Reach',reach),('Bokeh',bokeh),('Gust',gust)]:
        if not near and key in ('Priority','Bokeh','Gust'):continue
        vect=arr.ndim==2
        attr=me.attributes.new('R20_'+key,'FLOAT_VECTOR' if vect else 'FLOAT','POINT')
        attr.data.foreach_set('vector' if vect else 'value',np.repeat(arr.astype('f'),vpf,axis=0).ravel())
    me.materials.append(mat)
    ob=O.new(name,me)
    c.objects.link(ob)
    ob.parent=cam
    for prop in ('visible_shadow','visible_diffuse','visible_glossy','visible_transmission','visible_volume_scatter'):
        setattr(ob,prop,False)
    ob.visible_camera=True
    for prop in ('hide_render','hide_viewport'):drive(ob,prop,HIDE[j-1])
    trajectory(ob,ref,near,half,j==5,pivot,REG_PIVOT[j-1])
    return dict(object=name,tracks=n,vpf=vpf,fpf=fpf,pivot=pivot if near else 0,bokeh_tracks=int(bokeh.sum()),vertices=len(me.vertices),span=[first,last],ref=ref,
                regular_pivot=REG_PIVOT[j-1] if near else 0.,front_share=0. if near else MID_FRONT[j-1],
                velocity_min=vel.min(0).tolist(),velocity_max=vel.max(0).tolist(),mean_velocity=vel.mean(0).tolist(),
                speed_min=float(np.linalg.norm(vel,axis=1).min()),speed_max=float(np.linalg.norm(vel,axis=1).max()),
                diameter_mm=[float(diam.min()*1000),float(diam.max()*1000)])


def pelting():
    c=collection('Blizzard Pelting')
    mats=[flake_material(True),flake_material(False)]
    rows={}
    for code,(_,name,f) in ANGLE_TABLE.items():
        S.frame_set(f)
        cam=O[name]
        assert cam==S.camera
        half=np.array([1.,9/16])*cam.data.sensor_width/(2*cam.data.lens)
        w=cam.matrix_world.to_3x3().inverted()@Vector(W)
        row=dict(camera=name,local_wind=list(w),hide=HIDE[int(code)-1],half_frustum=half.tolist())
        for label,m in zip(('Near','MidNear'),mats):
            row[label]=build_layer(c,cam,code,w,half,f,label=='Near',m)
        rows[code]=row
        print('M'+code, row['Near']['tracks'],row['MidNear']['tracks'],flush=True)
    return rows


def cloud_state():
    rows={}
    for o in O:
        if o.type=='VOLUME' and o.name.startswith(('R18.2 /','R18.3 /')):
            node=o.active_material.node_tree.nodes['R18_2_DistantSkyReturn']
            fade=[round(node.inputs[i].default_value,5) for i in range(1,5)]
            assert fade==[800,1070,.025,1]
            rows[o.name]=[o.data.name,list(o.dimensions),[list(r) for r in o.matrix_world],fade]
    assert len(rows)==5
    return rows


def particles(row,kind):
    obj=O[row[kind]['object']]
    me=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    coords=np.empty(len(me.vertices)*3,'f')
    me.vertices.foreach_get('co',coords)
    vpf=12 if kind=='Near' else 8
    assert len(me.vertices)==row[kind]['tracks']*vpf
    co=coords.reshape(-1,vpf,3)
    delta=co[:,0]-co[:,6 if kind=='Near' else 3]
    valid=np.linalg.norm(delta,axis=1)>.0005
    centers=co.mean(1)
    d=-centers[:,2]
    assert d[valid].min()>1.8 and -co[valid,:,2].max()>1.8
    xy=centers[:,:2]/(d[:,None]*row['half_frustum'])
    visible=valid & (np.abs(xy)<1.).all(1)
    return xy,visible,d


def groups(row,kind,ok):
    yield kind,ok
    if kind=='Near':
        me=O[row[kind]['object']].data
        def flag(name):
            a=me.attributes['R20_'+name]
            assert a.domain=='POINT' and a.data_type=='FLOAT'
            buf=np.empty(len(me.vertices),'f')
            a.data.foreach_get('value',buf)
            data=buf.reshape(-1,12)
            assert np.all(data==data[:,:1]) and np.isin(data[:,0],[0.,1.]).all()
            return data[:,0].astype(bool)
        band=flag('Bokeh')
        gust=flag('Gust')
        assert not (band&gust).any()
        yield 'Regular',ok&~band
        yield 'Bokeh',ok&band
        yield 'Gust',ok&gust


def hero_readback(rows):
    out={}
    for code,(_,cam,f) in ANGLE_TABLE.items():
        S.frame_set(f)
        active=[o for o in D.collections['R20 / Blizzard Pelting'].objects if not o.hide_render]
        assert len(active)==2 and all(o.parent==S.camera==O[cam] and not o.hide_viewport for o in active),[o.name for o in active]
        rec=dict(frame=f,active=[o.name for o in active])
        for kind in ('Near','MidNear'):
            xy,ok,d=particles(rows[code],kind)
            for name,visible in groups(rows[code],kind,ok):
                r=np.linalg.norm(xy[visible],axis=1)
                rec[name]=dict(count=int(visible.sum()),inner=int((r<.30).sum()),outer=int((r>.48).sum()),
                               rim=int((r>.40).sum()),beyond_038=int((r>.38).sum()),min_depth=float(d[visible].min()),max_depth=float(d[visible].max()))
        print(code,rec,flush=True)
        out[code]=rec
    return out


def build():
    assert Path(D.filepath).resolve()==SRC and not DST.exists()
    before=baselines()
    prior=read(s5.AUDIT)
    assert len(D.volumes)==17 and prior['before_actions']==s5.actions()
    banks=cloud_state()
    a=dict(revision='R20.2',emission=EMISSION,opacity=OPACITY,feather=FEATHER,bokeh_speed=BOKEH_SPEED,bokeh_flux=BOKEH_FLUX,source=str(SRC),target=str(DST),temp=bpy.app.tempdir,baseline_before=before,banks=banks,
           regular_flux=REGULAR_FLUX,mid_flux=MID_FLUX,gust_rate=GUST_RATE,gust_speed=GUST_SPEED,center_weight=CENTER_WEIGHT)
    a.update(weather=weather(),visibility=visibility(),rigs=pelting())
    a['shots']=hero_readback(a['rigs'])
    assert S.frame_current==666 and len(D.volumes)==17 and banks==cloud_state()
    a['gpu']=configure_cycles_gpu(S)
    assert '2070 SUPER' in a['gpu'][1][0]
    S.cycles.use_denoising=S.cycles.use_auto_tile=S.render.use_motion_blur=True
    S.cycles.denoiser='OPENIMAGEDENOISE'
    S.cycles.tile_size=512
    bpy.context.preferences.filepaths.save_version=0
    r=bpy.ops.wm.save_as_mainfile(filepath=str(DST),compress=True,relative_remap=False,copy=True)
    assert 'FINISHED' in r and Path(D.filepath).resolve()==SRC and baselines()==before
    a.update(output_bytes=DST.stat().st_size)
    save(AUDIT,a)
    print('Saved',DST,a['output_bytes'])


if __name__=='__main__':
    assert all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP'))
    assert OUT.resolve()==OUT and DST.resolve()==DST and TMP.resolve()==TMP
    if sys.argv[-1]=='build':build()



def image_stats(path):
    from PIL import Image
    with Image.open(path) as im:
        assert im.size==(960,540) and im.mode=='RGB'
        rgb=np.asarray(im,dtype=float)
    y=rgb@[.2126,.7152,.0722]
    p=np.percentile(y,[10,50,95])
    x=rgb.mean((0,1))
    stats=dict(mean=y.mean(),P10=p[0],P50=p[1],P95=p[2],below25=(y<25).mean()*100,
               above245=(y>245).mean()*100,R_B=x[0]-x[2])
    out={k:round(float(v),4) for k,v in stats.items()}
    out.update(rgb=x.round(3).tolist())
    regions={'04':{'ridge':(485,65,600,123),'hangar':(462,208,738,299)},'06':{'sky':(730,10,930,85)}}
    for name,box in regions.get(path.name[5:7],{}).items():
        x1,y1,x2,y2=box
        sample=rgb[y1:y2,x1:x2]
        mean=sample.mean((0,1))
        out[name]=dict(xyxy=box,rgb=mean.round(3).tolist(),R_B=round(float(mean[0]-mean[2]),3),
                       warm_pixels=int(((sample[:,:,0]-sample[:,:,2])>35).sum()))
    if path.name[5:7] in ('04','05'):
        # Screen coordinates, left of the B07 apron, beneath the service truss.
        box=(148,413,378,507) if path.name[5:7]=='05' else (50,415,260,510)
        x1,y1,x2,y2=box
        roi=rgb[y1:y2,x1:x2]
        yr=roi@[.2126,.7152,.0722]
        out.update(bridge_roi=dict(xyxy=box,mean=round(float(yr.mean()),3),p95=round(float(np.percentile(yr,95)),3),
                                  rgb=roi.mean((0,1)).round(3).tolist()))
    return out


def compare():
    rows={}
    for path in sorted(OUT.glob('angle0*_r20.png')):
        code=path.name[5:7]
        r19=image_stats(next(S5.glob(f'angle{code}*_r19_s5.png')))
        r20=image_stats(path)
        previous=image_stats(OUT/'review_r20_1'/path.name)
        passed=r20['below25']<=previous['below25']+1.5 and r20['above245']<1.5
        old=image_stats(OUT/'review_r20_0'/path.name)
        trial=OUT/'review_r20_2_pass1'/path.name
        if code=='04':passed=passed and r20['ridge']['R_B']<-25 and r20['hangar']['warm_pixels']>0
        rows[code]=dict(R19=r19,R20_0=old,R20_1=previous,R20_2_pass1=image_stats(trial) if trial.exists() else None,
                        R20_2=r20,R20=r20,passed=passed and r20['R_B']<0)
        print(code,r20)
    save(OUT/'comparison.json',rows)
    return rows


if __name__=='__main__' and sys.argv[-1]=='stats':compare()



def verify():
    a=read(AUDIT)
    assert Path(D.filepath).resolve()==DST and DST.stat().st_size==a['output_bytes']
    assert baselines()==a['baseline_before'] and S.frame_current==666
    prior=read(s5.AUDIT)
    inp=prior['input']
    grids={v.name:[g.name for g in v.grids] if v.grids.load() else [] for v in D.volumes}
    assert grids==inp['VDB'] and len(grids)==17 and all('density' in x for x in grids.values())
    assert {v.name:v.filepath for v in D.volumes}==inp['vdb_paths']
    assert cloud_state()==a['banks'] and O['Stormlight / Cloudbreak'].visible_shadow
    planes={n:list(O[n].scale) for n in s4.PLANES}
    assert planes==inp['aircraft'] and len(planes)==8
    assert all(abs(si-.7)<1e-6 for xyz in planes.values() for si in xyz)
    assert {n:s4.graph(M[n].node_tree) for n in inp['shader_and_core_sha256']}==inp['shader_and_core_sha256']
    geo=read(s4.S3)['geometry']
    clamps={x['name']:s4.driver(O[x['name']]) for x in geo['hardware']['parts']}
    cables={}
    for x in geo['strands']:
        key=O[x['name']].data.shape_keys
        cables[x['name']]=s4.digest([s4.driver(key),[[list(p.co) for p in k.data] for k in key.key_blocks]])
    assert s4.digest(cables)==inp['strand_geometry_driver_sha256'] and len(cables)==32
    assert s4.digest(clamps)==inp['collar_driver_sha256'] and len(clamps)==480
    assert len(D.lights)==212
    lights=read(s4.AUDIT)['lights']
    for name,(energy,color) in LAMPS.items():
        got=s4.params(O[name])
        assert abs(got['energy']-energy)<1e-4 and np.allclose(got['color'],color)
        lights[name]['after_base'].update(energy=got['energy'],color=got['color'])
    assert s4.evaluate(lights)==prior['blink_W']
    actions=s5.actions()
    assert actions==prior['before_actions']
    assert sum(x['keys'] for x in actions.values())==5124 and sum(len(x['channels']) for x in actions.values())==42
    dof=s5.focus_readback()
    assert dof==prior['dof']
    now=s5.check_comp(prior['comp_before'])
    assert len(now['nodes'])==31 and abs(now['view'][2]-EV)<1e-5
    now['view'][2]=prior['comp']['view'][2]
    assert now==prior['comp'] and s4.driver(s5.TREE)[2]=='frame * 1.37'
    readings=s5.verify_drivers(False)
    for code,row in readings.items():assert row['drivers']==prior['drivers_at_build'][code]['drivers']
    shots=hero_readback(a['rigs'])
    assert shots==a['shots']
    for key in ('Front','Foehn'):
        assert not M['R8 / Stormlight / '+key].node_tree.nodes['Material Output'].inputs['Volume'].is_linked
    assert np.allclose(S.world.node_tree.nodes['R20_Cold skylight'].inputs[1].default_value,SKYLIGHT)
    assert np.allclose(M['rock'].node_tree.nodes['Mix (Legacy).008'].inputs['Color2'].default_value,(*RIDGE,1.))
    prev=read(OUT/'review_r20_1'/AUDIT.name)
    assert a['revision']=='R20.2' and a['banks']==prev['banks']
    for k in ('lamps','skylight','ridge','wind','sun_rotation','exposure','ambient','cloud_peaks','far_fields'):
        assert a['weather'][k]==prev['weather'][k],k
    assert np.isclose(S.world.node_tree.nodes['Background'].inputs['Strength'].default_value,ENV)
    assert np.isclose(M['MX / R18 B07 Contact Mist'].node_tree.nodes['Math.003'].inputs[1].default_value,.00449)
    assert np.isclose(M[FOG].node_tree.nodes['R20_Visibility base'].inputs[1].default_value,RHO)
    far=M['MX / wind snow particles'].node_tree.nodes['R20_Far crystals']
    assert np.allclose([far.inputs[i].default_value for i in range(1,5)],[2.5,6,0,FAR_ALPHA])
    assert len(a['weather']['far_fields'])==4 and all(not O[n].visible_shadow for n in a['weather']['far_fields'])
    for name,row in a['weather']['blowing'].items():
        node=M[name].node_tree.nodes['Math.014' if name.endswith('clearjet') else 'R18_MulBase']
        assert np.isclose(node.inputs[0 if name.endswith('clearjet') else 1].default_value,row['after'])
        boost=1.12 if name in ('Blowing snow / plumes','Ice / SnowBanner','Ice / Entrained ice') else 1.
        assert np.isclose(row['multiplier'],prev['weather']['blowing'][name]['multiplier']*boost)
    for code,row in shots.items():
        assert 190<=row['Bokeh']['count']<=225 and row['Bokeh']['inner']<=3
        assert row['Bokeh']['beyond_038']>=row['Bokeh']['count']*.98
        assert 310<=row['Regular']['count']<=390
        count=row['Near']['count']+row['MidNear']['count']
        old=prev['shots'][code]
        assert 1.7<=count/(old['Near']['count']+old['MidNear']['count'])<=2.
        assert row['Bokeh']['min_depth']>1.8 and row['Bokeh']['max_depth']<4.6
        assert row['Near']['count']==row['Regular']['count']+row['Bokeh']['count']
        for kind,vpf,fpf in [('Near',12,20),('MidNear',8,12)]:
            layer=a['rigs'][code][kind]
            me=O[layer['object']].data
            assert len(me.vertices)==vpf*layer['tracks'] and len(me.polygons)==fpf*layer['tracks']
    assert M[NEAR].node_tree.nodes['R20_Snow band'].attribute_name=='R20_Bokeh'
    for label,values in [('Snow return',EMISSION),('Opacity cap',OPACITY),('Edge exponent',FEATHER)]:
        inputs=M[NEAR].node_tree.nodes['R20_'+label].inputs
        assert np.allclose([inputs[2].default_value,inputs[1].default_value+inputs[2].default_value],values[:2])
    assert np.isclose(M[MID].node_tree.nodes['R20_Lit ice'].inputs['Emission Strength'].default_value,EMISSION[2])
    box=O['R20 / Visibility Blizzard']
    assert box.type=='MESH' and list(box.dimensions)==[2200,2400,640] and not box.visible_shadow
    assert list(box.location)==[0,-140,140]
    assert M[FOG].node_tree.nodes['R20_Cold air'].inputs['Density Attribute'].default_value==''
    assert all(not O[n].visible_shadow for n in a['weather']['shadow_off'])
    pelting=D.collections['R20 / Blizzard Pelting'].objects
    assert len(pelting)==12
    for o in pelting:
        assert o.visible_camera and not any((o.visible_shadow,o.visible_diffuse,o.visible_glossy,o.visible_transmission,o.visible_volume_scatter))
        assert o.cycles.use_motion_blur and o.cycles.use_deform_motion
        assert len(o.animation_data.drivers)==2 and all(fc.driver.is_simple_expression and fc.driver.is_valid for fc in o.animation_data.drivers)
    # Read the actual evaluated deformed mesh at both shutter endpoints, including
    # fractional frames. Track the same crystal IDs through projection into pixels.
    motion={}
    for code,(_,name,frame) in ANGLE_TABLE.items():
        both=[]
        for sign in (-.5,.5):
            t=frame+sign*SHUTTER_TABLE[code]
            S.frame_set(math.floor(t),subframe=t-math.floor(t))
            both.append([particles(a['rigs'][code],k) for k in ('Near','MidNear')])
        motion[code]={}
        for k,kind in enumerate(('Near','MidNear')):
            xy0,v0,d0=both[0][k]
            xy1,v1,d1=both[1][k]
            for key,mask in groups(a['rigs'][code],kind,v0&v1):
                vec=(xy1-xy0)[mask]*[480,-270]
                dz=d0[mask]-d1[mask]
                assert dz.min()>0 and mask.sum()>(3 if key=='Gust' else 60)
                motion[code][key]=dict(matched=int(mask.sum()),median_approach_m=float(np.median(dz)),
                    median_xy_px=np.median(vec,axis=0).round(3).tolist(),
                    p10_p50_p95_px=np.percentile(np.linalg.norm(vec,axis=1),[10,50,95]).round(3).tolist())
        print('MOTION',code,motion[code],flush=True)
    for frame in range(1,721):
        S.frame_set(frame)
        code=f'{(frame-1)//120+1:02d}'
        active=[o for o in pelting if not o.hide_render]
        assert len(active)==2 and all(o.parent==O[ANGLE_TABLE[code][1]] for o in active)
        assert all(o.hide_render==o.hide_viewport for o in pelting)
        if frame in (1,120,121,240,241,360,361,480,481,600,601,720):
            assert all(particles(a['rigs'][code],kind)[1].sum()>100 for kind in ('Near','MidNear'))
        if frame%120==0:print('Checked visibility through',frame,flush=True)
    S.frame_set(666)
    a['reopened']=dict(temp=bpy.app.tempdir,autoexec=False,volumes=grids,aircraft=planes,bank_geometry_unchanged=True,
        lights=212,blink_W=prior['blink_W'],weathering_shaders=inp['shader_and_core_sha256'],weathering_nodes=inp['s3_shader_nodes'],
        cables=32,clamps=480,action_curves=42,action_keys=5124,actions=actions,comp_nodes=31,comp_equal=True,
        drivers=readings,dof=dof,hero_checks=shots,shutter_motion=motion,frames_checked=720,baseline_equal=baselines()==a['baseline_before'])
    save(AUDIT,a)
    print('R20 REOPEN PASSED')


if __name__=='__main__' and sys.argv[-1]=='verify':verify()



def finish():
    a=read(AUDIT)
    assert a['reopened']['frames_checked']==720 and DST.stat().st_size==a['output_bytes']
    from run_r20_2 import check,GUARD,sha,TRIAL
    guard=check()
    guard['content_and_mtime_equal']=True
    save(GUARD,guard)
    rows=compare()
    assert len(rows)==6 and all(x['passed'] for x in rows.values())
    meta={}
    for i,code in enumerate(sorted(rows)):
        p=next(OUT.glob(f'angle{code}*_r20.json'))
        r=read(p)
        assert p.stat().st_mtime_ns>DST.stat().st_mtime_ns and r['angle']==code
        assert Path(r['source_blend']).resolve()==DST and r['blender_version']=='5.3.1'
        assert r['gpu_devices']==['NVIDIA GeForce RTX 2070 SUPER (CUDA)'] and r['gpu_backend']=='CUDA'
        assert r['vdb_loaded']==17 and r['tile_size']==512 and r['denoiser']=='OPENIMAGEDENOISE'
        assert r['motion_blur'] and r['shutter']==[.28,.30,.42,.34,.28,.26][i] and r['shutter_source']=='table'
        assert r['format']=='PNG8' and r['samples']==16 and r['resolution']==[960,540] and r['adaptive_threshold']==.02
        assert r['frame']==[114,182,286,422,548,666][i] and Path(r['temp']).is_relative_to(TMP)
        for ext in ('png','jpg'):
            f=p.with_suffix('.'+ext)
            assert f.stat().st_mtime_ns>DST.stat().st_mtime_ns
            assert Path(r[ext+'_path'])==f and f.stat().st_size==r[ext+'_bytes']>10000
        meta[code]=r
    assert TMP.resolve()==ROOT/'.tmp' and not TMP.is_symlink() and not TMP.is_junction()
    assert baselines()==a['baseline_before']
    for code in ('03','04','06'):
        trial=read(TRIAL/(meta[code]['stem']+'_r20.json'))
        for k in ('blender_version','gpu_devices','gpu_backend','angle','frame','samples','resolution','format','vdb_loaded','shutter','denoiser','tile_size'):
            assert trial[k]==meta[code][k]
        assert Path(trial['temp']).is_relative_to(TMP)
    shutil.rmtree(TMP)
    assert not TMP.exists()
    after=baselines()
    save(OUT/'baseline_after.json',after)
    a.update(baseline_after=after,comparison=rows,render=meta,temp_cleaned=True,
             review='R20.2. Trial M03/M04/M06 archived. R20.1 light and sky preserved. Foehn and Front muted.',
             protected_files_verified=10,archive_files_verified=42,blend_sha256=sha(DST),
             scripts_unchanged=['render_angles_r17.py','render_angles_r19.py'])
    save(AUDIT,a)
    files=[ROOT/'work'/name for name in ('build_r20_blizzard.py','probe_r20.py','probe_r20_1.py','run_r20_1.py',
                                         'predict_r20_1.py','report_r20.py','run_r20_2.py','predict_r20_2.py',
                                         'report_r20_2.py')]+[DST]+sorted(f for f in OUT.rglob('*') if f.is_file() and f.name!='manifest.json')
    manifest={str(f):f.stat().st_size for f in files}
    save(OUT/'manifest.json',manifest)
    print('8/8 baselines, 6/6 renders verified. Temp cleaned.')
    import runpy
    runpy.run_path(str(ROOT/'work/report_r20_2.py'),run_name='__main__')


if __name__=='__main__' and sys.argv[-1]=='finish':finish()

