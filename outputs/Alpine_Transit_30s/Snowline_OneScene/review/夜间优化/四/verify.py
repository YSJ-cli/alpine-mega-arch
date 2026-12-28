"""离线回归。只读工程数据，合成数值阵列仅驻内存。绝不加载三维程序或媒体。"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import importlib.util
from types import SimpleNamespace as NS
import json
import math
import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("shadow_candidate", HERE/"patch.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def rows(ob):
    if isinstance(ob, dict):
        yield ob
        for v in ob.values():
            yield from rows(v)
    elif isinstance(ob, list):
        for v in ob:
            yield from rows(v)


def reference(plan):
    # 只核对两份已知审阅数值表。不搜索日志、共享映射或图像。
    evidence = []
    for p in HERE.parents[1].glob("*.json"):
        if p.is_symlink() or p.stat().st_size not in (8655, 17185):
            continue
        s = p.read_text(encoding="utf-8-sig")
        if plan.shot not in s or "luma" not in s.lower():
            continue
        data = json.loads(s)
        for r in rows(data):
            if plan.shot not in r.values():
                continue
            values = {k.lower():v for k,v in r.items()}
            def has(name, expected):
                return any(name in k and v == expected for k,v in values.items())
            if (has("luma", [21,95,166]) and has("expo", .08) and has("view", "AgX")
                    and has("lens", 16.9) and has("sample", 12) and has("frame", 1249)
                    and plan.source_key in r.values()):
                evidence.append([21,95,166])
                break
    check(len(evidence)==2, "审阅数值表变更，停止沿用旧基准")
    return evidence[0]


def grey(a, dtype=np.float64):
    x = np.asarray(a)
    if x.ndim == 0:
        x = np.full((9,9), float(a))
    if x.ndim == 1:
        x = x[None,:]
    x = np.repeat(x[...,None], 3, 2)
    if dtype == np.uint8:
        return np.rint(x.clip(0,255)).astype(dtype)
    if dtype == np.uint16:
        return np.rint((x*257.).clip(0,65535)).astype(dtype)
    return (x.clip(0,255)/255.).astype(dtype)


def intensity(x):
    v = np.asarray(x)
    scale = 255. if v.dtype.kind == "f" else 255./np.iinfo(v.dtype).max
    return v[...,:3].astype(float) @ np.array([.2126, .7152, .0722]) * scale


def run():
    plan = m.project_plan()
    check((plan.first,plan.last,plan.source_first,plan.output_key,plan.source_key)
          == (100,238,241,169,310), "区间变化")
    points=reference(plan)
    def frame(x, f=169, mask=None):
        return m.DisplayFrame(x,plan.shot,f,plan.source_first+f-plan.first,plan.source_scene,
                              plan.camera,plan.lens,m.SCOPE,m.DISPLAY,"AgX",True,True,mask)
    def render_array(x, mask=None):
        f=frame(x,mask=mask)
        c=m.apply(f)
        check(c is not None and c.applied, "离线候选未生效")
        return np.asarray(c.pixels)
    def level(v):
        return float(intensity(render_array(grey(v))).mean())
    def round6(x):
        return round(float(x),6)

    # 活动场景接口用只读替身校验，实际生产场景未加载。
    sc=NS(view_settings=NS(view_transform="AgX",gamma=1.,use_curve_mapping=False,exposure=.08),
          display_settings=NS(display_device="sRGB"),frame_current=310,frame_subframe=0.,
          camera=NS(name=plan.camera,data=NS(lens=plan.lens)),
          view_layers=[NS(material_override=None)],sun=NS(rotation=(.1,.2,.3),energy=2.),
          render=NS(engine="CYCLES",use_sequencer=False,use_compositing=False))
    def snapshot():
        return m.capture(sc,grey(21),shot=plan.shot,output=169,source_scene=plan.source_scene,
                         scope=m.SCOPE,encoding=m.DISPLAY,clean=True)
    before=repr(sc)
    fr=snapshot()
    c=m.apply(fr)
    check(c and c.applied and before==repr(sc), "场景适配或只读性失败")
    check(m.revert(fr) is fr.pixels and m.apply(c) is c and not c.pixels.flags.writeable,
          "回退或重复调用失败")
    check(m.apply(fr._replace(pixels=c.pixels)) is None, "候选像素重复叠加")
    check(m.apply(sc) is None and m.apply(None) is None, "无显示输入未退出")
    rejects=[dict(scope="正式片"),dict(shot="其他镜次"),dict(output=99,source=240),
             dict(output=239,source=380),dict(output=1249),dict(source=309),
             dict(source_scene="无关"),dict(camera="其他"),dict(lens=22.),
             dict(lens=float("nan")),dict(native_materials=False),dict(clean=False),
             dict(view="其他"),dict(encoding="线性"),dict(pixels=np.zeros((1,1))),
             dict(pixels=np.full((3,3,3),np.nan)),dict(pixels=np.ones((1,1,3))*2),
             dict(masks={"背景":np.ones((9,9))}),dict(output=169.25)]
    for change in rejects:
        check(m.apply(fr._replace(**change)) is None, "不合规输入未被拒绝")
    for ob,key,value in [(sc.render,"use_sequencer",True),(sc.render,"use_compositing",True),
                         (sc.view_layers[0],"material_override",1),(sc,"frame_subframe",.5),
                         (sc.view_settings,"gamma",1.1),(sc.view_settings,"use_curve_mapping",True),
                         (sc.display_settings,"display_device","其他"),(sc.render,"engine","其他")]:
        old=getattr(ob,key)
        setattr(ob,key,value)
        check(snapshot() is None, "场景条件不符未退出")
        setattr(ob,key,old)
    check(repr(sc)==before, "场景状态未还原")

    # 数值哨兵。包含明度较低的饱和高光、零通道、透明与半透明。
    rng=np.random.default_rng(508)
    x=rng.integers(0,256,(261,91,4),dtype=np.uint8)
    x[:180,:,3]=255
    x[0,:6,:]=np.array([[0,0,0,255],[8,8,8,255],[96,0,0,255],
                         [0,0,210,255],[21,21,21,128],[77,4,37,255]])
    orig=x.copy()
    y=render_array(x)
    lum=intensity(x)
    keep=(lum<=8.) | (lum>=88.) | (x[:,:,:3].max(2)>=95) | (x[:,:,3]!=255)
    check(np.array_equal(orig,x) and not np.shares_memory(x,y), "原件受影响")
    check(np.array_equal(x[keep],y[keep]) and np.array_equal(x[...,3],y[...,3]),
          "锚点、透明度或高光发生变化")
    check(np.all(y>=x) and np.max(y.astype(float)-x)<=6. and np.all(y[x==0]==0), "通道越界")
    for dtype in [np.uint8,np.uint16,np.float32,np.float64]:
        r=grey(np.arange(256),dtype)
        b=render_array(r)
        check(np.array_equal(b[:,88:],r[:,88:]) and np.array_equal(b[:,:9],r[:,:9]),
              "端点锁定失败")
        check(np.min(np.diff(intensity(b)))>=-1.e-4, "灰阶反转")
    a=grey(np.linspace(0.,255.,4097))
    b=render_array(a)
    check(np.min(np.diff(intensity(b)))>=-1.e-4, "连续过渡发生反转")
    x=rng.uniform(.02,.25,(258,31,3)).astype(np.float32)
    y=render_array(x)
    chroma=lambda z:z/np.maximum(1.e-8,z.sum(axis=-1,keepdims=True))
    hue_err=np.max(abs(chroma(x)-chroma(y)))
    check(hue_err<2.e-6, "浮点通道比例漂移")
    # 比较整帧与独立带重叠边缘切片，避免分块接缝。
    for k in (128,256):
        tile=render_array(x[k-4:k+4])
        check(np.array_equal(tile[2:6],y[k-2:k+2]), "分块接缝")
    soft={k:np.zeros((9,9),np.float32) for k in ("车身","轮胎","背景")}
    for z in soft.values():
        z[:,:3]=1.;z[:,3:6]=.5
    x=grey(21);single=render_array(x);masked=render_array(x,soft)
    check(np.max(abs(masked[:,:3]-single[:,:3]))==0 and np.array_equal(masked[:,6:],x[:,6:])
          and np.allclose(masked[:,3:6],(x[:,3:6]+single[:,3:6])*.5), "分区重叠叠加")
    for z in [np.full((9,9),2.),np.zeros((3,3)),np.full((9,9),np.nan)]:
        check(m.apply(frame(x,mask=dict(soft,背景=z))) is None, "异常遮罩未拒绝")

    ref=[level(t) for t in points]
    ratio=(ref[2]-ref[0])/(points[2]-points[0])
    check(1.5<ref[0]-21<2.5 and abs(ref[1]-95)<1.e-5 and abs(ref[2]-166)<1.e-5
          and ratio>.98, "中高位或跨度保护不足")
    detail={}
    for part,v,pitch,amp in [("车身",27.,12,4.),("轮胎",18.,6,3.),("背景",44.,16,5.)]:
        levels=v+amp*np.cos(np.arange(192)*2*np.pi/pitch)
        inp=grey(np.tile(levels[None],(16,1)))
        out=render_array(inp)
        pre,post=intensity(inp),intensity(out)
        contrast=post.std()/pre.std()
        lift=np.mean(post-pre)
        check(.5<lift<5.25 and .9<contrast<1.4, "分区代理超限")
        detail[part]=[round6(lift),round6(contrast)]
    bars=[]
    for period in (2,4,6,12,24):
        t=grey(21.+3.*np.cos(2.*np.pi*np.arange(120)/period))
        bars.append(intensity(render_array(t)).std()/intensity(t).std())
    check(min(bars)>.97,"过细纹理损失")
    edge=grey(np.repeat([0.,21.,56.,166.],16))
    step=intensity(render_array(edge)).reshape(-1,16)
    check(np.max(np.ptp(step,axis=1))<1.e-5, "强边界光晕")

    # 平场噪声样本。报告最差值，不用均值掩盖局部增幅。
    noise=np.random.default_rng(983).standard_normal((120,120))[:64,:112]
    rgb_noise=np.random.default_rng(912).standard_normal((64,112,3))
    noise_stats={}
    for sig in (1.6,2.5):
        peak=[]
        for v in range(8,46):
            for test in [grey(v+sig*noise,np.float32),grey(v+sig*noise,np.uint8),
                         (v+sig*rgb_noise).clip(0,255).astype(np.float32)/255.]:
                peak.append(intensity(render_array(test)).std()/intensity(test).std())
        worst=max(peak)
        check(worst < 1.015,"暗部噪声增幅超限")
        noise_stats[str(sig)]=round6(worst)

    # 整段帧数只代表测试覆盖。输入为数值阵列，没有读取影片。
    pattern=grey(np.tile(26.+13.*np.sin(np.arange(80)*np.pi/8.),(12,1)))
    batch=[frame(pattern,f) for f in range(plan.first,plan.last+1)]
    anchor=render_array(pattern)
    total=0
    for item in m.apply_sequence(batch):
        check(np.array_equal(item.pixels,anchor), "静态帧波动")
        total+=1
    check(total==139, "全段长度不符")
    broken=batch.copy()
    broken[-1]=broken[-1]._replace(clean=False)
    check(next(m.apply_sequence(broken),None) is None and
          next(m.apply_sequence(batch[:-1]),None) is None, "预检未阻断不完整片段")
    translated=[]
    diffs=[]
    last=None
    for j,fr in enumerate(batch):
        shift=j%16
        patch=np.roll(pattern,shift,axis=1)
        move=m.apply(fr._replace(pixels=patch)).pixels
        restored=np.roll(np.asarray(move),-shift,axis=1)
        translated.append(float(np.max(abs(restored[:,20:60]-anchor[:,20:60]))*255))
        t=21.+.6*math.sin(j*2*math.pi/37)
        current=level(t)-t
        if last is not None:
            diffs.append(abs(current-last))
        last=current
    check(max(translated)<1.e-5 and max(diffs)<.05, "跨帧运动或慢变门槛失败")
    return {"审阅分位":points,"同值灰阶试算":list(map(round6,ref)),
            "高低位跨度保留率":round6(ratio),"分区代理提亮与纹理倍率":detail,
            "最细纹理保留倍率":round6(min(bars)),"平场噪声最差倍率":noise_stats,
            "跨帧覆盖":total,"静态差":0,"平移对齐最大差":round6(max(translated)),
            "慢变提亮量最大步差":round6(max(diffs)),"黑位高光与透明保护样本":int(keep.sum()),
            "锁定样本误差":0,"色度最大偏移":round(float(hue_err),9),
            "单帧拒绝样例":len(rejects)+8+3+2,
            "状态":"仅轻量离线验证，画面未验收"}


if __name__=="__main__":
    try:
        run()
    except Exception:
        print("离线自检未通过")
        raise SystemExit(1)
    print("独立候选离线自检通过，画面未验收")
