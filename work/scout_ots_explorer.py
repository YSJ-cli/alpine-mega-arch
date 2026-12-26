"""Polar field operator. TEMP and TMP must be D:/alpine-mega-arch/.tmp.
Run python -B work/scout_ots_explorer.py probe B A finish from workspace.
Blender processes are serialized. All changes to the scene exist in RAM only.
"""
import datetime, json, math, os, sys, time, hashlib, subprocess, shutil
from pathlib import Path
ROOT=Path('D:/alpine-mega-arch')
BASE=ROOT/'outputs/Alpine_Transit_30s'
OUT=BASE/'angles_r20_scout'
SOURCE=BASE/'MX_assets_r20_blizzard.blend'
TMP=ROOT/'.tmp'
WORK=ROOT/'work'
BLENDER=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe')
GUARD=TMP/'before.json'
assert __debug__ and all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP'))
assert all(p.resolve()==p for p in (ROOT,OUT,SOURCE,TMP,WORK))

def write(p,data):
    assert p.resolve().parent in (OUT,TMP) and p.suffix=='.json'
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')

def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))

def snapshot():
    paths=sorted(BASE.glob('MX_assets_r*.blend'))
    assert len(paths)==9 and SOURCE in paths
    paths += [WORK/('render_angles_r%d.py'%i) for i in (17,19)]
    result={}
    for p in paths:
        assert p.resolve()==p
        st=p.stat()
        s,ns=divmod(st.st_mtime_ns,10**9)
        stamp=datetime.datetime.fromtimestamp(s,datetime.timezone.utc)
        result[str(p)]=dict(bytes=st.st_size,utc=f'{stamp:%Y-%m-%dT%H:%M:%S}.{ns//100:07}Z',mtime_ns=st.st_mtime_ns)
    return result

def launch():
    TMP.mkdir(exist_ok=True)
    assert not TMP.is_junction() and not TMP.is_symlink()
    if not GUARD.exists():
        assert not any(TMP.iterdir()), 'Existing temporary workspace'
        write(GUARD,snapshot())
    before=read(GUARD)
    assert before==snapshot()
    OUT.mkdir(exist_ok=True)
    for key in ('TEMP','TMP','TMPDIR','USERPROFILE','APPDATA','LOCALAPPDATA','HOME','XDG_CACHE_HOME',
                'BLENDER_USER_RESOURCES','BLENDER_USER_CONFIG','BLENDER_USER_DATAFILES','BLENDER_USER_SCRIPTS',
                'BLENDER_USER_EXTENSIONS','CUDA_CACHE_PATH','OPTIX_CACHE_PATH','OIIO_CACHE_PATH','BLENDER_USER_CACHE',
                'XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_STATE_HOME'):
        d=TMP if key in ('TEMP','TMP','TMPDIR') else TMP/key.lower()
        d.mkdir(exist_ok=True)
        os.environ[key]=str(d)
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    for mode in sys.argv[1:]:
        if mode=='finish':
            finish(before)
            break
        assert mode in ('probe','survey','A','B')
        args=[str(BLENDER),'-b','--factory-startup','--offline-mode','--disable-autoexec',
              '--python-exit-code','9',str(SOURCE),'-P',str(Path(__file__).resolve()),'--',mode]
        print('Blender',mode,flush=True)
        with (TMP/('ots_'+mode+'.log')).open('wb') as f:
            result=subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print((TMP/('ots_'+mode+'.log')).read_text(encoding='utf-8',errors='replace')[-2300:],flush=True)
        assert before==snapshot()
        result.check_returncode()

if '--' in sys.argv:
    import bpy
    from mathutils import Vector as V, Matrix, Euler
    from bpy_extras.object_utils import world_to_camera_view
    D,S,O,C=bpy.data,bpy.context.scene,bpy.data.objects,bpy.context
    assert bpy.app.version==(5,3,1) and bpy.app.background and Path(D.filepath).resolve()==SOURCE
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    assert not C.preferences.filepaths.use_scripts_auto_execute and snapshot()==read(GUARD)
    C.preferences.filepaths.use_auto_save_temporary_files=False
    C.preferences.filepaths.temporary_directory=str(TMP)
    assert Path(bpy.app.tempdir).resolve().is_relative_to(TMP)
    MODE=sys.argv[sys.argv.index('--')+1]


import random
from math import sin, cos, tan, pi, atan2, radians, degrees, sqrt, exp, copysign, acos, dist
FR=666
STEMS=dict(A='scout07_OTS_A_focus_arch',B='scout08_OTS_B_focus_explorer')
if '--' in sys.argv:
    sys.path.insert(0,str(WORK))
    import scout_storyboard_angles as scout
    from mathutils import Quaternion
    from scout_storyboard_angles import cast,pixel,optics,vec,box
    S.frame_set(FR)
    ROOTOBJ=O['Explorer · 1.75 m']
    HEM,WHIP=O['Jacket hem'],O['Whip']
    WATCH=D.collections['10   /   Watch']
    ORIGIN=ROOTOBJ.matrix_world.translation.copy()
    X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
    TARGET=V((0,0,410))
    MESHES=[o for o in WATCH.objects if o.type=='MESH' and o in ROOTOBJ.children_recursive]
    AIR=['Kestrel.0','Kestrel.1','Kestrel.2','Tern']

def mat(m): return [list(row) for row in m]
def transform(o):
    a=o.animation_data.action if o.animation_data else None
    return dict(name=o.name,parent=o.parent.name if o.parent else None,matrix_world=mat(o.matrix_world),
                matrix_local=mat(o.matrix_local),location_local=list(o.location),rotation_local=list(o.matrix_local.to_euler()),
                world_xyz=list(o.matrix_world.translation),forward_world=list(o.matrix_world.to_3x3()@Y),
                action=a.name if a else None,keys=list(a.frame_range) if a else None)

def source_pose():
    items={o.name:transform(o) for o in [ROOTOBJ,HEM,WHIP]}
    for f in (660,665,666,667,672):
        S.frame_set(f)
        for o in (HEM,WHIP): items[o.name].setdefault('rotations',{})[str(f)]=list(o.matrix_local.to_euler())
    S.frame_set(FR)
    return dict(anchors=items,placeholders=[o.name for o in MESHES],planes={k:list(O[k].matrix_world.translation) for k in AIR},
        angle_to_tower_deg=degrees((ROOTOBJ.matrix_world.to_3x3()@Y).angle(TARGET-ORIGIN)),
        original_camera=optics(S.camera))

def probe():
    data=source_pose()
    write(TMP/'observed.json',data)
    print('RIG',data['anchors'],flush=True)
    print('OBJECTS',[(o.name,o.type) for o in WATCH.objects],flush=True)
    print('AIM',data['angle_to_tower_deg'],data['planes'],data['original_camera'],flush=True)
    print('SUN',[(o.name,list(-o.matrix_world.col[2].xyz),o.data.energy) for o in S.objects if o.type=='LIGHT' and o.data.type=='SUN'])
    print('COLLECTIONS',[(c.name,len(c.objects)) for c in D.collections if c.name[:2] in ('01','02','03','04','05')])
    for ob in MESHES: ob.hide_viewport=True
    scout.hide_effects()
    print('GROUND',cast(ORIGIN+Z*.36,-Z,2),'TOWER',cast(ORIGIN+Z*1.5,TARGET-ORIGIN-Z*1.5,1550),flush=True)



