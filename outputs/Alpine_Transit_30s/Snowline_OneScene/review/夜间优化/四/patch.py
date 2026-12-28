"""货车独立第二镜。只接收显示变换后的直通道副本，不挂接渲染器，不写文件。"""
import json
import math
from pathlib import Path
from typing import NamedTuple
import numpy as np


class Plan(NamedTuple):
    shot: str
    camera: str
    source_scene: str
    lens: float
    first: int
    last: int
    source_first: int
    output_key: int
    source_key: int


class DisplayFrame(NamedTuple):
    pixels: np.ndarray
    shot: str
    output: int
    source: int
    source_scene: str
    camera: str
    lens: float
    scope: str
    encoding: str
    view: str
    native_materials: bool
    clean: bool
    masks: object = None


class _Processed(np.ndarray):
    """只标记候选缓冲，禁止用它作为下一次原始输入。"""


class Candidate(NamedTuple):
    pixels: np.ndarray
    reason: str
    applied: bool


SCOPE = "货车独立段"
DISPLAY = "sRGB-full-straight"
LUMA = np.array([.2126, .7152, .0722], dtype=np.float32)
LUMA.flags.writeable = False


def _unique(values):
    items = list(values)
    if len(items) != 1:
        raise ValueError("计划记录不唯一")
    return items[0]


def _match(row, test):
    return _unique(v for k, v in row.items() if test(k.lower()))


def project_plan():
    """仅读同一审阅目录中的独立货车计划。镜次按独立输出锚点确定。"""
    import re
    folder = Path(__file__).resolve().parents[2]
    p = _unique(p for p in folder.glob("*.json")
                if re.search("truck.*plan|plan.*truck|货车", p.name, re.I))
    if p.is_symlink() or p.stat().st_size > 65536:
        raise ValueError("计划文件不符合预期")
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    group = _unique(v for v in data.values() if isinstance(v, dict) and len(v) == 5
                    and all(isinstance(q, dict) and "camera" in q and "scene" in q
                            and "f" in {k.lower() for k in q} for q in v.values()))
    def anchors(q):
        return (_match(q, lambda k: k.startswith("out")), _match(q, lambda k: k == "f"),
                _match(q, lambda k: k.endswith(("src", "source"))))
    rows = sorted(group.items(), key=lambda item: anchors(item[1])[0])
    key, q = rows[1]
    at, local, src = anchors(q)
    following, offset, _ = anchors(rows[2][1])
    start, stop = at - local + 1, following - offset
    lens = _match(q, lambda k: k.startswith("lens"))
    if (not all(type(z) is int for z in (at, local, src, following, offset))
            or (at, local, src, start, stop) != (169, 70, 310, 100, 238)
            or not math.isclose(lens, 16.9, abs_tol=.001)
            or not q["camera"] or not q["scene"] or q["camera"] != rows[2][1]["camera"]):
        raise ValueError("独立段版本或时间映射变化，需复核")
    return Plan(key, q["camera"], q["scene"], lens, start, stop, src-local+1, at, src)


def capture(scene, pixels, *, shot, output, source_scene, scope, encoding, clean, masks=None):
    """可选只读适配。必须在原始建场、机位、材质和色彩设置完成后取得快照。"""
    try:
        settings = scene.view_settings
        native = (not scene.render.use_sequencer and not scene.render.use_compositing
                  and len(scene.view_layers) > 0
                  and all(v.material_override is None for v in scene.view_layers))
        if (scene.frame_subframe != 0 or not native or scene.render.engine != "CYCLES"
                or scene.display_settings.display_device != "sRGB"
                or not math.isclose(settings.gamma, 1., abs_tol=1.e-5)
                or settings.use_curve_mapping):
            return None
        return DisplayFrame(pixels, shot, output, scene.frame_current, source_scene,
                            scene.camera.name, scene.camera.data.lens, scope, encoding,
                            settings.view_transform, native, clean, masks)
    except (AttributeError, ReferenceError, ValueError, TypeError, RuntimeError):
        return None


def _eligible(frame, plan):
    return (isinstance(frame, DisplayFrame) and frame.scope == SCOPE
            and frame.clean is True and frame.native_materials is True
            and frame.encoding == DISPLAY and frame.view == "AgX"
            and frame.shot == plan.shot and frame.camera == plan.camera
            and frame.source_scene == plan.source_scene
            and type(frame.output) is int and type(frame.source) is int
            and plan.first <= frame.output <= plan.last
            and frame.source - plan.source_first == frame.output - plan.first
            and isinstance(frame.lens, (int, float)) and math.isfinite(frame.lens)
            and abs(frame.lens-plan.lens) <= .001)


def _smooth(x):
    u = np.clip(x, 0., 1.)
    return u*u*u*(10. + u*(-15. + 6.*u))


def _lift(y):
    return 5. * _smooth((y-9.)/27.) * _smooth((88.-y)/52.)


