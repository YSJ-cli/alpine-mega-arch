"""R2 data contract. No Blender imports, no scene or filesystem writes."""
import hashlib
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent / 'Snowline-Receipt'
OUT = ROOT.parent / 'Snowline-Merge-Repair-02'
SRC = ROOT / 'received-99b4618/checkpoint-1229/巨构'
BASE = ROOT / 'upstream/outputs/雪线巨拱_四项实装/合并实装.blend'
BASE_SHA = '8b9bc03393867c90b5e912762c2a7d1907485d7c99bdee244cff7f7605c88d4c'
R1 = ROOT.parent / 'Snowline-Snow-752-R1'
DATA = R1 / 'records/world752.npz'
NPZ_SHA = '9ac8f2ed47135e33ecea13d198c59d9643ec1398a8c72daa4ebb22998c343707'
GEOM_SHA = 'a430d0388873ef319c0e020d895e558a246d6f80e6b380ccf7553bd2795fda64'
REF = SRC / '塔后暮光/左移试灯/T09-1486-C.json'
C_SHA = '3b5ce689b26bcd79aafe795fb735b012a0370e5cdd848c4baa03d44fb43ae507'
SIG = {
    'p': 'c74d43766d36f59f522507a9839e09e3620499590fe6e2ce48837b579382f188',
    'vel': '42beefe3f09b3cdd34082b5d432bdbd145fe43849d34a7dfdea87c169673eab9',
    'width': 'a18fec988e9cc7e840a1167d8eda65664c3d8af5898e45096574b3c7b977cbf7',
    'expo': 'ed1692c212855ada1ce86bbd05df4a9675c87e39031d857651a53443fb251d9e',
    'alpha': '61207ccc597a6c7af71bd7885f846cbc8ab768a1e96c8ffb56f648bd5e14b62b',
    'band': '1eda2e89f476b27d6505183865acb5d7dabb89379a47511a5a1a1b92d6245cc9',
    'id': '044dbbb7414e9cccb041da904a3dc48c6364381c4d8d7617c1b78956325e0c04',
}
ANGLES = {'E': 0, 'SE': -45, 'NE': 45}
COUNTS = {'E': 11590, 'SE': 11935, 'NE': 11922}
N = 33327
TEST = 'R2 | 仅 0752 · 东侧静态雪场 · 无布景'
MESH = 'R1 | 世界雪场 · 752 · 共用 ID'
MAIN = '雪线巨拱 | ONE'
SUN = 'Stormlight · 10°'
FRAMES = (1, 210, 313, 640, 662, 751, 752, 753, 1006, 1179, 1180, 1319,
          1392, 1393, 1486, 1578, 1579, 1858, 2082)
CUTS = [1,181,241,601,691,781,931,1081,1180,1319,1393,1579,1633]
LEGACY = (tuple('Wind / snow exposure '+v for v in 'S01 S02 S05 S06 T05 T06 T08 T09 T12'.split())
          + ('实装雪场 640','实装雪场 662','实装雪场 752'))
EXTRA = ('PV / Spindrift / S03','PV / Spindrift / S04',
         'R22.3 / S01 Body Crosswind','R22.3 / S01 Body Impact Spray')
GAIN, TOWER, SHIFT, HALO = ('暮光 · 太阳直射倍率','11 · 塔后暮光倍率','11 · 太阳左移角度','11 · 云隙辉光')
VALUES = {GAIN:1.30, TOWER:5.0, SHIFT:5.0, HALO:1.0}
GATE = '1393 <= frame < 1579'
HIDE = '0.0 if frame == 752.0 else 1.0'
ENABLE = '1.0 if frame == 752.0 else 0.0'
RAD = '0.017453292519943295'

def need(ok, msg):
    if not ok:
        raise RuntimeError(str(msg))

def close(a,b,label,eps=1e-5):
    need(np.allclose(a,b,rtol=0,atol=eps), (label,a,b))

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as file:
        for buf in iter(lambda:file.read(2**20),b''):
            h.update(buf)
    return h.hexdigest()

def pinned(path, expected):
    need(path.resolve(strict=True)==path and path.drive.upper()=='D:',path)
    need(sha(path)==expected, 'SHA-256 mismatch: '+str(path))

def reference():
    pinned(REF,C_SHA)
    return json.loads(REF.read_text(encoding='utf-8'))

def validate(data):
    need(set(data)==set(SIG),'unexpected fields')
    for k,h in SIG.items():
        v=data[k]
        shape=(N,3) if k in ('p','vel') else (N,)
        dtype='<i4' if k in ('id','band') else '<f8'
        need(v.shape==shape and v.dtype.str==dtype and np.isfinite(v).all(),k)
        need(hashlib.sha256(v.tobytes(order='C')).hexdigest()==h,'field signature: '+k)
    need(np.all(np.diff(data['id'])>0),'unsorted or repeated IDs')
    need(np.bincount(data['band']).tolist()==[826,8609,16778,4766,2348],'bands')

def read_data():
    pinned(DATA,NPZ_SHA)
    with np.load(DATA,allow_pickle=False) as z:
        need(len(z.files)==len(SIG),'archive keys')
        data={key:z[key] for key in z.files}
    validate(data)
    for v in data.values():
        v.flags.writeable=False
    return data

def pose(deg):
    a=np.deg2rad(deg)
    z=np.array([np.cos(a),np.sin(a),0.])
    mat=np.eye(4)
    mat[:3,3]=[0.,0.,235.]+400*z
    mat[:3,:3]=np.column_stack(([-np.sin(a),np.cos(a),0.],[0.,0.,1.],z))
    return mat

def project(points,mat,lens=42.,width=36.,near=1.,far=30000.,sx=0.,sy=0.,aspect=16/9):
    """Horizontal-fit, square pixels. Report normalized coordinates and depth, no occlusion."""
    x,y,z=((points-mat[:3,3])@mat[:3,:3]).T
    depth=-z
    with np.errstate(divide='ignore',invalid='ignore'):
        u=.5-sx+(lens/width)*x/depth
        v=.5+aspect*(sy-(lens/width)*y/depth)
    ok=(u>=0)&(u<1)&(v>=0)&(v<1)&(depth>near)&(depth<far)
    return ok,np.column_stack((u,v,depth))

def coverage(points,mat,**kw):
    mask,uvd=project(points,mat,**kw)
    d=uvd[mask,2]
    grid=np.histogram2d(uvd[mask,1],uvd[mask,0],bins=4,range=[[0,1],[0,1]])[0].astype(int)
    return dict(count=int(mask.sum()),depth_m=np.round(np.percentile(d,[0,50,100]),4).tolist() if d.size else [],
                depth_bins=np.histogram(d,[0,15,42,110,250,400,np.inf])[0].tolist(),grid=grid.tolist())

def views(data):
    p=data['p']
    masks=[project(p,pose(a))[0] for a in ANGLES.values()]
    need([int(v.sum()) for v in masks]==list(COUNTS.values()),'R1 camera counts')
    need(np.all(masks,axis=0).sum()==2176 and np.any(masks,axis=0).sum()==29897,'R1 overlap')
    return {tag:coverage(p,pose(a)) for tag,a in ANGLES.items()}

def shot(on,off):
    return f'({on}) if {GATE} else ({off})'

def energy(old):
    return shot('0.72*gain*tower',repr(float(old)))

def turn(old):
    return shot('az*'+RAD,repr(float(old)))

SKY_TURN=shot('-az*'+RAD,'0.0')
GLOW=shot('h*g*min(1.0,az)/5.0','0.0')
BRANCH=shot('1.0','0.0')
