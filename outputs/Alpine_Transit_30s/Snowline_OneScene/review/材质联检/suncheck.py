"""镜头、日照和专项间的独立交叉检查。"""
from plan import *
from adapter import projection,solar_locator
from gate import inspect
import csv, re, traceback, datetime
def sunlight():
    d=N/'六'
    rows=list(csv.DictReader((d/'逐帧投影.csv').read_text(encoding='utf-8-sig').splitlines()))
    table=list(csv.DictReader((d/'逐镜复测.csv').read_text(encoding='utf-8-sig').splitlines()))
    need(len(rows)==2082 and len(table)==13 and [int(r['主帧']) for r in rows]==list(range(1,2083)),110)
    plan=read(C/'review/plan.json')
    for r,m in zip(table,plan['shots'].values()):
        need((int(r['始帧']),int(r['终帧']))==(m['start'],m['end']),111)
    track=read(Path(read(V/'one_scene.json')['shots']['T09']['document']))['09']['frames']
    err=[]
    for frame,z in enumerate(track,1393):
        measured=[float(n) for n in re.findall(r'-?\d+\.\d+',rows[frame-1]['太阳横纵'])]
        need(len(measured)==2,112)
        err.append(math.dist(measured,projection(z)))
    need(max(err)<.00004,113)
    need(sum(r['太阳横纵'].startswith('画内') for r in rows[600:690])==34,114)
    sky=loadmod(N/'七/patch.py','sky_check')
    solar=loadmod(d/'patch.py','sun_check')
    locate=solar_locator(sky,solar)
    need(locate.__name__=='locate',115)
    return dict(日照样本=len(rows),变焦投影=len(err),误差百万分之=round(max(err)*1e6,2))
def main():
    data=read(H/'专项核验.json')
    n='六';entry=inspect(n)
    try:
        checks=sunlight()
        entry.update(通过=True,检查=checks)
        print('日照和逆光交叉验证',*checks.values())
    except Exception as e:
        entry.update(通过=False,位置=[m.lineno for m in traceback.extract_tb(e.__traceback__)][-4:],异常=type(e).__name__)
        print('核验未过',*entry['位置'],e.args[0] if e.args and type(e.args[0])==int else 0)
    entry['时点']=datetime.datetime.now().isoformat(timespec='seconds')
    entry['测试版']=digest(Path(__file__))
    data[n]=entry
    write(H/'专项核验.json',data)
if __name__=='__main__':main()
