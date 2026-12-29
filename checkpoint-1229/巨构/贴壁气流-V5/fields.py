"""Tileable three-dimensional transport fields and the measured centerlines in metres."""
from pathlib import Path
import sys,json,numpy as np, OpenEXR
from PIL import Image
P=Path(__file__).parent
old=P.parent/'贴壁气流-V4'
sys.path.insert(0,str(old))
from paths import D,C,Z,arch,smooth
# Reuse the exact shoulder, clearance and wake equations of V4. No ribbon geometry.
src=(old/'paths.py').read_text(encoding='utf8')
impl=src[src.index('def generate(e):'):src.index(' out=[];faces=[];offset=0')].replace('def generate','def centerline')
exec(impl+' return center\n')
es=json.loads((old/'seeds.json').read_text(encoding='utf8'))
active=[[2,4,6,7,9,10,11,12,14,15,16,17,19,20,21,23,24,25],
        [26,28,30,31,33,34,36,37,38,39,55],
        [40,43,45,47,49,50,51,52,53,54],
        [57,59,60,62,63,64,66,67,68]]
routes=[];stats={}
for group,ids in enumerate(active):
 items=[es[i-1] for i in ids]
 drift=np.mean([np.dot(np.array(e['end'])-e['origin'],C) for e in items])
 for e in items:
  r=np.random.default_rng(e['no']*10289+17)
  base=np.array(e['origin'])
  xyz=centerline(e)-base
  assert np.max(np.abs(xyz[-1]-(np.array(e['end'])-base)))<.001
  xyz-=np.linspace(0,1,len(xyz))[:,None]*C*drift
  direction=xyz[-1].copy();direction[2]=0;direction/=np.linalg.norm(direction)
  side=np.cross(Z,direction)
  axial=xyz@direction
  if np.min(np.diff(axial))<0:print('fold',e['no'],np.min(np.diff(axial)))
  travel=np.r_[0,np.cumsum(np.linalg.norm(np.diff(xyz,axis=0),axis=1))]
  local=np.column_stack([travel,xyz@side,xyz[:,2]])
  length=axial[-1]
  xs=np.linspace(0,length,512)
  route=np.stack([np.interp(xs,axial,chan)for chan in local.T],1)
  width=r.uniform(.78,1.16)*[1.115,1.18,1.04,1.46][group]
  wy=width*r.uniform(.88,1.22)
  wz=width*r.uniform(.78,1.13)
  spread=smooth(xs/100)
  ry=(6.4+11.2*spread)*wy
  rz=(4.5+8.7*spread)*wz
  # Use the same smooth limit for shader support and geometry bounds.
  extent=np.column_stack([ry,rz])*2.35+1.2
  lo=np.min(route[:,1:]-extent,axis=0);hi=np.max(route[:,1:]+extent,axis=0)
  e.update(idx=len(routes),group=group,axis=direction.tolist(),L=length,lo=lo.tolist(),hi=hi.tolist(),end=(xyz[-1]+base).tolist(),
           wy=wy,wz=wz,seed=r.uniform(-4.9,4.9,3).tolist(),scale=r.uniform(.79,1.27),
           strength=e['gain']*r.uniform(.91,1.13)/(wy*wz)**.63,arc=travel[-1])
  routes.append(route)
 v=np.mean([np.array(e['end'])-e['origin'] for e in items],0)
 stats[e['part']]=[len(items),float(np.degrees(np.arctan2(v[1],v[0])))]
print('active',stats,flush=True)
out=[es[i-1] for ids in active for i in ids]
(P/'domains.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')
xyz=np.array(routes,dtype='f')
np.save(P/'routes',xyz)
# Write unassociated float data. Blender reads the bottom row as y = 0.
OpenEXR.File({},dict(R=xyz[::-1,:,0].copy(),G=xyz[::-1,:,1].copy(),B=xyz[::-1,:,2].copy())).write(str(P/'routes.exr'))
if (P/'eddies.png').exists():quit()
N=128; g=np.random.default_rng(685762);ff=np.fft
k0=ff.fftfreq(N).astype('f')*N
ksq=k0[:,None,None]**2+k0[None,:,None]**2+k0[None,None,:N//2+1]**2
def noise(cut,fall,band):
 a=g.normal(size=(N,N,N)).astype('f')
 freq=ff.rfftn(a)
 freq*=np.exp(-ksq/band**2)*(ksq+cut**2)**(-fall)
 freq[0,0,0]=0
 x=ff.irfftn(freq)
 return (x/x.std()).astype('f')
# A solenoidal displacement field rolls the larger masses into the mixing layer.
def grad(q,i):return np.roll(q,1,i)-np.roll(q,-1,i)
def curl(c,band):
 a,b,d=(noise(c,1.65,band)for _ in range(3))
 v=np.array([grad(d,1)-grad(b,2),grad(a,2)-grad(d,0),grad(b,0)-grad(a,1)])
 return v/v.std()
def gather(data,p):
 base=np.floor(p).astype('i')
 t=p-base.astype('f')
 out=np.zeros_like(data)
 for i in range(2):
  for j in range(2):
   for k in range(2):
    weight=(t[0] if i else 1.-t[0])*(t[1] if j else 1.-t[1])*(t[2] if k else 1.-t[2])
    out+=data[(base[0]+i)%N,(base[1]+j)%N,(base[2]+k)%N]*weight
 return out
grid=np.indices((N,)*3,dtype='f')
velocity=curl(2.1,10)*4.6+curl(7,24)*1.35
pos=grid.copy()
for i in range(4):
 pos+=np.stack([gather(v,pos)for v in velocity])*.25
fields=[]
for j in range(3):
 field=gather(noise(2.85 if j==0 else 2.1,1.32,18),pos)
 field=field/field.std()+noise(12,1.,44)*(.115 if j==0 else .065)
 fields.append(field)
fog=np.clip(np.stack(fields,3)*44+127.5,0,255).round().astype('uint8')
np.save(P/'noise',fog)
# One-pixel gutters keep the 16 x 8 tile atlas continuous with bilinear filtering.
atlas=np.pad(fog,[(0,0),(1,1),(1,1),(0,0)],mode='wrap').reshape(8,16,130,130,3).transpose(0,2,1,3,4).reshape(1040,2080,3)
Image.fromarray(atlas[::-1]).save(P/'eddies.png',compress_level=2)
print('Volume field ready.',flush=True)
