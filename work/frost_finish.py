"""Local winter detailing. SI units, collar at chainage -380."""
from assembly import *
import importlib
from pathlight import Graph
from relief import air
RNG=random.Random(763)
def shader(name,c,metal=0.,rough=.62):
 m=bpy.data.materials.new(name);M[name]=m;m.diffuse_color=(*c,1.)
 g=Graph(m.node_tree);out=g.new('OutputMaterial');b=g.new('BsdfPrincipled')
 g.put(b,'Base Color',(*c,1.));g.put(b,'Roughness',rough);g.put(b,'Metallic',metal);g.put(out,0,b.outputs[0])
 m.cycles.emission_sampling='NONE'
 return g,b,out
def aged_steel():
 pal=importlib.import_module('02_materials_clouds_sky').pal
 for k in ['skin','steel','iron','pipe','ash','bright','rust']:
  c=pal[k];m=M[k];g=Graph(m.node_tree);out=g.new('OutputMaterial')
  bs=g.new('BsdfPrincipled','Thin ice over a blasted alloy');geo=g.new('NewGeometry')
  p=geo.outputs['Position'];nz=g.z(geo.outputs['Normal'])
  o=g.new('ObjectInfo');panel=g.add(.792,g.mul(o.outputs['Random'],.34))
  # Distance to a machined edge. For a box one parameter is already on the surface.
  tc=g.new('TexCoord');uvw=g.new('SeparateXYZ');g.put(uvw,0,tc.outputs['Generated'])
  d=[g.op('MINIMUM',a,g.sub(1.,a)) for a in uvw.outputs]
  median=g.op('MAXIMUM',g.op('MINIMUM',d[0],d[1]),g.op('MINIMUM',d[2],g.op('MAXIMUM',d[0],d[1])))
  edge=g.ramp(median,.079,.011)
  peak=g.noise(p,.227,5,.64,'Areas of delamination')
  spot=g.noise(p,1.58,5,.641,'Chipped primer')
  fleck=g.noise(p,6.85,3,.558,'Mill scale')
  streak=g.noise(g.vec(p,(1.6,1.6,.097)),.633,4,.64,'Leaching from the joint')
  stria=g.noise(g.vec(p,(.49,.63,.033)),.691,4,.593,'Meltwater stains')
  snowmap=g.noise(g.vec(p,(.392,.66,1.34)),.85,4,.556,'Rime')
  b=g.new('AmbientOcclusion','Sheltered oxide seams');b.samples=2;g.put(b,'Distance',.86)
  seam=g.sub(1,b.outputs['AO'])
  thresh=g.add(g.mul(peak,.44),g.add(g.mul(spot,.21),g.add(g.mul(streak,.224),g.mul(fleck,.126))))
  thresh=g.add(thresh,g.add(g.mul(.115,seam),g.mul(.068,edge)))
  pitting=g.ramp(thresh,.547,.598)
  raw=g.ramp(g.add(thresh,g.mul(.073,g.sub(fleck,.5))),.589,.619)
  thin=g.ramp(g.add(g.mul(.64,streak),g.mul(.36,stria)),.515,.677)
  cobalt=g.ramp(g.add(g.mul(.41,streak),g.add(g.mul(.35,peak),g.mul(.24,spot))),.343,.661)
  color=g.mix(cobalt,tuple(.49*u for u in c),tuple(1.27*u for u in c))
  color=g.vec(color,panel)
  color=g.mix(g.mul(.58,thin),color,(.074,.045,.031))
  color=g.mix(g.mul(.65,pitting),color,(.089,.049,.024))
  burn=g.mix(g.ramp(g.add(g.mul(.59,stria),g.mul(.41,spot)),.395,.639),(.076,.023,.006),(.401,.112,.025))
  color=g.mix(raw,color,burn)
  bare=g.mul(g.ramp(median,.029,.002),g.ramp(g.add(spot,g.mul(.342,g.sub(fleck,.5))),.46,.661))
  color=g.mix(g.mul(.62,bare),color,(.431,.459,.463))
  color=g.mix(g.mul(.653,seam),color,(.025,.018,.014))
  frost=g.ramp(g.add(g.add(nz,g.mul(g.sub(snowmap,.5),1.34)),g.add(g.mul(edge,.104),g.mul(g.sub(fleck,.5),.29))),1.02,1.166)
  snow=g.mul(.795,frost)
  color=g.mix(snow,color,(.756,.822,.912))
  g.put(bs,'Base Color',color)
  metallic=g.mul(g.add(.513,g.mul(.212,spot)),g.sub(1.,g.mul(.81,raw)))
  g.put(bs,'Metallic',g.mul(metallic,g.sub(1,snow)))
  g.put(bs,'Roughness',g.add(.335,g.add(g.mul(.239,spot),g.add(g.mul(.138,raw),g.mul(.18,snow)))))
  g.put(bs,'Coat Weight',g.mul(.075,g.sub(1,raw)));g.put(bs,'Coat Roughness',.26)
  g.bump(bs,g.add(g.add(g.mul(1.34,spot),g.mul(.39,fleck)),g.sub(g.mul(.73,frost),g.mul(.52,pitting))),.073,.43)
  g.put(out,0,air(g,bs.outputs[0],.000027));g.arrange(out)
 for k in ('frost','rime','clear'):
  g,b,out=shader(k,(.789,.873,.979),rough=.63 if k=='frost' else .31)
  p=g.new('NewGeometry').outputs['Position']
  a=g.noise(p,2.14,5,.61);n=g.noise(p,14.,2,.54)
  g.put(b,'Base Color',g.mix(a,(.444,.591,.746),(.921,.966,.991)))
  g.put(b,'Subsurface Weight',.16 if k=='frost' else .074);g.put(b,'Subsurface Radius',(.36,.73,1.));g.put(b,'Subsurface Scale',.137)
  if k!='frost':
   g.put(b,'Transmission Weight',.52 if k=='clear' else .158);g.put(b,'IOR',1.31);g.put(b,'Roughness',.227 if k=='clear' else .409)
  g.bump(b,g.add(a,g.mul(.227,n)),.116,.53);g.arrange(out)
 for k,col in [('oxide',(.216,.044,.014)),('scale',(.051,.021,.01)),('bleed',(.271,.076,.021)),('zinc',(.39,.438,.45))]:
  g,b,out=shader(k,col,.2 if k!='zinc' else .68,.68 if k!='zinc' else .375)
  p=g.new('NewGeometry').outputs['Position']
  pat=g.noise(p,1.78,4,.671);mott=g.noise(p,8.9,3,.654)
  g.put(b,'Base Color',g.mix(g.ramp(pat,.347,.642),tuple(.24*q for q in col),tuple(1.6*q for q in col)))
  g.bump(b,g.add(pat,g.mul(mott,.66)),.047,.61)
  if k=='bleed':g.put(b,'Alpha',g.ramp(g.add(g.mul(.79,pat),g.mul(.21,mott)),.396,.661))
  g.arrange(out)
