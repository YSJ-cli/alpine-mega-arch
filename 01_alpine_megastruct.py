"""Snowline · structural steel, civil works, field equipment and terrain (all dimensions SI)."""
from assembly import *
import terrain
H=100.
def crown(x):return 462-362*(x/950)**2
def arch():
 group('01   /   Bow · twin lattice')
 for i in range(-40,40):
  x0=i*23.75;x1=x0+23.75
  a=V((x0,0,crown(x0)));v=V((x1,0,crown(x1)))-a
  l=v.length;u=v.normalized();n=u.cross(Y);q=Quaternion(Y,-atan2(v.z,v.x))
  def p(x,y,z):return a+x*u+y*Y+z*n
  def panel(x,y,z,w,d,h,m='skin',b=.125):box(p(x,y,z),(w,d,h),m,q,b)
  def beam(x,y,z,xx,yy,zz,w,m,h=None):bar(p(x,y,z),p(xx,yy,zz),w,h or w,m,.105)
  for side in (-1,1):
   y=side*23.0
   # Four plated chords on each rail with recessed maintenance galleries.
   for s in (-1,1):
    z=13*s
    panel(l/2,y,z,l+1.05,17.2,5.5,'steel')
    panel(l/2,y,z+3*s,l+.65,16,.85,'skin')
    panel(l/2,y+side*9.44,z+3.44*s,l+.41,.92,.34,'iron',.07)
    for t in (-1,1):
     yy=y+t*8.45
     panel(l/2,yy,z,l+.85,1.3,6.75,'iron')
     panel(l/2,yy+t*.72,z,l+.75,.42,6.4,'skin')
     for zz in (-2.72,2.72):panel(l/2,yy+t*1.03,z+zz,l+.6,.24,.22,'bright',.05)
     if t==side:
      for j in range(3):
       cx=(j+.5)*l/3
       panel(cx,yy+t*.99,z,l/3-.16,.28,4.87,'skin' if (i+j)%6 else 'ash')
       panel(cx-l/6+.23,yy+t*1.2,z,.36,.28,6.12,'iron',.05)
       for f in (-1,1):tube(p(cx-l/6+.22,yy+t*1.21,z+f*1.7),p(cx-l/6+.22,yy+t*1.44,z+f*1.7),.148,'bright',8)
    for t in (-1,1):panel(l/2,y+t*6.0,16.63*s,l+.6,1.06,.74,'bright')
   for j in range(3):
    cx=(j+.5)*l/3
    for ff in (-1,1):
     for off in (-2.14,2.14):
      panel(cx,y+side*9.815,13*ff+off,l/3-.48,.19,.123,'iron',.032)
     for off in (-1.94,0,1.94):
      for fx in (-1,1):dot(p(cx+fx*(l/6-.66),y+side*9.89,13*ff+off),.121,'iron')
    panel(cx,y,16.62,l/3-.2,9.85,.42,'ash' if (i+j)%5 else 'steel')
    for t in (-1,1):
     panel(cx,y+t*5.15,16.81,l/3-.26,.19,.26,'iron',.04)
     for xx in [-.4,.4]:tube(p(cx+xx*l/3,y+t*4.5,16.8),p(cx+xx*l/3,y+t*4.5,17.02),.17,'bright',8)
   panel(.22,y,0,1.18,17,21,'steel')
   for yy in (y-side*7.35,y+side*7.35):
    # Open Warren and counter-braced lower web, flange and gusset plates.
    for t in (-1,1):
     beam(l*(.5+.5*t),yy,-10,l/2,yy,10,1.53,'steel',1.66)
     beam(l*(.5+.5*t),yy+side*.79,-10,l/2,yy+side*.79,10,.29,'bright',1.9)
     beam(l*(.5+.5*t),yy-1.45*side,10,l/2,yy-1.45*side,-10,.85,'iron')
    panel(l*.5,yy,0,.61,.77,20,'iron')
    for xx,zz in [(0,-8.6),(l/2,8.6)]:
     panel(xx,yy+side*.92,zz,3.4,.57,3.1,'steel')
     for t in (-1,1):dot(p(xx+t*.94,yy+side*1.25,zz),.22,'bright')
   for zz in (-8.8,-7.5,8.9):
    tube(p(0,y,zz),p(l+.3,y,zz),.49,'dark',10)
   for z in (14.3,-14.3):
    beam(0,side*15,z,l,side*(-15),z,1.95,'steel',1.45)
    panel(.1,side*7.5,z,1.5,16,1.88,'iron')
   tube(p(0,side*13,12),p(l+.4,side*13,12),.65,'pipe')
   panel(l*.5,side*12.9,15,l+.57,.66,1.3,'bright')
   if i%4==0:worklight(p(1,y+side*9.5,-9),.44)
  if i%8==0 and i!=0:
   # Split band, locking shoulders, rubber gap and bolted shoe.
   for zz in (-1,1):
    panel(0,0,zz*17.2,12,69,3.8,'iron')
    panel(0,0,zz*19.1,9.4,66,1.6,'ash')
    for k in range(-6,7):
     panel(0,k*4.96,zz*19.93,6.34,4.82,.34,'steel' if k%3==0 else 'ash')
     for e in (-1,1):
      panel(e*2.67,k*4.96,zz*20.17,.32,4.76,.28,'iron',.064)
      for t in (-1,1):dot(p(e*1.95,k*4.96+t*1.74,zz*20.18),.16,'bright')
    for xx in (-5.3,5.3):
     panel(xx,0,zz*19.4,1.24,70,2.2,'bright')
     panel(xx*.67,0,zz*19.86,.54,67,.64,'rust')
     for y0 in range(-32,33,4):tube(p(xx,y0,zz*20.38),p(xx,y0,zz*20.90),.35,'iron',8)
   for s in (-1,1):
    panel(0,s*33.4,0,12.6,4.6,36.5,'iron')
    panel(0,s*35.8,0,9.6,1.68,35,'skin')
    panel(0,s*36.6,0,6.75,.42,30,'ash')
    for jj in range(-12,14,4):
     panel(0,s*36.96,jj,6.68,.42,3.89,'steel' if jj==0 else 'ash')
     for xx in (-2.55,2.55):dot(p(xx,s*37.25,jj+1.15),.23,'iron')
    for xx in (-5.55,5.55):
     panel(xx,s*36.6,0,1.04,1.24,37,'bright')
     panel(xx*.7,s*36.8,0,.53,.64,34,'rust')
     for zz in range(-16,17,3):tube(p(xx,s*37,zz),p(xx,s*37.53,zz),.29,'iron',8)
    panel(0,s*37,-12,4,.78,2.56,'dark')
    for xx in (-1,1):
     panel(xx*2.14,s*37.24,1,.28,.58,22.65,'iron',.069)
     panel(xx*2.08,s*37.54,1,.14,.26,22.44,'bright',.03)
     for kk in (-9,-6,-3,0,3,6,9):
      panel(xx*2.12,s*37.52,kk,1.13,.39,.48,'steel',.072)
    for xx in (-1,0,1):worklight(p(xx,s*37.6,-12),.47)
    beacon(p(0,s*29.5,20),.83,1.45)
    panel(0,s*29.5,20,4.8,4,1.16,'steel')
 for s in (-1,1):
  box((s*953,0,-78),(59,86,372),'stone');box((s*951,0,108),(64,89,12),'steel')
  for j in (-1,1):bar((s*944,j*29,101),(s*885,j*29,154),6,7,'iron')