# Coordinates for the sewing patterns are in metres. Local +Y looks out over the valley.
BUILT=[]
M={}
TAU=2*pi
rng=random.Random(7314)

def link(name,data,parent=None,pos=(0,0,0),rot=(0,0,0)):
    o=O.new('OTS · '+name,data)
    WATCH.objects.link(o)
    o.parent=parent if parent is not None else ROOTOBJ
    o.location=pos
    o.rotation_euler=rot
    BUILT.append(o)
    return o

def geo(name,vs,fs,key,parent=None,sub=0,smooth=True):
    me=D.meshes.new(name)
    me.from_pydata(vs,[],fs)
    me.update()
    me.materials.append(M[key])
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(fs))
    obj=link(name,me,parent)
    if sub:
        md=obj.modifiers.new('Tailored Catmull-Clark','SUBSURF')
        md.levels=md.render_levels=sub
    return obj

def ringmesh(name,rows,key,parent=None,sub=1,caps=True,closed=True):
    n=len(rows[0]); off=n*(len(rows)-1)
    fs=[(j*n+k,j*n+(k+1)%n,j*n+n+(k+1)%n,j*n+n+k) for j in range(len(rows)-1) for k in range(n if closed else n-1)]
    if caps: fs+=[tuple(reversed(range(n))),tuple(range(off,off+n))]
    return geo(name,[tuple(p) for row in rows for p in row],fs,key,parent,sub)

def pipe(name,pts,r,key,parent=None,loop=False,taper=None,smooth=True):
    data=D.curves.new(name,'CURVE')
    data.dimensions='3D'
    data.resolution_u=5
    data.bevel_depth=r
    data.bevel_resolution=3 if r>.003 else 2
    data.materials.append(M[key]); data.use_fill_caps=True
    sp=data.splines.new('BEZIER' if smooth else 'POLY')
    seq=sp.bezier_points if smooth else sp.points
    seq.add(len(pts)-1)
    for i,(p,q) in enumerate(zip(pts,seq)):
        if smooth:
            q.co=p
            q.handle_left_type=q.handle_right_type='AUTO'
        else: q.co=(*p,1)
        if taper: q.radius=taper[i]
    sp.use_cyclic_u=loop
    return link(name,data,parent)

def block(name,p,d,r,key,parent=None,rot=(0,0,0)):
    x,y,z=[v*.5 for v in d]
    rows=[[(a*x,b*y,c*z) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))] for c in (-1,1)]
    ob=ringmesh(name,rows,key,parent,0)
    ob.location=p; ob.rotation_euler=rot
    if r:
        mod=ob.modifiers.new('Rolled edges','BEVEL')
        mod.width=r; mod.segments=5; mod.harden_normals=True
        ob.modifiers.new('Panel normals','WEIGHTED_NORMAL')
    return ob

def drum(name,p,r,h,key,parent=None,axis=(0,0,1),n=32):
    ob=ringmesh(name,[[(r*cos(i*TAU/n),r*sin(i*TAU/n),z*h) for i in range(n)] for z in (-.5,.5)],key,parent,0)
    ob.location=p; ob.rotation_euler=V(axis).to_track_quat('Z','Y').to_euler()
    m=ob.modifiers.new('Machined lip','BEVEL'); m.segments=3; m.width=min(h*.18,r*.135)
    ob.modifiers.new('Cap normals','WEIGHTED_NORMAL')
    return ob

def spow(x,k):return copysign(abs(x)**k,x)
def ellipse(a,b,t,k=1):return V((a*spow(sin(t),k),-b*spow(cos(t),k),0))
def ball(name,p,d,key,parent=None,rot=(0,0,0)):
    rows=[]
    for j in range(13):
        t=pi*(j/12-.5)*.97
        rows.append([ellipse(d[0]*cos(t),d[1]*cos(t),k*TAU/24)+Z*d[2]*sin(t) for k in range(24)])
    ob=ringmesh(name,rows,key,parent,1);ob.location=p;ob.rotation_euler=rot
    return ob

def frost_shader(key,color,rough=.66,metal=0.,ice=1.,fabric=True,emit=None):
    m=M[key]=D.materials.new('OTS / '+key)
    m.use_nodes=True
    nt=m.node_tree; nodes=nt.nodes
    p=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    def put(s,v):
        if isinstance(v,bpy.types.NodeSocket): nt.links.new(v,s)
        else: s.default_value=v
    def add(t,inputs=(),**props):
        n=nodes.new('ShaderNode'+t)
        for k,v in props.items():setattr(n,k,v)
        for k,v in enumerate(inputs):put(n.inputs[k],v)
        return n
    def op(k,a,b):return add('Math',[a,b],operation=k).outputs[0]
    def mix(f,a,b):return add('MixRGB',[f,a,b]).outputs[0]
    def fade(a,lo,hi,x=0,y=1):return add('MapRange',[a,lo,hi,x,y],clamp=True,interpolation_type='SMOOTHSTEP').outputs[0]
    def dot(a,b):return add('VectorMath',[a,b],operation='DOT_PRODUCT').outputs['Value']
    def setp(n,v):put(p.inputs[n],v)
    setp('Base Color',(*color,1));setp('Roughness',rough);setp('Metallic',metal)
    if emit:
        setp('Emission Color',(*emit[0],1));setp('Emission Strength',emit[1]);return m
    if key=='mirror':
        setp('Coat Weight',.9);setp('Coat Roughness',.085);return m
    g=add('NewGeometry').outputs
    # Mesh/object coordinates keep the weave on moving material. Normals stay in world space.
    uv=add('TexCoord').outputs['Object']
    def noise(scale,detail=3):
        q=add('TexNoise');put(q.inputs[0],uv);put(q.inputs['Scale'],scale);put(q.inputs['Detail'],detail);put(q.inputs['Roughness'],.69)
        return q.outputs['Fac']
    grain=noise(1034,2);worn=noise(95);flurry=noise(30,4)
    base=mix(fade(worn,.21,.8),(*[v*.56 for v in color],1),(*[v*1.4 for v in color],1))
    if key in ('oxide','alloy','plating'):
        chips=fade(op('ADD',worn,op('MULTIPLY',grain,.45)),.937,1.045)
        base=mix(chips,base,(.24,.205,.165,1))
    if fabric:
        twill=op('SINE',op('MULTIPLY',dot(uv,(.74,.92,1.34)),7634),0)
        knit=op('MULTIPLY_ADD',twill,.12)
        grain=op('ADD',grain,knit)
        setp('Sheen Weight',.16);setp('Sheen Roughness',.71)
    if ice:
        up=dot(g['Normal'],(0,0,1))
        wind=dot(g['Normal'],(-.741797,.670625,0.))
        facing=op('ADD',up,op('MULTIPLY',wind,.23))
        field=op('ADD',op('MULTIPLY',flurry,1.18),op('MULTIPLY',worn,.86))
        field=op('ADD',field,op('MULTIPLY',grain,.58))
        frost=fade(op('ADD',facing,field),1.83/ice,2.34/ice)
        snow=mix(grain,(.35,.425,.50,1),(.92,.96,1.,1))
        base=mix(frost,base,snow)
        if metal:setp('Metallic',op('MULTIPLY',metal,op('SUBTRACT',1,frost)))
        setp('Roughness',mix(frost,fade(worn,.25,.72,rough-.08,rough+.09),(.84,.84,.84,1)))
        grain=op('ADD',grain,op('MULTIPLY',frost,.95))
    setp('Base Color',base)
    b=add('Bump');put(b.inputs['Height'],grain);put(b.inputs['Strength'],.47 if fabric else .33);put(b.inputs['Distance'],.00069 if ice else .00035)
    setp('Normal',b.outputs[0]);return m

