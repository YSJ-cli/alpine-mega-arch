import numpy as np, cv2, json, math
from pathlib import Path
cv2.setNumThreads(1)
base=Path(__file__).resolve().parents[2]
out=Path(__file__).resolve().parent
r=base/'山体07'
cam=json.loads((r/'cam03.json').read_text('utf8'))
a=cam['420']; p=np.array(a['eye']); f=2560*17.8/36
fw=np.array([.8547031879425049,.5133839845657349,-.07693891227245331]); fw/=np.linalg.norm(fw)
h=np.array([-1233.16235,-652.89471,407.81418])-p; t=h/(h@fw)-fw
u,v=a['uv'];x=(u-.5)*2560/f;y=(.5-v)*1440/f
right=(x*t+y*np.cross(fw,t))/(x*x+y*y);right/=np.linalg.norm(right);up=np.cross(right,fw)
grid=np.array([list(s) for s in a['grid']]);iy,ix=np.where(grid=='T');V=fw+((ix-15.5)*80/f)[:,None]*right+((8.5-iy)*80/f)[:,None]*up;V/=np.linalg.norm(V,axis=1)[:,None]
g=np.load(r/'traverse.npy',mmap_mode='r');o=g[0,0,:2].astype(float);vx,vy=g[0,-1,:2]-o,g[-1,0,:2]-o;vx/=np.linalg.norm(vx);vy/=np.linalg.norm(vy);xx=(g[0,:,:2]-o)@vx;yy=(g[:,0,:2]-o)@vy
D=np.arange(140.,670.,.2);j=p[:2]-o;X=j@vx+(V[:,:2]@vx)[:,None]*D;Y=j@vy+(V[:,:2]@vy)[:,None]*D
I=np.searchsorted(xx,X)-1;J=np.searchsorted(yy,Y)-1;ok=(I>=0)&(I<len(xx)-1)&(J>=0)&(J<len(yy)-1);I=np.clip(I,0,len(xx)-2);J=np.clip(J,0,len(yy)-2)
dx=np.diff(xx)[I];dy=np.diff(yy)[J];u=(X-xx[I])/dx;v=(Y-yy[J])/dy;Z=g[:,:,2];height=95+(1-u)*(1-v)*Z[J,I]+u*(1-v)*Z[J,I+1]+(1-u)*v*Z[J+1,I]+u*v*Z[J+1,I+1];hit=ok&(height>=p[2]+V[:,2,None]*D);k=np.argmax(hit,axis=1);rows=np.where(hit.any(axis=1))[0];ind=(rows,k[rows]);px=np.maximum(dx[ind],dy[ind])*f/D[k[rows]]
print('420 T matched',len(rows),'of',len(ix),'range',np.percentile(D[k[rows]],[0,50,95]),'grid',np.percentile(dx[ind],[0,50,95]),np.percentile(dy[ind],[0,50,95]),'coarse',int(sum(np.maximum(dx[ind],dy[ind])>5)),'px',np.percentile(px,[10,50,90]))
print('front',fw,'R',right,'U',up)
with (out/'T420.csv').open('w',encoding='utf8') as file:
 print('u_px,v_px,d_m,world_x,world_y,world_z,cell_x_m,cell_y_m,nominal_max_step_px',file=file)
 for z,i in enumerate(rows):
  dist=D[k[i]];print(','.join('%.3f'%b for b in ((ix[i]+.5)*80,(iy[i]+.5)*80,dist,*(p+V[i]*dist),dx[i,k[i]],dy[i,k[i]],px[z])),file=file)
# Coordinates are in the original 896x504 inspection thumbnails, converted to native frame size below.
boxes={313:{'S-left':(22,56,133,176),'T':(132,260,285,313),'C':(18,362,162,464),'S-right':(707,390,814,447)},420:{'T':(38,211,301,353),'S-right':(770,383,870,435)},528:{'S-left':(7,433,128,493)},1723:{'S-left':(22,56,133,176),'T':(132,260,285,313),'C':(18,362,162,464),'S-right':(707,390,814,447)},1486:{'left':(68,322,189,341),'right':(667,306,804,334)}}
with (out/'roi.csv').open('w',encoding='utf8') as file:
 print('frame,region,x0,y0,x1_exclusive,y1_exclusive,native_width,median_gray,P90_abs_DoG_1_4,P90_abs_DoG_4_12',file=file)
 for frame,rects in boxes.items():
  path=base/'正片审看-5857916'/'film'/({313:'07',420:'08',528:'09'}.get(frame,'')+'.jpg') if frame<600 else base/'合片06'/'final'/(str(frame)+'.jpg');g=cv2.imdecode(np.fromfile(path,np.uint8),0).astype(np.float32);w=g.shape[1];b=[cv2.GaussianBlur(g,(0,0),s*w/2560) for s in [1,4,12]]
  for name,box in rects.items():
   x,y,x1,y1=[round(a*w/896) for a in box];sl=np.s_[y:y1,x:x1];row=(frame,name,x,y,x1,y1,w,float(np.median(g[sl])),*[round(float(np.percentile(abs(hi[sl]-lo[sl]),90)),2) for hi,lo in zip(b,b[1:])]);print(*row,sep=',',file=file);print(*row)
  del g,b

# Estimate S/N skyline only. No roll stored in 06, so model zero roll for this view.
p=np.array([-405.4697570800781,-19.733243942260742,105.85713958740234]);fw=np.array([.9651502966880798,.1688394546508789,.1999460905790329]);rt=np.cross(fw,[0,0,1]);rt/=np.linalg.norm(rt);up=np.cross(rt,fw);f=640/np.tan(1.4150513410568237/2)
with (out/'skyline1486.csv').open('w',encoding='utf8') as file:
 print('candidate,screen_x_1280,top_y_720,d_m,world_x,world_y,world_z',file=file)
 for n in ['xyz','north']:
  mesh=np.load(r/(n+'.npy'),mmap_mode='r');rows=[]
  for i in range(0,len(mesh),60):
   q=mesh[i:i+60].reshape(-1,3)-p;q=q[(q@fw)>100];w=q@fw;U=640+f*(q@rt)/w;V=360-f*(q@up)/w;sel=(U>=0)&(U<1280)&(V>=0)&(V<720)
   rows.append(np.column_stack([U[sel],V[sel],np.linalg.norm(q[sel],axis=1),q[sel]+p]))
  z=np.concatenate(rows);tops=[]
  for b in range(0,1280,16):
   pts=z[(z[:,0]>=b)&(z[:,0]<b+16)]
   if len(pts):
    peak=pts[pts[:,1].argmin()];print(n+','+','.join('%.2f'%x for x in peak),file=file);tops.append(peak)
  for a,b in [(97,270),(953,1149)]:
   peaks=np.array([q for q in tops if a<=q[0]<b]);print(n,a,b,len(peaks),np.round(np.percentile(peaks[:,1:3],[0,50,100],axis=0),1).tolist() if len(peaks) else '-')
