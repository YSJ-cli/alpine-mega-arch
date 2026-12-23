"""Kestrel · twin powerplant courier. Local X forward, Z up. One source for flight and isolated asset."""
from assembly import *
def flight(count=3,display=False):
 for i in range(count):
  group('11   /   Courier flight')
  root=empty('Kestrel.%d'%i);group('11   /   Courier flight',root)
  def shell(name,profile,ma,yo=0,zo=0,closed=True,smooth=True):
   rings=[[V((x,yo+cos(a*pi/20)*w,zo+h+sin(a*pi/20)*d)) for a in range(40)] for x,w,d,h in profile]
   o=loopmesh(name,rings,ma,closed,0,smooth)
   if closed:
    o.data.polygons[-1].use_smooth=False;o.data.polygons[-2].use_smooth=False
   return o
  def fairing(name,profile,ma):
   o=shell(name,profile,ma)
   d=o.modifiers.new('Aerodynamic skin','SUBSURF');d.levels=2;d.render_levels=2
   return o
  def rim(x,y,z,r,minor,ma,slices=40):
   curve('Machined lip',[(x,y+r*cos(a*2*pi/slices),z+r*sin(a*2*pi/slices)) for a in range(slices+1)],minor,ma,2)
  fairing('Pressure hull',[(-10.21,1.36,.51,-.14),(-9.97,2.06,.72,-.1),(-8.9,2.82,1.25,0),(-6,3.64,1.83,.05),(-1,3.78,2.06,.16),(4,3.32,1.93,.17),(8.5,2.01,1.27,.03),(12.35,1.18,.72,-.12),(13.7,.54,.34,-.23),(13.89,.13,.13,-.23)],'skin')
  fairing('Cockpit sill',[(-1.91,1.47,.36,1.8),(.08,1.88,.63,1.81),(3.3,1.88,.69,1.72),(6.2,1.55,.49,1.33),(9.4,.86,.24,.88),(10.6,.16,.09,.71)],'steel')
  fairing('Observation blister',[(-.91,1.44,.14,2.06),(.26,1.74,.57,1.98),(2.81,1.72,.98,1.87),(5.7,1.32,.65,1.62),(9.4,.35,.11,1.02)],'glass')
  for x,w,d,z in [(.35,1.61,.66,1.95),(3.51,1.59,.78,1.81)]:
   curve('Canopy arch',[(x,w*cos(a*pi/24),z+d*sin(a*pi/24)) for a in range(25)],.069,'bright',2)
  curve('Canopy spline',[(-.4,0,2.41),(.34,0,2.63),(2.2,0,2.73),(3.55,0,2.62),(5.3,0,2.36),(8,0,1.46)],.053,'iron')
  fairing('Keel',[(-10.3,.62,.47,-.5),(-8,1.83,.58,-.79),(-2,2,.69,-1.28),(6.4,1.32,.68,-1.03),(11,.65,.24,-.63)],'iron')
  for s in (-1,1):
   # Rounded leading edge, tapered, washout at the clipped tip.
   def wing(name,rows,ma):
    pts=[]
    for y,x,back,z,thick in rows:
     ring=[(back+(x-back)*u,s*y,z+thick*v) for u,v in ((1,0),(.982,-.43),(.81,-.7),(.56,-.83),(.16,-.53),(0,-.15),(0,.13),(.25,.56),(.68,1),(.87,.94),(.98,.49))]
     pts.append(ring if s==1 else ring[::-1])
    loopmesh(name,pts,ma,True,.055)
   wing('Blended delta',[(1.4,10.15,-8.92,0,1.16),(3.4,7.6,-9.1,.03,.83),(4.32,6.36,-8.9,.03,.67),(4.36,1.25,-8.9,.03,.67),(6,1.25,-8.84,.03,.61),(7.94,1.24,-7.74,-.1,.505),(8,2.62,-7.7,-.1,.485),(14.78,-3.95,-8.46,-.53,.265),(15.2,-4.4,-8.12,-.46,.225)],'ash')
   wing('Split elevon',[(8.37,-4.79,-7.84,-.03,.29),(14.48,-6.44,-8.46,-.41,.186)],'steel')
   for step in (.0,.1,.19):
    curve('Wing fence',[(2.37-step,8*s,.19),(-4.25-step,14.96*s,-.31)],.067,'bright' if step==0 else 'iron')
   for k in (0,1,2,3,4):
    u=k/4;y=s*(8.9+5.29*u)
    bar((-4.4-1.93*u,y,.24-.48*u),(-7.66-.55*u,y,.085-.48*u),.075,.082,'iron',.015)
    box((-7.67-.55*u,y,.067-.48*u),(.96,.19,.21),'bright',I,.06)
   bar((-7.95,13.71*s,-.242),(-3.05,13.71*s,-.145),.36,.112,'rust',.039)
   dot((-5.8,15.11*s,-.31),.168,'red' if s<0 else 'blue',(1.56,1,1))
   for y in (8.7,10.55,12.43):
    xx=2.62-.966*(y-8);z=.37-.09*(y-8)
    curve('Panel seam',[(xx-.57,y*s,z-.053),(xx-1.95,y*s,z+.012),(-5.8,y*s,z-.196)],.026,'iron')
   for j in range(5):
    xx=-4.34+j*.69
    box((xx,s*2.56,1.43+j*.055),(.25,1.14,.19),'ash',Quaternion(X,-s*.435),.045)
   # Recessed windmilling fans and convergent, petalled nozzle shrouds.
   yc=s*6.16;zc=-.35
   shell('Nacelle',[(-10.2,1.54,1.54,0),(-9.84,1.74,1.74,0),(-8,1.86,1.86,0),(-4,1.99,1.99,0),(.6,1.94,1.94,0),(2.82,1.59,1.59,0),(3.24,1.5,1.5,0),(3.35,1.36,1.36,0),(3.25,1.23,1.23,0),(2.08,1.13,1.13,0)],'steel',yc,zc,False)
   for x,r in [(-9.72,1.77),(-7.99,1.86),(-5.07,1.98),(-.2,1.971),(2.68,1.61),(3.27,1.415)]:
    rim(x,yc,zc,r,.067,'iron');rim(x-.115,yc,zc,r,.042,'bright')
   tube((2.04,yc,zc),(2.16,yc,zc),1.19,'dark',32)
   dot((2.29,yc,zc),.45,'ash',(1.79,1,1))
   for a in range(16):
    dr=V((0,cos(a*pi/8),sin(a*pi/8)));c=V((2.32,yc,zc))
    bar(c+dr*.42,c+dr*1.17+X*.05,.086,.13,'iron',.022,X)
    bar(V((-10.01,yc,zc))+dr*1.61,V((-11.62,yc,zc))+dr*1.27,.193,.472,'iron',.047,dr)
   shell('Nozzle sleeve',[(-11.69,1.28,1.28,0),(-11.32,1.39,1.39,0),(-10.12,1.52,1.52,0)],'dark',yc,zc,False)
   rim(-11.66,yc,zc,1.25,.093,'bright')
   rim(-11.18,yc,zc,1.06,.085,'iron' if display else 'blue')
   tube((-10.86,yc,zc),(-11,yc,zc),1.35,'dark' if display else 'blue',32)
   if display:
    dot((-11.12,yc,zc),.54,'steel',(1.54,1,1))
   else:
    dot((-11.8,yc,zc),1,'blue',(1.37,.83,.83))
    for j in range(7 if i!=0 else 0):
     t0=3.6*j*j;t1=3.6*(j+1)**2
     tube((-12-t0,yc,zc),(-12-t1,yc,zc),.38+j*.146,'trail'+str(j),10)
   for k in range(7):
    xx=-7.47+.32*k
    box((xx,yc,1.55+(xx+7)*.048),(.175,1.62,.16),'iron',I,.04)
   # Canted fins carry an inset control surface.
   rings=[[(x,s*(y+dy),z) for x,y,z in [(-10.12,6.12,1.12),(-4.12,6.12,1.26),(-8.38,7.84,3.64),(-10.06,7.85,3.64)]] for dy in (.17,-.17)]
   if s<0:rings=rings[::-1]
   loopmesh('Yaw vane',rings,'ash',True,.081)
   bar((-9.21,s*6.39,1.42),(-9.21,s*8.02,3.52),.057,.086,'iron',.014)
   bar((-9.79,7.8*s,3.63),(-8.35,7.8*s,3.63),.38,.13,'rust',.024)
   for k in range(4):
    box((-7.43+.53*k,s*1.13,1.51+.104*k),(.32,1.32,.145),'iron',Quaternion(Y,-.16),.029)
  for k in range(5):
   box((-10.25,(k-2)*.46,-.08),(.19,.24,.64),'iron',I,.033)