def _base(y):
    # 只平滑增量的驱动量。邻域相差十七级即断开，原像素不卷积。
    h, w = y.shape
    p = np.pad(y, 2, mode="edge")
    total = np.zeros_like(y)
    norm = np.zeros_like(y)
    kernel = (1., 4., 6., 4., 1.)
    for i, a in enumerate(kernel):
        for j, b in enumerate(kernel):
            t = p[i:i+h, j:j+w]
            diff = t-y
            wgt = a*b*np.maximum(1.-diff*diff/289., 0.)**2
            total += wgt*diff
            norm += wgt
    # 连续细纹往往沿一个方向相近。四向均不连续时，才加强颗粒抑制。
    rough = np.full_like(y, 9.)
    for dy, dx in ((1,0), (0,1), (1,1), (1,-1)):
        u, v = 2+dy, 2+dx
        a = p[u:u+h, v:v+w]
        u, v = 2-dy, 2-dx
        b = p[u:u+h, v:v+w]
        rough = np.minimum(rough, abs(a-y)+abs(b-y))
    return y + total/norm, _smooth(rough/4.)


def _mask(masks, shape):
    if masks is None:
        return None
    if type(masks) is not dict or set(masks) != {"车身", "轮胎", "背景"}:
        raise ValueError("分区遮罩不完整")
    result = np.zeros(shape, dtype=np.float32)
    for a in masks.values():
        if (type(a) is not np.ndarray or a.shape != shape or a.dtype.kind not in "bf"
                or not np.isfinite(a).all() or np.min(a)<0. or np.max(a)>1.):
            raise ValueError("分区遮罩数值不合法")
        np.maximum(result, a, out=result)
    return result


def _validate(pixels):
    """八位、十六位全范围，或零至一浮点。直通道，半透明与透明像素原样保留。"""
    if (type(pixels) is not np.ndarray or pixels.ndim != 3 or pixels.shape[2] not in (3, 4)
            or min(pixels.shape) == 0 or pixels.dtype not in
            (np.uint8, np.uint16, np.float32, np.float64)):
        raise ValueError("帧格式不支持")
    if pixels.dtype.kind == "f" and (not np.isfinite(pixels).all() or
                                     pixels.min()<0. or pixels.max()>1.):
        raise ValueError("浮点帧超出显示范围")


def _process(pixels, masks=None):
    _validate(pixels)
    limit = float(np.iinfo(pixels.dtype).max) if pixels.dtype.kind == "u" else 1.
    h, w, c = pixels.shape
    mask = _mask(masks, (h,w))
    result = pixels.copy()
    for a in range(0, h, 128):
        b = min(a+128, h)
        lo, hi = max(a-2, 0), min(b+2, h)
        cut = slice(a-lo, b-lo)
        x = pixels[lo:hi, :, :3].astype(np.float32) * (255./limit)
        y = x[...,0]*LUMA[0] + x[...,1]*LUMA[1] + x[...,2]*LUMA[2]
        low, grain = _base(y)
        base = low[cut]
        y, rgb = y[cut], x[cut]
        peak = rgb.max(axis=-1)
        direct = _lift(y)
        delta = direct + np.clip(_lift(base)-direct, -1.5, 1.5)
        # 暗平区限制颗粒增幅，收敛到原图的每像素细节。只调增量，不做时域降噪。
        detail = y-base
        delta -= (.09+.12*grain[cut])*detail*np.exp(-detail*detail/50.)*_smooth((base-8.)/8.)*_smooth((77.-base)/30.)
        delta = np.maximum(delta, 0.)
        delta *= _smooth((y-8.)/6.) * _smooth((88.-y)/8.) * _smooth((95.-peak)/23.)
        if mask is not None:
            delta *= mask[a:b]
        active = (y > 8.) & (y < 88.) & (peak < 95.) & (delta > 0.)
        if c == 4:
            active &= pixels[a:b,:,3] == limit
        if not np.any(active):
            continue
        gain = np.minimum(.20, np.minimum(delta[active]/y[active], 6./peak[active]))
        old = pixels[a:b,:, :3][active].astype(np.float64)
        new = old*(1.+gain.astype(np.float64)[:,None])
        if pixels.dtype.kind == "u":
            new = np.rint(new)
        result[a:b,:,:3][active] = np.clip(new, 0., limit).astype(pixels.dtype)
    result.flags.writeable = False
    return result.view(_Processed)


def apply(scene):
    """入口接受已核对的显示帧适配对象。缺条件返回空值，候选再次传入直接复用。"""
    if isinstance(scene, Candidate):
        return scene
    if not isinstance(scene, DisplayFrame):
        return None
    try:
        if not _eligible(scene, project_plan()):
            return None
        pixels = _process(scene.pixels, scene.masks)
        return Candidate(pixels, "独立暗部候选，未通过画面验收", True)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, AttributeError):
        return None


def apply_sequence(frames):
    """整段入口。先核对所有帧和遮罩，再逐帧生成候选。整段不符则无输出。"""
    try:
        plan = project_plan()
        if len(frames) != plan.last-plan.first+1:
            return
        signature = None
        for i, frame in enumerate(frames):
            if (not _eligible(frame, plan) or frame.output != plan.first+i
                    or type(frame.pixels) is not np.ndarray):
                return
            x = frame.pixels
            _validate(x)
            key = (x.shape, x.dtype, frame.masks is not None)
            if signature is not None and signature != key:
                return
            signature = key
            _mask(frame.masks, x.shape[:2])
    except (OSError, ValueError, TypeError, KeyError, OverflowError, AttributeError):
        return
    for frame in frames:
        yield Candidate(_process(frame.pixels, frame.masks), "独立暗部候选，未通过画面验收", True)


def revert(scene):
    """返回保留的输入，不生成逆曲线。"""
    return scene.pixels if isinstance(scene, DisplayFrame) else None
