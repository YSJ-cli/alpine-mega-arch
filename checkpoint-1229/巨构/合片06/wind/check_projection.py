"""Measure screen-right using unoccluded landmarks and the same orthographic model as viewer/air.js."""
from pathlib import Path
import json, math
import numpy as np
import cv2
w=Path(__file__).resolve().parent
p=w.parents[1]/'贴壁气流-5857916'
a=json.loads((p/'scene-air.json').read_text(encoding='utf8'))
viewer=json.JSONDecoder().raw_decode((p/'viewer/model.js').read_text(encoding='utf8').split('const AIR=',1)[1])[0]
assert viewer==a==json.loads((p/'kit-air.json').read_text(encoding='utf8'))
im=cv2.imdecode(np.fromfile(w/'用户风向.png',dtype=np.uint8),cv2.IMREAD_COLOR)[:,:,::-1].astype(float)
assert im.shape[:2]==(835,1601)
# Identify the nearest circle of each expected colour, by the centroids from the screenshot.
anchors={8:(717,695),9:(866,132),18:(796,461),21:(764,548),1:(751,545),2:(769,514),3:(776,459),4:(773,428),5:(802,361),6:(814,307),7:(828,278),19:(842,433),20:(849,352)}
colors={'拱肋':(120,231,247),'承台':(184,233,145)}
xy=[];xyz=[]
for i,(x,y) in anchors.items():
    it=a['items'][i-1];xyz.append(it['xyz']);r=7
    cut=im[y-r:y+r+1,x-r:x+r+1]; mask=np.linalg.norm(cut-colors[it['region']],axis=2)<48
    _,_,stats,centroids=cv2.connectedComponentsWithStats(mask.astype('uint8'))
    dist=np.linalg.norm(centroids[1:]-[r,r],axis=1);j=1+int(np.argmin(dist))
    assert stats[j,4]>=12 and min(dist)<2
    xy.append(tuple(centroids[j]+[x-r,y-r]))
xy=np.array(xy);xyz=np.array(xyz,dtype=float)
# Fit x = tx + a*X + b*Y, y = ty + (b*X-a*Y)*sin(pitch) - scale*Z*cos(pitch).
A=np.stack((np.ones(len(xy)),*xyz[:,:2].T),axis=1)
tx,a1,b1=np.linalg.lstsq(A,xy[:,0],rcond=None)[0]
scale=np.hypot(a1,b1);yaw=math.atan2(b1,a1)
hterm=b1*xyz[:,0]-a1*xyz[:,1];zterm=-scale*xyz[:,2]
B=np.stack((np.ones(len(xy)),hterm,zterm),axis=1)
ty,sp,cp=np.linalg.lstsq(B,xy[:,1],rcond=None)[0]
# Refine with the unit-length sine/cosine constraint.
pitch=math.atan2(sp,max(0,cp))
def project(par,points=xyz):
    yaw,pitch,scale,tx,ty=par
    cs,sn=math.cos(yaw),math.sin(yaw)
    X=np.array([cs,sn,0]);Y=np.array([-sn*math.sin(pitch),cs*math.sin(pitch),math.cos(pitch)])
    return np.stack((tx+scale*(points@X),ty-scale*(points@Y)),axis=1)
par=np.array([yaw,pitch,scale,tx,ty]);eps=1e-6
for step in range(10):
    uv=project(par);jac=np.array([((project(par+q*eps)-uv)/eps).ravel() for q in np.eye(5)]).T
    par+=np.linalg.lstsq(jac,(xy-uv).ravel(),rcond=None)[0];par[1]=min(math.pi/2,par[1])
yaw,pitch,scale,tx,ty=par
err=np.linalg.norm(project(par)-xy,axis=1);axis=json.loads((w/'axis.json').read_text('utf8'))['axis']
def offset(v):return ((project(par,np.array([v]))[0]-[tx,ty])/scale).tolist()
red=(im[:,:,0]>210)&(im[:,:,1]<120)&(im[:,:,2]<120)
n,labels,stats,centers=cv2.connectedComponentsWithStats(red.astype('uint8'))
vec=[]
for i,(x,y,width,height,area) in enumerate(stats):
    if not i or width<250:continue
    yy,xx=np.where(labels==i);m=xx<xx.max()-20
    slope=np.polyfit(xx[m],yy[m],1)[0];vec.append(math.degrees(math.atan(slope)))
assert len(vec)==4 and max(err)<1.6 and offset(axis)[0]>.99 and -80<math.degrees(yaw)<-70
result=dict(source='贴壁气流-5857916/viewer/air.js, model.js, scene-air.json, kit-air.json',source_tables_match=True,screen_right_world=[math.cos(yaw),math.sin(yaw),0],yaw_deg=math.degrees(yaw),pitch_deg=math.degrees(pitch),pixels_per_m=scale,translation_px=[tx,ty],ids=list(anchors),centroids_px=xy.tolist(),point_error_px=err.tolist(),max_error_px=float(max(err)),rms_error_px=float(np.sqrt(np.mean(err**2))),axes_screen_xy_down={'+X':offset([1,0,0]),'+Y':offset([0,1,0]),'wind':offset(axis)},arrow_shaft_slopes_screen_deg_down=vec,wind_screen_deg_down=math.degrees(math.atan2(*offset(axis)[::-1])))
print('projection',result['yaw_deg'],result['pitch_deg'],result['max_error_px'],result['wind_screen_deg_down'],vec)
(w/'projection.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