def materials():
    frost_shader('shell',(.042,.073,.107))
    frost_shader('yoke',(.023,.036,.051),.67,0,.98)
    frost_shader('hood',(.069,.103,.139),.67,0,1.03)
    frost_shader('gaiter',(.024,.028,.035),.73,0,.94)
    frost_shader('web',(.016,.021,.024),.69,0,.86)
    frost_shader('welt',(.105,.138,.162),.58,0,.87)
    frost_shader('retro',(.32,.36,.37),.30,.28,.86,False)
    frost_shader('canvas',(.065,.079,.082),.69,0,.88)
    frost_shader('oxide',(.69,.114,.012),.48,.22,.95,False)
    frost_shader('plating',(.064,.074,.079),.45,.57,1,False)
    frost_shader('alloy',(.205,.231,.239),.35,.81,.9,False)
    frost_shader('rubber',(.009,.012,.015),.49,.16,.77,False)
    frost_shader('mirror',(.12,.29,.37),.085,.9,0,False)
    frost_shader('snow',(.76,.84,.93),.87,0,0,False)
    frost_shader('amber',(.42,.071,.004),.24,.25,0,False,((1.,.145,.006),2.55))
    frost_shader('ruby',(.25,.022,.008),.26,.15,0,False,((1.,.015,.004),1.18))
    print('Surface library ready',flush=True)

# Ribs are horizontal pattern sections (height, half-width, depth radius, fore-aft centre, lateral centre).
def garment(name,sections,key,parent=None,k=1.,amount=.004,phase=0.,sub=2,n=48,warp=None):
    def sample(j,t,off=0):
        z,w,d,y,x=sections[j]
        wave=sin(t*4+z*12+phase)*.65+sin(t*7-z*17+phase)*.65+sin(t*11+z*21-1.6*phase)*.49+sin(t*16-z*32)*.41
        ripple=amount*wave*min(1,w*19)
        pt=ellipse(w+ripple+off,d+ripple+off,t,k)+V((x,y,z+amount*(sin(3*t+z*8+phase)+.42*sin(t*7-11*z))))
        if warp: pt=warp(pt,j,t)
        return pt
    rows=[[sample(j,i*TAU/n) for i in range(n)] for j in range(len(sections))]
    ob=ringmesh(name,rows,key,parent,sub)
    return ob,sample

def parallel(fn,j,n=36,off=.0):return [fn(j,i*TAU/n,off) for i in range(n)]
def rim(name,fn,j,r,key,parent,off=0):return pipe(name,parallel(fn,j,40,off),r,key,parent,True)
def patch(name,fn,jj,angles,off,key,parent,trim=None):
    rows=[[fn(j,a,off) for a in angles] for j in jj]
    o=ringmesh(name,rows,key,parent,1,False,False)
    mod=o.modifiers.new('Bonded backing','SOLIDIFY');mod.thickness=.0015
    if trim:
        edge=rows[0]+[r[-1] for r in rows[1:-1]]+list(reversed(rows[-1]))+[r[0] for r in rows[-2:0:-1]]
        pipe('Bound seam',edge,.00135,trim,parent,True,smooth=False)
    return o

def rime(name,pts,count,parent,size=.003):
    # Small faceted deposits, grouped as one mesh per seam. No particle system or disk cache.
    vs=[];fs=[]
    for i in range(count):
        j=rng.randrange(len(pts)-1);q=V(pts[j]).lerp(V(pts[j+1]),rng.random())
        r=rng.uniform(.14,1.2)*size
        q+=V((rng.gauss(0,size*.7),rng.gauss(0,size*.64),rng.gauss(0,size*.56)))
        a=len(vs)
        vs.extend([tuple(q+v*r*rng.uniform(.6,1.42)) for v in (X,Y,-X,-Y,Z,-Z)])
        for k in range(4):
            b=a+(k+1)%4
            fs.extend([(a+k,b,a+4),(b,a+k,a+5)])
    geo(name,vs,fs,'snow',parent,0,False)

