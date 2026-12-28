"""只汇集有真实实机回执、摘要匹配且已通过数值质检的当前批次静帧。"""
from pathlib import Path
import html,os,sys,json,hashlib,math,datetime,shutil,io
import numpy as np
from PIL import Image
M=Path(__file__).resolve().parent
A=M/'审片'
A.mkdir(exist_ok=True)
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def output(p,t):
    q=p.with_suffix('.new')
    q.write_text(t,encoding='utf8')
    os.replace(q,p)
def need(v):
    if not v:raise ValueError('验收不符')
def verify(p,h):
    need(p.resolve().is_relative_to(M.resolve()) and p.is_file() and 0<p.stat().st_size<1000000 and sha(p)==h)
    with Image.open(p) as im:
        need(im.size==(1024,576) and im.format in ('JPEG','PNG'))
        rgb=np.asarray(im.convert('RGB'),np.float32)/255.
    y=rgb@np.array([.2126,.7152,.0722])
    low,mid,high=np.percentile(y,[5,50,95])
    magenta=((rgb[:,:,0]>.8)&(rgb[:,:,2]>.8)&(rgb[:,:,1]<.18)).sum()
    edge=(np.abs(np.diff(y,axis=1)).mean()+np.abs(np.diff(y,axis=0)).mean())*.5
    need(high-low>.04 and edge>.0003 and (y>.994).mean()<.35 and (y<.006).mean()<.5 and magenta<6)
    return dict(mid=round(float(mid*100),2),range=round(float((high-low)*100),2),edge=round(float(edge*100),4),high=round(float((y>.994).mean()*100),3),low=round(float((y<.006).mean()*100),3))
def add(p,h,tag):
    stats=verify(p,h)
    dest=A/(tag+p.suffix)
    if not dest.exists():shutil.copyfile(p,dest)
    need(sha(dest)==h and dest.stat().st_size<1000000)
    return dest.name,stats
def collect():
    manifest=load(M/'静帧清单.json')
    rows=manifest['rows']
    known=list(dict.fromkeys(row['key'] for row in rows))
    approved={}
    for p in M.glob('联检批次*.json'):
        j=load(p)
        if j['state']!='已退出' or j['source']!=manifest['source'] or not (M/j['report']).is_file():continue
        for k,v in load(M/j['report']).items():
            if v.get('ok') and k in j['keys']:approved[k]=list(j.values())[1]
    titles=['开场远景','塔身仰拍','正式座舱','云上过境','外景 · 四','外景 · 五','外景 · 六','外景 · 七','货车侧光','外景 · 八','逆光建筑','终段外景','独立座舱','独立货车']
    verified=[];seen=set();issues=0
    for p in sorted((M/'样片').glob('*/回执.json')):
        try:
            d=load(p);v=list(d.values());r=d['row'];k=r['key']
            need(r in rows and d['source']==manifest['source'] and k in approved and approved[k]==v[2])
            need(all(sha(M/name)==h for name,h in v[3].items()))
            need(v[7] not in seen and abs(d['exposure']-.08)<.001 and d['samples']==r['samples'])
            need(v[10]['step']=='渲染')
            need(load(p.parent/'质检.json')['ok'])
            task=load(next(y for y in [M/(prefix+p.parent.name+'.json') for prefix in ('补帧任务_', '静帧任务_')] if y.is_file() and load(y).get('exit')==0))
            need(task['state']=='退出' and task['exit']==0 and task['row']==r)
            image=p.parent/d['view']
            need(image.stat().st_size==d['size'])
            n=rows.index(r);file,stats=add(image,v[7],f'镜帧{n+1:02d}')
            layers=list(r['layers'])
            if r['group']=='独立座舱':layers.extend(z for z in '九十' if z not in layers)
            verified.append(dict(n=n,title=titles[known.index(k)],file=file,stats=stats,local=r['local'],source=r['source'],samples=r['samples'],exposure=d['exposure'],layers='、'.join(layers),before=None))
            seen.add(v[7])
        except Exception:issues+=1
    for p in sorted((M/'独立样片').glob('*/验收.json')):
        try:
            v=load(p);r=v['row'];n=rows.index(r)
            need(v['ok'] and r['group']=='独立货车' and v['pairs'][0]['sha']!=v['pairs'][1]['sha'])
            d=load(p.parent/'独立回执.json')
            need(d['ok'] and d['row']==r and v['source']==d['source'])
            (bef,_),(file,stats)=[add(p.parent/i['file'],i['sha'],f'货车{n+1:02d}'+tag) for tag,i in zip(('前','后'),v['pairs'])]
            verified.append(dict(n=n,title='独立货车',file=file,stats=stats,local=r['local'],source=r['source'],samples=r['samples'],exposure=d['exposure'],layers='四',before=bef))
        except Exception:issues+=1
    return sorted(verified,key=lambda x:x['n']),issues,len(approved)
