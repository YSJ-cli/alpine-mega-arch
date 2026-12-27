"""用当前仓库内的场景检查或启动四百八十行白模。默认只检查。"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "package.json").read_text(encoding="utf-8"))
TEMPLATE = HERE / "template"
WORK = HERE / "work"
SCENE = HERE.parent / CONFIG["scene"]


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def plan_data():
    return json.loads((TEMPLATE / CONFIG["plan"]).read_text(encoding="utf-8"))


def check():
    require(os.name == "nt", "本版控制器在 Windows 上运行。")
    require(sys.version_info >= (3, 10) and __debug__, "请用常规模式的 Python 3.10 或以上版本。")
    require(not os.environ.get("PYTHONOPTIMIZE"), "请关闭 Python 优化模式，保留渲染校验。")
    require(not WORK.is_symlink() and WORK.resolve().parent == HERE, "工作目录不能重定向。")
    require(SCENE.is_file() and SCENE.stat().st_size > 1024, "场景未就绪，请先在仓库根目录运行 git lfs pull。")
    for name, expected in CONFIG["template_hashes"].items():
        path = TEMPLATE / name
        require(path.is_file() and file_hash(path) == expected, "分镜模板与发布时不一致，请检查文件及换行设置。")
        if path.suffix == ".py":
            compile(path.read_bytes(), name, "exec")
    plan = plan_data()
    require(file_hash(SCENE) == plan[CONFIG["hash_key"]], "场景与本批白模不匹配，请检查分支和大文件。")
    require(plan[CONFIG["size_key"]] == [854, 480] and plan[CONFIG["fps_key"]] == 30, "画幅或帧率不匹配。")
    expected = 1
    for start, end in sorted((s[CONFIG["first"]], s[CONFIG["last"]]) for s in plan[CONFIG["shots_key"]].values()):
        require(start == expected and end >= start, "分镜帧号不连续。")
        expected = end + 1
    require(expected == 2083, "分镜总帧数异常。")
    from PIL import Image
    exe = os.environ.get("BLENDER_EXE") or shutil.which("blender")
    if not exe:
        candidates = sorted((Path(os.environ["ProgramFiles"]) / "Blender Foundation").glob("Blender 5.2*/blender.exe"))
        exe = candidates[-1] if candidates else None
    require(exe and Path(exe).is_file(), "未找到 Blender，请设置 BLENDER_EXE。")
    require(shutil.which("ffmpeg") and shutil.which("ffprobe"), "请将 FFmpeg 和 FFprobe 加入系统搜索路径。")
    queue = Path(os.environ.get("CLAY_SHARED_QUEUE") or HERE / "queue_runner.py").resolve()
    require(queue.is_file(), "找不到共享队列入口。")
    print("检查通过。白模共十三段，二千零八十二帧，画幅八百五十四乘四百八十，帧率三十。")
    return str(Path(exe).resolve()), str(queue)


def prepare():
    plan = plan_data()
    plan[CONFIG["source_key"]] = str(SCENE.resolve())
    current = WORK / CONFIG["plan"]
    id_keys = CONFIG["run_keys"]
    if WORK.exists():
        require(current.is_file(), "已有工作区缺少计划，请保留现场并检查。")
        saved = json.loads(current.read_text(encoding="utf-8-sig"))
        for key in id_keys:
            plan[key] = saved[key]
        require(plan == saved, "已有工作区与本次计划不同，已保留原进度。")
        for name in CONFIG["template_hashes"]:
            if name != CONFIG["plan"]:
                f = WORK / name
                require(f.is_file() and file_hash(f) == CONFIG["template_hashes"][name], "已有工作区脚本或分镜已变化，已保留原进度。")
        return
    for key in id_keys:
        plan[key] = str(uuid.uuid4())
    temp = HERE / ("work-init-" + uuid.uuid4().hex)
    temp.mkdir()
    for d in CONFIG["directories"]:
        (temp / d).mkdir(exist_ok=True)
    for name in CONFIG["template_hashes"]:
        if name != CONFIG["plan"]:
            shutil.copyfile(TEMPLATE / name, temp / name)
    (temp / CONFIG["plan"]).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.rename(WORK)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--prepare", action="store_true", help="生成本地工作区，不渲染")
    choice.add_argument("--render", action="store_true", help="启动或继续白模")
    args = parser.parse_args()
    exe, queue = check()
    if not args.prepare and not args.render:
        return
    prepare()
    if args.prepare:
        print("白模工作区已就绪，未启动渲染。")
        return
    env = dict(os.environ, CLAY_BLENDER=exe, CLAY_QUEUE=queue, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    raise SystemExit(subprocess.call([sys.executable, "-B", str(WORK / CONFIG["controller"])],
                                   cwd=WORK, env=env, creationflags=subprocess.IDLE_PRIORITY_CLASS))


if __name__ == "__main__":
    main()
