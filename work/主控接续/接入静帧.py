from pathlib import Path
import json,os,hashlib,re
from collections import defaultdict
pl=__import__('pathlib')
d=Path(__file__).resolve().parent
def read(p):return Path(p).read_text(encoding='utf-8-sig')
def data(n):return json.loads(read(d/(n+'.json')))
reg=data('本地现任')
me=os.getenv('CODEX_THREAD_ID')
def digest(b):return hashlib.sha256(b).hexdigest()
template=Path('C:\\Users\\83871\\Documents\\ChatGPT\\巨构\\work\\总控24\\联合验收\\template.html')
landing=Path('C:\\Users\\83871\\Documents\\ChatGPT\\巨构\\outputs\\雪线巨拱_联合验收\\联合验收.html')
manifest=Path('C:\\Users\\83871\\Documents\\ChatGPT\\巨构\\work\\总控24\\联合验收\\验收清单.json')
collection=Path('D:\\Codex\\2026-12-28\\omini-100\\outputs\\主片39张静帧PNG')
source=Path('C:\\Users\\83871\\Documents\\ChatGPT\\巨构\\outputs\\雪线巨拱_四项实装\\合并实装.blend')
heads=[1, 181, 241, 601, 691, 781, 931, 1081, 1180, 1319, 1393, 1579, 1633, 2083]
def material_html(available):
    from html import escape
    n=sum(len(v) for v in available.values())
    rows=[]
    for shot in range(1,14):
        links=[]
        for j,label in enumerate(('前','中','后'),1):
            rec=available.get(shot,{}).get(j)
            if rec:
                frame,path=rec
                url=escape(path.as_uri(),quote=True)
                links.append(f'<a data-shot="{shot}" data-sample="{j}" data-frame="{frame}" href="{url}" target="_blank" rel="noopener noreferrer" aria-label="第{shot}镜{label}段，第{frame}帧，打开原图">{label} <small>{frame:04d}</small></a>')
            else:
                links.append(f'<span>{label} · 待出</span>')
        rows.append(f'<div class="ms-row"><b>镜 {shot:02d}</b>{"".join(links)}</div>')
    completion='全部到齐' if n==39 else '陆续更新，刷新本页查看新图'
    return '''<!--local-stills-start--><style>
#material-stills{margin:12px 0 16px;padding:clamp(12px,1.7vw,22px);border-radius:12px;border:1px solid var(--line,#2d3c48);background:var(--panel,#131c24);color:var(--ink,#edf2f5);font-variant-numeric:tabular-nums}
#material-stills .ms-head{display:flex;align-items:center;flex-wrap:wrap;gap:8px 14px}
#material-stills .ms-title{font-size:18px;letter-spacing:.03em;color:var(--ice,#bce0ee)}
#material-stills .ms-note{font-size:13px;color:var(--dim,#a4b4c0);line-height:1.6}
#material-stills .ms-count{margin-left:auto;color:var(--gold,#fbb783);font-size:15px}
#material-stills .ms-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,295px),1fr));gap:7px 14px;margin-top:12px}
#material-stills .ms-row{display:grid;grid-template-columns:49px repeat(3,minmax(0,1fr));gap:5px;align-items:center;font-size:13px}
#material-stills .ms-row b{font-weight:600;color:var(--ice,#bce0ee)}
#material-stills .ms-row a,#material-stills .ms-row span{display:block;box-sizing:border-box;white-space:nowrap;line-height:2.35;text-align:center;border:1px solid transparent;border-radius:5px;font-size:12px}
#material-stills .ms-row span{color:#94a5b2;background:#0f171e}
#material-stills .ms-row a{border-color:#355568;background:#183443;color:#edf2f5;text-decoration:none}
#material-stills .ms-row a:hover,#material-stills .ms-row a:focus-visible{outline:2px solid #fbb783;outline-offset:1px;background:#254657}
#material-stills .ms-row small{font-size:12px}
</style><div id="material-stills" role="region" aria-label="分镜材质原图"><div class="ms-head"><strong class="ms-title">分镜材质原图</strong><span class="ms-note">2560 × 1440　无损 PNG　·　按镜头前、中、后排列，点击帧号打开原图</span>''' + f'<strong class="ms-count">{n} / 39　{completion}</strong></div><div class="ms-grid">{"".join(rows)}</div></div><!--local-stills-end-->'
START=b'<!--local-stills-start-->'
END=b'<!--local-stills-end-->'
def without(b):
    assert b.count(START)==b.count(END)<=1
    if START in b:
        i=b.index(START);j=b.index(END)+len(END)
        assert j>i
        return b[:i]+b[j:]
    return b
