"""Sunlit snow, outcrop-scale geometry and matte alloys. Helpers for pathlight.py."""
from assembly import *
from terrain import noise
import importlib
Graph=importlib.import_module('02_materials_clouds_sky').Graph
def updated_massif():
 o=next(o for o in S.objects if o.name.startswith('Snow range'))
 v=o.data.vertices;pts=np.empty(len(v)*3,'f');v.foreach_get('co',pts);pts=pts.reshape((-1,3))
 x,y,z=pts.T
 r=np.hypot(x,y)
 u=.821*x+.569*y;w=-.569*x+.821*y
 a=u+noise(x,y,219,155)*53+noise(x,y,52,156)*14
 b=w+noise(x,y,240,158)*56+noise(x,y,56,160)*18
 # Sharpen the watershed lines and carve ablation gullies downwind.
 ledges=.0
 for j,(width,amp) in enumerate([(308,83),(141,57),(87,36),(42,18),(19,8),(9,3.4)]):
  t=noise(a,b*1.29,width,164+j)
  ledges=ledges+amp*((1.-np.abs(t))**2-.494)
 canopy=np.clip((r-990)/540.,0.,1.)*np.clip((z+207)/385.,.0,1.)
 z+=ledges*canopy
 # Intersection of three planes produces knife-edge ridges and asymmetric glacial faces.
 for j,(cx,cy,h,t,wall) in enumerate([(-1575,1030,544,.84,.91),(-794,2144,647,.36,.9),(-296,2782,812,-.85,.95),(605,2351,579,1.03,1.13),(1103,3002,700,-1.7,.89),(2038,2367,661,-1.29,.9),(1706,-1534,438,.74,1.13),(2184,-719,473,1.08,.91),(2096,45,461,.24,.9),(3115,826,577,1.21,.98),(1652,1284,389,-.16,.99),(463,1714,400,1.6,1.05)]):
  local=(np.abs(x-cx)<1180)&(np.abs(y-cy)<1180)
  dx=x[local]-cx;dy=y[local]-cy
  cross=dx*cos(t)+dy*sin(t);along=-dx*sin(t)+dy*cos(t)
  g=along+noise(dx,dy,250,22+j)*43
  flank=np.maximum.reduce([.33*cross+g*.99,.37*cross-g*.86,-.88*cross+g*.19,.62*cross+.03*g])
  weight=np.maximum(0.,np.minimum(1.,(1020-np.hypot(dx,dy))/198.))
  divergence=37*noise(cross,g*2.3,154,26+j)+12*noise(cross,g*3,59,j+109)
  candidate=h-wall*flank+ledges[local]*.917+divergence
  z[local]+=weight*np.maximum(0.,candidate-z[local])
 z+=np.clip((r-788)/85,0,1)*np.clip((1170-r)/80,0,1)*np.clip((np.minimum(np.abs(x),np.abs(y))-62)/64,0,1)*ledges*.58
 # Preserve an open window around the arch crown and separate the remote ridges.
 fade=np.clip((r-1030)/547,0,1);fade=fade*fade*(3-2*fade)
 corridor=np.exp(-((x*.556-y*.831)/1175)**2)
 z-=fade*np.maximum(0,z-68)*(.227+.264*corridor)
 v.foreach_set('co',pts.ravel());o.data.update()
 obs=next(b for b in S.objects if b.name.startswith('Traverse / wind'))
 verts=obs.data.vertices;ground=np.empty(len(verts)*3,'f');verts.foreach_get('co',ground);ground=ground.reshape(-1,3)
 gx,gy,gz=ground.T
 bx=(gx-P.x)*R.x+(gy-P.y)*R.y;by=(gx-P.x)*U.x+(gy-P.y)*U.y
 # Tracks extend behind both parked crawlers and curl round the service pad.
 for cx,cy,phi in [(-18.23,-2.75,-.78),(-10.8,-2.38,-.58)]:
  a=(bx-cx)*cos(phi)+(by-cy)*sin(phi);b=-(bx-cx)*sin(phi)+(by-cy)*cos(phi)
  a+=np.minimum(b+1.9,0)**2*.018
  delta=np.abs(np.abs(a)-.98)
  gz+=np.clip((-b-.72)*.83,0,1)*(.045*np.exp(-((delta-.432)/.134)**2)-(.087+.034*np.sin(19*b))*np.exp(-(delta/.313)**4))
 for j in range(24):
  xx=1.59-.228*j+.119*(-1)**j;yy=4.46-.421*j
  gz-=.148*np.exp(-((bx-xx)/.125)**2-((by-yy)/.148)**2)
 gz+=np.maximum(0,noise(bx,by,.84,52)+.37*noise(bx,by,.31,33)-.38)*.089
 verts.foreach_set('co',ground.ravel());obs.data.update()
 # Compound mineral texture. Snow gathers on shelves, in seams and in sheltered bowls.
 m=M['rock'];g=Graph(m.node_tree);out=g.new('OutputMaterial');geo=g.new('NewGeometry')
 p=geo.outputs['Position'];n=g.z(geo.outputs['Normal']);z=g.z(p)
 eye=g.new('LightPath');range_=eye.outputs['Ray Length']
 vt=g.vec(p,(1.14,.92,.36))
 ridge=g.noise(vt,.066,5,.623,'Glacial joints')
 soil=g.noise(g.vec(p,(.53,.46,2.21)),.245,5,.63,'Granite foliation')
 crack=g.noise(g.vec(p,(1.07,.71,.21)),.36,4,.57,'Exfoliation')
 dust=g.noise(p,1.94,3,.56,'Snow grit')
 powder=g.noise(p,12.,3,.62,'Wind-packed sastrugi')
 shelter=g.noise(p,.028,5,.612,'Drifts')
 hard=g.mix(g.ramp(g.add(g.mul(soil,.67),g.mul(crack,.33)),.315,.677),(.012,.015,.023),(.199,.159,.126))
 stone=g.mix(g.ramp(ridge,.32,.66),hard,(.048,.049,.054),'MULTIPLY')
 snow=g.mix(g.ramp(shelter,.29,.697),(.618,.71,.799),(.958,.969,1))
 field=g.add(g.mul(g.sub(ridge,.5),.71),g.mul(g.sub(soil,.5),.966))
 grade=g.add(g.add(n,g.mul(g.ramp(z,-80,598),.127)),g.add(field,g.mul(g.sub(dust,.5),.45)))
 cover=g.ramp(grade,.604,.753)
 near=g.ramp(range_,138.,44.)
 cover=g.mix(near,cover,g.ramp(grade,.401,.659))
 col=g.mix(cover,stone,snow)
 bs=g.new('BsdfPrincipled','Wind crust & schist')
 g.put(bs,'Base Color',col);g.put(bs,'Specular IOR Level',.285);g.put(bs,'Roughness',g.add(.56,g.mul(cover,.156)))
 # Short-distance multiple scattering at snow grain scale. The rock remains opaque.
 sss=g.mul(g.mul(.158,cover),near);g.put(bs,'Subsurface Weight',sss);g.put(bs,'Subsurface Radius',(.47,.79,1.));g.put(bs,'Subsurface Scale',.084)
 h=g.add(g.mul(ridge,4.76),g.add(g.mul(soil,1.19),g.mul(crack,.32)))
 rough=g.add(g.mul(.086,dust),g.mul(.016,powder));h=g.mix(near,h,rough)
 g.bump(bs,h,2.68,g.sub(.898,g.mul(cover,.681)))
 g.put(out,0,air(g,bs.outputs[0],.000128));g.arrange(out)