def hood():
    head=link('Look / crown',None,ROOTOBJ,(-.014,.077,1.64),(radians(3.0),radians(-3.5),radians(.5+6.94)))
    # Wide loose pleats collapse into a fitted rear crown with two taped princess seams.
    sections=[(-.17,.107,.113,-.026,0),(-.145,.138,.148,-.028,.003),(-.122,.149,.15,-.025,.004),
        (-.106,.157,.159,-.023,.007),(-.092,.149,.153,-.019,.004),(-.081,.158,.164,-.019,.002),
        (-.067,.149,.156,-.016,.002),(-.052,.142,.148,-.015,.001),(-.042,.149,.147,-.017,0),
        (-.027,.141,.151,-.014,0),(-.013,.137,.152,-.011,0),(.018,.135,.154,-.006,0),
        (.05,.136,.157,-.003,0),(.08,.135,.159,-.001,0),(.103,.127,.153,.001,0),
        (.125,.113,.141,.004,0),(.147,.091,.114,.004,0),(.159,.061,.082,.006,0),(.168,.032,.042,.006,0),(.17,.01,.012,.006,0)]
    sections=[(z*1.044,min(w*.76,.109),d*.76,y*.76,x*.6) for z,w,d,y,x in sections]
    def crease(p,j,t):
        a=exp(-((j-5)/4.8)**2)
        p.z+=a*(.023*sin(2*t+.4)-.013*cos(3.2*t-.5+j*.21)+.005*sin(6*t-j*.65))
        p.y+=max(cos(t),0)**2*(.006*sin(4*t+j*.6)+.014*exp(-((j-10)/1.1)**2))
        if j>=13:p.y+=max(-cos(t),0)**3*.032*exp(-((j-14)/1.5)**2)
        return p
    cap,fn=garment('Hood / wind shell',sections,'hood',head,.86,.0021,2.1,2,64,crease)
    for s in (-1,1):
        angles=[s*(.49+.11*sin(j*.44)+.05*sin(j*.97)) for j in range(7,19)]
        line=[fn(j,t,.0015) for j,t in zip(range(7,19),angles)]
        line.extend([fn(j,s*(pi-.52),.001) for j in range(18,13,-1)])
        pipe('Crown piping',line,.00135,'yoke',head)
        pipe('Twin needle',[(v.x+s*.004,v.y,v.z+.0005) for v in line],.00073,'welt',head)
        rime('Needle ice',line[5:],85,head,.0016)
        pipe('Hood tension dart',[fn(j,s*a,.002) for j,a in ((7,.78),(8,1.04),(9,1.27),(11,1.49),(13,1.85),(14,2.04))],.0013,'yoke',head)
    # Laminated double visor lip and curved visor/face seal. A continuous tension strap runs around the hood.
    angles=[1.49+i*(TAU-2*1.49)/32 for i in range(33)]
    for j,r,key in ((13,.0017,'yoke'),(14,.0016,'welt')):
        lip=[fn(j,a,.004)+Y*.017+Z*(.01*cos(a*2)) for a in angles]
        pipe('Reinforced storm lip',lip,r,key,head)
        rime('Rim crystals',[q+Z*r*.9 for q in lip],160,head)
    for a0,a1,key,off in ((1.53,TAU-1.53,'rubber',.006),(1.65,TAU-1.65,'mirror',.009)):
        patch('Panoramic goggles',fn,[10,11,12,13],[a0+(a1-a0)*k/32 for k in range(33)],off,key,head,'rubber')
    def belt(t,h):
        p=fn(11,t,.004)
        p.z=.019+.019*(1-cos(t))+.005*sin(3*t+.4)+h
        return p
    arcs=[-1.83+3.66*i/54 for i in range(55)]
    rows=[[belt(t,h) for t in arcs] for h in (-.021,-.019,0,.019,.021)]
    ringmesh('Mask / wide tension strap',rows,'web',head,1,False,False)
    for h,key,r in [(-.02,'rubber',.00135),(.02,'rubber',.00135),(.014,'welt',.0013)]:
        pipe('Elastic edge',[belt(t,h) for t in arcs],r,key,head)
    for s in (-1,1):
        # Comms shell, rubber gasket, metal inserts and an exposed side hinge.
        x=s*.106
        ball('Ear insulation',(x,-.002,-.017),(.008,.046,.054),'yoke',head,(.25,0,0))
        for thick,w,d,k in [(.004,.036,.007,'rubber'),(.007,.028,.005,'plating'),(.009,.02,.002,'yoke')]:
            drum('Comms / acoustic cover',(x+s*thick,0,-.013),w,d,k,head,(s,0,0))
        for i in range(4):
            a=TAU*i/4+.45
            drum('Recessed screws',(x+s*.009,.024*cos(a),-.013+.024*sin(a)),.0012,.001,'alloy',head,(s,0,0),8)
            block('Acoustic vent',(x+s*.010,.0,-.021+i*.005),(.001,.023,.002),.0006,'rubber',head)
        block('Hinge',(x,.032,.037),(.011,.022,.038),.004,'plating',head,(.16,0,0))
        block('Rescue pull',(x+s*.006,.032,.04),(.002,.008,.017),.001,'oxide',head,(.16,0,0))
        for u in (.74,.87):
            line=[belt(s*u,h)+ellipse(.002,.002,s*u) for h in (-.021,.021)]
            pipe('Retro flash',line,.0015,'retro',head)
        pipe('Comms loom',[(s*.11,-.019,-.036),(s*.112,-.036,-.063),(s*.102,-.07,-.093),(s*.086,-.089,-.151)],.0022,'rubber',head)
    block('Strap adjustment',(.003,-.129,.018),(.046,.009,.039),.004,'rubber',head)
    for h in (-.009,0,.009):block('Grip ribs',(.003,-.134,.018+h),(.033,.003,.002),.0008,'plating',head)
    pipe('Bungee',[(-.072,-.104,-.047),(-.043,-.123,-.05),(-.004,-.132,-.043),(.042,-.123,-.042),(.076,-.101,-.066)],.0015,'rubber',head)
    block('Cinch',(.002,-.133,-.045),(.021,.01,.017),.004,'plating',head)
    pipe('Pull loop',[(.007,-.137,-.05),(.017,-.142,-.075),(.009,-.14,-.084),(-.006,-.135,-.051)],.0013,'oxide',head)
    return head