def pylon():
 group('02   /   Needle · diaphragms & buttresses')
 drum('Through pier',[(-1000,56,15),(-130,34,9),(20,38,9),(91,76,32),(140,46,12),(223,28,6),(394,28,6),(430,34,9),(480,34,9)],'iron')
 drum('Transfer plate',[(68,83,36),(79,99,64),(96,99,64),(104,88,54)],'steel')
 for z,w,c,m in [(66,84,41,'iron'),(78,97,60,'bright'),(83,99.5,64,'dark'),(91,100,64,'iron'),(93,100,64,'bright'),(101,91,56,'skin')]:
  drum('Offset flange',[(z,w,c),(z+1.55,w,c)],m)
 for i in range(4):
  q=Quaternion(Z,i*pi/2)
  def p(x,y,z):return q@V((x,y,z))
  def panel(x,y,z,w,d,h,m='skin',b=.125):box(p(x,y,z),(w,d,h),m,q,b)
  def beam(a,b,w,d,m):bar(p(*a),p(*b),w,d,m,.13,q@X)
  # Closed service shaft, full-height fluted equipment recesses and armored corner fins.
  for x in (-17,-9,0,9,17):
   panel(x,-28,318,7.7,3.25,202,'steel' if x else 'dark')
   panel(x-2.85,-30.1,318,.84,1.1,206,'bright' if abs(x)>10 else 'iron')
   panel(x+2.85,-30.1,318,.62,.84,206,'iron')
   if abs(x)<10:tube(p(x,-30.2,210),p(x,-30.2,439),1.39,'pipe',12)
  for z in (225,263,330,382,410):
   panel(0,-31.6,z,47,3,3.3,'iron')
   panel(0,-33.3,z+1.3,46,.53,.56,'bright')
   if z in (263,382):
    for x in (-9,9):worklight(p(x,-34.5,z),.83)
  for s in (-1,1):
   # Each curved rib is a succession of chamfered castings.
   path=[(-540,30,54),(-110,23,34),(-23,23,35),(11,24,40),(36,26,49),(55,29,65),(70,32,84),(88,32,91),(102,30,81),(122,26,65),(146,23,51),(177,21,41),(204,20,35),(230,20,32),(386,20,32),(410,21,33),(429,21,42),(480,21,42),(490,21,41)]
   for (z,x,y),(zz,xx,yy) in zip(path,path[1:]):
    for off,w,d,ma in [(0,14,9,'steel'),(4,10.7,3,'skin'),(5.56,8.9,.64,'ash')]:
     beam((s*x,-y-off,z),(s*xx,-yy-off,zz),w,d,ma)
    for e in (-6,6):beam((s*x+e,-y-4.6,z),(s*xx+e,-yy-4.6,zz),1.06,1.65,'bright')
    if z>=-110:
     panel(s*x,-y-4.7,z,14,3.35,1.22,'iron')
     panel(s*x,-y-6.5,z,12,.75,.49,'bright')
     if z in (36,122,177,410):worklight(p(s*x,-y-6.86,z+1),.68)
    if zz<=230 and z>=102:
     rings=[]
     for ht,ax,ay in [(z,x,y),(zz,xx,yy)]:
      rings.append([p(s*ax+dx,dy,ht) for dx,dy in [(-5,-ay),(5,-ay),(5,-24),(-5,-24)]])
     loopmesh('Radial shear wall',rings,'iron',True,.11)
   for z in range(235,386,13):
    panel(20*s,-38,z,10.36,.85,12.76,'skin' if z%3 else 'ash')
    for off in (-4,4):dot(p(20*s+off,-38.52,z-5.4),.225,'iron')
   panel(21*s,-40,340,13,4,15,'steel');panel(21*s,-42,340,9,2,12,'iron')
   panel(21*s,-43.3,340,5,1.6,9,'ash')
   for dx in (-3.3,3.3):
    for dz in (-4.2,4.2):dot(p(21*s+dx,-44,340+dz),.6,'bright')
   panel(s*21,-38,460,14,17,66,'steel')
   panel(s*21,-47,460,11,1.9,64,'skin')
   for k in (-5,5):panel(s*21+k,-48.2,460,.9,1,65,'bright')
   for z in range(432,494,9):panel(s*21,-48,z,10,.65,.41,'iron',.08)
   if i%2==0:beacon(p(s*21,-42,493),.89,3.4)
   if i%2==1:
    beam((s*23,-32,392),(s*23,-109,447),6,7,'steel')
    beam((s*23,-47,410),(s*23,-76,447),2.7,3,'bright')
   if i==0 and s==1:
    tube(p(21,-33,492),p(21,-33,516),.36,'steel');beacon(p(21,-33,516),.84,1)
   for z,w in [(309,39),(422,46)]:beacon(p(s*24,-w,z),.56,1)
   for j in range(4):
    panel(s*(39+13*j),-96+13*j,87,8,5,6,'dark')
    worklight(p(s*(39+13*j),-99+13*j,87),.45)
   # Pier-to-deck knee and underside outriggers
   pts=[p(s*17,-(36+260*t),-51+126*(2*t-t*t)) for t in [j/24 for j in range(25)]]
   curve('Underslung bow',pts,1.77,'steel',2)
   for j in (5,11,17,22):tube(pts[j],pts[j]+Z*(77-pts[j].z),.68,'iron')
  for ss in (-1,1):
   for xx in (6,11,15):
    tube(p(xx*ss,-29,287),p(xx*ss,-42,145),.69,'pipe')
    tube(p(xx*ss,-42,145),p(xx*ss,-72,99),.69,'iron')
   for zz in (129,152,188,269,364):
    yy=np.interp(zz,[105,140,215,365],[74,55,35,32]);panel(ss*21,-yy-4,zz,11.42,3.1,1.67,'iron')
  panel(0,-38,459,22,8,42,'iron')
  for x in (-8,-3,3,8):panel(x,-42,460,1.9,3,54,'pipe')
  for z in (439,459,479):panel(0,-43,z,20,3,2,'bright')