def origin(i):
 x=i*23.75;z=462-362*(x/950)**2;v=V((x,0,z));dz=462-362*((x+23.75)/950)**2-z
 return v,Quaternion(Y,-atan2(dz,23.75)),math.hypot(23.75,dz)
def trough(i):
 v,q,l=origin(i)
 return lambda x,y,z:v+q@V((x,y,z))
# Tessellated, asymmetric cornice deposits. Surface cap follows the actual chord.
def ridge(ring,start,end,width,height,tag='frost',tilt=0):
 r=RNG;L=(end-start).length;f=(end-start).normalized();right=f.cross(Z).normalized()
 N=max(12,int(L*5.8));pa=r.random()*8;pb=r.random()*26
 v=[];faces=[];w=10
 for k in range(N+1):
  u=k/N;a=u*L
  fall=(4*u*(1-u))**.42
  weight=(.687+.204*sin(a*1.33+pa)+.192*sin(a*3.12+pb)+r.uniform(-.196,.179))
  offset=right*(.224*width*sin(a*1.05+pa)+.096*cos(a*2.19))
  for j in range(w+1):
   t=j/w*2-1
   surf=height*fall*weight*max(0.,1-t*t)**.697*(1-tilt*t)
   z=surf-.075+fall*r.uniform(-.087,.087)-.062*abs(t)
   v.append(start.lerp(end,u)+offset+t*right*width*fall*(.69+.167*weight+r.uniform(-.075,.075))+Z*z)
   b=len(v)-1
   if j*k:faces.append((b-w-2,b-w-1,b,b-1))
 # Chord starts and ends follow the upward-facing rail.
 ring[0].extend(v);o=len(ring[0])-len(v);ring[1].extend([tuple(k+o for k in face) for face in faces])
