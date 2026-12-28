"""总控五的独立静帧计划。只读取现有机位、已交候选与旧图，禁止改写源数据。"""
from pathlib import Path
import sys, json, hashlib, math, importlib.util, os
H=Path(__file__).resolve().parent
V=H.parent
R=V.parent
N=V/'夜间优化'
C=R/'clay_motion_480'
def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write(p,v):
    tmp=p.with_suffix(p.suffix+'.part')
    tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    os.replace(tmp,p)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(v,num):
    if not v: raise ValueError(num)
def loadmod(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec)
    sys.modules[name]=m
    spec.loader.exec_module(m)
    return m
def distance(a,b):return math.dist(list(map(float,a)),list(map(float,b)))
def build():
    from PIL import Image
    import numpy as np
    plan=read(C/'review/plan.json')
    master=read(V/'one_scene.json')
    ledger=read(V/'manifest.json')['items']
    proof=read(V/'S02B_V5_LONG_checked.json')
    shots=plan['shots']
    need(list(master['shots'])==[x['id'] for x in ledger]==list(shots)[:12],1)
    need(plan['main_frames']==1632 and plan['frames']==2082 and plan['fps']==30 and len(shots)==13,2)
    need(Path(plan['source']).is_file() and proof['sha256']==plan['sha256'] and proof['passed'],3)
    need(all(a['end']+1==b['start'] for a,b in zip(shots.values(),list(shots.values())[1:])),4)
    baseline={}
    for x in ledger:
        p=R/x['file']
        need(p.resolve().is_relative_to(R) and 0<p.stat().st_size==x['bytes']<1000000,5)
        receipt=read(R/x['receipt'])
        need(digest(p)==x['sha256']==receipt['sha256'] and x['timeline_frame']==shots[x['id']]['frame'],6)
        with Image.open(p) as img:
            need(img.size==(1024,576) and img.format=='JPEG',7)
            rgb=np.array(img.convert('RGB'),dtype=np.float32)/255
        y=rgb @ np.array([.2126,.7152,.0722],dtype=np.float32)
        need(np.isfinite(y).all() and np.std(y)>.008,8)
        baseline[x['id']]=dict(digest=x['sha256'],median=float(np.median(y)),range=np.percentile(y,[5,95]).tolist(),
            black=float((y<.01).mean()),peak=float((y>.99).mean()),sample=x['max_samples'],seconds=x['render_sec'])
    need(len({x['digest'] for x in baseline.values()})==12,9)
    arc=loadmod(N/'一/patch.py','night_arc')
    samples=[arc.sample(i) for i in range(1,121)]
    need(len(samples)==arc.COUNT==120 and arc.START==181 and arc.END==240,10)
    need(all(abs(row['source']-arc.source_for_edit(row['edit']))<1e-7 and
             distance(row['aim'],samples[0]['aim'])<1e-7 and abs(sum(t*t for t in row['quaternion'])-1)<1e-6
             for row in samples),11)
    need(all(a['source']<b['source'] and a['angle']<b['angle'] for a,b in zip(samples,samples[1:])),12)
    need(arc.source_for_edit(180)==180 and arc.source_for_edit(301)==241 and arc.source_for_edit(1692)==1632,13)
    # 先选可复核的原参考点，同时保留前后大幅动作与日轮出入画。
    pick={'S01':[24,78,156],'S02':[6,61,115],'S02B':[53,234,324],
          'S03':[40,62,84],'S04':[33,62,78],'S05':[35,110],'S06':[23,72,128],
          'T05':[23,73],'T06':[21,70,119],'T08':[15,59],'T09':[30,106,157],
          'T12':[15,54],'S02B_V5_LONG':[75,236,412]}
    need(list(pick)==list(shots),14)
    rows=[];tracks={};ind=proof['alternate']
    for k,v in shots.items():
        a,b=v['start'],v['end'];count=b-a+1
        if k=='S02B_V5_LONG':
            document=Path(proof['source_files']['motion.json']['path'])
            need(ind['camera']==v['camera'] and ind['start']==a and ind['end']==b and
                 digest(document)==proof['source_files']['motion.json']['sha256'],15)
            frames=read(document)['frames']; shutter=.255
        else:
            orig=master['shots'][k];document=Path(orig['document']);data=read(document)
            need(orig['camera']==v['camera'] and orig['start']==a and orig['end']==b,16)
            frames=(data[k[1:]]['frames'] if k.startswith('T') else data['camera']['samples'] if k=='S01' else
                 data['shots'][k]['frames'] if 'shots' in data else data['frames'])[:count]
            shutter=orig['shutter']
        need(len(frames)==count,17)
        def pos(frame):
            if 'eye' in frame and isinstance(frame['eye'][0],list): return [row[3] for row in frame['eye'][:3]]
            return frame.get('p',frame.get('camera_location'))
        track=[pos(o) for o in frames]
        need(all(len(point)==3 and all(math.isfinite(c) for c in point) for point in track),18)
        exp=v['expected']['camera_location']
        gap=distance(track[v['frame']-a],exp)
        need(gap<.005,19)
        tracks[k]=dict(count=count,reference_error=gap,travel_m=sum(distance(u,w) for u,w in zip(track,track[1:])))
        for f in pick[k]:
            local=frames[f-1] if k!='S02' else samples[f-1]
            src=local['source'] if k=='S02' else a+f-1
            need(a<=src<=b,20)
            if k=='S03':
                need(local['ndc']['in_frame'] and local['ndc']['occluder'] is None,21)
            if k=='S04':need(local['ndc']['inside'],22)
            if k=='S06':need(sum(1 for jet in local['jets'].values() if jet['active'])==4,23)
            camera=list(local['location'] if k=='S02' else track[f-1])
            layers=list('五六八')
            if k=='S02':layers.insert(0,'一')
            if k=='T06':layers+=['二']
            if k=='T09':layers+=['三']
            if k=='S03':layers+=['七']
            if k=='S02B':layers+=['九','十']
            group='独立座舱' if k=='S02B_V5_LONG' else '正式'
            rows.append(dict(key=k,group=group,local=f,source=src,edit=arc.edit_at(f) if k=='S02' else
                (src+60 if a>240 and group=='正式' else src if group=='正式' else f),
                eye=camera,layers=layers,shutter=shutter,samples=max(24,baseline.get(k,baseline['S02B'])['sample']),
                stage='单独核实独立段' if group!='正式' else '待联检'))
    tp=read(V/'truck_plan.json')
    tr=tp['shots']['T06']
    need((tr['outputF'],tr['F'],tr['source'])==(169,70,310),24)
    for row in tuple(rows):
        if row['key']!='T06':continue
        local=row['local'];ref=read(Path(master['shots']['T06']['document']))['06']['frames'][local-1]
        need(ref['f']==240+local and row['source']==1179+local,25)
        rows.append(dict(row,key='TR2',group='独立货车',source=ref['f'],edit=99+local,layers=['五','六','八','四'],stage='独立底图与暗部专测'))
    need(len(set((r['key'],r['local']) for r in rows))==len(rows),26)
    need(all(2<=sum(row['key']==k for row in rows)<=3 for k in [*shots,'TR2']),27)
    need(set(''.join(''.join(r['layers']) for r in rows))==set('一二三四五六七八九十'),28)
    write(H/'静帧清单.json',dict(version=1,source=plan['sha256'],baseline=baseline,tracks=tracks,rows=rows))
    print('旧图核验',len(baseline),'轨迹逐帧',sum(m['count'] for m in tracks.values()),'塔镜时间核验',len(samples))
    print('正式镜数',12,'正式静帧',sum(row['group']=='正式' for row in rows),'独立候选',sum(row['group']!='正式' for row in rows),'覆盖专项',10)
if __name__=='__main__':
    try:build()
    except Exception as ex:
        import traceback
        print('联检中断',traceback.extract_tb(ex.__traceback__)[-2].lineno,ex.args[0] if type(ex)==ValueError and type(ex.args[0])==int else 0)
        raise
