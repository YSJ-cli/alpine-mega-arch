'''核查本批联合页条目，只读对照维护模板、原内容和清晰源。'''
import re,json,time,os,sys,html
from urllib.parse import urlsplit
from urllib.request import url2pathname
from pathlib import Path
import 接入静帧 as g

def validate():
    rows=g.records()
    contents=[p.read_bytes() for p in (g.template,g.landing,g.manifest)]
    base=g.d/'联合页原始备份'
    old=[(base/(str(i)+'.bak')).read_bytes() for i in range(3)]
    j=json.loads(contents[2]); prev=json.loads(old[2])
    assert j.pop('page')==g.digest(contents[1]) and prev.pop('page')==g.digest(old[1])
    assert prev==j
    assert all(g.without(v)==old[i] for i,v in enumerate(contents[:2]))
    snippets=[x.split(g.START)[1].split(g.END)[0].decode('utf-8') for x in contents[:2]]
    assert snippets[0]==snippets[1]
    block=snippets[0]
    assert not re.search(r'<(?:img|video|audio|script|iframe|object|link|source|embed|picture)\b|\burl\s*\(',block,re.I)
    assert [int(k) for k in re.findall(r'<b>镜 (\d{2})</b>',block)]==list(range(1,14))
    links=re.findall(r'<a data-shot="(\d+)" data-sample="(\d+)" data-frame="(\d+)" href="([^"]+)" target="_blank"',block)
    assert len(links)==len(rows)==block.count('<a ')
    for (s,jj,f,u),ref in zip(links,rows):
        parsed=urlsplit(html.unescape(u))
        assert parsed.scheme=='file' and not parsed.netloc and not parsed.query and not parsed.fragment
        q=Path(url2pathname(parsed.path)).resolve(strict=True)
        assert (int(s),int(jj),int(f),q)==ref and q.stat().st_size>0
        progress=(int(f)-g.heads[int(s)-1])/(g.heads[int(s)]-g.heads[int(s)-1]-1)
        assert abs(progress-[.2,.5,.8][int(jj)-1])<.035
    if len(rows)==39:
        assert [(s,k) for s,k,_,_ in rows]==[(s,k) for s in range(1,14) for k in range(1,4)]
    return dict(原图直达=len(rows),原有卡片=len(j['cards']),原有文件记录=len(j['files']),分组未变=True,挂载区无预载=True)
def current():
    return g.me==g.data('本地现任')['active']['总控']==g.data('总控接手')['owner'] and not (g.d/'暂停接入').exists()
def watch(goal,seconds):
    start=time.monotonic()
    until=start+seconds
    cache={}
    previous=None
    latest=None
    while current():
        index=next((p for p in g.collection.glob('*.json') if '索引' in p.name and 'records' in g.read(p)),None)
        marker=(index.stat().st_mtime_ns,index.stat().st_size,g.landing.stat().st_mtime_ns,g.template.stat().st_mtime_ns) if index else None
        if marker and marker!=previous:
            result=g.refresh(cache)
            if result['异常'] or result['待复核镜号']:
                print('画面需复核',result,flush=True)
                return
            latest=validate()
            previous=(marker[0],marker[1],g.landing.stat().st_mtime_ns,g.template.stat().st_mtime_ns)
            print('已查',result['已解码'],'完整镜数',len(result['合齐镜号']),'原图直达',latest['原图直达'],'重复像素',result['已解码']-result['像素独立'],flush=True)
            if latest['原图直达']>=goal:
                print('达到核验节点',latest,flush=True)
                return
        if time.monotonic()>=until:
            print('本次复核结束',latest,flush=True)
            return
        time.sleep(5)
    print('本任写入已停',flush=True)
if __name__=='__main__':
    try:
        if len(sys.argv)>1:watch(int(sys.argv[1]),int(sys.argv[2]))
        else:print(validate())
    except Exception as e:
        import traceback
        print('待核实',type(e).__name__,[x.lineno for x in traceback.extract_tb(e.__traceback__)][-4:])

