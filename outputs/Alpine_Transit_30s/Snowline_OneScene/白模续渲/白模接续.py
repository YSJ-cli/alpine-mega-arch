"""白模跨机续渲。默认只恢复和核对，显式选择后才允许开渲。"""
from pathlib import Path
import json, shutil, os, sys, subprocess, zipfile, hashlib, uuid, tempfile
import ctypes, contextlib, importlib.util

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "模板"
RUN = HERE / "续渲工作区"
CFG = json.loads((HERE / "checkpoint.json").read_text(encoding="utf-8"))
SCENE = HERE.parent / CFG["scene"]
PAUSE = RUN / CFG["pause"]

def require(test, reason):
    if not test:
        raise ValueError(reason)

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def confined(root, name):
    p = (root / name).resolve()
    require(p.is_relative_to(root.resolve()) and p != root.resolve(), "目录超出恢复范围")
    return p

def sources():
    require(__debug__ and not os.getenv("PYTHONOPTIMIZE"), "请使用保留断言的标准解释器")
    require(SCENE.is_file() and digest(SCENE)==CFG["source_sha256"], "请先同步大文件并核对源工程版本")
    guard = HERE.parent / CFG["guard"]
    require(guard.is_file() and digest(guard)==CFG["guard_sha256"], "队列辅助程序与交接版本不一致")
    require(digest(HERE.parent / CFG["reference"])==CFG["reference_sha256"],"参考配置与交接版本不一致")
    require(len(CFG["groups"])==13 and sum(g["stored"] for g in CFG["groups"])==755, "恢复清单不完整")
    for p, expected in CFG["files"].items():
        require(digest(confined(TEMPLATE,p))==expected, "模板文件发生变化")
    for arc in CFG["packages"]:
        require(digest(confined(HERE,arc["name"]))==arc["sha256"],"帧包校验失败，请重新同步")

def unpack(root):
    for rel in CFG["roots"]:
        confined(root,rel).mkdir(parents=True,exist_ok=True)
    shutil.copytree(TEMPLATE,root,dirs_exist_ok=True)
    expected = set()
    for g in CFG["groups"]:
        for n in range(g["start"],g["start"]+g["stored"]):
            for ext in (".jpg",".json"):
                expected.add(g["folder"]+"/"+str(n).zfill(g["digits"])+ext)
    for arc in CFG["packages"]:
        with zipfile.ZipFile(HERE/arc["name"]) as pack:
            require(len(pack.infolist())==2*arc["count"],"帧包的文件数量不符")
            for item in pack.infolist():
                require(item.filename in expected and 0<item.file_size<1000000, "帧包成员超出交接清单")
                expected.remove(item.filename)
                dest=confined(root,item.filename)
                dest.parent.mkdir(parents=True,exist_ok=True)
                with pack.open(item) as src, dest.open("xb") as dst:
                    shutil.copyfileobj(src,dst)
    require(not expected,"帧包不完整")
    planfile=root/CFG["plan"]
    plan=read(planfile)
    keys=list(plan)
    plan[keys[0]],plan[keys[1]]=str(uuid.uuid4()),str(uuid.uuid4())
    plan[keys[2]]=str(SCENE.resolve())
    planfile.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
    return validate(root,initial=True)

