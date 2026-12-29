import json,math
from pathlib import Path
P=Path(__file__).resolve().parent
A=P.parent/'贴壁气流-V6'/'二调'
V=P.parent/'贴壁气流-V4'
B=P.parent/'贴壁气流-V5'
DST=Path('D:/巨构查阅/贴壁气流-V7-5857916')
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
items=read((P if (P/'domains.json').exists() else A)/'domains.json')
gust=read(V/'calibration.json')['gust']
assert read(V/'axis.json')['axis']==read(P.parent/'合片06/wind/axis.json')['axis']
root='SL_AIR_07 | 横风 · 贴壁雪雾'
kit='雪线巨拱_雪雾V7_可追加.blend'
full='雪线巨拱_贴壁雪雾V7.blend'
part=['拱肋','塔腰','塔冠','承台']
shots=[('arch',691,150,'斜掠拱肋'),('waist',715,165,'双侧分流'),('flank',698,150,'侧看塔腰'),('crown',697,150,'塔冠上下'),('table',741,120,'承台'),('cross',714,150,'横风俯视'),('wide',707,150,'全桥')]
shots.extend([('water',699,135,'掠水低雾'),('valley',736,120,'山谷与前山'),('convoy',691,120,'桥面车队'),('camp',1,135,'营地两车'),('explorer',26,135,'探险者')])
part+=['低空水雾','山谷','山脊','桥面车队','营地车辆','探险者','南北引桥','桥间散雾','外移雾带','横风散片','近景保留']
gain=[.057,.066,.059,.138,.023,.010,.034,.132,.25,.135,.078,.010,1.,1.,1.]
fog=.50
ice=[.68*1.15,.855*1.15,1.15]
def smooth(x):
 x=max(0,min(x,1));return x*x*(3-2*x)
def clock(f):
 t=(f-1)/30
 cyc=math.floor(t/6)
 integral=cyc*.116*16/3+sum(smooth((t-6*cyc-c+.116)/.232)*.116*4/3 for c in gust)
 return t,6*(t+integral*15/31)
def factor(e):
 if 'gain6' in e:return e['gain6']
 return gain[e['group']]*e['strength']*(1.082 if e['group']<4 else 1.)
def platepath(k):return V if (V/(k+'.json')).exists() else B
def shot(k):return read(platepath(k)/(k+'.json'))



def protected(eye):
 x,y,z=eye
 camp=math.dist(eye,[-1240.,-653.,407.])
 lane=math.dist(eye,[min(-120.,max(-850.,x)),-12.,104.])
 return 1-min(smooth((camp-50.)/55.),smooth((lane-18.)/32.))
