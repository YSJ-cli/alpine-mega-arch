"""校验第三次优化快照，在空白位置还原独立副本。全程离线，不启动场景软件。"""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
REPO = SOURCE.parents[1]


def check(ok):
    if not ok:
        raise ValueError("文件内容不符合快照清单")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def path_at(base, key):
    path = (base / key).resolve()
    check(path.is_relative_to(base) and path != base)
    return path


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def expand(value, root):
    if isinstance(value, dict):
        return {k: expand(v, root) for k, v in value.items()}
    if isinstance(value, list):
        return [expand(v, root) for v in value]
    if isinstance(value, str) and value.startswith("@ROOT@/"):
        return str(path_at(root, value[7:]))
    return value


def main():
    idx = read(HERE / "交付清单.json")
    files = idx["文件"]
    for key, item in files.items():
        p = path_at(SOURCE, key)
        check(p.is_file() and p.stat().st_size == item["字节"] and digest(p) == item["摘要"])
        if p.suffix == ".py":
            compile(p.read_text(encoding="utf-8-sig"), p.name, "exec")
        elif p.suffix == ".json":
            read(p)
        elif p.suffix == ".npz":
            with zipfile.ZipFile(p) as array:
                check(array.testzip() is None and all(v.endswith(".npy") for v in array.namelist()))
    plan = read(path_at(SOURCE, idx["计划"]))
    check(len(list(plan.values())[-1]) == 38)
    group_record = path_at(SOURCE, idx["专项记录"]).read_text(encoding="utf-8-sig")
    check(len(idx["十项候选"]) == 10 and len(set(idx["十项候选"])) == 10)
    check(all(files[s]["摘要"] in group_record for s in idx["十项候选"]))
    code = [f for f in files.values() if f["用途"].endswith("候选代码")]
    check(len(code) == 34 and all(f["摘要"] in group_record for f in code))
    print("十组候选、三十四份专项源码和三十八项计划已核对。")
    for key, h in idx["基准"].items():
        p = path_at(SOURCE, key)
        if not p.is_file() or digest(p) != h:
            print("基准文件缺失或不匹配。请先完整取回该分支和大文件，再重试。")
            return 2
    check(next(iter(idx["基准"].values())) == list(plan.values())[1])
    if "--check" in sys.argv:
        print("离线完整性检查完成。未执行场景、渲染或验收。")
        return 0
    parent = REPO.parent
    if len(sys.argv) > 1:
        parent = Path(sys.argv[1]).resolve()
    check(parent.is_dir() and not parent.is_relative_to(REPO))
    check(shutil.disk_usage(parent).free > 1100000000)
    dest = Path(tempfile.mkdtemp(prefix="第三次复验副本-", dir=parent)).resolve()
    for key in idx["基准"]:
        to = path_at(dest, key)
        to.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path_at(SOURCE, key), to)
        check(digest(to) == idx["基准"][key])
    converted = 0
    for key, info in files.items():
        src = path_at(SOURCE, key)
        if src.is_relative_to(HERE / "输入"):
            to = path_at(dest, src.relative_to(HERE / "输入"))
            to.parent.mkdir(exist_ok=True, parents=True)
            check(not to.exists())
            obj = expand(read(src), dest)
            to.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            check(read(to) == obj)
            converted += 1
        elif not src.is_relative_to(HERE):
            to = path_at(dest, key)
            to.parent.mkdir(exist_ok=True, parents=True)
            check(not to.exists())
            shutil.copyfile(src, to)
            check(digest(to) == info["摘要"])
    check(converted == 14)
    scene = str(path_at(dest, next(iter(idx["基准"]))))
    for key in idx["场景配置"]:
        check(scene in list(read(path_at(dest, key)).values()))
    for key in idx["十项候选"]:
        check(path_at(dest, key).is_file())
    print("已在所选目录生成独立复验副本。默认位置在仓库同级。")
    print("只完成了内容和恢复检查。未运行场景，所有候选仍待验收。")
    return 0


if __name__ == "__main__":
    try:
        rc = main()
    except Exception as ex:
        print("检查未完成。请核对完整分支、大文件、可写空间和解释器版本。")
        rc = 1
    if sys.platform == "win32" and len(sys.argv) == 1 and sys.stdin.isatty():
        input("按回车键退出。")
    raise SystemExit(rc)