def main():
    items,issues,passed=collect()
    report=dict(verified=items,issues=issues,combinations=passed,visual=False)
    output(A/'验收索引.json',json.dumps(report,ensure_ascii=False,indent=2))
    frame=''
    for x in items:
        q=x['stats'];before=x['before']
        compare=f'<img class="clip" src="{before}" alt="处理前"><input aria-label="左右拖动比较" type="range" value="50" oninput="this.parentElement.style.setProperty(\'--cut\',this.value+\'%\')">' if before else ''
        caption='左侧为处理前，拖动分界查看暗部变化' if before else '点击查看原尺寸'
        frame+=f'''<article id="f{x['n']}"><header><h2>{x['title']}</h2><span>镜内第 {x['local']} 帧　·　源帧 {x['source']:.3f}</span></header>
        <section><a href="{x['file']}"><img src="{x['file']}" alt="{x['title']}"></a>{compare}</section>
        <aside>{caption}　·　采样 {x['samples']}　·　曝光 {x['exposure']:.2f}　·　专项 {x['layers']}</aside>
        <footer>亮度中位 {q['mid']}%　　亮度跨度 {q['range']}%　　近白 {q['high']}%　　近黑 {q['low']}%</footer></article>'''
    stamp=datetime.datetime.now().strftime('%H:%M')
    page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>雪线巨拱 · 夜间材质审片</title>
<style>*{box-sizing:border-box}body{margin:auto;background:#0b1118;color:#d9e2e5;font:15px/1.7 "Microsoft YaHei",sans-serif;max-width:1088px;padding:42px 28px}small{letter-spacing:4px;color:#dcb981}h1{font-size:clamp(32px,6vw,64px);letter-spacing:.14em;font-weight:500;margin:0}header{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}article{margin:46px 0 80px;border-top:1px solid #33404e}h2{font-weight:500;font-size:23px}span,aside,footer,p{color:#9eafb9}section{position:relative;--cut:50%}img{width:100%;display:block}.clip{position:absolute;inset:0;clip-path:inset(0 calc(100% - var(--cut)) 0 0);pointer-events:none}input{width:100%;position:absolute;bottom:10px;left:0;accent-color:#e9c281}aside,footer{font-size:13px;margin-top:10px}nav a,button{color:#dcb981;text-decoration:none;border:0;background:none;font:inherit;padding:6px 14px 6px 0;cursor:pointer}nav{padding:12px 0;border-top:1px solid #344454}b{color:white}footer{color:#899da9}</style>
<small>夜间材质审片　／　技术候选</small><h1>雪线巨拱</h1>'''
    page+=f'<header><p>已通过实机组合 {passed} 镜　　已核验 <b>{len(items)} / 38</b> 帧　　更新于 {stamp}</p><button onclick="location.reload()">刷新结果 ↻</button></header>'
    page+='<nav>'+''.join(f'''<a href="#f{x['n']}">{x['title']} · {x['local']}</a>''' for x in items)+'</nav>'
    page+=frame if items else '<p>正在等共享队列。首张真实材质帧通过技术检查后会在这里出现。</p>'
    page+='<footer>仅收录当前批次的实机抽帧。亮度跨度为百分之九十五与百分之五分位之差。构图、材质可信度与最终取舍仍需人工审片。</footer></html>'
    if (A/'塔身仰拍待复核.jpg').is_file() and 0<(A/'塔身仰拍待复核.jpg').stat().st_size<1000000 and sha(A/'塔身仰拍待复核.jpg')==load(A/'塔身临时核对.json')['原图摘要']:
        page=page.replace('</nav>','</nav>'+ '<article><header><h2>塔身仰拍\u3000·\u3000首张实机输出</h2><span>镜内第 61 帧\u3000·\u3000待复核</span></header><section><a href="塔身仰拍待复核.jpg"><img src="塔身仰拍待复核.jpg" alt="塔身实机抽帧"></a></section><aside>真实材质抽帧。尺寸与像素检查通过。渲染器写图后异常退出，缺完整回执，未计入通过数。</aside></article>').replace('正在等共享队列。首张真实材质帧通过技术检查后会在这里出现。','首图已出，正在复核。')
    output(A/'夜间材质审片.html',page)
if __name__=='__main__':main()
