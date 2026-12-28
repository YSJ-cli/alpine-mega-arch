"""Run with Python 3.9+ after Git LFS checkout. Only reads listed files."""
import hashlib
from pathlib import Path


def verify(directory):
    root = Path(directory).resolve()
    total, count = 0, 0
    failures = []
    with (root / 'SHA256SUMS.sha256').open(encoding='utf-8') as manifest:
        for row in manifest:
            expected, name = row.rstrip('\n').split('  ', 1)
            path = (root / name).resolve()
            if root not in path.parents or not path.is_file():
                failures.append(name)
                continue
            digest = hashlib.sha256()
            with path.open('rb') as f:
                for block in iter(lambda: f.read(2 ** 20), b''):
                    digest.update(block)
                    total += len(block)
            if digest.hexdigest() != expected:
                failures.append(name)
            count += 1
    if failures or count == 0:
        raise SystemExit('文件缺失或内容不同。请检查本地修改与 Git LFS 下载。\n' + '\n'.join(failures))
    print(f'OK  {count} files  {total:,} bytes')


if __name__ == '__main__':
    verify(Path(__file__).resolve().parent)
