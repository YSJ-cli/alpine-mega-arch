"""World-space wind zones. All distances are in metres."""
from pathlib import Path
import numpy as np, json
from math import sin,cos,pi
from PIL import Image
import OpenEXR
from model import P,V
D=np.array([.2588190451,-.9659258263,0])
C=np.array([-D[1],D[0],0]);Z=np.array([0.,0.,1.])
R=np.random.default_rng(350027);u=R.uniform
base=json.loads((P/'bridge.json').read_text(encoding='utf8'))
tracks=list(np.load(P/'bridge.npy'))
for e in base:
 e['unit']=1.
 if e['no'] in [62,64,67]:
  # Exposed deck and gantry caps lie above the engineering datum.
  i=e['idx'];z={62:103.1,64:110.2,67:102.6}[e['no']]
  e['origin'][2]=z
  tracks[i][:,2]=tracks[i][:,2]*.2+np.sin(np.linspace(0,2.4,512))*6.
  e['end'][2]=float(z+tracks[i][-1,2])
  e['lo'][1]=-48.;e['hi'][1]=48.
  ds=np.diff(np.stack([np.linspace(0,e['L'],512),*tracks[i][:,1:].T],1),axis=0)
  tracks[i][:,0]=np.r_[0,np.cumsum(np.linalg.norm(ds,axis=1))]
  e['arc']=float(tracks[i][-1,0])
 if e['no'] in [33,39,36,45,55]:e['strength']*=.54
 if e['no'] in [26,28,30,31,40]:e['strength']*=1.35
 if e['no'] in [21,23,24]:e['strength']*=1.32
def smooth(t):
 t=np.clip(t,0,1);return t*t*(3.-2*t)
tags=['拱肋','塔腰','塔冠','承台','低空水雾','山谷','山脊','桥面车队','营地车辆','探险者','南北引桥']
extra=[]
def add(g,kind,p,L,a,b,unit,vel,amp,up=0,yaw=None,scale=None):
 # y,z are the upwind radii. The outer eddies expand and dissolve downstream.
 extra.append(dict(group=g,kind=kind,part=tags[g],origin=list(map(float,p)),L=L,wy=a/6.4,wz=b/4.5,
           v3=vel,strength=amp,unit=unit,rise=up,yaw=u(-16,16) if yaw is None else yaw,
           scale=scale or u(.82,1.26),seed=u(-6,6,3).tolist()))
sea=np.load(P/'sea.npy');rock=np.load(P/'rock.npy')
def surface(A,x,y):
 return float(A[round((y+1740)/10),round((x+1740)/10)])
# Scatter over the entire open basin. Avoid isolated vertical walls and the central pile.
xy=[]
for it in range(4000):
 x,y=u(-740,807),u(-800,781)
 if x*x+y*y<157**2 or surface(rock,x,y)>-422 or min([np.hypot(x-i,y-j) for i,j in xy]+[1e6])<111:continue
 xy.append((x,y))
 if len(xy)==30:break
for x,y in xy:
 add(4,'掠水', [x,y,u(-404.4,-401.6)],u(106,305),u(6,15),u(1.1,3.4),1.45,int(R.integers(13,21)),u(.48,1.15),u(-1.4,6.8))
# Patches run across the low-angle camera, broken by strips of clear surface.
for x,y,L,h in [(-482,325,136,1.2),(-393,281,187,1.55),(-353,387,224,1.9),(-248,270,128,2.7),(-136,351,230,2.1),(-89,295,146,2.2)]:
 add(4,'浪尖', [x,y,-404.1+u(.1,1.2)],L,u(5,12),h,1.2,int(R.integers(12,20)),u(.52,1.03),u(1.6,4.2))
for j in range(20):
 x,y=u(-798,830),u(-577,843);z=u(-240,59)
 if surface(rock,x,y)>z-55:continue
 add(5,'离地碎雾',[x,y,z],u(134,348),u(9,22),u(4,10),1.65,int(R.integers(13,21)),u(.55,1.05),u(-24,16))
# Actual scanned rock tips at four different heights.
for name,label,count in [('crag','前山',8),('east','东坡',6),('north','北坡',6),('campbase','营地山脊',7)]:
 points=np.load(P/(name+'.npy'))
 if name=='campbase':
  points=points[(points[:,2]>320)&(np.linalg.norm(points[:,:2]-[-1240,-653],axis=1)>90)]
 else:points=points[points[:,2]>23]
 chosen=[]
 for idx in R.integers(0,len(points),300):
  p=points[idx].astype(float)
  if min([np.linalg.norm(p-q)for q in chosen]+[1e6])<87:continue
  chosen.append(p)
  add(6,label,p+2*Z,u(91,257),u(4,10),u(2.3,5.4),1.,int(R.integers(12,21)),u(.45,1.08),u(2.5,24.5))
  if len(chosen)==count:break