def bridges():
 group('03   /   Junction · elevated ways')
 for i in range(4):
  q=Quaternion(Z,i*pi/2)
  def p(x,y,z):return q@V((x,y,z))
  def panel(x,y,z,w,d,h,m='skin',b=.13):box(p(x,y,z),(w,d,h),m,q,b)
  def beam(a,b,w,d,m):bar(p(*a),p(*b),w,d,m,.096,q@Y)
  for j in range(36):
   x=68+j*26
   panel(x+13,0,99,26.5,48,4.6,'iron')
   panel(x+13,0,101.4,25.8,31,.76,'ash')
   panel(x+13,0,102,26,7,.58,'dark')
   panel(x+13,0,77,26.2,42,3.1,'iron')
   for s in (-1,1):
    for y in (3.8,13.3,16):panel(x+13,s*y,102.32,26,.62,.58,'bright')
    panel(x+13,s*20,103,26,7,2.5,'steel')
    panel(x+13,s*20,104.28,25.76,5.74,.38,'skin')
    panel(x+13,s*25.1,96,26.4,4,4.5,'steel')
    panel(x+13,s*24.5,79.2,26.4,5.1,3.8,'steel')
    for z in (78.3,80.8,94.3,97.8):panel(x+13,s*27.1,z,26,.65,.72,'bright')
    for z in (85,87.5,91.5):tube(p(x,s*19,z),p(x+26,s*19,z),1.07,'pipe')
    panel(x,s*25,87.6,1.12,2,16,'bright')
    for a,b in [(0,13),(26,13)]:
     beam((x+a,s*25.3,81),(x+b,s*25.3,94),1.49,1.24,'steel')
     beam((x+a,s*26.1,81),(x+b,s*26.1,94),.32,1.32,'bright')
     beam((x+a,s*23,94),(x+b,s*23,81),.86,.84,'iron')
    for k in range(2):
     u=x+6.5+13*k
     box(p(u,s*25,101),(12.82,9,1.06),'skin' if (j+k)%7 else 'ash',q@Quaternion(X,-s*.81),.14)
     panel(u-6.19,s*28.4,98.1,.48,.76,1.46,'iron')
     for d in (-5.1,5.1):dot(p(u+d,s*27.5,99.1),.23,'iron')
    if j%2==0 and j<22:rail(p(x,s*21,104.5),p(x+52,s*21,104.5),1.26,5)
    panel(x,s*22,102.3,3.34,5.6,5,'iron')
    if j%2==1:worklight(p(x,s*27.59,95.8),.4)
    if j%5==1:beacon(p(x,s*22,105),.46,1.46)
    if j%3==0:
     panel(x,s*24.7,87.6,3.4,7.6,23,'iron')
     panel(x,s*28.6,88.1,3,1.2,19,'skin')
     worklight(p(x,s*29.28,91.1),.44)
   for s in (-1,1):beam((x,21*s,76),(x+26,-21*s,76),1.68,1.64,'steel')
  # Mirrored cable pairs with catenary sag and twin vertical droppers.
  group('04   /   Cable saddles & hangers')
  for s in (-1,1):
   def cbl(t,line=0,off=0):
    return p(42+661*t,s*(21+off),105+(233+16*line)*(1-t)**2.23)
   for line in (0,1):
    for off in (-.89,.89):curve('Catenary · strand',[cbl(j/96,line,off) for j in range(97)],.84 if not line else .65,'pipe',2)
   for j in range(1,9):
    t=j/9;a=cbl(t);b=cbl(t,1);l=42+661*t
    for off in (-1.15,1.15):tube(p(l+off,s*21,104),a+q@X*off,.36,'dark')
    if (a-b).length>1:tube(a,b,.67,'steel')
    for pt in (a,b):
     box(pt,(3.75,4.7,3.45),'steel',q,.15)
     for off in (-1.34,1.34):box(pt+q@X*off,(.49,5.12,4.14),'bright',q,.09)
     dot(pt+q@Y*(2.52*s),.62,'iron')
    panel(l,s*21,105,6.4,5,2.64,'steel')
    panel(l,s*21,106.6,3.71,3.6,1.21,'rust')
  group('05   /   Quay · cantilever berths')
  for s in (-1,1):
   if (i,s) in [(0,1)]:continue
   pos=269 if i==2 and s==1 else 342+65*(i%2)
   panel(pos,s*30,85,106,13.2,16,'iron')
   for off in range(-48,49,8):
    panel(pos+off,s*36.3,86,7.73,1.44,10.45,'ash')
    panel(pos+off,s*37.2,85,5.84,.58,7.28,'steel')
    panel(pos+off,s*37.55,86,4.8,.38,4.3,'iron')
    if off%24==0:worklight(p(pos+off,s*38,89),.39)
   for off in (-35,35):
    x=pos+off
    panel(x,s*57,82,20,60,8.4,'steel')
    panel(x,s*60,78,16.5,55,3.18,'iron')
    panel(x,s*60,86,18,54,1.5,'skin')
    panel(x,s*60,86.85,11.6,54,.46,'ash')
    panel(x,s*88,82,19.72,2.3,7.8,'dark')
    for f in (-1,1):
     panel(x+9.43*f,s*60,85,2,58,3.36,'bright')
     panel(x+9.94*f,s*60,81.6,1.43,56,2.57,'iron')
     panel(x+8.1*f,s*39,85,4.86,12.2,16.22,'steel')
     panel(x+7.1*f,s*88.91,81.82,3,.96,1.72,'rust')
     worklight(p(x+f*7,s*89.5,82),.56)
     for k in range(5):
      panel(x+f*9.7,s*(44+9*k),84.1,2.04,.65,6.7,'steel')
      worklight(p(x+f*9.66,s*(45+9*k),86.83),.27)
     tube(p(x+f*9.92,s*29,72),p(x+f*9.92,s*61,78),.92,'steel')
    for k in range(6):panel(x,s*(42+k*8),87,11,.18,.22,'bright',.024)
    panel(x,s*30,84,23,12,20,'iron')
   for off in (1,3,4.2):
    curve('Service loop',[p(pos+36+110*t,s*(24+off),76-(19+off)*sin(pi*t)) for t in [j/24 for j in range(25)]],.48,'dark')
  group('03   /   Junction · elevated ways')
  panel(988,0,-85,53,70,370,'stone')
  for s in (-1,1):beacon(p(980,28*s,106),.72,2.2)
