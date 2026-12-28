"""状态只输出枚举与必要计数，不打印目录、标识或原始异常。"""
from pathlib import Path
import sys,json,datetime,os
M=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def code(v):return v if type(v)==int and -9999<v<9999 else '待核查'
def state(d):
    s=d.get('state')
    return s if s in ('补首图提交中','等待三镜退出','联检提交中','等待首图退出','联检已退出','待核查','核对首帧','暂停','排队','已退出','退出','预检','接续故障','超时','检查中','完成','实机核验','等待验收','核验中','暂停待复核','首帧技术通过','未通过','已有结果') else '待复核'
def run():
    print('观察时刻',datetime.datetime.now().strftime('%H时%M分'))
    for k in ('首图自动化','联调接续','补首图状态','独立任务','补帧任务','静帧任务','联调后续状态'):
        for p in sorted(M.glob(k+'*.json')):
            d=read(p)
            print(k,state(d),code(d.get('row',{}).get('local',None)) if d.get('row') else '',code(d.get('exit',d.get('code'))) if 'exit' in d or 'code' in d else '')
    for i,p in enumerate(sorted(M.glob('联检批次*.json'),key=lambda x:x.stat().st_mtime)):
        d=read(p)
        result=M/d['report']
        v=read(result) if result.is_file() else {}
        print('组合',i+1,state(d),'目标',len(d['keys']),'回执',len(v),'通过',sum(x.get('ok') is True for x in v.values()))
        for e in v.values():
            if e.get('ok') is True:continue
            stage=e.get('step')
            kind={'ValueError':'取值','RuntimeError':'运行','TypeError':'类型','AttributeError':'属性','KeyError':'缺项','FileNotFoundError':'文件缺失','AssertionError':'断言','IndexError':'越界','ImportError':'模块','NameError':'名称'}.get(e.get('error'),'待查')
            print(stage if stage in ('运镜','载入','风雪','日光','云层','过境','侧光','逆光','撞雪','磨损','组合','渲染') else '待查',kind,code(e.get('reason')),[[code(j) for j in ar][:5] for ar in e.values() if isinstance(ar,list) and all(type(j)==int for j in ar)][:1])
    for group in ['样片','独立样片']:
        print(group,'目录',sum(p.is_dir() for p in (M/group).glob('*')),'回执',len(list((M/group).glob('*/*回执.json'))),'待查',len(list((M/group).glob('*/待复核.json'))))
    if (M/'审片'/'验收索引.json').is_file():
        a=read(M/'审片'/'验收索引.json')
        print('桌面审片已核验',len(a['verified']),'异常数',code(a['issues']))
if __name__=='__main__':
    try:run()
    except Exception:print('状态读取待复核')