def pendants(store,root,L,radius,bend):
 r=RNG;v,f=store;offset=len(v);n=9
 for j in range(9):
  t=j/8
  s=radius*(1.03-t**.87)*(.92+.113*sin(11*t)+r.uniform(-.076,.067))
  p=root-Z*t*L+V((.72,-.69,0))*bend*t**1.73
  for k in range(n):
   a=k*2*pi/n
   v.append(p+V((cos(a),sin(a),0))*s*r.uniform(.77,1.21))
   if j>0:
    j0=offset+(j-1)*n;u=j0+k;w=j0+(k+1)%n
    f.append((u,u+n,w+n,w))
 f.append(tuple(offset+j for j in range(n)))
def crust():
 group('20  /  Windpack · verglas')
 r=RNG;acc=([],[]);ice=([],[]);fine=([],[])
 def cluster(loc,axis,scale,number):
  for j in range(number):
   p=loc+axis*r.uniform(-1.86,1.86)*scale+V((r.random()*.13,r.uniform(-.061,.061),r.uniform(-.105,.12)))
   l=(.57+3.52*r.random()**2)*scale
   pendants(ice if r.random()>.27 else fine,p,l,r.uniform(.082,.238)*scale+.018*l,l*r.uniform(.031,.134))
 for i in range(-23,-8):
  p=trough(i);v,q,l=origin(i)
  for y in (-29.,-17.48,16.7,29.47):
   for k in range(2):
    if r.random()<.28:continue
    a=r.uniform(-.2,4.72)+k*l*.5;end=min(l+.32,a+r.uniform(3.69,13.2))
    if end-a>1.6:
     ridge(acc,p(a,y,17.11),p(end,y,17.11),r.uniform(.5,2.05),r.uniform(.31,.97),tilt=.48)
  for y in (-32.37,-13.98,13.95,32.41):
   for z in ([16.57,-9.53] if y<0 else [16.57]):
    for j in range(2):
     if r.random()<.128:continue
     a=l*.5*j+r.uniform(-.25,4.14);end=min(l+.21,a+r.uniform(3.7,13.6))
     ridge(acc,p(a,y,z),p(end,y,z),r.uniform(.536,1.28),r.uniform(.37,.886),tilt=-.24)
    if y<-30:
     for k in range(2):
      x=r.uniform(2,l-1.8)
      cluster(p(x,-32.777,z-.16),q@X,r.uniform(.62,1.43),r.randint(6,16))
  # Broken frost lacing on the internal truss.
  for j in (0,1):
   if r.random()<.84:
    a=p(l*j,-30.37,-8.81);b=p(l*.5,-30.37,10.57)
    ridge(acc,a,a.lerp(b,r.uniform(.55,.986)),.44,.429)
  for z in (17.09,-9.58):
   for j in range(56):
    x=r.random()*l;y=r.choice((-32.32,-29.32,-16.89,16.78,29.8)) if z>0 else -32.17
    rad=r.uniform(.053,.318)
    dot(p(x,y+r.uniform(-.28,.28),z+r.uniform(-.149,.049)),rad,'rime',(1.41,.771,.712),q@Quaternion(Z,r.uniform(-.5,.54)))
 p=trough(-16)
 for x in [-5.48,5.23,-3.41]:
  for j in range(6):
   y=-34+j*11.07
   ridge(acc,p(x,y,20.44 if x!=-3.41 else 20.14),p(x,y+r.uniform(7.3,12.7),20.44 if x!=-3.41 else 20.14),r.uniform(.46,1.19),r.uniform(.37,.95),tilt=.48)
 for s in (-1,1):
  for z in (-18.,18.41):
   ridge(acc,p(-5.94,s*35.19,z),p(5.97,s*35.19,z),1.69,.92)
   cluster(p(-3.43,s*35.79,z-.26),origin(-16)[1]@X,1.32,15)
  for y in (-31,-18,-5,17,30):
   cluster(p(-6.35,y,18.43),Y,.883,10)
  for y in (-29.5,29.5):
   for j in range(35):
    rad=r.uniform(.11,.44);theta=r.random()*2*pi;w=r.uniform(.84,1.81)
    dot(p(w*cos(theta),y+w*sin(theta),20.48),rad,'frost',(1.3,.86,.84))
 for name,parts,k,smooth in [('Scoured cornices',acc,'frost',True),('Rime daggers',ice,'rime',True),('Glaze daggers',fine,'clear',True)]:
  o=mesh(name,*parts,k,smooth)
  if k=='frost':
   md=o.modifiers.new('Deposit base','SOLIDIFY');md.thickness=.112

