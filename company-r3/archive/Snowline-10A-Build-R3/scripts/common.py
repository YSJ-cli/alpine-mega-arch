"""10A R3. Read-only inputs and local outputs, common to Blender and Python."""
from pathlib import Path
import hashlib, json
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WD = ROOT.parent / 'Snowline-Receipt'
SRC = WD / 'received-99b4618/checkpoint-1229/巨构'
M = SRC / '山体08'
DATA = ROOT / 'data'
BASE = SRC / '雪山实景制作/data'
R2 = ROOT.parent / 'Snowline-10A-Build-R2/data'
FC = ROOT.parent / 'Snowline-10A-FlightCheck-R2/cameras.csv'
HORIZON = ROOT.parent / 'Snowline-10A-Horizon-R3'
BLEND = M / '雪线巨拱_联合09B_高低雪线.blend'
OUT = ROOT / 'Snowline_10A_Build_R3_Candidate.blend'
NAMES = dict(near='Traverse / wind cornice',low='09 / 西侧低脊 · 薄雪与裸岩',far='Snow range  /  42 km',camp='R21 / OTS Sastrugi Ridge')
SHAPES = dict(near=(902,1034),low=(888,921),far=(1499,1492))
TEX = dict(pack='snow_windpack_basecolor.webp',scree='gneiss_scree_basecolor.webp',ice='snow_scoured_ice_basecolor.webp')
PICS = {k:SRC/'雪山验收/来图原件'/name for k,name in TEX.items()}
POINTS = [(226,515),(204,403),(324,721)]

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def dump(name,obj):
    p=DATA/name
    p.with_suffix('.tmp').write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    p.with_suffix('.tmp').replace(p)

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while b:=f.read(8<<20):
            h.update(b)
    return h.hexdigest()

def arrhash(a):
    return hashlib.sha256(np.ascontiguousarray(a)).hexdigest()

def check(condition,msg):
    if not condition:
        raise RuntimeError(msg)

def validate(paths):
    manifest=read(SRC.parent/'manifest.json')
    result={}
    for p in paths:
        key = p.relative_to(SRC.parent).as_posix()
        m = manifest[key]
        check(0<p.stat().st_size==m['size'],'input size')
        result[key]=sha(p)
        check(result[key]==m['sha256'],'input sha256')
    return result

CUTS=[(1,False),(240,False),(241,True),(600,True),(601,False),
      (1632,False),(1633,True),(2082,True),(2083,False)]

def in_scope(f):
    return 241<=f<=600 or 1633<=f<=2082

def gate(block,prop,on,off,label):
    owner=block.id_data
    check(not owner.animation_data or not owner.animation_data.action,'unexpected action')
    # 5.3 can implicitly reuse an object's visibility action for its Key
    # datablock. Allocate a new action and bind the matching slot BEFORE
    # inserting any keys. Never rename a pre-existing action.
    import bpy
    action=bpy.data.actions.new('R3 / '+label)
    slot=action.slots.new(id_type=owner.id_type,name=owner.name)
    anim=owner.animation_data_create()
    anim.action=action
    anim.action_slot=slot
    for f,active in CUTS:
        setattr(block,prop,on if active else off)
        check(block.keyframe_insert(data_path=prop,frame=f),'gate key')
    check(anim.action==action and anim.action_slot==slot and action.users==1,'exclusive action')
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for kf in fc.keyframe_points:kf.interpolation='CONSTANT'
    setattr(block,prop,on)

def original(key):
    with np.load(M/dict(far='far_data.npz',near='near_data.npz',low='low09.npz')[key]) as d:
        a,snow = d['xyz'],d['snow']
    if key=='near':
        snow=np.load(M/'high09.npy')
    if key=='low':
        z=a[...,2]
        avg=z.copy()
        for _ in range(15):
            avg[1:-1,1:-1]=.25*(avg[1:-1,:-2]+avg[1:-1,2:]+avg[:-2,1:-1]+avg[2:,1:-1])
        z+=(avg-z)*.54*np.clip((z-25)/55,0.,1.)
    return a,snow

def horizon():
    ready=HORIZON/'ready.json'
    path=HORIZON/'far_r3.npz'
    check(ready.is_file() and path.is_file(),'horizon not ready')
    manifest=read(ready)
    expected=dict(file='far_r3.npz',key='xyz',dtype='float32',space='world',shape=[1499,1492,3],
                  status='ready',only_z=True,rendered=False,frames=810,bytes=path.stat().st_size)
    check(all(manifest.get(k)==v for k,v in expected.items()),'invalid ready marker')
    sig=manifest['sha256'].lower()
    check(len(sig)==64 and sha(path)==sig,'horizon SHA')
    with np.load(path,allow_pickle=False) as d:
        f=d['xyz']
    check(sha(path)==sig==read(ready)['sha256'].lower(),'horizon changed')
    base=original('far')[0]
    check(f.dtype==np.float32 and f.shape==base.shape and np.isfinite(f).all(),'far schema')
    check(np.array_equal(f[...,:2],base[...,:2]),'far XY')
    dz=f[...,2]-base[...,2]
    check(np.any(dz!=0),'no far changes')
    return f,sig
