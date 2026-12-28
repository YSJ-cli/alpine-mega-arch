"""只读核验主场景。禁用字节码缓存，不载入三维程序，不生成图片。"""
import os
import sys
sys.dont_write_bytecode = True
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
from pathlib import Path

def require(condition):
    if not condition:
        raise ValueError("检查未通过")

def linked_scene(f, scene):
    """通过场景集合过滤不属于主场景的同名数据。"""
    seen=set()
    objects=set()
    def walk(group):
        if not group or group in seen:
            return
        seen.add(group)
        objects.update(f.ptr(item,'ob') for item in f.linked(group,'gobject'))
        for child in f.linked(group,'children'):
            walk(f.ptr(child,'collection'))
    walk(f.ptr(f.rows(b'SC')[0],'master_collection'))
    scene.objects=[ob for ob in scene.objects if ob.source in objects]

def check_guards(scene,materials):
    import patch
    from inspect_scene import snapshot
    def state():
        return tuple(snapshot(m) for m in materials.values())
    pool=patch._collect(scene)
    require(len(pool)==4 and len(materials)==17)
    require(sum(any(obj.data is data for _,_,data in pool.values()) for obj in scene.objects)==9)
    original=state()
    def reject():
        before=state()
        try:
            patch.apply(scene)
        except ValueError:
            require(before==state())
            return
        raise AssertionError("未能拦截异常")
    last=pool[3][0]
    last.cycles.volume_step_rate=.55
    reject()
    last.cycles.volume_step_rate=1.
    slot=pool[1][1]
    high=slot.default_value
    slot.default_value=.95
    reject()
    slot.default_value=high
    saved=scene.objects
    scene.objects=[obj for obj in saved if obj.data is not pool[0][2]]
    reject()
    scene.objects=saved
    # 模拟最后一个参数写入失败，检查前面已修改的材质是否完整恢复。
    class Block:
        @property
        def volume_step_rate(self):
            return 1.
        @volume_step_rate.setter
        def volume_step_rate(self,value):
            raise RuntimeError("模拟只读")
    tmp=last.cycles
    last.cycles=Block()
    try:
        patch.apply(scene)
    except RuntimeError:
        require(state()==original)
    else:
        raise AssertionError("未执行写入失败测试")
    finally:
        last.cycles=tmp
    require(patch.apply(scene)["变化参数数"]==4)
    actual=state()
    require(sum(a!=b for a,b in zip(original,actual))==4)
    require(all(a[1]==b[1] for a,b in zip(original,actual)))
    require(patch.apply(scene)["变化参数数"]==0 and state()==actual)
    require(patch.revert(scene)["变化参数数"]==4 and state()==original)
    require(patch.revert(scene)["变化参数数"]==0 and state()==original)
    patch.apply(scene)
    return pool,original

def report(label,rows,cost):
    from optics import summary
    a,b=summary(rows)
    # 三项误差及平均误差均比较同一原始密度的细步长参考。
    require(all(y<x for x,y in zip(a[:4],b[:4])))
    require(abs(a[6]-b[6])<.002 and abs(a[7]-b[7])<.002)
    require(cost[1]<=cost[0]*1.16)
    print(label+"步进增幅",round(100*(cost[1]/cost[0]-1),3))
    for prefix,s in zip(("原","改"),(a,b)):
        print(label+prefix+"误差与分布",*[round(100*x,4) for x in s[:8]],s[8])

def main():
    import patch
    from inspect_scene import Scene,proxy,snapshot
    from optics import scan,summary,overlap_stress
    root=Path(__file__).resolve().parents[3]
    paths=[q for q in root.glob("*.blend") if "scene" in q.stem.casefold()]
    require(len(paths)==1)
    f=Scene(paths[0])
    try:
        sc=f.rows(b'SC')[0]
        require(f.num(sc,'r.sfra')==1 and f.num(sc,'r.efra')==2082)
        scene,materials=proxy(f)
        linked_scene(f,scene)
        pool,original=check_guards(scene,materials)
        print("接入重复撤回及异常保护通过")
        rows,parts,overlap,cost=scan(f,scene,pool)
        require(len(rows)==400 and len(parts)==4)
        print("主测有效体素与相交包围盒对数",sum(q[0] for q in parts),overlap)
        report("主测",rows,cost)
        for i in range(5):
            before,after=summary([r for r in rows if r[1]==i])
            require(all(x>y for x,y in zip(before[:4],after[:4])))
        print("五个时点总体误差均降低")
        for angle in (-8,13,34,68):
            before,after=summary([r for r in rows if r[2]==angle])
            print("方向绝对角度与前后超限数",abs(angle),before[8],after[8])
        alt,_,_,cost2=scan(f,scene,pool,2.,(-4,21,46,78))
        report("复测",alt,cost2)
        stress=overlap_stress(f,scene,pool)
        require(len(stress)==2)
        for count,loss,old,new in stress:
            require(count>0 and loss>=0 and new<old)
            print("重叠线数与自然衰减及误差",count,*[round(x*100,5) for x in (loss,old,new)])
        require(patch.revert(scene)["变化参数数"]==4)
        require(tuple(snapshot(m) for m in materials.values())==original)
        print("离线检查通过，画面未验收")
    finally:
        f.close()

if __name__=="__main__":
    if not __debug__:
        print("请启用常规断言检查")
        sys.exit(1)
    try:
        main()
    except Exception:
        print("离线检查未通过，请在本地核对场景版本和校验环境")
        sys.exit(1)

