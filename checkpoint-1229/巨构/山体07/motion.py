from pathlib import Path
import json,numpy as np,math
from PIL import Image,ImageFont,ImageDraw
r=Path(__file__).parent
cam=json.loads((r/'速度复核.json').read_text('utf8'))['210'];W,H=1500,650;S=2;night='#0a1623';white='#f1f7fd';cy='#65dded';gold='#ffbd71';mut='#a0b5c8';orange='#ff956e'
im=Image.new('RGB',(W*S,H*S),night);g=ImageDraw.Draw(im,'RGBA')
exec((r/'plan.py').read_text('utf-8-sig').split('def px')[1].split('cy=')[0].join(('def px','')))
label(50,57,'02   /   迎面风为什么拍成横雪',white,32,True);label(1450,56,'第 210 帧     ·     俯视图',mut,21,False,'rm');line([(0,107),(W,107)],'#365163');line([(706,107),(706,535)],'#365163')
label(50,158,'站在桥上看',white,24,True);label(756,158,'跟着摄影机看',white,24,True)
for x in (340,1195):
 line([(x,215),(x,472)],'#708ea5',2);line([(x-97,218),(x,462),(x+97,218)],'#385066',2);label(x,202,'镜头前方',mut,16,False,'mm');dot((x,462),15,cy);dot((x,462),8,night)
# Wind axis versus the reverse of the camera direction in the horizontal plane.
ang=math.radians(cam['main_angle']);start=(340-218*math.tan(ang),225);arrow(start,(336,439),gold,5,22);label(166,292,'主风向',gold,23,True);label(166,332,'与迎面方向',mut,18);label(166,363,'只差 12.8°',gold,20,True)
arrow((362,462),(625,462),cy,5,21);label(489,393,'相机向右横移',cy,20,True,'mm');label(489,429,'110.6 m/s',cy,23,True,'mm');label(340,505,'02 机位',white,17,True,'mm')
side,up,front=cam['relative'];u=3.40;xx=1195+side*u;yy=269+front*u;line([(1195,269),(1195,yy),(xx,yy)],'#597487',2);arrow((1195,269),(xx,269),cy,3,15);arrow((xx,269),(xx,yy),gold,3,15);arrow((1195,269),(xx,yy),orange,5,23);dot((1195,269),6,white);label(1020,236,'向左约 102 m/s',cy,21,True,'mm');label(1220,322,'迎面约 29 m/s',gold,20,True);label(937,407,'近处雪花的相对运动',orange,21,True,'mm');label(1195,505,'02 机位',white,17,True,'mm')
box(0,543,W,H,'#102234');label(50,579,'世界主风与桥身呈 75°。右图取主流速度估算，近景横移占主导，远景还会受到镜头转动和距离影响。',white,20);label(50,616,'方向按机位对齐，镜头朝上。图中只画水平运动，未画沉降和局部乱流。',mut,17)
im.resize((W,H),Image.Resampling.LANCZOS).save(r/'02相对风.jpg',quality=94)
