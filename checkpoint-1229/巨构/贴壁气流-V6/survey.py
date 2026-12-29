from review import *
for k,st,_,_ in shots:
 f=752 if platepath(k)==V else st+61
 camera(k)
 draw(f)
 a=alpha()
 b=np.load(B/f'tau-{k}-{f:04}.npy').astype('f')
 print(k, 'V5 diff',abs(a-b).mean(),abs(a-b).max(),float(a.mean()),float(b.mean()))
 show=[]
 for n,match in [('tower',lambda e:e['group'] in (1,2)),('near arch',lambda e:e['no'] in (12,14,15,16)),('table',lambda e:e['group']==3)]:
  camera(k,match);draw(f)
  v=alpha();mass=((1-np.exp(-a))-(1-np.exp(-np.maximum(a-v,0)))).sum()
  print(n,round(v.max(),3), round(mass/(1-np.exp(-a)).sum(),4), end=' | ')
  if n=='tower' and v.max()>.0:
   for vec in (v.sum(0),v.sum(1)):
    print(np.searchsorted(vec.cumsum(),vec.sum()*np.array([.01,.05,.95,.99])), end=' ')
 print(flush=True)