def parka():
    def fold(p,j,t):
        p.z+=.022*sin(t*2+j*.28)+.007*sin(t*4.0-j*.86)
        return p
    _,body=garment('Parka / lofted torso',[(.89,.201,.156,0,0),(.97,.219,.162,0,0),(1.02,.213,.158,.006,.002),
        (1.045,.23,.169,.01,.002),(1.057,.209,.161,.012,.003),(1.081,.217,.175,.018,0),(1.15,.233,.182,.02,-.003),
        (1.23,.245,.191,.022,-.006),(1.31,.257,.193,.029,-.007),(1.365,.279,.185,.035,-.006),
        (1.404,.282,.168,.037,-.008),(1.431,.253,.157,.041,-.009),(1.452,.198,.143,.044,-.011),
        (1.477,.149,.122,.048,-.012),(1.507,.106,.1,.05,-.014)],'shell',ROOTOBJ,.85,.005,1.65,warp=fold)
    _,hem=garment('Parka / floating storm skirt',[(-.212,.249,.191,-.003,0),(-.202,.248,.189,-.003,0),(-.18,.249,.192,.002,0),
        (-.14,.241,.186,0,0),(-.09,.24,.182,.005,0),(-.043,.235,.171,.006,0),(-.021,.221,.173,.01,0),(.01,.229,.169,.01,0),
        (.03,.207,.162,.012,0),(.07,.187,.135,.018,0)],'shell',HEM,.85,.006,1,warp=fold)
    rim('Skirt / edge binding',hem,1,.0016,'web',HEM)
    rim('Hem drawstring',hem,6,.0015,'yoke',HEM)
    pipe('Centre zipper',[body(j,pi,.002) for j in range(1,14)],.007,'rubber')
    for s in (-1,1):
        pipe('Jacket / vertical seams',[body(j,s*1.19,0) for j in range(3,13)],.0015,'yoke')
        # Compressed baffles at the inner elbow, with an asymmetric shoulder slope.
        arm=link('Sleeve / articulated',None,ROOTOBJ,(-.01,.035+s*.012,s*.012),(0,0,-s*.03))
        def flex(p,j,t):
            p.z+=sin(t*2+.28*j)*.015+.008*sin(3*t-.4*j)+.022*cos(t+j*.1)*exp(-((j-8)/4)**2)
            return p
        # Load the right elbow slightly outboard. Tilt the forearm cross sections
        # and the glove together, so the cuff follows the bent forearm.
        bend=.94 if s>0 else .51
        rows=[(.866,.071,.081,.20,.235),(.891,.078,.082,.18,.246),(.912,.082,.087,.17,.255),
              (.93,.089,.095,.155,.262),(.969,.093,.097,.133,.267),(1.012,.096,.102,.098,.273),
              (1.037,.088,.093,.081,.276),(1.057,.098,.103,.065,.275),(1.092,.106,.111,.043,.27),
              (1.114,.094,.099,.03,.267),(1.133,.105,.112,.022,.262),(1.163,.099,.113,.013,.256),
              (1.188,.102,.116,.01,.25),(1.214,.096,.11,.005,.246),(1.245,.104,.117,.002,.236),
              (1.277,.099,.117,.0,.226),(1.302,.103,.12,-.002,.216),(1.325,.106,.126,-.003,.206),
              (1.358,.108,.128,.0,.197),(1.393,.106,.118,.002,.194),(1.42,.094,.107,.002,.191),
              (1.439,.071,.079,.004,.176),(1.45,.036,.048,.008,.159)]
        def articulate(p,j,t):
            p=flex(p,j,t)
            a=bend*min(1,max(0,(10-j)/6))
            z,w,d,y,x=rows[j]
            cy=y*(1.26 if s>0 else .82)
            p.y,p.z=cy+(p.y-y)*cos(a),p.z+(p.y-y)*sin(a)+(.115 if s>0 else .044)*max(0,1-j/11)**2
            p.x+=s*((.021 if s>0 else -.01)*exp(-((j-9)/4.8)**2)-.004*exp(-((j-18)/3)**2))
            return p
        _,af=garment('Sleeve / articulated shell',[(z,w,d,y,x*s) for z,w,d,y,x in rows],'shell',arm,.92,.006,s*1.31,warp=articulate)
        patch('Elbow guard',af,range(5,14),[-1.28+i*.16 for i in range(17)],.003,'yoke',arm,'web')
        patch('Shoulder / welded yoke',af,range(17,23),[i*TAU/32 for i in range(33)],.003,'yoke',arm)
        rim('Sealed shoulder',af,17,.00165,'welt',arm,.003)
        rim('Reflector cuff',af,16,.0015,'retro',arm,.002)
        rim('Elastic wrist',af,2,.004,'web',arm)
        pipe('Welded sleeve seam',[af(i,.75*s,.004) for i in range(3,22)],.0015,'yoke',arm)
        for j in (19,20,21):
            rime('Ridge frost',[af(j,s*(i*.08-.36),.004) for i in range(31)],180,arm,.00165)
        patch('Mountain patrol / sleeve patch',af,range(13,16),[s*1.38-.46+i*.092 for i in range(11)],.004,'web',arm,'welt')
        for j in (1.19,1.35,1.51):pipe('Patrol insignia',[af(13,j*s,.009),af(14,(j+.12)*s,.009)],.0016,'oxide',arm)
        glove=link('Glove / flex',None,arm,(s*.235,.252 if s>0 else .164,.981 if s>0 else .91),(bend,s*.27,0))
        ball('Glove / palm',(0,.008,-.056),(.062,.067,.09),'gaiter',glove,(-.25,0,0))
        for i in range(4):ball('Glove / fingers',(s*(-.005+.004*sin(i)),-.036+i*.029,-.12+.008*abs(i-2)),(.041,.019,.049),'rubber',glove,(-.18,.22*s,0))
        ball('Glove / thumb',(-.047*s,.058,-.07),(.025,.027,.061),'web',glove,(.22,s*.37,0))
    def collar(p,j,t):
        p.z+=.011*sin(3*t+j*.27)+.012*cos(2*t-1)+.008*sin(t*5-j*.49)-.013*sin(t+.2)
        p.y+=.005*sin(4*t+j*.7)
        return p
    _,cf=garment('Gorget / crumpled insulation',[(1.42,.125,.12,.04,-.013),(1.448,.141,.137,.04,-.013),
      (1.463,.148,.145,.039,-.014),(1.478,.142,.143,.044,-.013),(1.497,.127,.127,.05,-.012),
      (1.506,.138,.147,.05,-.012),(1.522,.139,.141,.052,-.012),(1.54,.131,.136,.053,-.013),
      (1.551,.125,.131,.055,-.015),(1.532,.102,.113,.056,-.013)],'shell',ROOTOBJ,.94,.004,3.3,warp=collar)
    rim('Storm collar / tape',cf,4,.0014,'yoke',ROOTOBJ)
    rim('Storm collar / insulated rim',cf,7,.0017,'welt',ROOTOBJ)
    rime('Collar rime',parallel(cf,7,72,.002),530,ROOTOBJ,.0018)

def boots():
    feet=[]
    for s in (-1,1):
        p=(s*.159,s*.064,0)
        foot=link('Snow boot',None,ROOTOBJ,p,(0,0,-s*.15))
        feet.append(foot)
        rows=[(.146,.079,.092,0,.155),(.19,.091,.094,0,.155),(.239,.101,.101,.01,.153),(.259,.087,.099,.014,.151),
            (.281,.102,.099,.015,.148),(.33,.089,.092,.02,.145),(.437,.1,.103,.049,.132),(.455,.097,.102,.052,.131),
            (.483,.104,.109,.056,.13),(.51,.091,.103,.045,.123),(.56,.1,.112,.038,.117),(.625,.115,.117,.021,.109),
            (.675,.109,.115,.012,.107),(.76,.122,.129,.003,.102),(.884,.121,.131,0,.101),(.939,.103,.094,0,.095)]
        _,leg=garment('Trousers / insulated',[(z,w,d,y+s*.064*(1-z),s*x) for z,w,d,y,x in rows],'gaiter',ROOTOBJ,.9,.005,s*2.9)
        patch('Knee reinforcement',leg,range(5,11),[pi-1+i*.2 for i in range(11)],.004,'yoke',ROOTOBJ,'web')
        rim('Gaiter lock',leg,1,.009,'web',ROOTOBJ)
        garment('Boot / shell',[(.025,.083,.157,.046,0),(.045,.09,.167,.049,0),(.082,.084,.163,.051,0),(.111,.08,.152,.046,0),
            (.135,.081,.119,.021,0),(.166,.084,.095,0,0),(.21,.08,.095,0,0)],'yoke',foot,.69,.001)
        block('Sole',(0,.049,.033),(.175,.335,.043),.02,'rubber',foot)
        for j in range(9):block('Tread',(0,-.092+j*.035,.01),(.164,.021,.02),.004,'rubber',foot,(0,0,.079*(-1)**j))
        for j in range(4):pipe('Lacing',[(-.067,.066+j*.019,.176-.013*j),(0,.096+j*.019,.17-j*.012),(.067,.066+j*.019,.176-.013*j)],.004,'web',foot)
    return feet

