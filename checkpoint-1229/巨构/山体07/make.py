from alpine import *
# S02 only, a single continuous variable-spacing surface from the horizon to the summit
params={'angle':75,'cx':-662,'cy':2450,'top':609,'scale':.516,'hs':.477}
def axes(x):return np.unique(np.concatenate(x)).astype('f')
xx=axes([ax[::6],ax[-1:],np.arange(-3400,-1700,30),np.arange(-1700,-1230,5),np.arange(-1230,1011,1.78),np.arange(1011,1651,5),np.arange(1651,3301,30)])
yy=axes([ax[::6],ax[-1:],np.arange(700,1190,6),np.arange(1190,2680,1.78),np.arange(2680,3351,6),np.arange(3351,5011,32)])
def dedup(x):
 keep=[x[0]]
 for a in x[1:]:
  if a-keep[-1]>1.05:keep.append(a)
 return np.array(keep,'f')
xx,yy=map(dedup,(xx,yy));x,y=np.meshgrid(xx,yy);print('grid',x.shape,flush=True)
def crater(x,y):
 z=alp(x,y,**params);originalz=original(x,y)
 # Preserve the valley and open up the secondary saddle on the right.
 z=np.maximum(z,originalz-215)
 # Emphasize real ledges and jointing lost to raster resampling. No random displacement of the ridge.
 detail=z-cv2.GaussianBlur(z,(0,0),2.15);wide=z-cv2.GaussianBlur(z,(0,0),7.0)
 mask=smooth((y-1210)/190)*smooth((2980-y)/420)*smooth((1430-abs(x))/230)
 z=z+mask*(.32*np.clip(detail,-4.,4.)+.17*np.clip(wide,-8.,8.))
 return z.astype('f')
def attrs(x,y,z):
 vy,vx=np.gradient(z,y[:,0],x[0,:]);g=cv2.GaussianBlur(z,(0,0),2.2);b=cv2.GaussianBlur(z,(0,0),10.0);dy,dx=np.gradient(g,y[:,0],x[0,:]);fz=1./np.sqrt(1+vx*vx+vy*vy);uz=1./np.sqrt(1+dx*dx+dy*dy)
 pocket=np.clip((g-z)*.045,-.125,.145)+np.clip((b-z)*.009,-.105,.115)
 lee=np.clip((.259*dx-.966*dy)*uz,-.8,.8)*.055
 store=np.clip(.69*fz+.31*uz+pocket+np.clip((z-320)*.00024,-.084,.089)-lee,0,1)
 occl=np.clip(1+np.clip((z-g)*.046,-.21,.115)+np.clip((z-b)*.011,-.20,.1),.55,1.19)
 return store.astype('f'),occl.astype('f')
z=crater(x,y);u,h=attrs(x,y,z)
for name,grid0 in [('dem',np.stack((x,y,z),axis=-1)),('lower',np.load(r/'north.npy'))]:
 if name=="lower" and abs(grid0[0,1,0]-grid0[0,0,0])<.01: grid0=grid0.transpose((1,0,2)).copy()
 if name=="lower" and grid0[0,1,0]<grid0[0,0,0]:grid0=grid0[:,::-1,:].copy()
 if name=="lower" and grid0[1,0,1]<grid0[0,0,1]:grid0=grid0[::-1].copy()
 u,h=attrs(*grid0.transpose(2,0,1)); assert np.isfinite(u).all() and np.isfinite(h).all();np.savez(r/(name+'.npz'),xyz=grid0,snow=u,ao=h)
print('outputs',params,flush=True);(r/'alignment.json').write_text(json.dumps(params));print(np.percentile(z[(abs(x+600)<600)&(y>1800)&(y<2700)],[1,25,50,95,100]))