def atomic(p,new,expected):
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(dir=p.parent,delete=False) as tmp:
        tmp.write(new)
        tmp.flush()
        os.fsync(tmp.fileno())
        q=pl.Path(tmp.name)
    try:
        if p.read_bytes()!=expected:raise RuntimeError('并发变更')
        os.replace(q,p)
    finally:
        if q.exists():q.unlink()
def deploy(entries):
    import msvcrt
    assert me==reg['active']['总控']==data('总控接手')['owner']
    guard=d/'联合页写入.lock'
    with guard.open('a+b') as lk:
        lk.seek(0)
        msvcrt.locking(lk.fileno(),msvcrt.LK_NBLCK,1)
        targets=(template,landing,manifest)
        original={p:p.read_bytes() for p in targets}
        content=material_html(entries).encode('utf-8')
        updated={}
        for p in targets[:2]:
            base=without(original[p])
            assert base.count(b'</header>')==1 and b'id="material-stills"' not in base
            assert original[p].count(b'data-sample=')<=content.count(b'data-sample=')
            updated[p]=base.replace(b'</header>',b'</header>'+content,1)
            assert without(updated[p])==base
        prev=digest(original[landing]).encode()
        assert original[manifest].count(prev)==1 and json.loads(original[manifest])['page']==prev.decode()
        updated[manifest]=original[manifest].replace(prev,digest(updated[landing]).encode(),1)
        assert json.loads(updated[manifest])['files']==json.loads(original[manifest])['files']
        backup=d/'联合页原始备份'
        backup.mkdir(exist_ok=True)
        for i,p in enumerate(targets):
            old=backup/(str(i)+'.bak')
            if not old.exists():
                assert START not in original[p]
                with old.open('xb') as f:f.write(original[p])
        assert all(p.read_bytes()==original[p] for p in targets)
        done=[]
        try:
            for p in targets:
                if original[p]!=updated[p]:
                    atomic(p,updated[p],original[p])
                    done.append(p)
            assert all(p.read_bytes()==updated[p] for p in targets)
        except BaseException:
            for p in reversed(done):
                if p.read_bytes()==updated[p]:atomic(p,original[p],updated[p])
            raise
    return len(done)
def records():
    jp=next(p for p in collection.glob('*.json') if '索引' in p.name and 'records' in read(p))
    doc=json.loads(read(jp))
    assert doc['lossless'] and str(doc['format']).upper()=='PNG'
    assert source.is_file() and (doc['source']==source.name or Path(doc['source']).resolve()==source.resolve())
    order=[]
    for rec in doc['records']:
        s,j,f=rec['shot'],rec['sample'],rec['frame']
        assert 1<=s<=13 and 1<=j<=3 and heads[s-1]<f<heads[s]-1
        q=(collection/rec['file']).resolve(strict=True)
        assert q.is_relative_to(collection.resolve()) and q.is_file() and q.suffix.lower()=='.png'
        assert rec['lossless'] and rec['format'].upper()=='PNG' and rec['size']==q.stat().st_size>0 and rec['width']==2560 and rec['height']==1440
        order.append((s,j,f,q))
    order.sort()
    assert len(set((s,j) for s,j,f,q in order))==len(order)<=39
    assert all(a[2]<b[2] for a,b in zip(order,order[1:]))
    return order
def refresh(cache=None):
    from 静帧核验 import check
    order=records()
    result=check([(s,f,q) for s,j,f,q in order],cache)
    if result['异常'] or result['待复核镜号']:
        return result
    links=defaultdict(dict)
    for s,j,f,q in order:links[s][j]=(f,q)
    result['写入项']=deploy(links)
    result['原图链接']=landing.read_bytes().count(b'data-sample=')
    return result
if __name__=='__main__':
    try:print(refresh())
    except Exception as e:
        import traceback
        print('待复核',type(e).__name__,[x.lineno for x in traceback.extract_tb(e.__traceback__)][-3:])