def pack():
    # Compression straps run continuously over the shoulders to the sternum buckle.
    for s in (-1,1):
        track=[(.10,-.192,1.133),(.126,-.165,1.325),(.14,-.124,1.405),(.153,-.073,1.451),(.16,.013,1.475),
               (.16,.105,1.46),(.155,.17,1.431),(.145,.204,1.39),(.135,.216,1.31),(.124,.211,1.21),(.147,.17,1.11),(.185,.123,1.01)]
        rows=[]
        for x,y,z in track:
            rows.append([(s*x+w,y,z+.006*(1-abs(w)/.035)) for w in (-.036,-.033,0,.033,.036)])
        pad=ringmesh('Load lifter / pad',rows,'web',ROOTOBJ,2,False,False)
        pad.modifiers.new('Foam','SOLIDIFY').thickness=.016
        for side in (0,-1):pipe('Lifter / edge piping',[q[side] for q in rows],.0014,'welt')
        pipe('Lifter / stripe',[q[2] for q in rows],.0017,'yoke')
        for px,py,pz in [(s*.14,-.131,1.404),(s*.139,.215,1.29)]:
            pipe('D-ring',[(px+dx,py,pz+v) for dx,v in [(-.024,.017),(.024,.017),(.023,-.006),(0,-.022),(-.023,-.006)]],.0036,'alloy',loop=True)
        block('Chest webbing',(s*.078,.214,1.234),(.147,.012,.033),.004,'web')
    block('Chest / buckle',(0,.226,1.234),(.059,.021,.044),.006,'rubber')
    block('Chest / release',(0,.238,1.234),(.027,.004,.019),.002,'oxide')
    pack=link('Pack / CR-7 relay',None,ROOTOBJ,(-.012,-.201,1.244),(-.078,-.028,.025))
    specs=[(-.25,.123,.069,0,0),(-.233,.156,.091,0,0),(-.214,.172,.102,0,0),(-.168,.174,.103,0,0),
    (-.08,.165,.096,0,0),(-.03,.177,.101,0,0),(.035,.175,.1,0,0),(.102,.176,.098,0,0),(.139,.174,.101,0,0),
    (.161,.17,.094,0,0),(.176,.148,.086,0,0),(.188,.11,.063,0,0)]
    _,base=garment('Pack / waterproof canvas body',specs,'canvas',pack,.42,.0038,1.9)
    for j in (2,8,9):rim('Pack / welded gusset',base,j,.0016,'web',pack,.001)
    for s in (-1,1):
        path=[(s*x,y,z) for x,y,z in [(.174,-.064,-.17),(.179,-.069,-.09),(.179,-.069,.075),(.168,-.068,.126),(.138,-.066,.165),(.095,-.067,.186),(.0,-.067,.19)]]
        pipe('Dry zipper',path,.0023,'rubber',pack)
        pipe('Zip track',[(x,y-.004,z+.003) for x,y,z in path],.0013,'welt',pack)
        for j in range(8):
            block('Teeth',(s*(.174-.001*j),-.074,.091+.005*j),(.012,.004,.002),.0006,'plating',pack,(0,s*-.17,0))
        block('Slider',(s*.18,-.071,.09),(.017,.019,.033),.004,'plating',pack)
        pipe('Zip / braided pull',[(s*.184,-.079,.08),(s*.191,-.086,.039),(s*.19,-.08,.028),(s*.182,-.074,.072)],.0025,'oxide',pack)
        block('Zip / grip',(s*.19,-.083,.028),(.012,.013,.027),.004,'rubber',pack)
    # Outer shell has true chamfered corners and a raised service panel.
    def shell(name,w,h,corner,y,depth,zc,key):
        profile=[(-w+corner,-h),(w-corner,-h),(w,-h+corner),(w,h-corner),(w-corner,h),(-w+corner,h),(-w,h-corner),(-w,-h+corner)]
        ob=ringmesh(name,[[(a,y-d,b+zc) for a,b in profile] for d in (0,depth)],key,pack,0)
        md=ob.modifiers.new('Milled edge','BEVEL');md.width=.004;md.segments=4;md.harden_normals=True
        ob.modifiers.new('Cap normals','WEIGHTED_NORMAL')
        return ob
    shell('Pack / armoured spine',.154,.192,.029,-.075,.053,-.016,'plating')
    shell('Pack / neoprene dampers',.141,.173,.024,-.126,.009,-.012,'rubber')
    shell('Pack / casing',.136,.169,.022,-.13,.018,-.012,'yoke')
    frame=[(-.165,-.136),(-.165,.117),(-.126,.164),(.126,.164),(.165,.117),(.165,-.136),(.127,-.192),(-.127,-.192)]
    rail=[]
    for i,(x,z) in enumerate(frame):
        for j in (i-1,(i+1)%8):
            dx,dz=frame[j][0]-x,frame[j][1]-z
            t=.012/sqrt(dx*dx+dz*dz)
            rail.append((x+dx*t,-.129,z+dz*t))
    pipe('Pack / external alloy roll cage',rail,.0042,'alloy',pack,True,smooth=False)
    rime('Powder / upper rail',[(x,y,z+.0038) for x,y,z in rail[3:9]],320,pack,.0015)
    # A recessed orange top cover, louvred speaker, data plate and two protected telltales.
    shell('Pack / warning panel',.124,.038,.013,-.145,.011,.106,'oxide')
    for i in range(6):block('Ingress baffle',(-.081+i*.012,-.157,.108),(.006,.006,.04),.002,'rubber',pack,(0,.2,0))
    block('Status / enclosure',(.059,-.161,.106),(.092,.018,.053),.007,'rubber',pack)
    block('Status / panel',(.059,-.172,.106),(.078,.006,.039),.002,'plating',pack)
    for x,key in [(.04,'amber'),(.075,'ruby')]:
        drum('LED / gasket',(x,-.177,.106),.0045,.006,'rubber',pack,(0,-1,0))
        drum('LED / bezel',(x,-.181,.106),.0036,.004,'alloy',pack,(0,-1,0))
        ball('LED / lens',(x,-.184,.106),(.0022,.0018,.0022),key,pack)
    for x in (-.112,.112):
        for z in (.106,.027,-.124):drum('Torx',(x,-.158,z),.0045,.006,'alloy',pack,(0,-1,0),8)
    block('Field battery',(.0,-.163,-.065),(.203,.058,.212),.021,'canvas',pack)
    block('Field battery / flap',(0,-.192,-.017),(.216,.029,.108),.013,'yoke',pack)
    block('Field battery / patch',(0,-.209,-.016),(.092,.004,.044),.0018,'web',pack)
    font=D.curves.new('Transfer / station','FONT');font.body='MX  /  07';font.align_x='CENTER';font.align_y='CENTER'
    font.size=.0165;font.space_character=1.04;font.extrude=.00024;font.materials.append(M['retro'])
    link('Station ID',font,pack,(0,-.212,-.016),(pi/2,0,0))
    for s in (-1,1):
        x=.076*s
        block('Cargo strap',(x,-.209,-.063),(.033,.012,.207),.005,'web',pack)
        for j in range(29):block('Nylon weave',(x,-.216,.036-j*.0066),(.031,.002,.0019),.0006,'yoke',pack)
        block('Cam lock',(x,-.222,-.059),(.046,.019,.057),.006,'plating',pack)
        block('Release',(x,-.23,-.058),(.031,.009,.029),.003,'rubber',pack)
        block('Reflective tab',(x,-.219,.012),(.031,.006,.011),.002,'retro',pack)
    # Side module and strain relief.
    block('Barometric sensor / gasket',(.184,-.005,.002),(.07,.13,.231),.02,'rubber',pack)
    block('Barometric sensor / shroud',(.19,-.017,.01),(.067,.124,.219),.018,'plating',pack)
    block('Sonde label',(.192,-.082,.05),(.046,.009,.083),.004,'oxide',pack)
    for j in range(6):block('Sonde grille',(.192,-.084,-.005-j*.011),(.041,.008,.006),.002,'rubber',pack)
    drum('Sonde cap',(.192,-.016,.128),.03,.035,'alloy',pack)
    for j in range(3):drum('Probe / shade',(.192,-.016,.131+.009*j),.032,.004,'yoke',pack)
    pipe('Power feed',[(.19,-.044,.104),(.205,-.043,.165),(.185,-.057,.181),(.13,-.074,.152)],.006,'rubber',pack)
    pipe('Pack / handle',[(-.067,-.028,.167),(-.061,-.03,.199),(-.042,-.032,.205),(.051,-.033,.205),(.068,-.03,.172)],.012,'web',pack)
    for i in range(6):drum('Handle rib',(-.034+i*.013,-.032,.205),.0127,.005,'yoke',pack,(1,0,0))
    # Fit the panel layout into a 27 cm frame. Bake the individual mounting
    # positions so lights, milled fixtures and round tubes retain metric radii.
    for ob in BUILT:
        if ob.parent!=pack:continue
        ob.location.x*=.646
        ob.location.y*=.78
        if ob.type=='CURVE':
            for spline in ob.data.splines:
                for pt in [*spline.bezier_points,*spline.points]:
                    pt.co.x*=.646
                    pt.co.y*=.78
        elif ob.type=='MESH' and 'LED /' not in ob.name:
            if 'Torx' in ob.name or 'rib' in ob.name or 'cap' in ob.name or 'shade' in ob.name:
                ob.scale=(.64,.64,.72)
            else:
                ob.scale=(.646,.78,1.)
    return pack

