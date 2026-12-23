"""Main pier, tied diaphragms, wind bracing and fork-pin anchors for the lowered bow."""
from assembly import *
from wide_span import crown
WIDTH=1.58
DECK=1.56
def body():
 group('02   /   Continuous pier · compression')
 # The narrow stem terminates in a broad, radiused transition under the crossing.
 drum('Cold cast foundation',[(-1080,77,17),(-192,48,14),(-57,45,11),(-18,47,12),(13,55,14),(37,69,22),(58,91,34),(71,114,57),(91,118,59),(106,96,45)],'iron',.163)
 drum('Axial fluted core',[(93,74,23),(109,69,18),(129,56,14),(154,46,12),(190,37.5,9),(227,35,8),(342,35,9),(358,39,10),(374,44,11),(412,44,9),(428,43,9)],'iron',.134)
 for ht,w,corner,m in [(66,106,47,'steel'),(73,113,54,'iron'),(78,115,56,'ash'),(80,116,57,'bright'),(82,117,58,'iron'),(91,117,58,'dark'),(94,118,59,'steel'),(96,117,58,'bright'),(101,111,52,'steel')]:
  drum('Deck distribution flange',[(ht,w,corner),(ht+2.09,w,corner)],m)
 group('02   /   Tapered blade columns')
 for i in range(4):
  q=Quaternion(Z,i*pi/2)
  def p(x,y,z):return q@V((x,-y,z))
  def pl(x,y,z,w,d,h,m='steel'):
   box(p(x,y,z),(w,d,h),m,q,.143)
  def strut(a,b,w,d,m='steel'):bar(p(*a),p(*b),w,d,m,.142,q@X)
  # Upper saddle throat and flared transverse chevron.
  for s in (-1,1):
   for x in (4.5,12.,18.):
    pl(s*x,35.74,281,5.81,3.42,164,'dark' if x==4.5 else 'iron')
    tube(p(x*s,38,197),p(x*s,38,377),1.16 if x==4.5 else 1.57,'pipe',14)
    pl((x+2.52)*s,38,274,1.1,1.42,155,'steel')
    for h in (180,216,253,278,317,345,369):pl(s*x,39.81,h,8.1,2.72,1.67,'steel')
   # The ribs diverge early on the lower third, then lock the wider arch into the crown.
   yhi=54 if i%2==0 else 42
   track=[(-309,29,48),(-116,29,43),(-42,29,43),(-16,29,46),(6,31,51),(26,33,60),(42,34,73),(57,38,92),(68,40,109),(89,40,113),(101,39,106),(114,36,94),(129,33,79),(149,30,64),(172,29,52),(193,28,45.5),(213,27,41.2),(238,27,39.7),(294,27,39.7),(341,27,39.7),(352,27,42),(367,27,yhi),(386,27,yhi+1),(415,27,yhi+1),(437,27,yhi+1)]
   for (z,x,y),(zz,xx,yy) in zip(track,track[1:]):
    for d,w,th,m in [(-2.,18,12,'steel'),(4.4,14.67,3.7,'skin'),(6.25,9.83,.85,'ash')]:
     strut((s*x,y+d,z),(s*xx,yy+d,zz),w,th,m)
    for e in (-7.56,7.56):strut((s*x+e,y+5.31,z),(s*xx+e,yy+5.31,zz),1.38,2.26,'bright')
    pl(s*x,y+5.1,z,16.3,3.57,.89,'iron')
    if z>=-116 and zz<365:
     rings=[]
     for h,c,b in [(z,x,y),(zz,xx,yy)]:
      rings.append([p(c*s+u,v,h) for u,v in [(-8.8,b),(8.8,b),(8.8,25),(-8.8,25)]])
     loopmesh('Stepped gusset',rings,'steel',True,.132)
    if z in [26,129,213,341,367]:worklight(p(s*x,y+7.18,z+1.74),.77)
   for a in range(6):
    h=229+a*19.
    pl(s*27,46.47,h,12.5,.93,18.65,'skin' if a%3 else 'ash')
    for dx in (-5.1,5.1):dot(p(s*27+dx,47.11,h-7.46),.36,'iron')
   pl(s*27,yhi,402,18.21,14.84,71.3,'steel')
   pl(s*27,yhi+7.66,402,13.2,1.72,71.24,'skin')
   for a in range(8):pl(s*27,yhi+8.65,370+8.85*a,13.38,.91,.56,'iron')
   for e in (-7.13,7.13):pl(s*27+e,yhi+8.26,402,1.42,1.79,70.54,'bright')
   if not i%2:
    pl(s*27,yhi,438,15.82,12.5,2.9,'ash')
    beacon(p(s*27,yhi,439),1.17,3.4)
    if s==1:
     tube(p(s*27,yhi-3.4,438),p(s*27,yhi-3.4,458),.47,'steel')
     beacon(p(s*27,yhi-3.4,458),.9,1.86)
   else:
    # Haunches converge smoothly into arch underside.
    br=[(42,335),(45,347),(51,358),(63,370),(78,378),(98,384),(119,387),(152,390)]
    for (a,h),(b,k) in zip(br,br[1:]):
     for offset in (-5.1,5.1):strut((34*s+offset,a,h),(34*s+offset,b,k),4.77,5.42,'steel')
     strut((s*34,a,h),(s*34,b,k),8.91,5.14,'iron')
     if a>52:strut((s*34,a,h),(s*34,a,395),2.09,2.45,'iron')
   for h,sz in [(346,47),(129,87)]:beacon(p(s*29,sz,h),.61,1.8)
   for x in (9,16):
    pts=[p(x*s,y,h) for y,h in [(37,330),(37,212),(41,179),(54,144),(78,112),(87,104)]]
    curve('Armored riser',pts,1.31,'pipe')
   # Internal longitudinal buttresses below the transverse bridge.
   curve('Foundation bow',[p(s*27,45+263*t,-55+130*(2*t-t*t)) for t in np.linspace(0,1,40)],2.28,'steel',2)
   for j in (.47,.66,.84):tube(p(s*27,45+263*j,-55+130*(2*j-j*j)),p(s*27,45+263*j,77),.98,'iron')
   for x in (7.,14.,20.):
    pts=[p(s*x,yy,z) for yy,z in [(47,-166),(45,-41),(52,8),(67,36),(88,57),(118,70)]]
    curve('Lower fluting',pts,1.17,'steel')
  pl(0,35.74,279,36.3,4.73,168,'dark')
  for z in (192,238,298,339):
   pl(0,40.4,z,48,2.14,2.46,'steel');pl(0,41.7,z+1.22,46,.79,.78,'bright')
   for s in [-1,1]:worklight(p(s*11,42.4,z-.49),.832)
  pl(0,45,398,34,9,62,'dark')
  for x in (-13,-6,6,13):pl(x,50,397,2.66,2.04,58,'steel')
  for h in [371,393,417]:pl(0,50,h,36,2.32,1.62,'bright')
  for t in np.linspace(0.,1.,12):
   a=V((58+59*t,-117+59*t,87))
   box(q@a,(4.72,2.45,5.63),'iron',q@Quaternion(Z,pi*.25))
   worklight(q@(a+V((.96,-.96,0))),.56)
  for h in (78,93,98):
   tube(p(58,117,h),p(117,58,h),1.25,'steel' if h!=93 else 'bright',10)
