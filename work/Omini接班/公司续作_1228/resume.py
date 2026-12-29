"""Check the Snowline stills handoff. Rendering requires both --shot and --blender."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parent
RUNNER = BASE / '静帧39.py'
FOLDER = '主片39张静帧PNG'


def require(test, reason):
    if not test:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(2 ** 20), b''):
            h.update(part)
    return h.hexdigest()


def inventory(folder, plan):
    known = {r['file']: r for r in plan['frames']}
    index = folder / '静帧索引.json'
    require(not index.with_suffix('.tmp').exists(), '存在写入中的临时索引，请先确认其他作业状态')
    data = read(index) if index.is_file() else None
    present = {p.name for p in folder.glob('*.png')}
    rows = data['records'] if data is not None else []
    if data is not None:
        require(data['source'] == plan['source'] and data['resolution'] == [2560, 1440]
                and data['format'] == 'PNG' and data['lossless'] is True, '索引来源或格式不匹配')
    names = {r['file'] for r in rows}
    require(len(names) == len(rows) and names == present and names <= set(known),
            '原图与索引不一致。请补齐配套文件，或另用空目录，勿覆盖已有原件')
    hashes = set()
    for row in rows:
        filename = row['file']
        expected = known[filename]
        file = folder / filename
        require(all(row[k] == expected[k] for k in ('shot', 'sample', 'frame'))
                and (row['width'], row['height']) == (2560, 1440)
                and row['lossless'] is True and row['format'] == 'PNG', '镜帧或规格不匹配 ' + filename)
        require(file.resolve().parent == folder.resolve() and file.stat().st_size == row['size'] > 0
                and digest(file) == row['sha256'], '文件校验失败 ' + filename)
        hashes.add(row['sha256'])
    require(len(hashes) == len(rows), '发现重复文件，请先复核')
    missing = [r for r in plan['frames'] if r['file'] not in names]
    print(f'本机索引与文件匹配 {len(rows)}/39，缺 {len(missing)} 张', flush=True)
    if missing:
        s = missing[0]['shot']
        print(f'第一个有缺口的镜头 {s:02d}，缺帧', *[r['frame'] for r in missing if r['shot'] == s], flush=True)
    if not rows:
        print('本目录没有已完成原图。原机器已完成前三镜，建议先复制原图和配套索引。')
    return missing


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source', required=True, type=Path, help='合并实装.blend')
    cli.add_argument('--out', required=True, type=Path, help='主片39张静帧PNG 的上级目录')
    cli.add_argument('--blender', type=Path)
    cli.add_argument('--shot', type=int, choices=range(1, 14))
    opt = cli.parse_args()
    require(bool(opt.blender) == bool(opt.shot), '出图必须同时指定 --blender 和 --shot')
    plan = read(BASE / 'frames.json')
    src, out = opt.source.resolve(), opt.out.resolve()
    require(src.name == plan['source'] and src.is_file(), '请指定合并实装.blend 原件')
    require(out.name != FOLDER and not (out / '静帧索引.json').exists(), '--out 应指向静帧目录的上一级')
    require(not out.exists() or out.is_dir(), '输出根目录无效')
    require(digest(RUNNER) == plan['runner_sha256'], '原取帧脚本与断点不符')
    require(src.stat().st_size == plan['source_bytes'] and digest(src) == plan['source_sha256'],
            '合并实装.blend 与四项重开记录不符，请核对原件')
    folder = out / FOLDER
    require(not folder.exists() or folder.is_dir(), '静帧输出位置已被文件占用')
    missing = inventory(folder, plan)
    if not opt.shot:
        print('只读检查完成，未启动 Blender')
        return
    shot = opt.shot
    if not any(r['shot'] == shot for r in missing):
        print('该镜已齐，跳过')
        return
    exe = opt.blender.resolve()
    require(exe.is_file(), '找不到 Blender 程序')
    out.mkdir(parents=True, exist_ok=True)
    lock = out / '.snowline-stills.lock'
    with lock.open('x') as handle:
        try:
            handle.write(str(shot))
            handle.flush()
            with tempfile.TemporaryDirectory(prefix='snowline-') as tmp:
                runtime = Path(tmp)
                cfg = runtime / '镜头复验' / '投产配置.json'
                cfg.parent.mkdir()
                cfg.write_text(json.dumps(dict(src=str(src), out=str(out), samples=plan['samples'])),
                               encoding='utf-8')
                script = runtime / RUNNER.name
                shutil.copyfile(RUNNER, script)
                subprocess.run([str(exe), '-b', str(src), '--python-exit-code', '1',
                                '-P', str(script), '--', '--shot', str(shot)], check=True)
            remain = inventory(folder, plan)
            require(not any(r['shot'] == shot for r in remain), '出图不齐，请核对 Blender 日志')
        finally:
            handle.close()
            lock.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        print('停止检查或出图', error, file=sys.stderr)
        sys.exit(1)
