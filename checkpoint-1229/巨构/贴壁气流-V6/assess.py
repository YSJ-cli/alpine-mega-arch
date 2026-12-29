from review import *
zones={'waist':(330,0,1030,845),'flank':(405,0,1060,900),'crown':(550,178,1300,900),'wide':(725,253,940,606),'cross':(685,225,1030,640),'valley':(360,0,662,377)}
summary={}
for k,st,n,name in shots:
 if len(sys.argv)>1 and k not in sys.argv[1:]:continue
 camera(k)
 frames=(713,752,800) if platepath(k)==V else (st+12,st+61,st+103)
 mass=[]
 for f in frames:
  draw(f)
  v=alpha()
  raw=np.load(B/f'tau-{k}-{f:04}.npy').astype('f')
  d=np.abs(raw-v)
  q=np.stack((1-np.exp(-raw),1-np.exp(-v)))
  x,y,X,Y=zones.get(k,(533,0,1067,900))
  core=q[:,y:Y,x:X]
  outer=np.concatenate((q[:,:,:470],q[:,:,1130:]),axis=2)
  def total(a):return a.sum(axis=(1,2),dtype='f8')
  mass.append([total(j) for j in [q,core,outer,outer>.025,outer<.005,q[:,:,533:1067],core>.25]]+[np.array([d.mean(),d.max()])])
  np.save(P/f'tau-{k}-{f:04}',v.astype('f2'))
  pic=Image.frombytes('RGB',(W,H),get()).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
  pic.save(P/f'look-{k}-{f:04}.jpg',quality=96,subsampling=0)
 m=np.array(mass)
 ss=m.sum(0)
 ratio=ss[:,1]/np.maximum(ss[:,0],.001)
 print(k,'total/ROI/outer/cover/clear/center/strong',ratio[:7].round(3),'center%',(ss[5]/ss[0]*100).round(1),'roi', (m[:,1,1]/m[:,1,0]).round(3),'diff',m[:,7].max(0).round(6),flush=True)
 summary[k]=dict(frames=frames,roi=[x,y,X,Y],paired=m.tolist(),ratio=ratio[:7].tolist(),center=(ss[5]/ss[0]).tolist(),max_tau_error=float(m[:,7,1].max()))
(P/'assessment.json').write_text(json.dumps(summary,indent=1))