def radio():
    holder=link('Whip / outboard bracket',None,WHIP,(-.224,-.063,.034))
    block('Antenna rail',(-.135,-.04,.03),(.197,.033,.018),.004,'plating',WHIP,(0,0,.23))
    for r,z,h,key in [(.026,.012,.056,'plating'),(.021,.041,.012,'alloy'),(.018,.065,.04,'rubber'),(.014,.089,.017,'oxide')]:
        drum('Whip / socket',(0,0,z),r*.58,h,key,holder)
    for j in range(5):drum('Whip / spring',(0,0,.098+j*.007),.0075-j*.0005,.005,'rubber',holder)
    path=[(0,0,.08),(.001,0,.144),(.002,-.002,.224),(.005,-.006,.313),(.019,-.011,.409),(.042,-.019,.47)]
    pipe('Whip / flexible carbon',path,.005,'rubber',holder,taper=[1,.9,.69,.52,.41,.32])
    ball('Antenna tip',path[-1],(.003,.003,.005),'rubber',holder)
    return V(path[-1])+holder.location

def weather_motion():
    # The source actions hold their final keys past 486. Extend their original six-frame sampling.
    for ob,amp in ((WHIP,.17),(HEM,.11)):
        assert ob.animation_data.action.frame_range[1]==486
        for f in range(492,727,6):
            ob.rotation_euler=(amp*(.66+.55*sin(f*.27)),amp*.53*cos(f*.31),amp*.41*sin(f*.4))
            ob.keyframe_insert(data_path='rotation_euler',frame=f)
    S.frame_set(FR)

def camera():
    for marker in S.timeline_markers:marker.camera=None
    cam=O.new('OTS / Traverse',D.cameras.new('OTS / Traverse'))
    S.collection.objects.link(cam)
    yaw,pitch,boom=map(radians,(37.35,-1.8,54.45))
    p=ORIGIN-V((cos(boom),sin(boom),0))*2.24+Z*1.508
    d=V((cos(yaw),sin(yaw),tan(pitch))).normalized()
    cam.location=p;cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    cam.data.lens=39.5;cam.data.sensor_width=36
    cam.data.clip_start=.055;cam.data.clip_end=68000
    cam.data.dof.use_dof=True
    cam.data.dof.aperture_blades=9
    S.camera=cam
    C.view_layer.update()
    return cam,p,d

def local_snow():
    # Ray-survey the actual cornice before levelling an in-memory patch at the boot soles.
    items=[]
    for s in (-1,0,1):
        p=ROOTOBJ.matrix_world@V((s*.159,s*.064,.49))
        items.append(cast(p,-Z,2))
    rows=[]
    for j in range(35):
        y=(j-17)*.04
        row=[]
        for i in range(35):
            x=(i-17)*.04
            r=max(abs(x),abs(y-.04))
            z=.001+max(min((r-.261)*20,1),0)*(.011*sin(x*37+y*9)+.014*cos(y*26-x*5)-3.1*max(r-.304,0)**2)
            row.append((x,y,z))
        rows.append(row)
    ringmesh('Pressed snow underfoot',rows,'snow',ROOTOBJ,1,False,False)
    return items

def survey(cam,p,d,head,bag,tip):
    rays=[]
    for i in range(64):
        z=1-(i+.5)/32
        a=i*2.39996323
        q=cast(p,(cos(a)*sqrt(1-z*z),sin(a)*sqrt(1-z*z),z),.45)
        if q:rays.append(q)
    center=cast(p,d)
    tower=cast(p,TARGET-p,1550)
    assert not rays and (center is None or center['meters']>100) and tower and tower['meters']>1050,(rays,center,tower)
    marks={'tower':V(tower['point']),'tip':WHIP.matrix_world@V(tip),'cap':head.matrix_world@V((0,-.03,.168)),
        'hood':head.matrix_world@V((0,-.116,.036)),'radio':bag.matrix_world@V(( .02584,-.14352,.106)),
        'shoulder':ROOTOBJ.matrix_world@V((.223,-.03,1.39)),'arch_far':V((1025,0,100)),'arch_near':V((-1025,0,100))}
    marks.update({k:O[k].matrix_world.translation for k in AIR})
    projected={k:dict(world=list(v),px=pixel(cam,v),depth=(v-p).dot(d),distance=(v-p).length) for k,v in marks.items()}
    for k in ('hood','radio','shoulder','Tern','Kestrel.0'):projected[k]['first_hit']=cast(p,marks[k]-p,projected[k]['distance']+10)
    print('PROJECTED',[(k,a['px'],round(a['depth'],3)) for k,a in projected.items()],flush=True)
    print('CLEAR',center,tower,flush=True)
    return dict(sphere_radius=.45,sphere_rays=64,near_hits=rays,center=center,arch=tower,ground=cast(p,-Z,12),marks=projected)

