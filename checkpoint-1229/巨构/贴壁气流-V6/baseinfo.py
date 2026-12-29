from review import *
for k,frame in [('flank',752),('valley',797),('convoy',752),('explorer',87),('waist',752)]:
 camera(k)
 orig=np.load(B/f'tau-{k}-{frame:04}.npy')
 for step in [1.,1.1,1.15,1.2,1.25,1.3,1.35,1.4,1.45,1.5,1.55,1.6,1.65,1.7,1.75,1.8,2.,2.2,2.5,3.]:
  program['spacing'].value=step
  draw(frame);diff=abs(orig.astype('f')-alpha())
  print(step,'%.3e'%diff.mean(),end=' ')
  if np.array_equal(orig,alpha().astype('f2')):print('exact');break
 print(k,flush=True)
 if k not in ['convoy','explorer','flank']:continue
 for e in items[:48]:
  camera(k,lambda i:i==e);draw(frame)
  a=alpha()
  if a.max()>.0001:
   y,x=np.where(a>.0001)
   print(e['no'],round(a.sum(),1),round(a.max(),4),[x.min().item(),x.max().item(),y.min().item(),y.max().item()])

