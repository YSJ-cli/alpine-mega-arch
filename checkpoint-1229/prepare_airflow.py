"""Build a new, independent airflow working copy. Never execute production scripts."""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from verify import BASE, check, digest, manifest

GROUPS = ('巨构/贴壁气流-', '巨构查阅/贴壁气流-', '巨构/合片06/wind/')
TABLES = ('巨构/贴壁气流-V5/v4-before.json', '巨构/贴壁气流-V6/before.json', '巨构/贴壁气流-V7/before.json')


def original_key(full):
    path = full.replace('\\', '/')
    for prefix in ('/巨构/', '/巨构查阅/'):
        if prefix in path:
            return prefix[1:] + path.split(prefix, 1)[1]
    raise ValueError('找不到旧路径 ' + full)


def relocate(dst, key):
    p = dst / key
    if p.suffix not in ('.py', '.ps1') or '/deps/' in key:
        return False
    content = p.read_bytes()
    old = content.decode('utf-8-sig')
    if 'D:/巨构查阅' not in old and 'C:/Users/' not in old:
        return False
    # Use forward slashes in Python literals. Escape apostrophes for each language.
    def quote(folder):
        return folder.as_posix().replace("'", "''" if p.suffix == '.ps1' else "\\'")
    new = old.replace('D:/巨构查阅/制作交接-5857916/outputs', quote(BASE.parent / 'outputs'))
    new = new.replace('D:/巨构查阅/', quote(dst / '巨构查阅') + '/')
    if key.endswith('/run.ps1'):
        new, count = re.subn(r"(?m)^\$py='C:/Users/[^']+/python.exe'", lambda _: "$py='" + quote(Path(sys.executable)) + "'", new)
        if count != 1:
            raise ValueError(key)
    if new == old:
        raise ValueError(key)
    if p.suffix == '.py':
        compile(new, str(p), 'exec')
    encoding = 'utf-8-sig' if p.suffix == '.ps1' or content.startswith(b'\xef\xbb\xbf') else 'utf-8'
    p.write_bytes(new.encode(encoding))
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='副本新目录，须在仓库外且尚不存在')
    args = parser.parse_args()
    dst = args.folder.resolve()
    if dst.exists() or dst == BASE.parent or BASE.parent in dst.parents or not dst.parent.is_dir():
        parser.error('请指定仓库外的新目录，父目录须存在。不会覆盖已有目录。')
    items = {k: v for k, v in manifest().items() if k.startswith(GROUPS) or k == '巨构/AGENTS.md'}
    required = sum(v['size'] for v in items.values())
    if shutil.disk_usage(dst.parent).free < required + 64 * 1024**2:
        parser.error('空间不足，请预留约 9 GB')
    for k, v in items.items():
        reason = check(BASE / k, v, sizes_only=True)
        if reason:
            parser.error(reason + ' ' + k)
    dst.mkdir()
    flag = dst / '复制未完成.txt'
    flag.write_text('副本校验完成前请勿使用。', encoding='utf8')
    changed = {}
    for k, v in items.items():
        p = dst / k
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BASE / k, p)
        reason = check(p, v)
        if reason:
            raise ValueError(reason + ' ' + k)
        if relocate(dst, k):
            changed[k] = digest(p)
    # Source tables stay in Git. Cross-check all original digests before adapting copies.
    counts = []
    for key in TABLES:
        table = dst / key
        doc = json.loads(table.read_text(encoding='utf-8-sig'))
        rows = [(r['Path'], r['Hash']) for r in doc] if isinstance(doc, list) else doc.items()
        result = {}
        for original, value in rows:
            k = original_key(original)
            if value.lower() != items[k]['sha256']:
                raise ValueError('依赖原始摘要不符 ' + k)
            result[str(dst / k)] = changed.get(k, items[k]['sha256'])
        if len(result) != len(doc):
            raise ValueError(key)
        counts.append(len(result))
        if isinstance(doc, list):
            result = [{'Hash': v.upper(), 'Path': k} for k, v in result.items()]
        table.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    (dst / '本机脚本变更.json').write_text(json.dumps(changed, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copyfile(BASE.parent / 'AGENTS.md', dst / 'AGENTS.md')
    flag.unlink()
    print(dst, '独立气流副本', len(items), '项，路径调整', len(changed), '份，依赖', counts)
    print('只复制和校验了文件，未运行制作脚本。保留当前路径，移动后请从原件重建。')


if __name__ == '__main__':
    main()
