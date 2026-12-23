"""Ancillary air traffic, metre-scale equipment designs. Forward is local X."""
from assembly import *
fleet={'Atlas':(32,12.2),'Tern':(39,10.5),'Pika':(8.3,4.5)}
def profile(name,stations,mat,sharp=.64,origin=(0,0,0),sub=1):
 rings=[]
 def power(u):return math.copysign(abs(u)**sharp,u)
 for x,y,z,dz in stations:
  rings.append([V(origin)+V((x,y*power(cos(i*pi/16)),dz+z*power(sin(i*pi/16)))) for i in range(32)])
 o=loopmesh(name,rings,mat,True,0,True)
 if sub:
  s=o.modifiers.new('Formed skin','SUBSURF');s.levels=sub;s.render_levels=sub
 return o
def contour(name,center,axis,r,thick,mat):
 w=Z.rotation_difference(V(axis))
 curve(name,[V(center)+w@V((cos(k*pi/24)*r,sin(k*pi/24)*r,0)) for k in range(49)],thick,mat,2)
def vane(a,b,widthA,widthB,h,m,sweep=0):
 v=(V(b)-V(a)).normalized();z=X.cross(v).normalized()
 if z.z<0:z=-z
 rings=[]
 for i,(p,w) in enumerate(((V(a),widthA),(V(b),widthB))):
  rings.append([p+X*w*u+z*h*l*(1-.54*i) for u,l in [(1,0),(.95,.46),(.71,1),(.39,.96),(.02,.24),(0,-.18),(.47,-.71),(.88,-.49)]])
 if v.y>0:rings=rings[::-1]
 loopmesh('Airfoil',rings,m,True,h*.11)
def duct(root,name,center,r,tilt,display,spin,section):
 # Annular wing with a lipped intake, recessed liner, stator vanes and a free impeller.
 c=V(center);q=Quaternion(Y,radians(tilt))
 def at(x,y,z):return c+q@V((x*r,y*r,z*r))
 profile2=[(1.036,-.18),(1.05,-.105),(1.05,.121),(1.034,.178),(1,.211),(.949,.224),(.89,.214),(.842,.174),(.823,.105),(.829,-.132),(.862,-.204),(.985,-.214),(1.036,-.18)]
 rings=[[at(a*cos(t*pi/40),a*sin(t*pi/40),z) for t in range(80)] for a,z in profile2]
 loopmesh('Duct / bellmouth',rings,'skin',False,0,True)
 for z,rad,t,ma in [(-.095,1.053,.016,'iron'),(.066,1.052,.014,'iron'),(.11,.827,.023,'dark'),(.215,.933,.017,'bright'),(-.196,.981,.034,'steel')]:
  contour('Annular stiffener',at(0,0,z),q@Z,rad*r,t*r,ma)
 for j in range(6):
  a=j*pi/3
  u=V((cos(a),sin(a),0));p=at(0,0,-.15)
  bar(p,p+q@u*(.87*r),r*.054,r*.069,'steel',.017)
  box(at(1.037*u.x,1.037*u.y,0),(r*.071,r*.17,r*.294),'rust' if j in [0,3] else 'steel',q@Quaternion(Z,a),r*.021)
 tube(at(0,0,-.25),at(0,0,.084),.205*r,'iron',24)
 hub=empty(name,at(0,0,.035),q);group(section,hub)
 dot((0,0,0),r,'ash',(.203,.203,.204))
 contour('Spindle',V((0,0,.056*r)),Z,.184*r,.018*r,'bright')
 for k in range(9):
  a=k*pi*2/9;u=V((cos(a),sin(a),0));v=Z.cross(u)*spin
  rings=[]
  for span,back,w,pitch in [(.14,0,.041,.042),(.43,-.022,.072,.041),(.718,.102,.067,.027),(.812,.159,.053,.016)]:
   p=(span*u+back*v)*r
   rings.append([p+v*r*w*x+Z*r*(pitch*x+.012*z) for x,z in [(-1,-1),(1,-1),(1,1),(-1,1)]])
  if spin<0:rings.reverse()
  loopmesh('Fan blade',rings,'iron',True,r*.005)
 if not display:
  hub.rotation_mode='QUATERNION'
  hub.rotation_quaternion=q
  # Local rotor angle is stored in an Euler child channel to keep the revolution count.
  hub.rotation_mode='XYZ';hub.rotation_euler=(0,radians(tilt),0)
  hub.rotation_mode='ZYX'
  hub.rotation_euler=(0,radians(tilt),0)
  for f in [0,482]:
   hub.rotation_euler.z=spin*f*(1.13 if r>2 else 1.97);hub.keyframe_insert(data_path='rotation_euler',frame=f)
  from importlib import import_module
  import_module('03_cameras_anim').linear(hub)
 group(section,root)
