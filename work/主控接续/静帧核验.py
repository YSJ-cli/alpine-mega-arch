"""只读核验本轮三十九张原生 PNG。调用方从本地交付清单传入镜号、采样帧、原图路径。
仅接受本批限定的镜帧，诊断只回传计数和分类。像素统计用于定位风险，不能代替审美验收。
"""
from pathlib import Path
import struct
import zlib
from hashlib import sha256
from collections import Counter, defaultdict
import numpy as np
from PIL import Image

def inspect_native(path):
    p = Path(path)
    a = p.stat()
    if a.st_size <= 0 or not p.is_file() or p.suffix.lower() != '.png':
        raise ValueError('文件无效')
    with p.open('rb') as f:
        if f.read(8) != b'\x89PNG\r\n\x1a\n':
            raise ValueError('格式不符')
        idat = 0
        ihdr = 0
        while True:
            head = f.read(8)
            if len(head) != 8:
                raise ValueError('文件截断')
            n, kind = struct.unpack('>I4s', head)
            if not ihdr and kind != b'IHDR':
                raise ValueError('头信息缺失')
            if n > a.st_size - f.tell() - 4:
                raise ValueError('数据块截断')
            if kind == b'IHDR' and (ihdr or n != 13):
                raise ValueError('头信息异常')
            crc = zlib.crc32(kind)
            remaining = n
            while remaining:
                buf = f.read(min(remaining, 1048576))
                if not buf:
                    raise ValueError('读取未完成')
                crc = zlib.crc32(buf, crc)
                remaining -= len(buf)
            if f.read(4) != struct.pack('>I',crc):
                raise ValueError('校验失败')
            if kind == b'IHDR':
                ihdr = 1
                w,h,depth,color,codec,flt,interlace = struct.unpack('>IIBBBBB',buf)
                if (w,h) != (2560,1440):
                    raise ValueError('尺寸错误')
                if depth not in (8,16) or color not in (2,6) or codec or flt or interlace > 1:
                    raise ValueError('色彩或封装异常')
            elif kind == b'IDAT':
                idat += n
            elif kind == b'acTL':
                raise ValueError('非静帧')
            elif kind == b'IEND':
                if n or not idat or f.read(1):
                    raise ValueError('结束异常')
                break
    with Image.open(p) as im:
        im.load()
        if im.size != (2560,1440) or im.format != 'PNG':
            raise ValueError('解码不符')
        if 'A' in im.getbands() and im.getextrema()[-1][1] == 0:
            raise ValueError('完全透明')
        rgb = im.convert('RGB')
        digest = sha256(rgb.tobytes()).digest()
        gray = np.asarray(rgb.convert('L'))
        hist = np.bincount(gray.ravel(),minlength=256)
        if hist.max() == gray.size:
            raise ValueError('单色待查')
        dark = round(int(hist[:4].sum())*100/gray.size,2)
        white = round(int(hist[252:].sum())*100/gray.size,2)
        level = round(float(gray.mean()),1)
        std = round(float(gray.std()),1)
    b = p.stat()
    if (a.st_size,a.st_mtime_ns) != (b.st_size,b.st_mtime_ns):
        raise ValueError('写入中')
    return dict(摘要=digest,位深=depth,字节=a.st_size,暗部=dark,亮部=white,均值=level,反差=std)

def check(entries, cache=None):
    if cache is None:
        cache = {}
    errors = defaultdict(list)
    grouped = defaultdict(list)
    digests = {}
    paths = set()
    frames = set()
    for shot,frame,path in entries:
        if type(shot)!=int or not 1<=shot<=13 or type(frame)!=int or frame<0:
            errors[0].append('镜帧无效')
            continue
        try:
            file = Path(path).resolve(strict=True)
            if file in paths or (shot,frame) in frames:
                errors[shot].append('清单重复')
                continue
            paths.add(file)
            frames.add((shot,frame))
            st = file.stat()
            key = file,st.st_mtime_ns,st.st_size
            if key not in cache:
                cache[key] = inspect_native(file)
            res = cache[key]
            if res['摘要'] in digests:
                errors[shot].append('像素重复')
                errors[digests[res['摘要']]].append('像素重复')
            digests[res['摘要']] = shot
            grouped[shot].append((frame,res))
        except ValueError as e:
            errors[shot].append(str(e) if str(e) in ['清单重复','文件无效','格式不符','文件截断','头信息缺失','数据块截断','头信息异常','读取未完成','校验失败','尺寸错误','色彩或封装异常','非静帧','结束异常','解码不符','完全透明','单色待查','写入中'] else '需复核')
        except FileNotFoundError:
            errors[shot].append('未到件')
        except Exception:
            errors[shot].append('解码待查')
    for shot,rows in grouped.items():
        if len(rows)>3:
            errors[shot].append('多于三张')
    passed = sorted(k for k,v in grouped.items() if len(v)==3 and k not in errors)
    stats = [v for rows in grouped.values() for _,v in rows]
    flags = sorted({k for k,rows in grouped.items() for _,v in rows
                    if v['暗部']>50 or v['亮部']>40 or v['反差']<5})
    result = dict(已解码=len(stats),合齐镜号=passed,像素独立=len(digests),
                  待复核镜号=flags,异常={k:dict(Counter(v)) for k,v in errors.items()},
                  已核字节=sum(v['字节'] for v in stats),位深=sorted(set(v['位深'] for v in stats)))
    if stats:
        result.update(亮度范围=[min(v['均值'] for v in stats),max(v['均值'] for v in stats)],
                      最大近黑比例=max(v['暗部'] for v in stats),最大近白比例=max(v['亮部'] for v in stats))
    return result

