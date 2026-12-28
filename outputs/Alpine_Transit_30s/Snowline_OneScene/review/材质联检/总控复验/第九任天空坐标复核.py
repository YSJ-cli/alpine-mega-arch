"""按场景既有天空贴图坐标约定复算。保留初始报告，以本表覆盖其中的未转换角度。"""
import math,json,ast
from pathlib import Path
from types import SimpleNamespace
H=Path(__file__).resolve().parent
INPUT=H/'第九任受光核算.json'
ORIGINAL=H/"..\\..\\夜间优化\\六\\patch.py"
def angle(v,s):
    denom=math.sqrt(sum(a*a for a in v)*sum(a*a for a in s))
    return math.degrees(math.acos(min(1,max(-1,sum(a*b for a,b in zip(s,v))/denom))))
def direction(a,e):
    return (-math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),math.sin(e))
def main():
    raw=json.loads(INPUT.read_text(encoding='utf-8-sig'))
    sky=raw['天空核算']['直接可追溯天空'][0]
    if sky['向量接线'] or sky['太阳盘'] or raw['太阳数']!=1:raise ValueError('天空拓扑变化')
    a=math.radians(sky['旋转']);e=math.radians(sky['仰角'])
    obj=SimpleNamespace(sun_rotation=a,sun_elevation=e)
    # 只取已审阅的纯数学方向函数。与独立三角恒等式逐项对照。
    tree=ast.parse(ORIGINAL.read_text(encoding='utf-8-sig'))
    f=[n for n in tree.body if isinstance(n,ast.FunctionDef)][4]
    permitted={'math','cos','sin','pi','radians','degrees','atan2','asin','acos','sqrt','abs','float'}
    if any(isinstance(t,(ast.Import,ast.ImportFrom,ast.With,ast.While,ast.For,ast.ClassDef,ast.Lambda)) for t in ast.walk(f)):raise ValueError('方向函数需复核')
    env={k:getattr(math,k) for k in permitted if hasattr(math,k)}
    env.update({'math':math,'__builtins__':{},'abs':abs,'float':float})
    exec(compile(ast.Module(body=[f],type_ignores=[]),'sky_axes','exec'),env)
    ref=env[f.name](obj)
    delta=angle(direction(a,e),ref)
    error=angle(ref,raw['太阳向量'])
    if delta>.00001 or error>.001:raise ValueError('太阳轴复核异常')
    data=dict(按现有场景方向函数复核=True,独立公式误差度=delta,天空实体太阳夹角度=error,天空太阳盘启用=False,直射太阳角直径度=raw['太阳角直径'],天空未启用盘面直径度=sky['直径'],
      原始未转换夹角作废=True,改动场景=False,说明='初表直接按方位解释天空旋转，横轴符号错误。以现有场景的坐标变换和独立三角复算为准。')
    out=H/'第九任天空坐标复核.json'
    if not out.exists():out.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
