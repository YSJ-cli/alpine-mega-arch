"""只读复核已写完的本地帧、逐镜页面和制作记录。只输出汇总，不调度任何制作。"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
from collections import Counter
from urllib.parse import unquote

M = Path(__file__).resolve().parents[1]
ROOT = M.parent
MR = M/'review'
RV = ROOT/'review'
LIMIT = 1_000_000
READ_CACHE = {}
PLAN_SIZES = [180,60,360,90,90,150,150,99,139,74,186,54,450]

def read(p):
    try:
        return json.loads(p.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):
        return {}

def plan():
    options = []
    for p in MR.glob('*.json'):
        if p.stem in ('threads','status','complete'):
            continue
        v = read(p)
        if isinstance(v,dict) and v.get('frames') == 2082 and isinstance(v.get('shots'),dict):
            options.append(v)
    if len(options)!=1:
        raise ValueError
    v = options[0]
    rows = sorted(v['shots'].items(),key=lambda kv:kv[1]['start'])
    if v.get('fps')!=30 or v.get('size')!=[854,480] or len(rows)!=13:
        raise ValueError
    first=1
    for i,((shot,a),size) in enumerate(zip(rows,PLAN_SIZES)):
        if (a['start'],a['end'])!=(first,first+size-1) or (('v5' in shot.lower())!=(i==12)):
            raise ValueError
        first+=size
    return rows

def jpg_size(data):
    if data[:2]!=b'\xff\xd8' or data[-2:]!=b'\xff\xd9':
        return None
    i=2
    while i+8<len(data) and data[i]==255:
        while i<len(data) and data[i]==255:
            i+=1
        if i+7>=len(data):
            break
        kind=data[i]
        n=int.from_bytes(data[i+1:i+3],'big')
        if n<2 or i+1+n>len(data):
            break
        if kind in (0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf):
            return [int.from_bytes(data[i+6:i+8],'big'),int.from_bytes(data[i+4:i+6],'big')]
        if kind==0xda:
            break
        i+=1+n
    return None

def check_file(p,r,size):
    p=p.resolve()
    if not p.is_relative_to(ROOT) or not p.is_file():
        return '缺件'
    st=p.stat()
    if not 0<st.st_size<LIMIT:
        return '大小保护'
    if r.get('bytes')!=st.st_size:
        return '记录长度'
    key=(p,st.st_size,st.st_mtime_ns)
    if key not in READ_CACHE:
        data=p.read_bytes()
        READ_CACHE[key]=(hashlib.sha256(data).hexdigest(),jpg_size(data))
    digest,wh=READ_CACHE[key]
    if digest!=r.get('sha256'):
        return '摘要'
    if wh!=size:
        return '画幅或编码'
    return None

def material(rows):
    items=read(RV/'manifest.json').get('items',[])
    expected={k for k,a in rows[:-1]}
    listed={x.get('id') for x in items}
    html=ROOT/'index.html'
    page=unquote(html.read_text(encoding='utf-8-sig')) if html.is_file() else ''
    issues=Counter()
    if listed!=expected or len(items)!=12:
        issues['镜表']+=1
    if len({x['file'] for x in items})!=len(items):
        issues['重复文件']+=1
    ok=linked=0
    for x in items:
        p=ROOT/x['file']
        reason=check_file(p,x,x.get('resolution'))
        if reason:
            issues[reason]+=1
        else:
            ok+=1
        if p.name in page:
            linked+=1
    print('材质实物核验',ok,'页面镜头覆盖',linked,'正式镜表一致',int(listed==expected and len(items)==12),'独立镜混入数',len(listed-expected),'异常分类',dict(issues) or '无')
    print('技术记录已生成',int((RV/'technical.json').is_file()),'网页检查记录已生成',int((RV/'webcheck.json').is_file()),'报告已生成',int((RV/'report.md').is_file()))

def capture(rows):
    images=[p for p in M.rglob('*.jpg') if p.stem.isdecimal() and 'qa' not in p.relative_to(M).parts]
    byshot={k:i for i,(k,a) in enumerate(rows)}
    pairs={}
    issues=Counter()
    pending=0
    for p in images:
        mp=p.with_suffix('.json')
        if not mp.is_file():
            pending+=1
            continue
        r=read(mp)
        i=byshot.get(r.get('shot'))
        f=int(p.stem)
        if i is None:
            issues['镜号']+=1
            continue
        shot,a=rows[i]
        if shot not in p.parts or r.get('frame')!=f or not a['start']<=f<=a['end']:
            issues['帧归属']+=1
            continue
        if f in pairs:
            issues['重复编号']+=1
            continue
        if r.get('camera')!=a['camera']:
            issues['机位']+=1
            continue
        if not (math.isfinite(r.get('lens',0)) and r.get('lens',0)>0):
            issues['焦距']+=1
            continue
        vectors=[v for v in r.values() if isinstance(v,list) and len(v) in (3,4)]
        if not {3,4}.issubset({len(v) for v in vectors}) or any(not math.isfinite(w) for v in vectors for w in v):
            issues['姿态']+=1
            continue
        reason=check_file(p,r,[854,480])
        if reason:
            issues[reason]+=1
            continue
        pairs[f]=(i,p.stat().st_mtime,float(r['seconds']),r['sha256'],'derivation' in r)
    return pairs,issues,pending

def summary(rows,pairs,issues,pending):
    counts=Counter(z[0] for z in pairs.values())
    normal=sum(f<=1632 for f in pairs)
    print('核实正式帧',normal,'独立帧',len(pairs)-normal,'缺配对记录',pending,'异常分类',dict(issues) or '无')
    print('复用帧',sum(v[4] for v in pairs.values()),'新渲帧',sum(not v[4] for v in pairs.values()))
    print('逐镜有效帧',[counts[i] for i in range(13)],'齐帧镜数',sum(counts[i]==n for i,n in enumerate(PLAN_SIZES)))
    if pairs:
        last=max(pairs,key=lambda f:pairs[f][1])
        current=pairs[last][0]
        recs=sorted((v[1],v[2]) for v in pairs.values() if v[0]==current and not v[4])
        secs=[b[0]-a[0] for a,b in zip(recs,recs[1:])][-12:]
        print('最近镜号',current+1,'最近帧',last,'距写入秒',max(0,round(time.time()-pairs[last][1])),'首帧记录秒',round(recs[0][1],1) if recs else '待测','近段帧间隔中位秒',round(statistics.median(secs),2) if secs else '待测')
        print('轮转区间尚未覆盖',max(pairs)-len(pairs),'相邻同摘要数',sum(pairs[f][3]==pairs[f-1][3] and pairs[f][0]==pairs[f-1][0] for f in pairs if f-1 in pairs))
    print('已生成影片数',len(list((M/'delivery').rglob('*.mp4'))),'成片报告存在',int((MR/'complete.json').is_file()))

def run():
    arg=argparse.ArgumentParser()
    arg.add_argument('--wait',type=int,default=0)
    arg.add_argument('--more',type=int,default=0)
    arg.add_argument('--stale',type=int,default=1200)
    args=arg.parse_args()
    rows=plan()
    started=time.monotonic()
    web=(RV/'technical.json').is_file()
    init=None
    while True:
        pairs,issues,pending=capture(rows)
        if init is None:
            init=len(pairs)
        idle=time.time()-max((v[1] for v in pairs.values()),default=time.time())
        if issues or time.monotonic()-started>=args.wait or (args.more>0 and len(pairs)>=init+args.more) or idle>=args.stale or (MR/'complete.json').is_file() or (not web and (RV/'technical.json').is_file()):
            break
        if read(MR/'status.json').get('errors'):
            break
        time.sleep(min(45,max(1,args.wait-(time.monotonic()-started))))
    material(rows)
    summary(rows,pairs,issues,pending)

if __name__=='__main__':
    try:
        run()
    except Exception as exc:
        print('核验异常类别', {OSError:'读写',PermissionError:'访问',ValueError:'计划或格式',KeyError:'字段缺失',TypeError:'字段类型',FileNotFoundError:'实物未就绪'}.get(type(exc),'数据结构'))
        sys.exit(2)
