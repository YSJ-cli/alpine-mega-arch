"""Close-up scale cues, service galleries, clip angles, lamp cages, access louvres."""
from assembly import *
def detail():
 group('15   /   Inspection rigging')
 for k in range(4):
  q=Quaternion(Z,k*pi/2)
  def p(x,y,z):return q@V((x,y,z))
  def pl(x,y,z,w,d,h,m='iron',b=.068):box(p(x,y,z),(w,d,h),m,q,b)
  def connect(v,w,r,m):tube(p(*v),p(*w),r,m,8)
  for s in (-1,1):
   for a,b in [((s*18,-36,214),(s*18,-54,144)),((s*18,-54,144),(s*28,-80,100)),((s*18,-36,215),(s*18,-36,375)),((s*20,-42,41),(s*14,-35,-87))]:
    v,w=V(a),V(b)
    for u in (-2.,0.,2.):
     aa=v+X*u;bb=w+X*u
     bar(p(*aa),p(*bb),.72,.89,'iron' if u else 'bright',.102,q@X)
     for j in (.2,.4,.6,.8):pl(*aa.lerp(bb,j),1.1,1.6,.79,'steel')
   for z in (172,219,269,361,395):
    y=-34 if z>215 else -44
    pl(11*s,y,z,17.66,6.3,.69,'steel')
    pl(11*s,y-3.21,z-.32,17.6,.64,.71,'bright')
    rail(p(3*s,y-3,z+.23),p(19*s,y-3,z+.23),1.4,3.2,'iron')
   for x in range(80,715 if k==2 else 437,26):
    yy=27.58*s
    pl(x+1.1,yy,91.7,17.11,1.01,.74,'iron')
    pl(x+1.1,yy,92.1,17.22,1.54,.17,'bright',.03)
    pl(x+1.1,yy,80.34,25.89,1.23,.34,'dark',.06)
    for u in (-.56,.56):connect((x-13,25*s,75+u),(x+13,25*s,75+u),.46,'pipe')
    pl(x+1.5,26.5*s,75,1.64,3.45,4.32,'steel')
    pl(x+1.5,28.3*s,75,1.38,.36,2.39,'iron')
    if k==2 and s==1:
     rail(p(x-7.15,28.31,92.19),p(x+9.37,28.31,92.19),1.12,3,'iron')
     for j in range(6):
      pl(x-6.43+j*2.78,27.65,91.24,.33,1.36,1.3,'steel')
     pl(x-6.34,28.31,98.82,1.25,.64,2.91,'steel')
     for z in (97.85,98.55,99.35):dot(p(x-6.33,28.79,z),.174,'dark')
     for z in (104.14,104.71):
      connect((x,19.81,z),(x+26,19.81,z),.162,'iron')
     pl(x+1,19,105.13,3.14,3.47,2.11,'rust')
     pl(x+1,19,106.37,3.58,3.88,.42,'ash')
     pl(x+1,20.85,105.49,2.43,.53,1.26,'iron')
     pl(x+1,21.12,105.58,1.74,.18,.58,'dark')
     worklight(p(x,21.26,105.65),.21)
  # Mechanical reveal below the polygonal intersection.
  for z,offset in [(84,0),(88,.62),(89.,0)]:
   connect((-35,-99.74-offset,z),(35,-99.74-offset,z),.34,'steel')
   connect((35,-99.74-offset,z),(99.74+offset,-35,z),.38,'pipe')
  for j in range(10):
   x=37+j*6.5
   pl(x,-135+x,88,1.53,2.1,9,'iron')
   dot(p(x,-136+x,91.42),.46,'bright')
   if j%3==1:worklight(p(x,-136.86+x,87.93),.41)
  for off in (-1,1):
   for w in (29,39):connect((w*off,-27,102),(79*off,-24,102),.47,'steel')
 # Removable shock snubbers and underside panels on the hero berths.
 group('16   /   Berth hydraulics')
 for x in (-304,-234):
  for side in (-1,1):
   for z in [79.93,83.44,85.03]:
    tube((x+10.69*side,-87,z),(x+10.69*side,-39,z),.224,'pipe')
   for j in range(4):
    cy=-81.33+j*11.23
    box((x+10.82*side,cy,82.34),(.48,8.91,2.18),'iron')
    box((x+11.09*side,cy,82.34),(.27,7.73,1.71),'steel')
    for n in (-1,1):dot((x+11.32*side,cy+3.21*n,82.34),.24,'bright')
    box((x+9.48*side,cy,77.41),(2.27,1.61,3.45),'iron')
   box((x+8.68*side,-88.61,82.77),(2.7,1.78,6.89),'steel')
   box((x+8.68*side,-89.64,82.77),(2.33,.49,6.29),'dark')
   worklight((x+8.68*side,-89.98,83.66),.43)
   box((x+7.86*side,-72,87.2),(1.12,27.6,.36),'ash')
   for j in range(8):box((x+7.77*side,-84+j*3.18,87.51),(.81,.39,.31),'iron')
  box((x,-89.33,82.36),(12.22,.66,4.66),'iron')
  for n in range(5):box((x,-89.82,80.76+n*.79),(11.22,.71,.28),'steel')
  for dx in (-4,4):
   box((x+dx,-62,87.34),(1.2,43,.26),'steel')
   for j in range(6):box((x+dx,-48-j*6.2,87.52),(1.39,.61,.25),'iron')
  for n in range(5):
   box((x-2.34+n*1.16,-70,87.38),(.81,15,.14),'iron')

