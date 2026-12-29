"""Offline integrity check for the handoff files. No Blender, downloads or changes."""
import argparse
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
MAIN = '巨构/山体08/雪线巨拱_联合09B_高低雪线.blend'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(2**20), b''):
            h.update(chunk)
    return h.hexdigest()


def manifest():
    data = json.loads((BASE / 'manifest.json').read_text(encoding='utf-8'))
    for key in data:
        path = BASE / key
        if path.resolve() == BASE or BASE not in path.resolve().parents:
            raise ValueError('路径越界 ' + key)
    return data


def check(path, expected, sizes_only=False):
    if not path.is_file():
        return '文件缺失'
    size = path.stat().st_size
    if size != expected['size']:
        if size < 1024 and path.read_bytes().startswith(b'version https://git-lfs.github.com/spec/v1'):
            return '仅有 LFS 指针'
        return '大小不符'
    if not sizes_only and digest(path) != expected['sha256']:
        return 'SHA-256 不符'
    return ''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--main', action='store_true', help='只检查 09B 工程与原始两张 WebP')
    parser.add_argument('--sizes', action='store_true', help='只检查文件大小和未取回的指针')
    args = parser.parse_args()
    items = manifest()
    if args.main:
        items = {k: items[k] for k in (MAIN, '巨构/山体08/artist_rock.webp', '巨构/山体08/artist_snow.webp')}
    bad = 0
    total = 0
    for key, item in items.items():
        try:
            reason = check(BASE / key, item, args.sizes)
        except OSError as e:
            reason = str(e)
        if reason:
            print(reason, key)
            bad += 1
        else:
            total += item['size']
    print('仅大小' if args.sizes else '大小与 SHA-256', len(items)-bad, '/', len(items), '相符', total, '字节')
    return int(bool(bad))


if __name__ == '__main__':
    raise SystemExit(main())
