"""V6. Use the V5 routes and eddy field, never write to the source folder."""
from model import *
import numpy as np, OpenEXR
base=read(B/'domains.json')
tracks=list(np.load(B/'routes.npy'))
R=np.random.default_rng(5857916)
u=R.uniform
# No resampling of the original streamlines. Changes are specified along the local arc.
# columns: release strength, tail strength, delay (metres), eddy phase offset (metres)
changes={
 26:(.65,.74,2,4),28:(.59,.65,4,-10),30:(.66,.78,1,5),31:(.50,.68,7,12),
 33:(.62,.76,2,-8),34:(.56,.72,4,6),36:(.68,.78,1,-7),37:(.53,.72,3,3),
 38:(.57,.69,6,9),39:(.48,.61,9,-13),55:(.54,.63,5,10),
 40:(.53,.65,6,-6),43:(.58,.73,3,8),45:(.61,.74,4,9),47:(.48,.67,8,-14),
 49:(.57,.74,2,8),50:(.64,.76,4,3),51:(.65,.81,1,-7),52:(.59,.76,3,10),
 53:(.49,.63,7,-11),54:(.66,.78,2,-5),
 12:(1,.72,0,0),14:(.66,.86,0,0),15:(.65,.76,0,0),16:(.81,1,0,0),
 60:(.78,1,0,0),62:(.74,1,0,0),63:(.81,1,0,0),64:(.65,.98,0,0)
}
for e in base:
 if e['no'] not in changes:continue
 head,tail,lag,shift=changes[e['no']]
 mul={0:.86,1:.845,2:.89,3:.87}[e['group']]
 e.update(head=head*mul,tail=tail*(mul if e['group'] in [1,2] else .97),lag=lag,shift=shift*e['scale']/508)
# Reference knots in open air; varied lengths and yaw about the V5 transport axis.
# x,y,z denote the region of strongest lateral spread, not a cut-off plane.
knots=[
 (-702,156,276,215),(-558,-212,233,312),(-468,287,388,252),(-359,-110,301,135),
 (-412,-359,164,285),(-294,210,243,238),(-249,-24,255,164),(-195,37,153,221),
 (-188,-143,486,196),(-148,117,353,238),(-101,114,266,190),(-139,-231,210,153),
 (-91,-202,293,118),(51,-290,253,172),(183,-99,283,127),(169,136,186,219),
 (239,-159,206,217),(232,114,323,183),(280,-293,135,209),(403,178,220,313),
 (528,-170,283,262),(562,322,318,249),(697,82,174,139),(764,-339,195,316),
 (-728,-395,385,254),(-590,357,461,348),(-513,138,143,152),(-303,378,184,348),
 (-135,467,403,293),(-162,336,72,172),(-24,285,472,260),(125,540,172,252),
 (237,306,239,177),(407,515,126,305),(512,492,362,280),(754,286,83,306),
 (-491,-623,76,256),(-317,-432,363,148),(-205,-538,113,306),(-88,-459,392,206),
 (22,-681,177,358),(87,-584,93,139),(369,-571,229,249),(309,-539,81,318),
 (420,-428,392,330),(567,-603,79,246),(769,-584,314,361)]
D=np.array([.25881904510252,-.96592582628907,0]);C=np.array([-D[1],D[0],0]);Z=np.array([0.,0.,1.])
t=np.linspace(0,1,512);pi=np.pi
def ease(a):
 a=np.clip(a,0,1);return a*a*(3-2*a)
yaw=np.deg2rad(u(-16,16,len(knots)))
yaw-=np.angle(np.sum(np.exp(1j*yaw)*np.array(knots)[:,3]))
for j,(x,y,z,L) in enumerate(knots):
 a=yaw[j];axis=np.cos(a)*D+np.sin(a)*C
 close=np.hypot(x,y)<320
 unit=u(1.16,1.65) if close else u(1.35,2.14)
 ry=u(1.22,2.12)*unit
 rz=u(.88,1.61)*unit
 height=u(-20,22)
 strength=(u(.38,.81) if close else u(.52,1.3))*(1.55/unit)
 strength*=.38 if j+210 in (213,215,217,219,224,241,254) else .59
 vel=int(R.integers(13,21))
 origin=np.array([x,y,z])-L*axis*u(.32,.56)
 sy=(np.sin(t*pi)*u(-.77,.91)+np.sin(t*2*pi)*u(-.53,.47))*ry*6
 sz=ease(t*1.46)*height+np.sin(t*2*pi)*u(-1.54,1.68)*rz
 s=t*L
 ds=np.sqrt(np.diff(s)**2+np.diff(sy)**2+np.diff(sz)**2)
 line=np.stack((np.r_[0,np.cumsum(ds)],sy,sz),1).astype('f')
 pad=2.36*np.column_stack(((6.4+11.2*ease(s/(unit*100)))*ry,(4.5+8.7*ease(s/(unit*100)))*rz))+.015
 e=dict(idx=len(base),no=210+j,group=11,part=part[11],kind=('两跨' if j<24 else '侧后' if j<36 else '谷口'),
        origin=origin.tolist(),end=(origin+axis*L+Z*height).tolist(),L=L,wy=ry,wz=rz,unit=unit,
        v3=vel,strength=strength,scale=u(.91,1.28),rise=height,seed=u(-6,6,3).tolist(),yaw=float(np.rad2deg(a)),
        axis=axis.tolist(),arc=float(line[-1,0]),lo=(line[:,1:]-pad).min(0).tolist(),hi=(line[:,1:]+pad).max(0).tolist())
 base.append(e);tracks.append(line)
routes=np.array(tracks,'f')
assert np.array_equal(routes[:183],np.load(B/'routes.npy'))
np.save(P/'routes',routes)
OpenEXR.File({},dict(R=routes[::-1,:,0].copy(),G=routes[::-1,:,1].copy(),B=routes[::-1,:,2].copy())).write(str(P/'routes.exr'))
(P/'domains.json').write_text(json.dumps(base,ensure_ascii=False,indent=1),encoding='utf8')
print('domains',len(base))



