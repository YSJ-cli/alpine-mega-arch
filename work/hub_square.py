"""Extend the transfer deck on all four arms of the existing octagonal pier."""
from assembly import *
from pathlight import fieldlight
def ring(name,layers,ma):
 # Layer values: Z, distance from axis to flat side, half the length of a flat side.
 return drum(name,[(z,r,r-f) for z,r,f in layers],ma,.157)
def podium():
 group('31  /  Widened transfer table · four arms')
 # Deep haunch built into the existing shaft, turning shear into the transverse box girders.
 ring('Bell-shaped pier head',[(-63.,45.8,33),(-24,51,37),(-5,58,39),(15,72,43),(30,89,53),(43,111,60),(51,132,68),(57,139,70)],'iron')
 ring('Octagonal transfer core',[(54,136,70),(65,141,72),(76,142,72),(93,142,72),(101,139,70)],'steel')
 for z,r,f,d,m in [(46,119,63,2.5,'ash'),(52,136.5,68,3.61,'steel'),(55.2,141,71,2.74,'iron'),(58,143,72,2.39,'ash'),(60,141.5,72,1.37,'bright'),(71,143,72,4.12,'steel'),(74.66,144,72,2.41,'skin'),(76.9,144,72,1.19,'iron'),(82,143,72,2.01,'ash'),(93.25,144,72,3.72,'iron'),(96.9,144.5,72,1.43,'bright'),(98.33,144,72,2.,'steel'),(100.35,142.7,71.6,1.22,'ash'),(101.45,142,72,.58,'steel')]:
  ring('Flanged diaphragm',[(z,r,f),(z+d,r,f)],m)
 # The central skirt flares in two stages above the deck; it never changes the upper shaft.
 ring('Pylon plinth',[(101.96,104.76,54),(106,101.92,53),(115,90.2,50),(127,76.24,45.7),(147,60,38.5),(170,46,33),(192,39,25)],'iron')
 ring('Upper plinth belt',[(108,101,51),(111.22,98.51,50)],'steel')
 for i in range(4):
  a=Quaternion(Z,i*pi/2)
  q=Quaternion(Z,pi/4+i*pi/2)
  def p(x,r,z):return q@V((x,-r,z))
  def b(x,r,z,l,w,h,mat='steel',be=.126):box(p(x,r,z),(l,w,h),mat,q,be)
  def pl(x,r,z,l,w,h,mat='steel'):box(a@V((x,-r,z)),(l,w,h),mat,a,.124)
  def girder(x,r,z,x2,r2,z2,w,h,mat='steel'):bar(p(x,r,z),p(x2,r2,z2),w,h,mat,.148,q@X)
  def t(x,r,z,x2,r2,z2,rad,mat='pipe'):tube(p(x,r,z),p(x2,r2,z2),rad,mat,12)
  # Two diaphragms, the upper service gallery is inset between solid plated flanges.
  b(0,151.19,88.94,100.6,3.39,9.1,'dark')
  b(0,151.45,66.44,100.4,2.31,9.74,'iron')
  for z in [62,70,84.57,93.12]:
   b(0,153.13,z,101.17,2.78,1.27,'steel')
   b(0,154.16,z+.52,101.17,.47,.54,'ash')
  for j in range(-6,7):
   x=j*7.59
   b(x,152.94,88.88,1.28,3.35,9.72,'steel')
   b(x,153.73,88.84,.68,2.26,7.69,'ash')
   b(x,152.21,66.18,2.69,3.12,11.74,'steel')
   for h in (63.27,69.68):t(x,153.81,h,x,154.62,h,.49,'bright')
   if j!=6:
    b(x+3.795,153.17,90.61,5.85,.71,2.98,'iron')
    b(x+3.795,153.47,87.45,5.73,.46,1.73,'steel')
    if j not in [-5,4]:
     b(x+3.795,153.92,89.97,2.58,.62,1.47,'dark')
     worklight(p(x+3.795,154.4,90.02),.698)
    if j%3:
     b(x+3.795,152.27,66.28,4.31,1.23,6.72,'ash')
     for h in [64.79,66.26,67.69]:b(x+3.795,153.04,h,3.47,.47,.65,'iron')
    else:
     girder(x,153,62,x+7.59,153,70,1.35,1.38,'steel')
     worklight(p(x+3.795,154.11,66.1),.53)
   b(x,152.45,78.91,7.32,1.74,2.29,'steel')
  for u in (-37,0,37):
   fieldlight('Hub / recessed sodium',p(u,155.11,90.17),72,.873,(1,.288,.047))
  # Deck surfacing between the diagonal plinth and the four tangential roads.
  for j in range(-5,6):
   x=j*8.86
   b(x,136.52,102.07,8.64,28.26,.34,'steel' if j%3 else 'ash')
   b(x,146.82,102.35,8.52,5.31,.36,'ash')
   b(x-4.14,136.82,102.31,.38,26.51,.25,'iron',.063)
  b(0,150.73,102.43,99.74,2.47,1.36,'skin')
  b(0,148.48,102.37,94,1.07,.59,'iron')
  rail(p(-49.72,150.72,103.06),p(49.72,150.72,103.06),1.47,3.9,'iron')
  t(-49.4,153.52,79.38,49.4,153.52,79.38,.78,'pipe')
  t(-49.4,153.52,81.01,49.4,153.52,81.01,.484,'iron')
  for s in (-1,1):
   # Flat-side return plates on the four bridge mouths.
   pl(s*59.88,143.75,87.23,23.72,3.54,14.08,'iron')
   pl(s*60.46,144.78,78.28,24.19,2.07,2.84,'ash')
   pl(s*61,144.41,64.42,23.72,3.87,7.22,'steel')
   pl(s*64.5,124.56,102.13,13.39,35.48,.46,'ash')
   for k in (51,57,63,69):
    pl(s*k,145.88,87.38,1.49,2.09,14.57,'steel')
    pl(s*k,145.04,66.89,2.52,4.22,12.64,'steel')
    if k in (57,69):worklight(a@V((s*k,-147.01,89)),.54)
   pl(s*70.12,141.11,100,6.39,7.63,9.15,'steel')
   pl(s*70.12,141.11,104.37,6.51,7.76,1.12,'ash')
   beacon(a@V((s*70.12,-141.11,104.89)),.693,1.2)
   for u in (-1,1):
    bar(a@V((s*48,-152,61.3+u*4)),a@V((s*48,-205,71.87+u*2)),3.55,2.83,'steel',.14,a@X)
   # Two fluted diagonal feet, deepened beneath the platform like an inverted corbel.
   for profile in [[(184,49.6,8.),(168,56.55,9.7),(146,70.66,12.36),(130,84.21,15.),(119,98.46,18.51),(108,119.55,23.18),(101.4,132.26,25.89)],
                   [(55,145.27,25.75),(43,120.88,22.18),(29,96.9,20.9),(9,76.1,18.65),(-16,64.46,15.3),(-49,54.4,12.3),(-118,51.8,11.61)]]:
    for (z,d,x),(h,d2,x2) in zip(profile,profile[1:]):
     girder(s*x,d-2.1,z,s*x2,d2-2.1,h,13.7,9.17,'iron')
     girder(s*x,d+2.7,z,s*x2,d2+2.7,h,10.63,3.17,'steel')
     for u in (-4.31,4.31):girder(s*x+u,d+4.29,z,s*x2+u,d2+4.29,h,1.33,1.27,'skin')
     b(s*x,d+3.97,z,11.43,2.21,1.56,'ash')
     if z in (119,29):worklight(p(s*x,d+5.61,z+.21),.69)
   b(s*42.22,139.94,103.43,10.29,9.02,2.46,'iron')
   b(s*42.22,139.94,104.91,9.96,8.57,.76,'ash')
   for k in range(4):b(s*42.22,137.3+1.79*k,105.37,8.65,1.25,.28,'steel')
  for x in [-12,0,12]:
   girder(x,83,11,x,119,39,2.81,3.39,'steel')
   girder(x,119,39,x,153,54,3.71,3.05,'steel')