def atlas(root,display,sec):
 profile('Atlas / main pressure shell',[(-11,1.52,1.39,.62),(-10.8,2.14,1.96,.43),(-8.5,2.94,2.39,.11),(-3,3.04,2.73,.02),(3.4,3.02,2.74,.18),(6.96,2.73,2.49,.09),(9.52,2.11,1.59,-.12),(10.75,1.15,1.07,-.32),(11.18,.38,.71,-.38)],'skin',.54)
 profile('Atlas / wraparound cockpit',[(4.1,2.67,1.48,1.0),(5.67,3.01,1.23,1.29),(7.82,2.79,1.02,1.12),(9.49,2.34,.88,.87),(10.29,1.59,.67,.52),(10.64,.68,.33,.33)],'glass',.48)
 profile('Atlas / dorsal spine',[(-9,1.11,.67,1.85),(-5,1.45,.53,2.47),(2,1.55,.53,2.67),(6.5,1.27,.44,2.33),(8.6,.59,.28,1.39)],'ash')
 box((-2,0,-2.39),(13,5.4,1.28),'steel',I,.17)
 for s in [-1,1]:
  vane((-4.35,1.95*s,1.71),(-3.44,7.75*s,2.35),7.36,4.31,.93,'ash')
  tube((-1.6,s*3,1.92),(-1.6,s*7.69,2.14),.74,'iron',24)
  tube((-1.6,s*7.02,2.1),(-1.6,s*7.59,2.1),1.17,'steel',24)
  duct(root,'Atlas • turbine %d'%s,(-1.6,11.53*s,2.21),4.12,34,display,s,sec)
  profile('Atlas / side sponson',[(-9,1,.91,0),(-7.8,1.16,1.12,0),(.3,1.06,1.21,0),(4.16,.66,.94,0),(5.81,.23,.5,0)],'ash',.55,(0,2.91*s,-1.59))
  for j in range(6):
   xx=-7.32+1.94*j
   box((xx,s*3.02,-.29),(1.76,.236,2.48),'steel',I,.092)
   box((xx,s*3.18,-.35),(1.52,.13,2.11),'skin',I,.065)
   box((xx,s*3.283,.16),(1.07,.14,.44),'dark',I,.067)
   box((xx,s*4.03,-1.47),(1.52,.12,.21),'rust',I,.04)
   for d in (-.54,.54):dot((xx+d,s*3.26,-1.14),.074,'iron')
  for xx in (5.9,7.76,9.13):bar((xx,s*(2.95-.15*(xx-5)),.22),(xx-.61,s*(2.59-.15*(xx-5)),2.09-.21*(xx-5)),.12,.18,'bright')
  for xx in (-7.04,2.42):
   bar((xx-.48,s*2.76,-2),(xx,s*3.12,-3.41),.27,.41,'steel')
   tube((xx,s*2.77,-3.38),(xx,s*3.52,-3.38),.71,'dark',28)
   tube((xx,s*3.54,-3.38),(xx,s*3.59,-3.38),.41,'steel',20)
  vane((-11.2,1.74*s,1.32),(-12.75,s*4.27,5.49),5.27,1.88,.44,'steel')
  vane((-10.94,1.44*s,1.32),(-12.15,s*6.81,1.98),4.48,2.18,.32,'ash')
  bar((-12.52,4.28*s,5.49),(-10.85,4.28*s,5.49),.43,.19,'rust')
  worklight((8.84,1.96*s,-1.37),.215)
  if not display:dot((-1.6,15.86*s,2.47),.14,'red' if s<0 else 'blue')
 for j in range(9):box((-10.99,0,-.63+.32*j),(.18,3.42,.23),'iron',I,.05)
 if not display:beacon((1,0,3.21),.19,.21)
def tern(root,display,sec):
 profile('Tern / central hull',[(-7,.19,.25,.15),(-5.42,.91,.93,.12),(-2.97,1.42,1.28,.05),(1.78,1.48,1.21,0),(4.41,1.22,1.03,-.03),(6.13,.78,.64,-.04),(6.94,.28,.27,-.12)],'porcelain',.91)
 profile('Tern / sensor hood',[(1.22,.74,.37,.91),(2.92,.96,.76,.76),(4.27,.8,.65,.59),(5.6,.31,.27,.55)],'glass',.8)
 profile('Tern / jet',[(-7.65,.65,.65,.35),(-7.47,.67,.67,.35),(-5.32,.87,.87,.44),(-1.61,.82,.76,.68),(.36,.52,.49,.96)],'steel',.9)
 contour('Jet lip',(-7.47,0,.35),X,.61,.08,'iron')
 tube((-7.44,0,.35),(-7.57,0,.35),.49,'dark' if display else 'blue',24)
 dot((5.24,0,-.76),.72,'steel');dot((5.64,0,-1.02),.41,'glass')
 for s in (-1,1):
  vane((-3,.94*s,.31),(-5.2,15.32*s,1.01),6.31,2.19,.51,'skin')
  vane((-5.2,15.32*s,1.01),(-6.53,19.47*s,2.61),2.19,1.21,.22,'ash')
  bar((3.23,s,.33),(-3.01,15.34*s,1.03),.19,.18,'steel')
  bar((-4.71,13.94*s,1.09),(-2.52,13.94*s,1.09),.58,.17,'rust')
  bar((-5.82,17.76*s,2.05),(-4.56,17.76*s,2.05),.32,.13,'iron')
  bar((-5.91,19.39*s,2.54),(-6.52,19.92*s,3.11),.16,.36,'steel')
  profile('Tern / tail boom',[(-12.89,.14,.13,.72),(-10.23,.29,.29,.39),(-3.51,.49,.44,0),(1.4,.52,.53,0),(2.6,.16,.16,0)],'steel',.97,(0,3.73*s,.44))
  vane((-12.94,3.72*s,1.06),(-12.96,-.048*s,3.41),3.15,2.15,.217,'steel')
  for j in range(6):
   y=(5+j*1.51);xx=-3-.15*(y-1)
   u=(y-1)/14.32
   bar((xx+.16,s*y,.44+u*.65),(xx+5.76-3.84*u,s*y,.63+.43*u),.051,.056,'steel',.009)
  dot((-6.09,s*19.53,2.71),.11,'iron' if display else 'red')
 tube((6.74,0,-.12),(8.96,0,-.12),.059,'steel')
