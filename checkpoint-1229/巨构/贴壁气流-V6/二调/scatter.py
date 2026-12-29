from model import *
import numpy as np, OpenEXR,copy
R=np.random.default_rng(492087);u=R.uniform
move=[31,34,36,39,47,49,52,53]
src=read(A/'domains.json')
tracks=np.load(A/'routes.npy')
D=np.array([.25881904510252,-.96592582628907,0]);C=np.array([-D[1],D[0],0]);Z=np.array([0.,0.,1.])
def write(base,lines):
 routes=np.array(lines,'f')
 np.save(P/'routes',routes)
 OpenEXR.File({},dict(R=routes[::-1,:,0].copy(),G=routes[::-1,:,1].copy(),B=routes[::-1,:,2].copy())).write(str(P/'routes.exr'))
 (P/'domains.json').write_text(json.dumps(base,ensure_ascii=False,indent=1),encoding='utf8')
def offset(e,center,path):
 axis=np.array(e['axis']);x,y,z=center
 origin=np.array([x,y,z])-.41*e['L']*axis
 e.update(origin=origin.tolist(),end=(origin+axis*e['L']+np.array([-axis[1],axis[0],0])*path[-1,1]+Z*path[-1,2]).tolist())
def make():
 base=copy.deepcopy(src);lines=list(tracks)
 for e in base:
  if e['no'] in move:
   e.update(gain6=factor(e),group=14,part=part[14],head=0.,tail=0.,shift=0.,lag=0.)
 # Original eight translated tracks retain their cross section, speed, phase and gain.
 t=np.linspace(0.,1.,512);pi=np.pi
 cams=np.array([np.array(shot(k)['matrix'])[:3,3] for k,*rest in shots])
 existing=np.array([(np.array(o['origin'])*.59+np.array(o['end'])*.41) for o in src if o['group']in (0,3,11)])
 def ease(x):
  a=np.clip(x,0,1);return a*a*(3-2*a)
 def sample():
  for j in range(200):
   a=R.random()
   if a<.46:mid=np.array([u(-350,350),u(-372,308),u(115,535)])
   elif a<.77:mid=np.array([u(-890,895),u(-680,805),u(4,555)])
   else:mid=np.array([u(-1090,1090),u(-962,1133),u(-270,498)])
   if np.linalg.norm(mid[:2])<166 or np.linalg.norm(cams-mid,axis=1).min()<188 or np.linalg.norm(existing-mid,axis=1).min()<54:continue
   return mid
 for j in range(1480):
  center=sample()
  if j<520:
   num=move[j%8];o=next(v for v in src if v['no']==num)
   e=copy.deepcopy(o);line=tracks[e['idx']]
   e.update(group=12,part=part[12],kind='来自 %03d'%num,from_no=num,gain6=factor(o))
  else:
   y=u(-16,16);axis=D*np.cos(np.deg2rad(y))+C*np.sin(np.deg2rad(y))
   k=u(1.03,1.7);L=u(98,198)*k
   ry=u(1.04,1.73)*k;rz=u(.86,1.36)*k
   rise=u(-25,29)
   sy=(np.sin(t*pi)*u(-1.28,1.05)+np.sin(t*2*pi)*u(-.67,.81))*ry*6
   sz=ease(t*1.5)*rise+np.sin(t*2*pi)*u(-1.88,1.74)*rz
   s=t*L
   ds=np.sqrt(np.diff(s)**2+np.diff(sy)**2+np.diff(sz)**2)
   line=np.stack((np.r_[0,np.cumsum(ds)],sy,sz),1).astype('f')
   pad=2.36*np.column_stack(((6.4+11.2*ease(s/(k*100)))*ry,(4.5+8.7*ease(s/(k*100)))*rz))+.015
   e=dict(group=13,part=part[13],kind='风中碎雪',axis=axis.tolist(),L=L,wy=ry,wz=rz,unit=k,rise=rise,yaw=y,
          v3=int(R.integers(13,21)),strength=1.,gain6=u(.013,.028)/k,scale=u(.91,1.28),seed=u(-6,6,3).tolist(),
          lo=(line[:,1:]-pad).min(0).tolist(),hi=(line[:,1:]+pad).max(0).tolist(),arc=float(line[-1,0]))
  offset(e,center,line)
  e.update(idx=len(base),no=301+j,mid=center.tolist())
  base.append(e);lines.append(line)
 write(base,lines)
if __name__=='__main__':make()

