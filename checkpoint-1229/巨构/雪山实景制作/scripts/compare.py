from core import *
from PIL import Image,ImageDraw,ImageFont
def font(size):
 return ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',size)
def pair(frame,tag):
 data=[I/f'{v}_{frame}_{tag}.png' for v in ['09B','10A']]
 if not all(p.exists() and p.with_suffix('.json').exists() for p in data):return
 rec=[json.loads(p.with_suffix('.json').read_text(encoding='utf8')) for p in data]
 for key in ['frame','width','height','samples','shutter','camera','eye']:assert rec[0][key]==rec[1][key],key
 a=rec[0];ims=[Image.open(p).convert('RGB') for p in data];w,h=ims[0].size
 title={'mask':'遮罩','all':'全山遮罩','beauty':'成图','side':'雪唇侧视','local':'近坡材质','section':'厚度剖面'}[tag]
 board=Image.new('RGB',(w*2+6,h+126),'#111922');t=ImageDraw.Draw(board)
 for i,im in enumerate(ims):
  x=i*(w+6);board.paste(im,(x,66))
  t.text((x+22,13),['09B    /    高低雪线','10A    /    风积雪'][i],fill=['#D6E1EF','#95E6DA'][i],font=font(26))
  t.text((x+w-26,18),f'{frame:04d}     {title}',font=font(21),fill='#DFE8EE',anchor='rt')
 s=f"Cycles CPU    {w} × {h}    {a['samples']} spp    快门 {a['shutter']:.2f} 帧    {a['camera']}"
 t.text((21,h+81),s,fill='#A8BDCD',font=font(19))
 desc={'mask':'近坡与低脊  /  白雪、黑岩，蓝灰为排除区','all':'全山  /  白雪、黑岩，蓝灰为排除区','beauty':'同机位  /  原光照与云海','side':'独立检查视角','local':'局部地形  /  原光照与云核','section':'独立剖面'}[tag]
 t.text((w*2-18,h+81),desc,font=font(19),fill='#D5E2E6',anchor='rt')
 dest=P/f'{frame}_{title}.jpg';board.save(dest,quality=96,subsampling=0)
 log(dest,board.size)
 if tag in ['mask','all']:
  for im in ims:
   v=np.array(im,dtype='f')[:,:,0];log('snow',np.mean(v>185),'rock',np.mean(v<64),'bg',np.median(v))
   for box in ([(.04,.71,.233,.94),(.22,.40,.38,.625)] if frame==313 else [(.02,.26,.39,.51),(.01,.51,.48,.75),(.02,.75,.49,.98)]):
    x,y,u,l=np.array([w,h,w,h])*box;vv=v[int(y):int(l),int(x):int(u)]
    log(box,float((vv>185).mean()),float((vv<64).mean()))
if __name__=='__main__':
 for tag in sys.argv[1:]:
  for f in frames:pair(f,tag)