def build(white=False):
 arch();pylon();bridges()
 from fittings import detail
 detail()
 terrain.land(white)
 station();shuttles()
 terrain.clouds(white)
 build_parts()

def station():
 group('08   /   Summit survey · refuge')
 root=empty('Survey camp',P,siteq);group('08   /   Summit survey · refuge',root)
 from fittings import camp,crawler
 camp(root)
 box((-17,3,.06),(9,6,.61),'stone');box((-17,3,1.72),(8.6,5.45,3.12),'stone')
 box((-17,3,3.34),(9,5.9,.32),'steel');box((-17,3,3.53),(8.83,5.88,.22),'snow')
 for j in range(9):
  x=-20.8+j*.95
  box((x,.23,2.12),(.83,.23,.91),'iron',I,.045)
  box((x,.095,2.12),(.71,.07,.73),'glass',I,.03)
  box((x,.14,.99),(.86,.19,.94),'ash',I,.05)
  box((x,0,2.75),(.95,.5,.12),'snow',I,.03)
 for y in (1,4.9):
  box((-12.66,y,1.44),(.43,1.6,2.59),'iron')
  box((-12.4,y,1.4),(.16,1.36,2.35),'steel')
  box((-12.28,y,2.66),(.94,1.86,.13),'skin',I,.035)
  worklight((-12.18,y,2.52),.083)
  for j in range(3):box((-12.18+.28*j,y,.37-.106*j),(.5,1.6,.146),'steel',I,.03)
 for y in (1,3.1,5.1):tube((-21.24,y,.32),(-21.24,y,3.46),.115,'pipe')
 box((-10,6,.26),(12,2.35,.42),'steel')
 rail((-21.5,7,.41),(-4,7,.41),1.25,1.83,'iron',True);rail((-4,7,.41),(-4,3.86,.25),1.24,1.41,'iron',True)
 rail((-21.2,5.77,3.62),(-13,5.77,3.62),.91,1.8,'iron')
 for j in range(7):
  x=rng.uniform(-12,-6);y=rng.uniform(3,5.3)
  box((x,y,.62),(.77,.69,.77),'rust' if j%3==1 else 'iron',I,.044);box((x,y,1.04),(.79,.71,.1),'ash',I,.022)
 for x,y,z,r in [(-19.6,2.7,3.52,1.65),(-8,5.3,.42,1.17)]:
  p=V((x,y,z));c=p+Z*(r+1.07)
  tube(p,c,.16,'iron');tube(p,p+.39*Z,.42,'steel')
  q=Quaternion(Z,-.71 if x<-10 else .88)@Quaternion(X,.78)
  rings=[[c+q@V((r*t*cos(a*pi/20),r*t*sin(a*pi/20),.41*r*t*t)) for a in range(40)] for t in [.001,.16,.36,.55,.7,.88,1]]
  dish=loopmesh('Ka band reflector',rings,'porcelain',False,0,True);dish.modifiers.new('Shell','SOLIDIFY').thickness=.046
  for a in range(12):
   curve('Radial stiffener',[row[round(a*40/12)%40]-q@Z*.046 for row in rings],.042,'steel')
   if a%4==0:tube(rings[-1][round(a*40/12)%40],c+q@Z*r*1.09,.028,'iron')
  tube(c+q@Z*r*.96,c+q@Z*r*1.19,.13,'dark')
 for x,y,h in [(-15.2,3.9,8),(-13.65,4.3,4.63)]:
  for j in (-1,1):
   tube((x+.26*j,y,3.6),(x+.08*j,y,h+2),.046,'iron')
   for k in range(8):
    t=k/8;u=(k+1)/8
    tube((x+(.26-t*.18)*j,y,3.6+t*(h-1.6)),(x-(.26-u*.18)*j,y,3.6+u*(h-1.6)),.017,'steel')
  tube((x,y,h+2),(x,y,h+3.3),.033,'iron')
  beacon((x,y,h+3.3),.052,.17)
  for i in (-2,0,2):tube((x,y,h+i*.43),(x-1.07,y,h+i*.43),.039,'iron')
 for j,(x,y,a) in enumerate([(-18.23,-2.75,-.78),(-10.8,-2.38,-.58)]):
  group('09   /   Snow tractors',root)
  cat=empty('Crawler %d'%j,(x,y,.025),Quaternion(Z,a));group('09   /   Snow tractors',cat)
  cat.scale=(.868,.868,.868);crawler()
  box((0,0,.81),(2.33,4.08,.52),'iron');box((0,-.6,1.59),(2.19,2.44,1.34),'porcelain')
  box((0,-.54,2.31),(2.36,2.51,.23),'snow',I,.082)
  box((0,1.21,1.24),(2.07,1.26,.48),'steel')
  box((0,-1.8,1.75),(2.04,.24,.79),'glass')
  box((0,-1.96,1.75),(.11,.1,.81),'steel',I,.018)
  box((0,-2.03,.87),(2.48,.21,.22),'steel',I,.037)
  for k in range(5):box((0,-1.97,1.02+.063*k),(1.21,.14,.034),'dark',I,.007)
  for k in range(3):box((0,-1.3+k*.7,2.435),(2.16,.06,.08),'steel',I,.016)
  for s in (-1,1):
   box((s*1.11,-.54,1.76),(.11,1.9,.73),'glass',I,.054)
   box((s*1.19,-.56,1.75),(.08,.12,.84),'iron',I,.02)
   box((s*1.13,0,.47),(.847,4.32,.93),'dark',I,.18)
   box((s*1.13,0,1.04),(.86,4.43,.16),'porcelain',I,.05)
   for i in range(5):
    pos=V((s*1.48,-1.58+i*.79,.47));tube(pos,pos+X*s*.12,.322,'steel',16);tube(pos,pos+X*s*.145,.171,'iron');tube(pos,pos+X*s*.17,.09,'steel')
   for i in range(19):
    for z in (.09,.86):box((s*1.15,-1.98+i*.22,z),(.89,.105,.14),'iron',I,.018)
   worklight((s*.87,-1.95,1.19),.086)
   box((s*.9,.97,1.64),(.27,1.19,.42),'rust',I,.042)
  tube((.85,.39,2.4),(.87,.58,3.15),.015,'dark');worklight((-.73,.28,2.51),.051)
  for s in (-1,1):
   tube((s*1.05,-1.36,2.18),(s*1.39,-1.47,2.06),.026,'iron');box((s*1.39,-1.47,1.99),(.18,.12,.33),'iron',I,.036)
   for k in range(2):box((s*1.142,-.06,1.18+k*.061),(.127,2.26,.037),'rust',I,.008)
   box((s*1.06,1.44,1.78),(.054,.36,.34),'steel',I,.011)
 group('10   /   Watch',root)
 human=empty('Explorer · 1.75 m',(1.59,4.46,.04),Quaternion(Z,-.12));group('10   /   Watch',human)
 for s in (-1,1):
  k=V((s*.12,.02,.48));b=V((s*.165,.044*s,.137));a=V((s*.081,0,.89))
  tube(k,a,.101,'coat');tube(k,b,.089,'coat');dot(k,.103,'coat');dot(b,.11,'dark',(1,1.72,.85))
  box((b.x,b.y+.019,.055),(.211,.34,.09),'dark',I,.034)
  aa=V((s*.198,0,1.36));bb=V((s*.281,.014,1.115));cc=V((s*.261,.093,.916))
  tube(aa,bb,.084,'coat');tube(bb,cc,.074,'coat')
  for pos in (aa,bb,cc):dot(pos,.081,'coat')
  dot(cc-.06*Z,.07,'dark',(1,1,1.4))
 dot((0,0,1.16),1,'coat',(.249,.179,.389));dot((0,.014,1.577),1,'coat',(.151,.161,.175))
 dot((0,-.052,1.42),1,'iron',(.206,.162,.102))
 box((0,-.168,1.207),(.32,.166,.41),'pack',I,.066)
 box((0,-.255,1.28),(.278,.04,.032),'rust',I,.01)
 hem=empty('Jacket hem',(0,0,1.01));group('10   /   Watch',hem)
 loopmesh('Wind shell',[[V((cos(k*pi/8)*w,sin(k*pi/8)*w*.74,z)) for k in range(16)] for z,w in [(-.168,.253),(0,.212),(.12,.227)]],'coat')
 group('10   /   Watch',human);a=empty('Whip',(.122,-.18,1.36));group('10   /   Watch',a);tube((0,0,0),(0,0,.463),.009,'dark')
def shuttles():
 from airframe import flight
 from aviation import extras
 flight();extras()
