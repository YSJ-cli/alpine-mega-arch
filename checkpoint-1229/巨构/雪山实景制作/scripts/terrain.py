"""Bake coverage on world-space DEMs. Run plan before relief. All distances in metres."""
from core import *
from scipy.ndimage import gaussian_filter, map_coordinates,uniform_filter
from scipy.spatial import cKDTree
def sm(x,a,b):
 t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def blur(v,s):return gaussian_filter(v,s,mode='nearest',truncate=3.)
def win(v,w):return uniform_filter(v,w,mode='nearest')
def q(a):return np.round(np.percentile(a,[0,10,50,90,100]),3).tolist()
def terrain(k):
 g,old=grids(k)
 if g.ndim==2:
  d=np.load(G/(k+'_base.npz'));idx=d['idx'];w=int(max(idx[:4]))
  if len(g)%w:w-=1
  assert len(g)%w==0 and w>2,(k,w,len(g),idx)
  g=g.reshape(-1,w,3);old=old.reshape(-1,w)
 return g,old
def geom(g):
 x,y,z=g.transpose(2,0,1)
 bx,ax=np.gradient(x);by,ay=np.gradient(y);det=ax*by-bx*ay
 sign=np.sign(np.median(det));det=sign*np.maximum(det*sign,.00001)
 def grad(h):
  v,u=np.gradient(h);return (u*by-v*ay)/det,(v*ax-u*bx)/det
 def sample(h,dx,dy):
  j,i=np.indices(z.shape,dtype='f')
  return map_coordinates(h,[j+(ax*dy-ay*dx)/det,i+(by*dx-bx*dy)/det],order=1,mode='nearest')
 return grad,sample,np.sqrt(abs(det))
rng=np.random.default_rng(190379);tab=rng.standard_normal((512,512),dtype='f')
def bend(x,y):
 return map_coordinates(tab,[y,x],order=3,mode='grid-wrap')
def protections(g):
 x,y,z=g.transpose(2,0,1);base=np.array([-1233.16235,-652.89471])
 v=g[0,-1,:2]-g[0,0,:2];v/=np.linalg.norm(v);n=np.array([-v[1],v[0]])
 u=(g[0,:,:2]-base)@v;t=(g[:,0,:2]-base)@n
 route=np.load(A/'flight.npy');fx=(route[:,:2]-base)@v;fy=(route[:,:2]-base)@n;order=np.argsort(fy)
 cx=np.interp(t,fy[order],fx[order]);cz=np.interp(t,fy[order],route[order,2])
 u=u[None,:].astype('f');t=t[:,None].astype('f')
 rim=np.minimum(np.minimum(u-u.min(),u.max()-u),np.minimum(t-t.min(),t.max()-t))
 X=x+1235.31372;Y=y+654.32281;clear=np.maximum(np.maximum(-18.538-X,X-23.549),np.maximum(-20.248-Y,Y-23.549))
 sep=np.hypot(u-cx[:,None],z-cz[:,None]);r=np.hypot(x-base[0],y-base[1]);deck=sm(abs(z-406),.38,4.9)
 deck=deck+(1-deck)*sm(r,66,92)
 band=sm(clear,1.81,16)*sm(r,23.05,56)*sm(sep,23.08,53)*sm(rim,12.03,52)*deck
 line=abs(u-np.maximum(0,-t)*.105);vis=np.minimum(1,sm(line,9,36)+sm(t,0,28))
 band*=1-sm(z,401.,405.7)*(1-vis)
 nearest=cKDTree(route).query(g.reshape(-1,3),workers=1)[0].reshape(z.shape)
 band*=sm(nearest,24,57)
 protected=(clear<=1.8)|(r<=23)|(sep<=23)|(rim<=12)|(nearest<=24)
 return band.astype('f'),protected,nearest