def air(g,shader,density):
 # Beer-Lambert distance falloff on eye rays only. No emissive contribution to secondary GI.
 path=g.new('LightPath');x=g.op('MAXIMUM',g.sub(path.outputs['Ray Length'],92),0)
 w=g.sub(1,g.op('EXPONENT',g.mul(x,-density),.0));w=g.mul(w,path.outputs['Is Camera Ray'])
 cold=g.em((.339,.46,.652),.905)
 return g.shader(w,shader,cold)
def metals():
 pal=importlib.import_module('02_materials_clouds_sky').pal
 for k in ('skin','steel','iron','pipe','bright','ash','stone','rust','porcelain'):
  c=pal[k];m=M[k];g=Graph(m.node_tree);out=g.new('OutputMaterial');geo=g.new('NewGeometry')
  p=geo.outputs['Position'];nz=g.z(geo.outputs['Normal']);bs=g.new('BsdfPrincipled','Weathered cladding')
  seams=g.noise(g.vec(p,(1.72,1.54,.113)),1.47,5,.68,'Runoff streaks')
  etch=g.noise(g.vec(p,(1.62,1.33,.236)),.24,3,.556,'Oxide scale')
  micro=g.noise(p,7.7,3,.62,'Pitting')
  wear=g.noise(p,.63,4,.591,'Zinc variability')
  drift=g.noise(g.vec(p,(.27,1.08,1)),.46,5,.59,'Frost')
  dirt=g.add(g.mul(.46,seams),g.add(g.mul(.34,etch),g.mul(.2,micro)))
  pat=g.ramp(dirt,.39,.61);s=g.ramp(seams,.48,.79)
  base=g.mix(pat,tuple(.44*x for x in c),tuple(1.37*x for x in c))
  ox=g.ramp(g.add(g.mul(.72,seams),g.mul(.28,etch)),.572,.714)
  base=g.mix(g.mul(ox,.83),base,(.159,.069,.027))
  ao=g.new('AmbientOcclusion','Salt at joints');ao.samples=2;g.put(ao,'Distance',.92)
  blocked=g.sub(1,ao.outputs['AO'])
  base=g.mix(g.mul(.63,blocked),base,(.028,.021,.017))
  base=g.mix(g.mul(.31,g.ramp(etch,.28,.41)),base,(.077,.062,.048))
  layer=g.ramp(g.add(g.add(nz,g.mul(g.sub(drift,.5),1.23)),g.mul(g.sub(micro,.5),.49)),1.013,1.195)
  snow=g.mul(layer,.67)
  base=g.mix(snow,base,(.72,.786,.867))
  g.put(bs,'Base Color',base)
  mt=g.add(.515,g.mul(.213,g.ramp(wear,.31,.735)))
  if k in ('stone','porcelain','rust'):mt={'stone':.009,'porcelain':.21,'rust':.35}[k]
  g.put(bs,'Metallic',g.mul(g.mul(mt,g.sub(1,g.mul(blocked,.42))),g.sub(1,snow)))
  rough=g.add(.351,g.mul(g.ramp(dirt,.39,.62),.262));rough=g.add(rough,g.mul(snow,.124))
  g.put(bs,'Roughness',rough if k!='stone' else .789)
  g.put(bs,'Coat Weight',.058 if k!='stone' else 0);g.put(bs,'Coat Roughness',.341)
  g.bump(bs,g.add(g.mul(.51,micro),g.add(g.mul(.37,seams),g.mul(1.8,wear))),.057,.468 if k!='stone' else .82)
  g.put(out,0,air(g,bs.outputs[0],.000026));g.arrange(out)
 m=M['glass'];g=Graph(m.node_tree);out=g.new('OutputMaterial');bs=g.new('BsdfPrincipled','Polarized laminated glazing')
 for n,v in [('Base Color',(.024,.071,.112,1)),('Metallic',.16),('IOR',1.47),('Roughness',.109),('Transmission Weight',.57),('Coat Weight',.31),('Coat Roughness',.091)]:g.put(bs,n,v)
 g.put(out,0,bs.outputs[0]);g.arrange(out)
