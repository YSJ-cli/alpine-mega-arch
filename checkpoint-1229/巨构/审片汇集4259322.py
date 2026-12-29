"""Build the portable local viewer from the exact Snowline handoff and separate reference directories."""
from pathlib import Path
from PIL import Image,ImageOps
import json,hashlib,shutil,re,subprocess,collections,cv2
base=Path(__file__).resolve().parent
src=Path('D:/巨构查阅/制作交接-4259322')
dest=base/'联合审片-4259322'
dest.mkdir(exist_ok=True)
out=src/'outputs'
sc=out/'Alpine_Transit_30s/Snowline_OneScene'
art=src/'assets/snowline'
wind=sc/'风雪二轮'
bridge=sc/'02与06联合精修'
read=lambda p:p.read_text(encoding='utf-8-sig')
load=lambda p:json.loads(read(p))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD']).decode().strip()=='42593223b6091188c90d39321028bf93cbdf2ed8'
idx=load(out/'主片39张静帧PNG/静帧索引.json')
plan=load(src/'work/Omini接班/公司续作_1228/frames.json')
frames=idx['records']
assert len(frames)==len(plan['frames'])==len({r['sha256'] for r in frames})==39
for i,(f,p) in enumerate(zip(frames,plan['frames'])):
    assert all(f[k]==v for k,v in p.items()) and (f['shot'],f['sample'])==(i//3+1,i%3+1)
    assert (f['width'],f['height'],f['format'],f['lossless'])==(2560,1440,'PNG',True)
    f['spp']=24 if i<10 else 8 if i<12 else 2 if i<15 else 1
groups=json.JSONDecoder().raw_decode(read(art/'assets.js').split('window.snowlineAssets = ')[1])[0]
sums={s.split('  ',1)[1]:s.split('  ',1)[0] for s in read(art/'SHA256SUMS.sha256').splitlines()}
def put(p,rel):
    q=dest/rel
    q.parent.mkdir(parents=True,exist_ok=True)
    if not q.exists() or sha(p)!=sha(q): shutil.copyfile(p,q)
    return q
stills=('.jpg','.jpeg','.png','.gif','.webp')
items=[]
def add(f,tab,group,label,detail='',rel=None):
    i=len(items); rel=rel or 'media/%03d%s'%(i,f.suffix.lower())
    video=f.suffix.lower()=='.mp4'
    n=f.stat().st_size
    assert n>0
    if video:
        assert n>500
        put(f,rel)
        v=cv2.VideoCapture(str(f))
        assert v.isOpened(),f
        count=round(v.get(cv2.CAP_PROP_FRAME_COUNT))
        fps=v.get(cv2.CAP_PROP_FPS)
        v.set(cv2.CAP_PROP_POS_FRAMES,int(count*.38))
        ok,img=v.read()
        v.release()
        assert ok and count>0 and fps>0
        im=Image.fromarray(cv2.cvtColor(img,cv2.COLOR_BGR2RGB))
        detail+=f'  ·  {count/fps:g} 秒 / {count} 帧'
    else:
        if n>=1000000:
            assert f.name=='Transit_18.jpg'
            q=dest/rel;q.parent.mkdir(parents=True,exist_ok=True)
            with Image.open(f) as full:
                full.thumbnail((1900,1900));full.convert('RGB').save(q,quality=84,optimize=True)
            detail+='  ·  审看缩图'
        else:q=put(f,rel)
        assert 0<q.stat().st_size<1000000
        im=Image.open(q)
        im.load()
    dim='%d × %d'%im.size
    alpha='A' in im.getbands()
    im.thumbnail((400,240),Image.Resampling.LANCZOS)
    if alpha:
        back=Image.new('RGB',im.size,'#777e83')
        back.paste(im,mask=im.getchannel('A'));im=back
    thumb='thumb/%03d.jpg'%i
    (dest/'thumb').mkdir(exist_ok=True)
    im.convert('RGB').save(dest/thumb,quality=83,optimize=True)
    im.close()
    assert 0<(dest/thumb).stat().st_size<1000000
    items.append(dict(tab=tab,group=group,name=label,detail=detail,src=rel,dim=dim,thumb=thumb,video=video,alpha=alpha))
for i,(f,name) in enumerate(zip(sorted((wind/'审片/images').glob('*.jpg')),['近雪扑面与人物遮挡','主风向与雪片偏转','人物周围的飞雪','风雪粗细与远近层次','整体风向与亮雪分布']),1):
    assert sha(f) in read(wind/'README.md')
    add(f,0,'风雪二轮',f'{i:02}　{name}','五镜定稿 · 风雪专项')
for f,name in zip(sorted((bridge/'images').glob('*.jpg')),['桥面展开','桥面与塔基','拱梁与主索','入口正立面','外墙转角','塔身与桥面']):
    assert sha(f)==load(bridge/'校验摘要.json')['文件']['images/'+f.name]['sha256']
    add(f,0,'桥面与塔基',f.stem.replace('A','F')+'　'+name,'合并前 · 贴图试装')
labels={s['src']:s['label'] for g in groups for s in g['slides']}
def asset_group(r):
    d=r.split('/')[0]
    if d=='titles':return '字卡 '+r.split('/')[1]+(' · 透明图层' if r.endswith('.png') else ' · 上镜预览')
    if d=='bridge' and '材质用图' in r:return '桥体贴图'
    if d=='convoy' and '/灯光/' in r:return '车队灯光'
    if d=='convoy' and '/近景/' in r:return '车队近景'
    return {'atlas':'Atlas 运输机','bridge':'桥体结构','convoy':'轮式车队','tracked':'履带双车','f22':'F-22 座舱' if not r.endswith('MX-22.jpg') else 'F-22 猛禽','explorer':'探险者','studies':'飞行器白模','materials':'共用材质'}[d]
all_art=[f.relative_to(art).as_posix() for f in art.rglob('*') if f.suffix.lower() in stills+('.mp4',)]
assert len(all_art)==169 and set(labels)<=set(all_art)
ordered=list(labels)+sorted(set(all_art)-set(labels))
for group in dict.fromkeys(asset_group(r) for r in ordered):
    for r in ordered:
        if asset_group(r)!=group:continue
        f=art/r
        assert sha(f)==sums[r],r
        name=labels.get(r,f.stem.replace('_',' · '))
        add(f,1,group,name,'机库选图' if r in labels else '资产补充图','hangar/'+r)
for f in (art/'viewer').rglob('*'):
    if f.is_file() and 'src' not in f.relative_to(art).parts:
        r=f.relative_to(art).as_posix()
        assert sha(f)==sums[r],r
        put(f,'hangar/'+r)
for f in (art/'titles/V02/04_字体').rglob('*'):
    if f.is_file() and (f.name in ['BarlowCondensed-SemiBold.ttf','XuelinePolar-Regular.ttf'] or f.suffix.lower() in ('.md','.txt')):
        put(f,'hangar/'+f.relative_to(art).as_posix())
for g in groups:g['links']=[]
web=read(art/'index.html')
web=re.sub('<a class="(?:manual|catalog)".*?</a>','',web)
(dest/'hangar/index.html').write_text(web,encoding='utf-8')
(dest/'hangar/assets.js').write_text('window.snowlineAssets = '+json.dumps(groups,ensure_ascii=False)+';',encoding='utf-8')
old=base/'验收分支交付'
names=re.findall(r'\[(\d\d +[^\]]+)\]\(images/\d\d.jpg\)',read(old/'README.md').split('## 离线查看')[0])
assert len(names)==14
for i,name in enumerate(names,1):
    add(old/'images'/f'{i:02}.jpg',2,'上一版材质分镜',name,'旧版 14 镜'+(' · 整合版同机位，独立暗部处理' if i==14 else ''))
for f,name in zip(sorted((base/'白模审片').glob('*.mp4')),['第 07 镜','第 12 镜','全段运镜预览']):
    add(f,2,'本机白模',name,'旧版白模 · 仅供运镜参考')
for f in sorted(out.rglob('*')):
    if not f.is_file() or f.suffix.lower() not in stills+('.mp4',) or bridge in f.parents or wind in f.parents:continue
    group={'480p':'早期六镜 · 18 帧','S':'早期 S 镜组','T':'早期 T 镜组','angles_r16':'场景视角 R16','angles_r19_step5':'场景视角 R19'}.get(f.parent.name,'早期六镜 · 白模' if f.suffix=='.mp4' else '早期场景参考')
    add(f,2,group,f.stem.replace('_',' '),'分支历史素材')
data={'items':items,'frames':frames}
(dest/'review.js').write_text('const review='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';',encoding='utf-8')
put(out/'主片39张静帧PNG/静帧索引.json','frames.json')
print('分类',collections.Counter(i['tab'] for i in items),'视频',sum(i['video'] for i in items),'合计',len(items),'索引',len(frames))