def solve(k,stage):
 g,old=terrain(k);x,y,z=g.transpose(2,0,1);grad,sample,step=geom(g)
 log(k,g.shape,'step',q(step),'z',q(z))
 if k=='camp':return
 near=k in ('near','low')
 coarse=k in ('wall','far')
 size=np.clip(step,.16,18)
 small=blur(z,1.12 if near else .86)
 mid=blur(z,3.85 if near else 2.4)
 large=win(win(z,23 if near else 13),19 if near else 11)
 def tilt(a):
  dx,dy=grad(a)
  return np.rad2deg(np.arctan(np.hypot(dx,dy))).astype('f')
 angle=tilt(z);broad=tilt(mid)
 slope=.27*angle+.44*tilt(small)+.29*broad
 dx,dy=grad(mid);den=np.sqrt(1+dx*dx+dy*dy)
 # A positive directional derivative means ascending into the windward face.
 upwind=(.258819*dx-.965926*dy)/den
 shade=-(.34*dx+.94*dy)/den
 reach=np.clip(size*10,6,110)
 ridge=(sample(mid,-.258819*reach,.965926*reach)-mid)/reach
 below=(sample(mid,.258819*reach,-.965926*reach)-mid)/reach
 pocket=np.tanh((mid-small)/(size*1.16)+.72*(large-mid)/(size*3.0))
 shelter=np.tanh((ridge+below)*.95-.51*upwind)
 basin=np.tanh((win(z,75 if near else 39)-z)/(size*(15 if near else 10)))
 # One absolute snow-climate field. Local divides, hollow storage and a small aspect term.
 sector=4.5*bend((x+.24*y)/285,(y-.24*x)/337)+2.7*bend((x+.16*z)/98,(y+.21*z)/117)
 level=sm(z+sector*3.,-28,425)
 envelope=35.+34.*level+2.2*sm(z,420,890)
 if k=='low':envelope+=4.5+5.0*sm(pocket,-.1,.8)
 if k in ('wall','foot'):envelope-=5.8
 if k=='near':envelope+=2.2*sm(z,60,250)+4.7*sm(z,321,422)
 if k=='far':envelope+=2.4*sm(z,240,550)
 warp=bend(x/77.,y/66.)
 line=bend((.966*x+.259*y+.28*z+6.5*warp)/(18 if not coarse else 66),(.259*x-.966*y+.14*z)/(39 if not coarse else 92))
 score=envelope-slope+10.4*pocket+5.5*shelter-3.25*upwind+2.2*shade+2.5*basin+3.25*line+1.85*warp
 # A broad upper apron and one continuous exposed buttress on the approach.
 if k=='near':
  u=x+1530;v=y+650
  apron=np.exp(-((u+.29*v)/199)**2-((v-.23*u)/128)**2)
  catchment=sm(-x+.16*(y+650),1410,1580)*sm(y,-864,-644)
  score+=4.6*apron*sm(z,108,295)+23.5*catchment*sm(z+8*warp,53,203)
  score+=2.8*catchment*sm(pocket,-.45,.5)
  score-=6.3*apron*sm(-pocket,.16,.73)*sm(slope,49,70)
 if k=='low':
  score-=3.8*sm(-pocket,.05,.71)
 if coarse:score=.64*score+.36*blur(score,1.65)
 else:score=.81*score+.19*blur(score,1.23)
 coverage=sm(score,-10.5,10.5)
 if k in sides:
  coverage=sm(score*.91+(old-.52)*3.,-11.5,11.5)
 coverage=coverage.astype('f')
 if stage=='plan':
  np.save(G/(k+'_cover.npy'),coverage)
 else:
  check=np.load(G/(k+'_cover.npy'));assert np.max(abs(check-coverage))<1.e-5
 delta=np.zeros_like(z);depth=np.clip((.18+1.12*level+.53*pocket+.44*shelter-.18*upwind)*sm(score,-8.,17.),0,2.7)
 if stage=='relief' and near:
  weight=np.ones_like(z)
  if k=='near':
   weight,guard,dist=protections(g)
  else:weight=sm(z,6,58)
  # Rounded deposition profile bridges small cracks but cannot excavate rock.
  filled=np.maximum(0,.79*(small-z)+.32*(mid-small))
  store=np.minimum(filled,2.12)*sm(score,-6,13)
  fall=sm(score,-10.,6.)
  layer=depth+.92*store
  layer=.51*layer+.49*blur(layer,1.46)
  edge=sm(blur(coverage,2.3)-coverage,.025,.36)
  cap=sm(shelter,-.49,.61)*sm(-pocket,-.42,.22)*sm(line,-.82,.45)
  layer+=.65*edge*cap
  delta=weight*(.36+.64*fall)*layer*(.58 if k=='low' else 1.)
  delta=np.maximum(0,np.minimum(delta,3.75))
  if k=='near':
   assert (delta[guard]==0).all()
   post=g.copy();post[:,:,2]+=delta
   flight=np.load(A/'flight.npy')
   v=cKDTree(flight).query(post.reshape(-1,3),workers=1)[0].reshape(z.shape)
   save(G/'guard.json',dict(locked=int(guard.sum()),vertices=int(z.size),max_change_locked=float(delta[guard].max()),before_min=float(dist.min()),after_min=float(v.min()),min_modified=float(v[delta>0].min())))
  depth=delta.copy()
 if stage=='relief':
  scree=(1-coverage)*sm(pocket+.54*basin,-.26,.46)*sm(slope,12,30)*(1-sm(slope,44,56))*(1-sm(z,182,353))
  ice=sm(upwind,.08,.57)*sm(-pocket,.02,.58)*sm(coverage,.05,.55)*(1-sm(depth,.45,1.4))*sm(line+.4*warp,-.67,.51)
  pack=coverage*sm(depth,.06,1.15)*sm(level+.34*shelter,.22,.85)
  np.savez(G/(k+'_pack.npz'),depth=depth.astype('f'),delta=delta.astype('f'),scree=scree.astype('f'),ice=ice.astype('f'),pack=pack.astype('f'))
 log(k,'mask',q(coverage),'depth',q(depth),'lift',q(delta),'lifted',int(np.count_nonzero(delta>.01)))
 bins=[]
 for a,b in [(20,40),(40,50),(50,60),(60,70),(70,82)]:
  for c,d in [(40,150),(150,285),(285,470),(470,1200)]:
   box=(z>=c)&(z<d)&(angle>=a)&(angle<b)
   if not box.any():continue
   vals=coverage[box];bins.append([a,b,c,d,len(vals),round(float(vals.mean()),4),int((vals>.5).sum()),round(float(depth[box].mean()),3)])
 save(G/(k+'_stats.json'),bins)
 if near:
  log(k,'slope 50-60',[r for r in bins if r[0]==50])
  np.savez(G/(k+'_diag.npz'),slope=angle,score=score,lee=shelter,pocket=pocket)
if __name__=='__main__':
 for item in sys.argv[2:]:solve(item,sys.argv[1])