# Fixed gusts sweeping both lanes of the animated convoy's route, with clear spaces.
for x in [-811,-786,-742,-698,-651,-579,-551,-484,-438,-390,-378,-341,-299,-264,-189,-140]:
 z=102.76+u(.11,.96)
 add(7,'路肩卷雪',[x+u(-3,3),u(-10,-6),z],u(18,46),u(1.,2.6),u(.32,.95),.19,int(R.integers(11,16)),u(.55,1.2),u(-.45,2.2),scale=u(.96,1.59))
for x,y,z in [(-397.85,-12.75,103.10),(-395.55,-14.35,103.44),(-390.5,-12.1,102.92),(-387.8,-15.,104.9),(-382.4,-13.,103.18),(-326.4,-16.,103.15)]:
 if x<-394:continue
 add(7,'掠过车道',[x,y,z],u(12,21),u(.9,1.41),u(.34,.52),.148,12,u(.44,.83),u(.18,.82))
for j in range(13):
 x,y=[u(-24,26),u(-730,735)] if j<=8 else [u(247,700),u(-18,21)]
 add(10,'支路雪脊',[x,y,u(102.8,104.2)],u(32,104),u(2.,5.4),u(.7,2.),.43,int(R.integers(11,17)),u(.46,1.06),u(.1,5.1))
# Fine drift at tread and boot height, occasional higher shoulder eddies behind the figure.
camp=np.load(P/'campground.npy')
for x,y,h,w,b,L,amp in [(-1252,-650,.29,.77,.22,13,.82),(-1248,-647,.6,1.1,.54,14,.8),
   (-1246,-652,.25,1.24,.29,11,1.1),(-1244,-649,.42,1.04,.33,15,.9),(-1243,-652,1.95,.62,.32,8,.55),
   (-1242,-652,.27,.79,.21,9,1.2),(-1239,-651,.43,.66,.28,14,.9),(-1238,-654,.19,.86,.18,7,.81),
   (-1237,-647,.37,.7,.21,12,.79),(-1235.6,-647.2,.45,.68,.26,11,.75),
   (-1235,-648.8,.14,.53,.135,10.5,1.12),(-1234,-651.7,.24,.34,.14,6.9,.94),
   (-1233.6,-648.9,.48,.58,.22,8.4,.75),(-1232.6,-649.2,.93,.65,.30,9.2,.48),
   (-1231.3,-651.1,.17,.55,.17,7.5,.94),(-1236.1,-652.3,.10,.419,.11,5.7,.85)]:
 z=float(camp[round((y+672)*8),round((x+1258)*8)])
 g=8 if x<-1237.5 else 9
 add(g,'履带与车顶' if g==8 else '雪脊与脚边',[x,y,z+h],L,w,b,L*.008,11,amp,u(-.07,.32),yaw=u(-12,12),scale=u(1.05,1.67))
for x,y,h,w in [(-397.65,-12.45,103.18,1.37),(-394.72,-14.9,103.49,.89),(-392.5,-12.6,104.68,1.07)]:
 add(7,'车轮与风挡',[x,y,h],15,w,.35,.15,11,.96 if h<104 else .57,.08,yaw=u(-6,6))
for g in range(4,len(tags)):
 group=[e for e in extra if e['group']==g]
 # Recenter each region on the prescribed common wind axis without eliminating local yaw.
 drift=np.sum([[e['L']*cos(e['yaw']*pi/180),e['L']*sin(e['yaw']*pi/180)]for e in group],axis=0)
 corr=np.arctan2(drift[1],drift[0])
 for e in group:
  i=e['idx']=len(base);e['no']=70+i-48
  a=e['yaw']*pi/180-corr;axis=cos(a)*D+sin(a)*C
  e['axis']=axis.tolist();L=e['L'];t=np.linspace(0,1,512);s=t*L
  k=e['unit'];y=e['wy'];z=e['wz']
  sy=(np.sin(t*pi)*u(-.83,1.1)+np.sin(t*2*pi)*u(-.8,.64))*y*6.
  sz=smooth(t*1.45)*e['rise']+np.sin(t*2*pi)*u(-1.35,1.35)*z
  ds=np.sqrt(np.diff(s)**2+np.diff(sy)**2+np.diff(sz)**2)
  line=np.stack((np.r_[0,np.cumsum(ds)],sy,sz),1).astype('f')
  e['arc']=float(line[-1,0]);e['end']=(e['origin']+L*axis+e['rise']*Z).tolist()
  ry=(6.4+11.2*smooth(s/(k*100)))*y
  rz=(4.5+8.7*smooth(s/(k*100)))*z
  pad=np.column_stack((ry,rz))*2.36+.015
  e['lo']=np.min(line[:,1:]-pad,0).tolist();e['hi']=np.max(line[:,1:]+pad,0).tolist()
  base.append(e);tracks.append(line)
 print(tags[g],len(group))
routes=np.array(tracks,'f')
np.save(P/'routes',routes)
OpenEXR.File({},dict(R=routes[::-1,:,0].copy(),G=routes[::-1,:,1].copy(),B=routes[::-1,:,2].copy())).write(str(P/'routes.exr'))
(P/'domains.json').write_text(json.dumps(base,ensure_ascii=False,indent=1),encoding='utf8')
print(len(base),'domains')