def detail():
 # Use secondary millwork to cast real sub-component shadows at the expansion collar.
 group('19   /   Seal plates and closers')
 for i in range(-27,-6):
  x=i*23.75
  z=462-362*(x/950)**2;end=462-362*((x+23.75)/950)**2
  q=Quaternion(Y,-atan2(end-z,23.75));v=V((x,0,z));l=math.hypot(23.75,end-z)
  def at(a,b,c):return v+q@V((a,b,c))
  for s in (-1,1):
   for j in range(3):
    cx=l*(j+.5)/3
    # Machined strips, rail fasteners and strap clips.
    for k in (-1,1):
     box(at(cx,23*s+k*5.85,17.108),(l/3-.31,.187,.165),'iron',q,.041)
     for u in (-2.44,0,2.44):
      tube(at(cx+u,23*s+k*5.85,17.13),at(cx+u,23*s+k*5.85,17.375),.121,'bright',8)
     for u in (-2.53,-1.39,1.39,2.53):
      dot(at(cx+u,32.977*s,13*k+1.79),.142,'iron')
      dot(at(cx+u,32.977*s,13*k-1.79),.142,'iron')
     box(at(cx,32.995*s,16.17*k),(l/3-.32,.318,.203),'steel',q,.059)
    box(at(cx-l/6+.239,23*s,16.91),(.241,9.7,.224),'iron',q,.058)
    if (i+j)%3==0:
     box(at(cx,23*s,16.97),(3.21,4.71,.164),'iron',q,.049)
     box(at(cx,23*s,17.073),(2.87,4.31,.177),'steel',q,.043)
     for u in range(-3,4):box(at(cx+u*.34,23*s,17.216),(.126,3.71,.149),'iron',q,.032)
   for h in (-8,8):
    for xx in (.64,l*.5):
     box(at(xx,31.649*s,h),(2.13,.27,1.84),'steel',q,.085)
     for u in (-.669,.669):
      for k in (-.504,.504):dot(at(xx+u,s*31.885,h+k),.143,'bright')
 build_parts()
