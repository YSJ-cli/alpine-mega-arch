"""A controlled illustration with one V6B source, the same instant, view and exposure in all six cells."""
from review import *
from sync import font,digits,paper,muted,accent,bg
from PIL import ImageDraw
e=next(x for x in items if x['no']==50)
assert e['group']==2
lx,ly=1100,462
fragment=fs[:fs.index(' vec3 eyeDir=')]+"""
 vec3 r=normalize(vec3(.000001,.819152,.573576));
 vec3 cameraPoint=vec3(origin.w*.5,3.,16.)+vec3(1.,0.,0.)*(screen.x-.5)*257.
     +vec3(0.,-r.z,r.y)*(screen.y-.5)*107.94 - r*260.;
"""+fs[fs.index(' vec3 a=(vec3'):].replace('origin.xyz','cameraPoint').replace('textureLod(depthTex,screen,0.).r*length(eyeDir)','5000.')
pr=ctx.program(vertex_shader=vs,fragment_shader=fragment)
bb=ctx.buffer(reserve=112)
va=ctx.vertex_array(pr,[(bb,'4f 4f 4f 4f 4f 4f 4f /i','rect','eye_len','rot_rad','bounds','look','seed_size','tuning')])
pr['res'].value=lx,ly
pr['eddies'].value=5;noise.use(5);look.use(4);pr['path'].value=4
pr['ds'].value=fog
pr['spacing'].value=.58
tt,ad=clock(752);pr['t'].value=tt;pr['advect'].value=ad
targ=ctx.texture((lx,ly),1,dtype='f4')
fb=ctx.framebuffer(color_attachments=[targ])
fb.use()
seed=e['seed'].copy();seed[0]+=e.get('shift',0.)
tiers=read(P/'audit.json')['levels']
sheet=Image.new('RGB',(1456,1156),bg);d=ImageDraw.Draw(sheet)
d.text((32,45),'雪线巨拱    /    雾带宽窄对照',font=font(30,True),anchor='lm',fill=paper)
d.text((1423,45),'V7       /       050       /       F  0752',font=digits(25),anchor='rm',fill=accent)
d.line((30,85,1426,85),fill='#385561',width=1)
results=[]
for j,level in enumerate(tiers[1:]):
 tier=level['level']
 sy=float(np.median([v['width']for v in items if v['tier']==tier]))
 sz=float(np.median([v['height']for v in items if v['tier']==tier]))
 params=[-1,-1,1,1,0,0,0,e['L'],1,0,e['wy']*sy,e['wz']*sz,-140,-120,140,145,(e['idx']+.5)/len(items),e['v3'],factor(e),e['unit'],*seed,e['scale'],e.get('head',1.),e.get('tail',1.),e.get('lag',0),(sy*sz)**.355]
 bb.write(np.array(params,dtype='f').tobytes())
 fb.clear();va.render(gl.TRIANGLE_STRIP,vertices=4,instances=1)
 a=1-np.exp(-np.frombuffer(targ.read(),dtype='f').reshape(ly,lx)[::-1])
 show=np.clip(a*1.32,0,1)**.65
 col=np.array([13,28,39])+show[:,:,None]*np.array([222.,215.,213.])
 pic=Image.fromarray(col.round().astype('uint8')).resize((690,290),Image.Resampling.LANCZOS)
 x=30+(j%2)*706;y=104+(j//2)*329
 sheet.paste(pic,(x,y+24))
 d.text((x+9,y+12),f'0{tier}   /   {level["name"]}',font=font(19,True),fill=paper,anchor='lm')
 d.text((x+680,y+12),f'{sy:.2f} ×',font=digits(23),fill=accent,anchor='rm')
 edge=float(max(a[0].max(),a[-1].max(),a[:,0].max(),a[:,-1].max()))
 occupied=int(np.count_nonzero(a>.03))
 results.append(occupied)
 print(tier,sy,sz,'mean peak 3%px edge',a.mean(),a.max(),occupied,edge,flush=True)
 assert edge<.015
assert all(x<y for x,y in zip(results,results[1:]))
d.line((30,1097,1426,1097),fill='#385561',width=1)
d.text((31,1125),'同一股塔冠雾的六次独立试渲，固定视角、风速和密度。倍率取各档相对 V6B 的横向宽度中位数。',font=font(19),fill=muted,anchor='lm')
sheet.save(DST/'六档宽窄_同一股塔冠雾.jpg',quality=95,subsampling=0,optimize=True)