def perimeter():
 # The projecting weather visor runs around the four diagonal gallery fronts.
 group('32  /  Octagon · outer service ledge')
 for j in range(4):
  q=Quaternion(Z,pi/4+j*pi/2)
  def p(x,y,z):return q@V((x,-y,z))
  def pl(x,y,z,l,d,h,m='steel',be=.143):box(p(x,y,z),(l,d,h),m,q,be)
  def fascia(name,z0,z1,half,front,mat):
   poly=[(-half+7,front),(half-7,front),(half,front-6),(half,front-10),(half-6,front-16),(-half+6,front-16),(-half,front-10),(-half,front-6)]
   loopmesh(name,[[p(x,d,z) for x,d in poly] for z in (z0,z1)],mat,True,.145)
  fascia('Gallery visor',92.46,95.2,57.4,160.3,'iron')
  fascia('Catch tray',95.2,97.37,57.3,160.6,'steel')
  fascia('Visor trim',97.37,98.44,57.1,159.98,'skin')
  fascia('Grating support',79.55,82.87,56.48,158.98,'iron')
  fascia('Access sill',82.87,84.26,56.38,159.12,'ash')
  for k in range(-6,7):
   x=k*7.62
   pl(x,155.8,88.58,.83,5.32,9.08,'steel')
   pl(x,158.57,88.58,.58,.95,8.97,'ash')
   pl(x,159.38,95.97,.81,3.21,3.84,'iron')
   if k%2==0:
    bar(p(x,156.97,79.93),p(x*.76,126.77,51.11),3.04,3.72,'steel',.13,q@X)
    pl(x,155.22,76.44,4.15,6.45,7.17,'steel')
    pl(x,158.41,76.31,2.91,.68,5.31,'ash')
    tube(p(x,158.21,76.62),p(x,159.17,76.62),.666,'iron',12)
   if k!=6:
    pl(x+3.81,156.65,98.47,7.36,5.12,.39,'ash' if k%3 else 'steel')
    pl(x+3.81,157.98,84.47,7.44,2.08,.54,'iron')
  for h in (85,85.9):
   tube(p(-48.12,158.63,h),p(48.12,158.63,h),.132,'ash',10)
  for s in (-1,1):
   pl(s*48.06,153.85,89.87,4.78,9.67,14.77,'steel')
   pl(s*48.06,158.73,88.47,4.07,1.41,9.34,'iron')
   worklight(p(s*48.06,159.76,88.52),.58)
   pl(s*48.11,152.37,100.25,5.46,10.7,3.88,'steel')
   pl(s*48.11,152.37,102.37,5.81,10.77,.57,'skin')
   bar(p(s*28,92.23,129.11),p(s*39,143.4,102.66),6.74,6.96,'steel',.16,q@X)
   bar(p(s*28,93.73,131.14),p(s*39,144.5,105.34),4.31,1.11,'ash',.11,q@X)