def validate(root, initial=False):
    from PIL import Image, ImageStat
    plan=read(root/CFG["plan"])
    info=list(plan.values())
    require(Path(info[2]).resolve()==SCENE.resolve() and info[3]==CFG["source_sha256"],"已恢复工作区的工程位置或版本发生变化")
    require(info[4]==30 and info[5]==[854,480] and info[9]==2082 and info[10]==1632, "成片规格与交接计划不符")
    for p, expected in CFG["files"].items():
        if p!=CFG["plan"]:
            require(digest(confined(root,p))==expected, "本机工作区与交接模板不同，保留现场并复核")
    totals=[0,0]
    ready=0
    warnings=[]
    for idx,g in enumerate(CFG["groups"],1):
        folder=confined(root,g["folder"])
        rng=list(info[7][folder.name].values())[1:3]
        require(rng==[g["start"],g["end"]],"分镜计划与清单冲突")
        fs=sorted((p for p in folder.glob("*.jpg") if p.stem.isdecimal()),key=lambda p:int(p.stem))
        nums=[int(f.stem) for f in fs]
        require(nums==list(range(g["start"],g["start"]+len(fs))) and len(fs)>=g["stored"] and nums[-1]<=g["end"],"存在断帧或超出镜头范围的帧")
        require({int(f.stem) for f in folder.glob("*.json") if f.stem.isdecimal()}==set(nums),"帧与记录未成对，保留现场")
        if initial:
            require(len(fs)==g["stored"],"恢复帧数量不符")
        for f in fs:
            rec=read(f.with_suffix(".json"))
            require(0<f.stat().st_size<1000000, "帧文件大小超出本次复核范围")
            bykey=CFG["metadata"]
            values=[rec[k] for k in bykey]
            require(values==[folder.name,int(f.stem),f.stat().st_size,digest(f),info[3]],"镜头、帧号、字节、图像或工程摘要不匹配")
            with Image.open(f) as im:
                require(im.format=="JPEG" and im.size==(854,480) and im.mode=="RGB","帧格式与交接规格不符")
                im.draft("RGB",(320,180))
                im.load()
                stat=ImageStat.Stat(im.convert("L"))
                if not (2<stat.mean[0]<253 and stat.stddev[0]>1):
                    warnings.append([idx,int(f.stem)])
        remaining=g["end"]-nums[-1]
        totals[g["part"]-1]+=len(fs)
        ready+=int(not remaining)
        print(f"第{idx}镜，已有{len(fs)}帧，待补{remaining}帧")
    if initial:
        require(totals==[723,32] and len(warnings)==5 and warnings==CFG["alerts"], "初始帧统计或预警与收尾记录不符")
    print(f"主片{totals[0]}帧，独立片{totals[1]}帧，合计{sum(totals)}帧，待补{2082-sum(totals)}帧，齐帧{ready}镜")
    print(f"亮度预检未通过{len(warnings)}帧，技术验收仍需单独完成")
    return warnings

def prepare():
    sources()
    if RUN.exists():
        require(RUN.is_dir() and not RUN.is_symlink(),"原工作区异常")
        return validate(RUN)
    with tempfile.TemporaryDirectory(prefix="restore-", dir=HERE) as temp:
        stage=Path(temp)/"ready"
        stage.mkdir()
        warnings=unpack(stage)
        require(not RUN.exists(),"检测到另一次恢复，停止覆盖")
        stage.rename(RUN)
        return warnings

def launch():
    require(os.name=="nt" and sys.maxsize>2**32, "原队列需要六十四位视窗系统")
    import msvcrt
    with (HERE/"本机队列.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        warnings=prepare()
        require(not PAUSE.exists(),"工作区处于暂停状态，请先确认原进程已经结束")
        require(not any(w not in CFG["alerts"] for w in warnings),"出现新的画面预检异常，保留现场")
        require(shutil.which("ffmpeg") and shutil.which("ffprobe"),"请先安装编码与探测工具，并将其加入系统搜索路径")
        binary=os.getenv("WHITE_RENDER_BIN") or shutil.which("blender")
        require(binary and Path(binary).is_file(),"请将渲染程序加入系统搜索路径")
        env=os.environ.copy()
        env["WHITE_RENDER_BIN"]=str(Path(binary).resolve())
        env["PYTHONUTF8"]="1"
        require(shutil.disk_usage(RUN).free>2*1024**3,"可用空间不足，请保留工作区")
        ctl=RUN/CFG["controller"]
        print("将使用原控制器单队列续渲，保留原验收阈值。已提示的低对比帧可能导致分镜封装暂停。",flush=True)
        trace=RUN/"本机启动记录.log"
        with trace.open("ab") as log:
            ret=subprocess.run([sys.executable,"-B",str(ctl),CFG["device"]],cwd=RUN,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        if PAUSE.exists():
            print("队列已返回，暂停标记保留。请确认没有遗留工作进程。")
        else:
            require(ret.returncode==0,"控制器退出，请核对本机记录和分镜验收，禁止直接重开")
            print("控制器已返回，请按交接计划复核两片完整性")

def main():
    action=sys.argv[1:] or ["检查"]
    if action==["检查"]:
        prepare()
        print("恢复核验结束，未启动渲染")
    elif action==["续渲"]:
        launch()
    elif action==["暂停"]:
        require(RUN.is_dir(),"请先核对当前工作区")
        PAUSE.touch(exist_ok=True)
        print("已提交暂停请求，请等待当前帧落盘和原队列退出")
    else:
        raise ValueError("可选操作为检查、续渲或暂停")

if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,ImportError,KeyError,IndexError,RuntimeError,zipfile.BadZipFile) as e:
        reason=str(e) if type(e) is ValueError and str(e) and all(c.isdigit() or "一"<=c<="鿿" or c in "，。" for c in str(e)) else "请检查软件依赖、数据完整性、互斥状态和可用空间"
        print("已停止本次操作，"+reason)
        sys.exit(1)