def chips():
 group('21  /  Chloride runoff & failed coating')
 r=RNG;paint={m:([],[]) for m in ['bleed','scale','oxide','zinc']}
 def scar(p,a,b,w,h,m,drip=0,seed=0):
  v,f=paint[m];o=len(v);steps=9 if drip==0 else 18
  drift0=r.uniform(-.058,.067)
  for j in range(steps+1):
   t=j/steps;fac=(.021+4*t*(1-t))**.422 if not drip else (.01+1-t)**1.646
   fw=w*fac
   q=p+(t-.5)*h*b if not drip else p+h*t*b
   q+=a*(fw*(.12*sin(j*.59+seed)+r.uniform(-.18,.18))+drift0*t)
   aa=q-a*fw*r.uniform(.43,1.25);bb=q+a*fw*r.uniform(.41,1.067)
   v.extend([aa,bb])
   if j>0:
    k=o+2*j;f.append((k-2,k-1,k+1,k))
 for i in range(-23,-9):
  p=trough(i);v,q,l=origin(i);ax=q@X;up=q@Z
  for j in range(3):
   x=(.5+j)*l/3
   for s in (-1,1):
    z=13*s
    if i+j in [-9,-13,-21]:
     # Small dissimilar replacement patches installed over the parent skin.
     box(p(x+.61,-32.654,z-.48),(2.41,.177,1.79),'steel',q@Quaternion(Y,.054),.053)
     for sx in [-.4,1.6]:
      for zz in (-1.04,.1):
       tube(p(x+sx,-32.764,z+zz),p(x+sx,-32.873,z+zz),.117,'bright',8)
    for u in [-2.71,-1.46,1.37,2.52]:
     if r.random()<.48:continue
     k0=x+u
     h=r.uniform(.93,4.06)
     origin_=p(k0,-32.603,z+2.12);offset=r.uniform(-.053,.052)
     scar(origin_,ax,-Z,.26+r.random()*.25,h,'bleed',1)
     scar(origin_-Y*.012,ax,-Z,r.uniform(.078,.214),h*.732,'oxide',1)
     scar(origin_-Y*.017+ax*offset,ax,-Z,r.uniform(.04,.113),h*.6,'scale',1)
    for t in (-1,1):
     if r.random()<.82:
      a0=p(x+t*(l/6-.58),-32.636,z+r.uniform(-.78,.78))
      scar(a0,ax,-up,r.uniform(.12,.44),r.uniform(1.4,4.19),'oxide')
      scar(a0-Y*.015,ax,-up,r.uniform(.08,.22),r.uniform(.86,3.12),'scale')
     for _ in range(3):
      pt=p(x+r.uniform(-2.79,2.79),-32.61,z+1.89*t)
      scar(pt,up,ax,r.uniform(.091,.26),r.uniform(.31,1.57),r.choice(['oxide','scale','zinc','bleed']))
    for _ in range(8):
     origin_=p(x+r.uniform(-3.49,3.49),-32.594,z+r.uniform(-1.62,1.62))
     scar(origin_,ax,-Z,r.uniform(.036,.164),r.uniform(.22,.77),r.choice(['oxide','oxide','scale','zinc']))
   for y in [-28.08,-18,18,28.08]:
    for _ in range(3):
     origin_=p(x+r.uniform(-2.84,2.84),y+r.uniform(-.614,.67),16.867)
     scar(origin_,Y,ax,r.uniform(.143,.432),r.uniform(.521,2.880),r.choice(['scale','oxide','zinc']))
 v,q,l=origin(-16);p=trough(-16);ax=q@X;up=q@Z
 for s in [-1,1]:
  for z in range(-16,18,3):
   center=p(s*5.55,-37.233,z)
   scar(center,ax,-up,.524,1.33,'oxide')
   scar(center-Y*.007,ax,-up,.284,1.07,'scale')
   scar(center-Y*.02,ax,-Z,.326,r.uniform(1.28,2.41),'bleed',1)
  for z in range(-12,14,4):
   pos=p(2.57*s,-37.202,z+1.11)
   scar(pos,ax,-Z,.386,2.67,'bleed',1);scar(pos-Y*.028,ax,-Z,.193,1.83,'oxide',1)
   scar(pos-Y*.046,ax,-Z,.132,.83,'scale',1)
  for y in range(-32,33,4):
   at=p(5.32*s,y,20.527)
   scar(at,ax,Y,.552,r.uniform(1.47,2.79),'oxide')
   scar(at+.025*up,ax,Y,.32,r.uniform(.95,1.4),'scale')
 for m,vs in paint.items():
  o=mesh('Surface loss · '+m,*vs,m,False)
  o.visible_shadow=False