def camp(root):
 group('08   /   Summit survey · refuge',root)
 for x in [-21.23,-19.37,-17.53,-15.46,-13.26]:
  box((x,.011,1.64),(.18,.26,3.09),'steel',I,.044)
  for z in [.73,1.56,2.71]:
   box((x,-.11,z),(.27,.11,.32),'ash',I,.023)
   dot((x,-.18,z),.05,'iron')
 for x in (-19.51,-15.98):
  box((x,.013,1.23),(1.55,.52,2.54),'dark',I,.055)
  box((x,-.24,1.23),(1.28,.12,2.38),'steel',I,.041)
  box((x,-.34,1.77),(.82,.087,.56),'glass',I,.044)
  box((x,-.35,1.06),(.29,.097,.08),'bright',I,.017)
  box((x,-.27,2.56),(1.92,1.21,.131),'iron',I,.027)
  box((x,-.27,2.676),(1.98,1.24,.15),'snow',I,.047)
  box((x,-.36,2.42),(.67,.26,.11),'amber',I,.029)
  for z in range(3):
   box((x,-.49-.31*z,.27-.09*z),(1.66,.46,.141),'stone',I,.033)
 for z in (.56,.69,2.919):tube((-21.38,-.079,z),(-13.04,-.079,z),.036,'iron')
 for j in range(13):
  x=-21.26+j*.691
  box((x,.11,3.13),(.609,.33,.306),'steel',I,.035)
  for n in range(3):box((x,-.06,3.03+n*.083),(.53,.06,.044),'iron',I,.008)
 for j in range(6):
  x=-16.8+j*.57
  box((x,1.75,3.77),(.5,1.69,.51),'steel',I,.052)
  box((x,1.75,4.036),(.47,1.72,.075),'snow',I,.018)
  for n in range(4):box((x,.864,3.65+n*.092),(.43,.083,.042),'iron',I,.01)
 for x,h in [(-20.7,4.76),(-20.16,4.44),(-13.32,4.83)]:
  tube((x,4.1,3.62),(x,4.1,h),.174,'steel',14)
  tube((x,4.1,h),(x,4.1,h+.18),.26,'iron',14)
 for x in (-21.3,-18.41,-13.03):
  tube((x,.31,3.55),(-15.2,3.9,8.5),.012,'pipe')
 for j in range(4):
  x=-9.3+j*.6
  tube((x,5.52,.51),(x,5.52,1.34),.225,'rust',14)
  for h in [.71,1.14,1.31]:tube((x,5.52,h),(x,5.52,h+.056),.23,'steel',16)
 for j in range(5):
  x=-12.22+j*.41
  curve('Flexible conduit',[(x,3.8,1.42),(x+.14,4,.88),(x+.46,4.2,.77),(x+1,4.86,1.08)],.046,'iron')
def crawler():
 for sign in (-1,1):
  for i in range(5):
   y=-1.58+i*.79;x=sign*1.664
   tube((x,y,.47),(x+sign*.057,y,.47),.278,'iron',20)
   tube((x,y,.47),(x+sign*.086,y,.47),.174,'ash',16)
   for j in range(6):
    a=j*pi/3;dot((x+sign*.082,y+.122*cos(a),.47+.122*sin(a)),.026,'dark')
  for y in (-2.19,2.19):
   for z in (.205,.414,.633,.813):box((1.117*sign,y,z),(.89,.12,.115),'iron',I,.027)
  for y in (-.19,.99,1.97):
   bar((sign*1.05,y,1.12),(sign*1.14,y,1.84),.062,.071,'steel',.017)
  for z in (1.11,1.89):
   tube((1.148*sign,.68,z),(1.148*sign,1.98,z),.046,'iron')
  box((1.12*sign,-1.14,1.26),(.184,.3,.085),'iron',I,.014)
  tube((sign*.62,-1.994,1.41),(sign*.38,-1.994,1.95),.026,'iron')
  tube((sign*.38,-1.99,1.73),(sign*.38,-1.99,2.04),.036,'dark')
  tube((sign*1.07,-1.44,2.49),(sign*1.07,.55,2.49),.041,'iron')
  for y in (-1.44,-.61,.55):tube((sign*1.07,y,2.3),(sign*1.07,y,2.5),.037,'iron')
  for y in (-1.98,1.99):
   box((sign*1.265,y,1.109),(.25,.144,.13),'rust',I,.037)
  for k in range(4):
   box((sign*.66,.73+k*.3,1.66),(.15,.18,.467),'iron',I,.035)
 for n in range(6):
  x=(n-2.5)*.25
  box((x,-1.64,2.48),(.206,.281,.142),'iron',I,.042)
  box((x,-1.78,2.48),(.135,.067,.091),'bright',I,.012)
