"""Plate-girder viaduct replacement for the sunset master; SI, world Z=104.5 at rail heads."""
from assembly import *
def spans():
 for i in range(4):
  q=Quaternion(Z,i*pi/2);along=q@X;cross=q@Y
  def p(x,y,z):return q@V((x,y,z))
  def block(x,y,z,l,w,h,m='steel',b=.123):box(p(x,y,z),(l,w,h),m,q,b)
  def web(a,b,w,h,m):bar(p(*a),p(*b),w,h,m,.125,cross)
  def duct(a,b,r,m='pipe',n=10):tube(p(*a),p(*b),r,m,n)
  def unit(s):
   def B(x,y,z,l,w,h,m='steel',b=.123):block(x,s*y,z,l,w,h,m,b)
   def P(x,y,z):return p(x,s*y,z)
   def rod(a,b,r,m='pipe'):tube(P(*a),P(*b),r,m,10)
   def W(a,b,w,h,m='steel'):bar(P(*a),P(*b),w,h,m,.127,cross)
   def face(x,y,z,w,d,h,theta,m):box(P(x,y,z),(w,d,h),m,q@Quaternion(X,-s*theta),.137)
   def lamp(x,y,z,r):worklight(P(x,y,z),r)
   def stud(x,y,z,r):tube(P(x,y,z),P(x,y+.47,z),r,'bright',8)
   def diagonal(a,b):
    W((a,39.74,70.8),(b,39.74,92.6),3.25,2.69)
    W((a,41.44,70.8),(b,41.44,92.6),.68,3.26,'ash')
   # Main cellular chord, inset service passage and weather shield.
   for j in range(38):
    x=68+j*26;cen=x+13
    near=(i==2 and s==1) or (i==3 and s==-1) or (i==0 and s==-1) or (i==1 and s==1)
    B(cen,22,97.7,26.2,44,7.08,'iron')
    B(cen,14,101.48,25.91,24.72,.86,'steel')
    B(cen,31.89,102.88,26.18,11.92,2.66,'steel')
    B(cen,31,104.34,25.77,9.84,.4,'skin')
    B(cen,15.17,102.03,25.76,13.13,.34,'ash' if j%6==3 else 'iron')
    for y in (5.2,7.51,22.94,25.56):
     B(cen,y,102.66,26.19,.74,.69,'bright')
    for a in range(3):
     B(x+4.31+8.68*a,15.11,102.39,8.44,11.18,.19,'steel' if (j+a)%5 else 'ash',.056)
    B(cen,41.33,95.68,26.3,8.64,6.87,'steel')
    B(cen,44.87,93.07,26.22,3.34,2.35,'skin')
    B(cen,46.56,92.51,26.1,1.28,.63,'bright')
    for k in range(2):
     mid=x+6.5+13*k
     face(mid,41.32,100.4,12.81,11.66,1.43,.69,'skin' if (j+2*k)%7 else 'ash')
     face(mid-6.02,41.42,100.59,.54,11.86,1.65,.69,'iron')
     if near:
      face(mid+4.43,41.42,100.9,.41,10.66,.97,.69,'steel')
      B(mid-5.32,46.09,97.31,.75,1.23,1.56,'iron')
      B(mid,38.01,103.88,12.46,1.44,.62,'bright')
      if (j+3*k)%5==1:
       face(mid,41.18,101.16,4.16,5,.83,.69,'iron')
       for u in range(4):face(mid,39.91+u*.84,102.67-u*.691,3.58,.41,.44,.69,'steel')
    # The back of the open truss is a setback utility spine; deep shadows between the beams.
    B(cen,13.17,81.9,26.17,21.37,21.7,'dark')
    for z,r,mat in [(75.8,1.41,'steel'),(79.2,1.17,'pipe'),(86.64,1.82,'iron'),(90.33,.92,'ash')]:
     rod((x,29.67,z),(x+26.11,29.67,z),r,mat)
    B(cen,32.79,82.76,26.15,5.98,.96,'steel')
    B(cen,35.68,83.32,26.19,.94,.46,'bright')
    B(x,29,81.47,1.54,7.84,22.76,'steel')
    B(x,39.57,81.62,2.4,4.87,24.4,'steel')
    B(x,42.12,81.61,3.36,.94,23.66,'ash')
    # 52 m Warren rhythm, with composite I-section diagonals and node plates.
    if j%2:
     diagonal(x,x+26)
     W((x,34.9,92.2),(x+26,34.9,71.24),1.64,1.45,'steel')
    else:
     diagonal(x+26,x)
     W((x,34.9,71.24),(x+26,34.9,92.2),1.64,1.45,'steel')
    hz=72.65 if j%2 else 90.36
    B(x,42.39,hz,8.72,1.48,5.26,'steel')
    B(x,43.12,hz,5.92,.67,4.11,'ash')
    if near:
     for dx in (-2.1,2.1):stud(x+dx,43.57,hz,.483)
     for z in (75.76,87.8):B(x,42.84,z,2.81,1.27,.72,'bright')
    # Deep twin lower chords, bearing strip and protected inspection/service level.
    B(cen,22.2,68.53,26.29,44.4,5.31,'iron')
    B(cen,39.65,68.86,26.34,10.31,6.54,'steel')
    B(cen,44.72,71.17,26.3,2.18,1.29,'skin')
    B(cen,44.98,72.06,26.17,2.17,.52,'bright')
    B(cen,44.31,66.41,26.31,1.56,.83,'bright')
    B(cen,20.24,61.2,26.22,40.48,10.81,'iron')
    B(cen,41.1,61.56,26.2,1.66,6.43,'dark')
    B(cen,29.52,55.01,26.27,15.39,4.29,'steel')
    B(cen,21.3,55.24,26.2,42.6,2.79,'iron')
    B(cen,41.86,57.1,26.19,4.38,2.31,'ash')
    B(cen,43.56,57.11,26.31,1.86,.74,'bright')
    for k in range(2):
     u=x+k*13+6.5
     B(u,44.89,68.87,12.76,.64,2.7,'ash' if (j+k)%6 else 'steel')
     B(u-5.89,43.03,61.84,1.3,4.1,8.16,'steel')
     face(u,38.71,54.37,12.66,7.19,.97,-.556,'steel')
     if (j*2+k)%5 not in (0,3):
      B(u,42.82,61.85,9.23,2.09,5.63,'steel')
      B(u,43.98,61.92,7.92,.46,4.13,'ash' if (j+k)%3 else 'iron')
      if near:
       B(u+.18,44.28,61.83,6.69,.29,2.29,'iron')
       for h in (61.11,61.91,62.71):B(u,44.55,h,6.49,.38,.25,'steel',.056)
     else:
      for h in (60.22,63.8):rod((u-6.03,42.69,h),(u+6.05,42.69,h),.63,'pipe')
      if near:lamp(u-2.71,43.38,63.12,.437)
    rod((x,33.84,52.62),(x+26.16,33.84,52.62),1.048,'pipe')
    if near:
     # Handrails, gutters, repeatable access covers and steel conduit supports.
     B(cen,45.69,67.36,26.21,4.67,.783,'steel')
     B(cen,48.01,67.38,26.11,.62,.68,'skin')
     for h in (68.22,69.01):rod((x,47.94,h),(x+26.,47.94,h),.126,'bright')
     for k in range(6):B(x+k*4.33,47.88,68.05,.19,.21,1.92,'iron',.034)
     rod((x,45.58,95.23),(x+26,45.58,95.23),.289,'pipe')
     B(x,45.94,95.44,.91,1.56,3.21,'iron')
     B(cen,36.13,104.25,26.35,.75,1.47,'iron')
     for a in [1.12,12.91,24.86]:
      B(x+a,43.2,57.68,.62,2.87,3.11,'steel')
     if j%3==1:
      B(x+6.34,32,105.44,4.85,6.2,2.76,'steel')
      B(x+6.54,32,106.97,4.41,5.58,.63,'skin')
      B(x+6.34,35.06,105.97,2.1,.85,1.13,'rust')
      lamp(x+6.29,35.67,106.13,.419)
    if j%2==1:
     B(cen,46.36,93.17,3.75,1.81,1.63,'iron')
     lamp(cen,47.48,93.06,.653)
     B(cen-2.24,46.37,70.35,2.91,1.48,1.27,'iron')
     lamp(cen-2.24,47.31,70.33,.438)
    if near and j%4==0:
     # De-ice plant: winding drums with a local motor enclosure and spaced shutters.
     B(x+11.31,31.55,105.18,8.37,6.9,1.3,'steel')
     B(x+11.31,31.55,106.47,4.41,5.93,2.31,'iron')
     B(x+11.31,31.48,107.69,4.37,5.72,.54,'ash')
     for t in (-1,1):
      B(x+11.31+t*3.12,31.61,106.49,1.47,5.72,2.38,'steel')
      rod((x+11.31+t*3.12,28.51,106.92),(x+11.31+t*3.12,34.83,106.92),1.07,'ash')
      for gap in [28.4,33.9]:rod((x+11.31+t*3.12,gap,106.92),(x+11.31+t*3.12,gap+.73,106.92),1.28,'iron')
     B(x+11.22,34.55,106.67,3.45,.27,1.13,'rust')
    if near:
     for ix in (3.13,9.66,16.09,22.55):
      B(x+ix,5.72,102.72,.73,6.62,.48,'ash')
      B(x+ix,27.92,104.78,4.46,.62,.63,'bright')
     for a in range(3):
      B(x+4.355+a*8.67,43.32,91.2,8.29,2.27,1.14,'iron')
      B(x+4.355+a*8.67,44.33,91.71,8.19,.49,.51,'skin')
    if j%4==2:
     # Compression frame. Tapered shoulders key into both chords at every fourth node.
     B(x,41.47,79.18,6.35,8.1,47.86,'iron')
     B(x,45.76,80,5.89,2.58,38.49,'steel')
     B(x,47.21,81.51,3.76,1.19,23.44,'iron')
     B(x,47.94,82.02,2.97,.49,19.86,'ash')
     B(x,43.3,95.56,8.11,10.61,6.79,'steel')
     B(x,43.21,68.99,8.68,10.88,7.31,'steel')
     B(x,43.29,58.41,6.74,7.63,6.17,'steel')
     for h in (68.78,96.):
      B(x,48.6,h,7.36,.81,4.33,'skin')
      for a in (-2.31,2.31):stud(x+a,49.03,h,.703)
     for m in (-1,1):
      B(x+m*2.76,47.04,81.76,.56,1.92,22.55,'bright')
      W((x+2.03*m,43.12,90.33),(x+8.71*m,43.12,94.31),1.94,1.76,'steel')
      W((x+1.45*m,42.92,72.79),(x+8.36*m,42.92,69.8),1.73,1.44,'ash')
     B(x,34.01,104.56,6.42,8.55,3.53,'iron')
     B(x,34.01,106.37,5.73,8.32,.72,'skin')
     beacon(P(x,34.8,106.5),.624,1.62)
    elif j%2==0:
     B(x,43.1,61.24,3.12,5.91,15.89,'steel')
     B(x,45.89,62.29,2.5,.87,8.5,'iron')
     B(x,40.38,54.16,4.42,8.34,3.72,'iron')
    # Heavy diaphragms beneath the bearing pads become progressively deeper towards the tower.
    if j<6:
     low=34.7+3.83*j
     B(cen,34,51.8,26.2,10.3,5.21,'iron')
     W((x,37.13,low),(x+26,37.13,low+3.83),5.81,4.21,'steel')
     B(x,37.47,(low+53)/2,3.92,5.63,55.21-low,'steel')
     W((x,34.,low),(x+26,34.,54.9),3.56,2.69,'iron')
    if j in (12,22,30):
     for n in range(3):
      curve('Expansion jumpers',[P(x+44*t,32.45+2.57*n,53-((9.57+n*2.15)*sin(pi*t))) for t in np.linspace(0,1,23)],.586,'pipe',2)
   # Transfer bracketry under each berth cantilever.
   if (i,s) not in ((0,1),(3,-1)):
    mid=342 if i==2 and s==1 else 339+45*(i%2)
    B(mid,48,70.27,104,8.8,6.38,'iron')
    B(mid,53.66,70.1,105,4.51,2.71,'steel')
    for u in (mid-35,mid+35):
     for t in (-7.4,7.4):
      bar(P(u+t,40.88,57.88),P(u+t,101,77.06),2.66,3.17,'steel',.145,along)
      bar(P(u+t,43,57.97),P(u+t,64.93,75.38),3.76,4.17,'iron',.135,along)
      B(u+t,87.5,76.42,3.21,75,3.43,'steel')
      B(u+t,49,65.94,6.22,10.54,15.38,'steel')
      lamp(u+t,54.62,67.13,.584)
     B(u,135.91,81.91,18.51,4.11,2.76,'iron')
     for r1 in (-6.32,6.32):B(u+r1,100.42,87.34,1.22,69,.42,'ash')
    for ix in (mid-49.9,mid-22,mid+22,mid+49.9):
     B(ix,58,83.17,4.42,3.56,16.21,'steel')
     B(ix,59.91,83.1,2.81,1.1,11.93,'iron')
     lamp(ix,60.93,87.8,.415)
  group('30  /  Trussed double deck · '+str(i))
  for s in (-1,1):unit(s)
  for j in range(38):
   x=68+j*26
   block(x+13,0,102.11,26.18,9.41,.81,'dark')
   block(x+13,0,54.18,26.53,44.06,4.41,'iron')
   block(x,0,57.26,3.21,87.02,4.42,'steel')
   for sy in (-1,1):web((x,sy*36.87,53.22),(x+26,-sy*36.85,53.22),2.16,1.9,'steel')
  block(1042,0,-85,53,109,370,'stone')
  for s in (-1,1):beacon(p(1037,43.68*s,106),.72,2.2)
  for s in (-1,1):
   pts=[p(45+305*t,30*s,-72+125*(1-(1-t)**2.3)) for t in np.linspace(0,1,47)]
   curve('Compression arch · deck tie',pts,2.39,'steel',2)
   for j in (15,23,30,37):
    pt=pts[j];tube(pt,pt+Z*(53-pt.z),1.29,'iron',14)
def hub():
 group('31  /  Pier head · stepped bearing')
 drum('Substructure ring',[(31,71,27),(41,87,35),(54,110,50),(67,117,57),(74,117,57)],'iron')
 for z,b,d,m in [(38,84,2.82,'steel'),(46,99,3.05,'ash'),(53,110,2.34,'steel'),(62,116,2.44,'steel'),(68,119,3.41,'ash')]:
  drum('Thrust collar',[(z,b,b-58),(z+d,b,b-58)],m)
 for i in range(4):
  q=Quaternion(Z,i*pi/2)
  for a in range(9):
   v=q@V((59+a*7.37,-118+a*7.37,67.9))
   box(v,(2.81,4.3,14.52),'steel',q@Quaternion(Z,pi/4))
   if a%2==0:worklight(v+q@V((1.76,-1.76,1.89)),.546)
