from pathlib import Path
import json,math,numpy as np,cv2
from PIL import Image, ImageDraw,ImageFont
r=Path(__file__).parent
cam={c['f']:c for c in json.loads((r/'cam.json').read_text('utf8'))}
S=2;W=1580;H=964; ox,oy,k=746,529,.384
q=np.load(r/'xyz.npy');axis=q[0,:,0];X,Y=np.meshgrid(np.interp((np.arange(W*S)/S-ox)/k,axis,np.arange(1007)),np.interp((oy-np.arange(H*S)/S)/k,axis,np.arange(1007)))
z=cv2.remap(q[:,:,2].copy(),X.astype('f'),Y.astype('f'),cv2.INTER_CUBIC);vy,vx=np.gradient(z);L=np.clip(.5+.32*vx+.27*vy,.05,1);val=(.16+.84*np.clip((z+200)/680,0,1))*L*34+(np.mod(z,55)<1)*5
im=Image.fromarray((np.array([12,25,39])+val[:,:,None]*[.74,1.03,1.25]).astype('uint8'));g=ImageDraw.Draw(im,'RGBA')
def pt(x,y,*a):return (ox+k*x,oy-k*y)
def px(p):return tuple(round(c*S) for c in p)
def line(pts,c,w=1):g.line(list(map(px,pts)),c,width=round(w*S),joint='curve')
def dot(p,r,c):g.ellipse([px((p[0]-r,p[1]-r)),px((p[0]+r,p[1]+r))],fill=c)
def box(x,y,u,v,c,rad=0):g.rounded_rectangle([px((x,y)),px((u,v))],radius=rad*S,fill=c)
def label(x,y,t,c='#e1ecf4',n=20,b=False,anchor='lm'):g.text(px((x,y)),t,fill=c,font=ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n*S),anchor=anchor)
def arrow(p,e,c,w=3,m=14):
 line([p,e],c,w);ang=math.atan2(e[1]-p[1],e[0]-p[0]);g.polygon([px(e)]+[px((e[0]-m*math.cos(ang+d),e[1]-m*math.sin(ang+d))) for d in [-.44,.44]],c)
cy='#65dded';gold='#ffbd71';mut='#94afc1';night='#0a1623';white='#f0f7ff'
for n in range(-2000,1601,200):
 line([pt(n,-1300),pt(n,1300)],(157,207,220,21));line([pt(-2000,n),pt(1000,n)],(157,207,220,21))
for f,col,fill,dist in [(1,gold,(255,178,78,32),1560),(210,cy,(60,228,255,35),1370)]:
 c=cam[f];p=pt(*c['p']);x,y,z=c['p'];ends=[]
 for l in [0,3]:
  a,b,_=np.mean(c['frame'][l-1:l+1] if l else c['frame'][:2],axis=0);t=dist/math.hypot(a,b);ends.append(pt(x+t*a,y+t*b))
 g.polygon(list(map(px,[p,*ends])),fill);line([ends[0],p,ends[1]],(*bytes.fromhex(col[1:]),110),1.5)
for a,b in [((-980,0),(980,0)),((0,-760),(0,760))]:
 line([pt(*a),pt(*b)],'#40586c',26);line([pt(*a),pt(*b)],'#7791a3',20);line([pt(*a),pt(*b)],'#344e61',16);line([pt(*a),pt(*b)],'#a0b3bf',1)
for i in [-1,1]:
 for j in [-1,1]:
  line([pt(53*i,32*j),pt(320*i,32*j),pt(850*i,21*j)],'#9cb2bd',2); line([pt(32*i,41*j),pt(32*i,600*j)],'#9cb2bd',1)
  for m in [410,625]:line([pt(m*i,-61),pt(m*i,61)],'#617789',6)
box(715,498,777,560,'#adbfca',5);box(720,503,772,555,'#274054',3);box(728,511,764,547,'#5e778b',2)
for f,col,dist in [(1,gold,1500),(210,cy,1300)]:
 c=cam[f];x,y,z=c['p'];a,b,h=c['d'];p=pt(x,y);e=pt(x+a*dist,y+b*dist);arrow(p,e,col,3,20);dot(p,16,night);dot(p,10,col);dot(p,4,night)
line([pt(*cam[f]['p']) for f in [181,193,210,228,240]],cy,3)
for f in [181,240]:dot(pt(*cam[f]['p']),3,cy)
label(786,481,'主塔',white,22,True);label(465,493,'西跨',mut,18);label(960,493,'东跨',mut,18);label(422,430,'桥身纵轴   +X  →',mut,17);label(714,146,'02 远山方向',cy,20,True,'mm'); label(777,318,'北引桥',mut,17)
line([(265,792),(224,833),(95,833)],gold,2);label(94,865,'01   营地越肩',gold,24,True);line([(746,682),(782,719),(940,719)],cy,2);label(791,749,'02   主塔南侧',cy,24,True)
arrow((78,264),(78,195),white,2,15);label(78,169,'北  +Y',white,17,True,'mm');line([(883,893),(1075,893)],mut,2);line([(883,885),(883,897)],mut,2);line([(1075,885),(1075,897)],mut,2);label(979,868,'500 m',mut,16,False,'mm')
box(0,0,W,110,night);box(1127,110,W,H,'#102234');line([(0,110),(W,110)],'#345068');label(48,56,'雪线巨拱    /    摄影机位置',white,32,True);label(1082,59,'俯视图     ·     北向上',mut,19,False,'rm'); label(1167,56,'场景坐标    /    单位为米',mut,20)
for y,f,col,name,info,info2 in [(163,1,gold,'01    正片首镜','距人物约 2.4 米，越肩向东北','向左摇摄，焦距 38 → 52 mm'),(489,210,cy,'02    上轮第一张','距主塔南侧锚点约 348 米','朝北偏西 2.2°，焦距 48 mm')]:
 c=cam[f];label(1167,y,name,col,27,True);label(1167,y+53,'第 %d 帧'%f,mut,20);label(1167,y+106,info,white,20);label(1167,y+144,info2,white,20);label(1167,y+201,'X   %.1f      Y   %.1f'%tuple(c['p'][:2]),mut,19);label(1167,y+239,'Z   %.1f'%c['p'][2],mut,19);line([(1167,y+282),(1534,y+282)],'#395064')
label(1167,830,'实线箭头为光轴的水平投影',white,18);label(1167,870,'扇形表示视野，桥体轮廓为示意',mut,18);label(1167,908,'地形与机位取自联合 06 工程',mut,18)
im.resize((W,H),Image.Resampling.LANCZOS).save(r/'机位.jpg',quality=94)