def shoot(code):
    src=source_pose()
    assert len(MESHES)==9
    for ob in MESHES:ob.hide_render=ob.hide_viewport=True
    settings=scout.configure(.26)
    settings['grids']=[v.filepath for v in D.volumes]
    print('SETTINGS',settings['gpu'],settings['vdb'],bpy.app.tempdir,flush=True)
    weather_motion()
    cam,p,d=camera()
    old=scout.hide_effects()
    materials()
    floor=local_snow()
    head=hood();parka();feet=boots();bag=pack();tip=radio()
    # Cool sky return to separate the shoulder from the dark armour.
    bounce=D.lights.new('OTS / ice bounce','AREA');bounce.energy=14;bounce.shape='DISK';bounce.size=1.34;bounce.color=(.77,.86,1.)
    key=link('Ice return',bounce,ROOTOBJ,(1.04,-.96,2.28),V((-1,.96,-.95)).to_track_quat('-Z','Y').to_euler())
    C.view_layer.update()
    print('BUILT',len(BUILT),'anchors',transform(WHIP)['world_xyz'],floor,flush=True)
    audit=survey(cam,p,d,head,bag,tip)
    dg=C.evaluated_depsgraph_get()
    meshes=[ob.evaluated_get(dg) for ob in BUILT if ob.type=='MESH']
    body=dict(anchor=transform(ROOTOBJ),jacket=transform(HEM),whip=transform(WHIP),hood=transform(head),pack=transform(bag),
        boots=[transform(f) for f in feet],ground_before=floor,objects=len(BUILT),meshes=len(meshes),
        polygons=sum(len(ob.data.polygons) for ob in meshes),materials=list(M),hidden=[o.name for o in MESHES if o.hide_render])
    for ob,h in old:ob.hide_viewport=h
    snow=scout.pelting(cam,'OTS','M06')
    for name in snow:
        near=name.endswith('/ Near')
        rig=O[name]
        tree=rig.modifiers['R20_Flight'].node_group
        inp=tree.nodes['R20_Ice size'].inputs['Vector']
        scale=tree.nodes.new('ShaderNodeVectorMath');scale.operation='SCALE'
        tree.links.new(inp.links[0].from_socket,scale.inputs[0]);scale.inputs['Scale'].default_value=1.47 if near else 1.27
        tree.links.new(scale.outputs[0],inp)
        if near:
            tree.nodes['R20_Band entrance'].inputs[2].default_value=1.74
            nt=rig.active_material.node_tree
            nt.nodes['R20_Near clip'].inputs['From Min'].default_value=1.54
            nt.nodes['R20_Near clip'].inputs['From Max'].default_value=1.96
    S.frame_set(FR)
    marks=audit['marks']
    dof=cam.data.dof
    dof.aperture_fstop=2.8 if code=='A' else 2.4
    dof.focus_distance=marks['tower']['depth'] if code=='A' else (marks['hood']['depth']+marks['radio']['depth'])*.5
    assert S.camera==cam and 1.7<=marks['shoulder']['distance']<=2.4
    info=dict(source=src,explorer=body,settings=settings,camera=optics(cam),projection=audit,pelting=snow)
    write(TMP/(code+'-setup.json'),info)
    if code=='survey':return
    stem=STEMS[code]
    png=OUT/(stem+'.png');jpg=OUT/(stem+'.jpg')
    S.render.filepath=str(png)
    t=time.monotonic()
    print('RENDER',code,info['camera'],flush=True)
    assert 'FINISHED' in bpy.ops.render.render(write_still=True)
    assert S.camera==cam and S.frame_current==FR
    from render_angles_r19 import save_jpg_copy
    save_jpg_copy(S,png,jpg,quality=95)
    info.update(stem=stem,png=str(png),jpg=str(jpg),seconds=round(time.monotonic()-t,2))
    write(TMP/(code+'.json'),info)
    print('SAVED',code,png,info['seconds'],flush=True)

# Post-render verification runs in the launcher after Blender has exited.
def finish(before):
    from scout_storyboard_angles import check_images
    assert snapshot()==before and len(before)==11
    rows={k:read(TMP/(k+'.json')) for k in STEMS}
    a,b=rows.values()
    assert a['source']==b['source']==read(TMP/'observed.json')
    for name in ('explorer','projection','pelting'): assert a[name]==b[name]
    assert {k for k,v in a['camera'].items() if b['camera'][k]!=v}=={'focus_distance','fstop'}
    assert all(v==b['settings'][k] for k,v in a['settings'].items() if k!='temp')
    shots={}
    for code,row in rows.items():
        settings=row['settings'];cam=row['camera']
        assert cam['frame']==666 and cam['dof'] and cam['lens']==39.5
        assert abs(cam['fstop']-(2.8 if code=='A' else 2.4))<.001
        assert cam['focus_distance']>1000 if code=='A' else 1.8<cam['focus_distance']<2.4
        assert settings['resolution']==[960,540] and settings['spp']==16 and settings['tile']==512
        assert settings['vdb']==len(settings['grids'])==17 and settings['backend']=='CUDA'
        assert settings['denoiser']=='OPENIMAGEDENOISE' and settings['use_motion_blur'] and settings['shutter']==.26
        assert row['stem']==STEMS[code] and not row['projection']['near_hits']
        shots[code]={k:row[k] for k in ('stem','png','jpg','seconds','camera')}
        shots[code].update(temp=settings['temp'],validation=check_images(row))
    shots['A']['review']='远焦可见斜雪、两架飞行器、中央主塔、桁架、红灯及塔下斜索。前景有自然虚焦，卫星碟和护栏均未入镜。左侧近拱段从右肩后入画，近端拱脚出框，远端部分没入云雪。'
    shots['B']['review']='近焦可辨帽背裁片、护耳、风雪护领、肩部压胶缝、天线及两枚暖色指示灯。背包左缘与下缘有裁切，肩部轮廓清楚。腿、靴、胸扣在镜头之外。'
    assert shots['A']['validation']['png']['sha256']!=shots['B']['validation']['png']['sha256']
    body=a['explorer']
    body.update(nominal_height_m=1.75,boot_sole_z_m=body['anchor']['world_xyz'][2],
        stance='原锚点不动。头部局部欧拉角为 3、−3.5、7.44 度。脚底局部 Z=0，原始雪面在两脚中心处分别低约 4、11 厘米，在内存补平靴下积雪。',
        animation='原动作结束于 f486。沿用原风振公式每六帧延长至 f726。天线通过左侧支架继承 Whip，衣摆继承 Jacket hem。',
        material='世界法线朝上与迎风权重叠加多频噪声，材质局部坐标用于织物斜纹。帽缘、领口、肩部和框架带几何冰晶。',
        antenna_bracket_offset_m=[-.209,-.06,.006],wind_world=[.741797,-.670625,0],
        fill_light=dict(watts=14,diameter_m=1.34,rgb=[.77,.86,1],local=[1.04,-.96,2.28]),
        counts_note='对象数量含空物体、曲线、文字、补雪与补光。面数为求值网格，不含曲线和文字。')
    data=dict(source=str(SOURCE),script=str(Path(__file__).resolve()),original=a['source'],explorer=body,
        units='米，焦段和传感器为毫米，rotation 为 XYZ 欧拉弧度。像素原点为左上，投影为合成前坐标。焦距读数 focus_distance 为沿光轴的焦平面距离。',
        camera_lock=True,settings={k:v for k,v in a['settings'].items() if k!='temp'},
        focus='A 取指向拱顶 (0,0,410) 的首个钢构交点在光轴上的投影。B 取帽背与电台灯面轴深的平均值。',
        projection=a['projection'],pelting=a['pelting'],snow=dict(near_scale=1.47,midnear_scale=1.27,near_fade_m=[1.54,1.96],regular_entrance_m=1.74),
        retake='首版天线穿过帽背轮廓。复拍调整天线支架与机位，减少竖直面的积雪，增加冷色雪地反射补光及掠镜雪。',
        shots=shots,protected=dict(before=before,after=snapshot(),unchanged=True,count=11))
    assert data['protected']['after']==before
    path=OUT/'ots_scout_report.json'
    write(path,data)
    assert read(path)['protected']['before']==snapshot()
    assert TMP.resolve()==ROOT/'.tmp' and not TMP.is_junction() and not TMP.is_symlink()
    shutil.rmtree('D:/alpine-mega-arch/.tmp', ignore_errors=True)
    assert not TMP.exists() and snapshot()==before
    data['temporary_workspace_removed']=True
    write(path,data)
    assert read(path)['protected']['after']==snapshot() and not TMP.exists()
    print('Verified both PNG8/JPG95 pairs, exact camera lock, unchanged protected files and removal of temporary directory.')

if __name__=='__main__':
    if '--' not in sys.argv:launch()
    elif MODE=='probe':probe()
    else:shoot(MODE)