def pika(root,display,sec):
 profile('Pika / avionics',[(-1.88,.67,.5,.11),(-1.55,1.07,.78,.02),(-.89,1.14,.89,0),(1.25,1.08,.85,0),(1.79,.78,.62,-.02),(1.92,.49,.31,-.06)],'porcelain',.52)
 profile('Pika / scanner',[(1.4,.99,.46,-.04),(1.75,1.01,.44,-.02),(1.96,.86,.39,0),(2.02,.57,.34,.02)],'dark',.47)
 box((-.4,0,.87),(1.69,1.31,.21),'steel',I,.095)
 for j in range(7):box((-1+.186*j,0,.979),(.087,.86,.091),'iron',I,.03)
 for s in (-1,1):
  for sign in (-1,1):
   c=V((2.09*sign,2.59*s,.41))
   v=V((.71*sign,.71*s,.011))
   for off in (-.216,.216):
    bar(v+off*X,c*.81+off*X,.168,.19,'iron',.036)
   bar(v,c*.79,.36,.24,'ash',.071)
   duct(root,'Pika · rotor %d %d'%(s,sign),c,1.32,0,display,s*sign,sec)
   dot((1.32*sign,1.54*s,.334),.139,'rust' if display else 'amber')
   tube((.81*sign,.67*s,-.54),(1.04*sign,1.09*s,-1.72),.076,'iron')
   tube((.6*sign,1.09*s,-1.76),(1.52*sign,1.09*s,-1.76),.095,'steel')
  tube((-.88,1.09*s,-1.76),(.88,1.09*s,-1.76),.081,'steel')
  arm=[V((.38,.71*s,-.49)),V((1.18,1.31*s,-1.25)),V((2.37,.87*s,-1.07))]
  for a,b in zip(arm,arm[1:]):
   tube(a,b,.124,'steel');dot(b,.173,'iron')
  for side in (-1,1):
   a=arm[-1];b=a+V((.36,.23*side,.015))
   bar(a,b,.093,.12,'ash',.022);bar(b,b+V((.29,-.13*side,.07)),.081,.102,'iron',.014)
  tube((1.96,.47*s,0),(2.07,.47*s,0),.231,'ash',24)
  tube((2.07,.47*s,0),(2.12,.47*s,0),.162,'glass' if display else 'amber',24)
  tube((-1.2,.54*s,.71),(-1.64,.63*s,1.46),.028,'iron')
 dot((.52,0,-.94),.472,'steel');dot((.75,0,-1.103),.268,'glass')
def create(kind,display=False):
 sec='14   /   '+kind;group(sec);root=empty(kind);group(sec,root)
 {'Atlas':atlas,'Tern':tern,'Pika':pika}[kind](root,display,sec)
 return root
def extras():
 from importlib import import_module
 for name in fleet:
  o=create(name)
  for f in range(-10,501,10):
   t=(f-240)/24
   if name=='Atlas':
    p=V((353-14*sin(t*.27),-375+29*t,131+7*sin(.3*t)));v=V((-3.78*cos(.27*t),29,2.1*cos(.3*t)))
   elif name=='Tern':
    p=V((-186+62*t,437+46*sin(.25*t),188+15*sin(t*.32)));v=V((62,11.5*cos(.25*t),4.8*cos(t*.32)))
   else:
    p=V((-305+10*sin(.51*t),-113+3.4*sin(t*.74),112+3*cos(.74*t)));v=V((1,.65+.2*cos(t),.06*sin(t)))
   o.location=p;o.rotation_euler=(v.to_track_quat('X','Z')@Quaternion(X,.067*sin(t*.66))).to_euler()
   for channel in ('location','rotation_euler'):o.keyframe_insert(data_path=channel,frame=f)
