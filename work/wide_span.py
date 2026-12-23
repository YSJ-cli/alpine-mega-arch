"""Snowline · structural steel, civil works, field equipment and terrain (all dimensions SI)."""
from assembly import *
import terrain
H=100.
def crown(x):return 410-310*abs(x/1025)**2.33
def arch():
 group('01   /   Bow · widened parallel arches')
 for i in range(-40,40):
  x0=i*25.625;x1=x0+25.625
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
  for sy in (-1,1):
   panel(l/2,sy*11.22,14.86,l+.11,3.1,2.82,'steel')
   panel(l/2,sy*10.15,16.59,l+.19,.94,.54,'bright')
   panel(l/2,sy*11.74,16.65,l+.23,.72,.42,'iron')
   panel(l/2,sy*15.36,17.1,l+.18,.72,.63,'skin')
   for k in range(3):
    panel((k+.5)*l/3,sy*23,17.02,l/3-.34,5.72,.32,'iron' if (i+k)%4 else 'ash')
   if i%4==1:panel(l/2,sy*23,17.33,5.89,4.24,.34,'steel')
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
  box((s*1028,0,-78),(59,86,372),'stone');box((s*1025,0,108),(64,89,12),'steel')
  for j in (-1,1):bar((s*1016,j*29,101),(s*952,j*29,148),6,7,'iron')
def bridges():
 for i in range(4):
  group('03   /   Deck span '+str(i))
  q=Quaternion(Z,i*pi/2)
  def p(x,y,z):return q@V((x,y,z))
  def panel(x,y,z,w,d,h,m='skin',b=.13):box(p(x,y,z),(w,d,h),m,q,b)
  def beam(a,b,w,d,m):bar(p(*a),p(*b),w,d,m,.096,q@Y)
  for j in range(38):
   x=68+j*26
   panel(x+13,0,99,26.5,48,4.6,'iron')
   panel(x+13,0,101.4,25.8,31,.76,'ash')
   panel(x+13,0,102,26,9,.58,'dark')
   for sy in (-1,1):
    panel(x+13,sy*9,102.19,25.84,7.36,.72,'steel')
    for uy in (4.8,5.5,12.62):panel(x+13,sy*uy,102.72,26,.38,.52,'bright')
    for off in range(2,26,4):panel(x+off,sy*8.93,102.59,.38,6.77,.28,'iron')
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

  group('05   /   Cantilever '+str(i))
  for s in (-1,1):
   if (i,s) in [(0,1),(3,-1)]:continue
   pos=342 if i==2 and s==1 else 339+45*(i%2)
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
  group('03   /   Deck span '+str(i))
  panel(1042,0,-85,53,70,370,'stone')
  for s in (-1,1):beacon(p(1037,28*s,106),.72,2.2)