def cables():
 group('04   /   Twin pin suspension')
 for i in range(4):
  q=Quaternion(Z,i*pi/2)
  def p(x,y,z):return q@V((x,y,z))
  def pl(x,y,z,w,d,h,m):box(p(x,y,z),(w,d,h),m,q,.141)
  # Cable bearings are tied across the core by a collar, not attached to a thin skin.
  for h in (281,314):
   pl(43,0,h,8.8,76,4.8,'steel')
   pl(47,0,h+.77,1.84,78,1.81,'bright')
  for sign in (-1,1):
   sy=sign*32.1
   pl(45,sy,297.6,12.7,19.4,39.6,'iron')
   pl(50,sy,297.6,7.8,17.43,36.82,'steel')
   for k in (-1,1):
    y=sy+k*8.75
    pl(47.34,y,298,8.9,2.35,40.12,'skin')
    bar(p(41.,y,262),p(54.7,y,291),2.16,4.68,'ash',.152)
    bar(p(42.,y,336),p(54.7,y,307),2.16,4.68,'ash',.152)
   def profile(t,level,offset=0.):
    end=733. if i%2 else 773.
    return p(60+(end-60)*t,sy+offset,106.7+(183.5+15.2*level)*(1-t)**1.93)
   for lv in (0,1):
    cen=profile(0,lv);e=(profile(.0001,lv)-cen).normalized()
    hoof=cen+e*13.5
    for k in (-1,1):
     y=sy+k*5.13
     pl(54.25,y,cen.z+1,20.42,3.58,11.79,'steel')
     pl(54.31,y+k*1.81,cen.z+1,18.14,.56,9.76,'ash')
     for z in (-3.,3.):dot(p(51,y+k*2.11,cen.z+z),.77,'bright')
     tube(p(60,y,cen.z),p(60,y+k*2.93,cen.z),5.62,'steel',20)
    tube(cen-q@Y*9.47,cen+q@Y*9.47,3.17,'bright',20)
    for k in (-1,1):
     a=cen+q@Y*(k*9.52)
     tube(a,a+q@Y*(k*.82),2.41,'iron',16)
     tube(a+q@Y*(k*.82),a+q@Y*(k*1.23),1.31,'rust',10)
    tube(cen,hoof,4.01,'iron',16)
    for dx,r in [(4.12,4.44),(9.88,4.21),(13.11,3.55),(17.43,2.81)]:
     tube(cen+e*dx,cen+e*(dx+1.33),r,'ash' if dx!=9.88 else 'rust',16)
    for off in (-1.19,1.19):
     v=q@Y*off
     tube(cen+e*12+v,cen+e*23+v,1.46,'steel',14)
     curve('Locked coil strand',[profile(t,lv,off) for t in np.linspace(.012,1,111)],.963 if not lv else .816,'pipe',2)
   beacon(p(50,sy,318),.578,1.18)
   worklight(p(54,sy,282),.74)
   for j in range(1,8):
    t=j/8.;a=profile(t,0);b=profile(t,1);l=60+(673 if i%2 else 713)*t
    for v in (a,b):
     box(v,(4.3,5.8,3.72),'steel',q)
     for m in (-1,1):
      box(v+q@X*(m*1.62),(.674,6.03,4.15),'bright',q)
      dot(v+q@Y*(3.07*m),.78,'iron')
    if (a-b).length>1:tube(a,b,.692,'steel')
    for k in (-1.35,1.35):tube(p(l+k,sy,106),a+q@X*k,.362,'pipe')
    pl(l,sy,105.1,7.54,7.7,3.33,'steel');pl(l,sy,106.8,4.78,4.63,1.93,'rust')
   pl(753 if i%2 else 793,sy,105.1,52,7,4.33,'steel')
