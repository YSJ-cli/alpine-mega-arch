"""从交付的两台履带车 GLB 无损提取 12 张原始 4K PNG。已有修改会保留。"""
from pathlib import Path
import json
import struct

ROOT = Path(__file__).resolve().parent


def images(model):
    source = ROOT / 'GLB' / (model + '.glb')
    with source.open('rb') as fp:
        magic, version, size, n, kind = struct.unpack('<4sIII4s', fp.read(20))
        if (magic, version, size, kind) != (b'glTF', 2, source.stat().st_size, b'JSON'):
            raise ValueError(f'{source.name} 数据不完整，请运行 git lfs pull')
        data = json.loads(fp.read(n))
        length, kind = struct.unpack('<I4s', fp.read(8))
        offset = fp.tell()
        if kind != b'BIN\x00' or offset + length != size:
            raise ValueError(source)
        names = {f'{model}_{part}_{channel}' for part in ('Hull', 'RunningGear')
                 for channel in ('BaseColor', 'NormalGL', 'ORM')}
        for info in data['images']:
            name = info['name']
            names.remove(name)
            view = data['bufferViews'][info['bufferView']]
            start, count = view.get('byteOffset', 0), view['byteLength']
            if view['buffer'] != 0 or start < 0 or count <= 0 or start + count > length:
                raise ValueError(name)
            fp.seek(offset + start)
            buf = fp.read(count)
            if not buf.startswith(b'\x89PNG\r\n\x1a\n') or struct.unpack('>II', buf[16:24]) != (4096, 4096):
                raise ValueError(name)
            yield ROOT / 'Textures' / model / (name + '.png'), buf
        if names:
            raise ValueError(names)


def main():
    for model in ('SALVAGE-04', 'EXPLORER-07'):
        for path, buf in images(model):
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                print('已存在' if path.read_bytes() == buf else '保留本地修改', path.name)
                continue
            with path.open('xb') as out:
                out.write(buf)
            print('已提取', path.name)


if __name__ == '__main__':
    main()
