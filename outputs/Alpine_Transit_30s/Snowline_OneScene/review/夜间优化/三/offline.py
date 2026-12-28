"""离线数值检查，只读已核准的审阅数据，不依赖三维应用。"""
from pathlib import Path
import hashlib
import json
import math
import sys
from types import SimpleNamespace as Obj
import runpy
import numpy as np
from PIL import Image

TOP = Path(__file__).resolve().parent
BASE = TOP.parents[2]
P = Obj(**runpy.run_path(str(TOP / "patch.py")))
_KEYS = {'f98a34753e2a47f22c085891863067358966adb636575bee475ba99cbd482995': ('b71094d99ecf18112d45d4ae666ae20f4d754bac801cea0cece7e1e73a095c0a', 0), 'fb744480288551664bbe64483204c0d6d3cf7a0bb5e92cf2b081ae7443e1e214': ('622e41cfcc057e9997819a09b58afbc3176e90db1e51e25b44d23bbfa6d70d0e', 1), '0c3d9170f1fd3c89835d958a875e421e1e28eacf32f64e12d114e0147ec02e85': ('0504edf4c709a9657dc6832cb4ce3d78d19cbd3bb2bbaa0485ec38e03dca1805', 2)}


def check(flag):
    if not flag:
        raise AssertionError("检查未通过")


def inputs():
    refs = {}
    for sub in BASE.iterdir():
        if not sub.is_dir() or sub.is_symlink():
            continue
        for p in sub.iterdir():
            key = hashlib.sha256(p.relative_to(BASE).as_posix().encode("utf8")).hexdigest()
            if key not in _KEYS:
                continue
            check(p.is_file() and 0 < p.stat().st_size < 1_000_000 and p.resolve() == p)
            data = p.read_bytes()
            check(hashlib.sha256(data).hexdigest() == _KEYS[key][0])
            refs[_KEYS[key][1]] = p
    check(len(refs) == 3)
    info = []
    for n in (1, 2):
        d = json.loads(refs[n].read_text("utf-8-sig"))
        matches = [v for v in d.values() if isinstance(v, dict)
                   and {"scene_name", "shot", "camera", "source"} <= v.keys()]
        check(len(matches) == 1)
        row = matches[0]
        info.append(tuple(row[k] for k in ("scene_name", "camera", "shot", "source")))
    check(info[0] == info[1] and info[0][3] == 586)
    check(info[0][2] in refs[0].stem)
    with Image.open(refs[0]) as im:
        check(im.size == (1024, 576))
        raw = np.array(im.convert("RGB"))
    return info[0][:2], raw


def soften(a):
    b = np.pad(a, 1, mode="edge")
    h, w = a.shape
    return sum(b[i:i+h, j:j+w] for i in range(3) for j in range(3)) / 9


def smooth(x):
    t = np.clip(x, 0, 1)
    return t*t*(3 - 2*t)


def geometry(h, w):
    y, x = np.ogrid[:h, :w]
    r2 = (((x+.5)/w-.414)/.245)**2 + (((y+.5)/h-.603)/.375)**2
    return r2, smooth((1-r2)/.72)


def expected(y, mask):
    soft = soften(soften(soften(y)))
    support = y + 3*np.maximum(soft-y, 0)
    rel = np.clip((soft-y)/np.maximum(.02, soft+y+.02), -.10, .10)
    return np.exp2(mask*smooth((support-.10)/.58)*(math.log2(.85)-rel))


# 最小合成接口替身。解释补丁实际创建的连线，另用上方独立公式核对。
class Port:
    def __init__(self, owner, name):
        self.node, self.name, self.identifier = owner, name, name
        self.links, self.default_value, self.enabled = [], 0., True
        self.type = "RGBA" if name == "Image" else "VALUE"


class Links:
    def new(self, out, dest):
        check(not dest.links)
        dest.links.append(Obj(from_node=out.node, from_socket=out, to_socket=dest))

    def remove(self, link):
        link.to_socket.links.remove(link)


class Nodes(list):
    def new(self, kind):
        inputs, outputs = {
            "CompositorNodeRLayers": ([], ["Image"]),
            "NodeGroupOutput": (["Image"], []),
            "CompositorNodeRGBToBW": (["Image"], ["Val"]),
            "CompositorNodeFilter": (["Factor", "Image"], ["Image"]),
            "ShaderNodeMath": (["A", "B"], ["Value"]),
            "CompositorNodeImageCoordinates": (["Image"], ["Pixel", "Normalized"]),
            "ShaderNodeSeparateXYZ": (["Vector"], ["X", "Y", "Z"]),
            "CompositorNodeImage": ([], ["Image"]),
            "CompositorNodeExposure": (["Image", "Exposure"], ["Image"]),
        }[kind]
        n = Obj(bl_idname=kind, location=(0, 0), name=kind, is_active_output=True, mute=False, type=kind, filter_type="")
        n.inputs = [Port(n, s) for s in inputs]
        n.outputs = [Port(n, s) for s in outputs]
        self.append(n)
        return n


class Tree(dict):
    def __init__(self):
        super().__init__()
        self.nodes = Nodes()
        self.links = Links()
        self.users = 0
        self.interface = Obj(new_socket=lambda **kw: None)

    def copy(self):
        from copy import deepcopy
        return deepcopy(self)


class Store(list):
    def new(self, *args, **kw):
        if "width" in kw:
            w, h = kw["width"], kw["height"]
            result = Obj(size=(w, h), update=lambda: None, users=0)
            def put(a):
                result.weights = a.reshape(h, w, 4)[::-1, :, 0].copy()
            result.pixels = Obj(foreach_set=put)
        else:
            result = Tree()
        self.append(result)
        return result

    def remove(self, obj):
        for i, v in enumerate(self):
            if v is obj:
                del self[i]
                return


def evaluate(tree, y):
    h, w = y.shape
    memo = {}

    def fetch(port):
        if not port.links:
            return port.default_value
        out = port.links[0].from_socket
        node = out.node
        if out in memo:
            return memo[out]
        kind = node.bl_idname
        if kind in ("CompositorNodeRLayers", "CompositorNodeRGBToBW"):
            result = y if not node.inputs else fetch(node.inputs[0])
        elif kind == "CompositorNodeImageCoordinates":
            check(out.name == "Normalized")
            result = ((np.arange(w)[None, :]+.5)/w, 1-(np.arange(h)[:, None]+.5)/h)
        elif kind == "ShaderNodeSeparateXYZ":
            result = fetch(node.inputs[0])[node.outputs.index(out)]
        elif kind == "CompositorNodeFilter":
            check(node.filter_type == "SOFTEN" and fetch(node.inputs[0]) == 1)
            result = soften(fetch(node.inputs[1]))
        elif kind == "CompositorNodeImage":
            result = node.image.weights
        elif kind == "ShaderNodeMath":
            op = {"MAXIMUM": np.maximum, "MINIMUM": np.minimum, "ADD": np.add,
                  "SUBTRACT": np.subtract, "MULTIPLY": np.multiply, "DIVIDE": np.divide}
            result = op[node.operation](*(fetch(v) for v in node.inputs))
            if node.use_clamp:
                result = np.clip(result, 0, 1)
        elif kind == "CompositorNodeExposure":
            result = fetch(node.inputs[0])*np.exp2(fetch(node.inputs[1]))
        else:
            raise AssertionError("未知运算")
        memo[out] = result
        return result

    return fetch(P._out(tree))


def run_graph(names, y):
    check("bpy" not in sys.modules)
    api = Obj(data=Obj(node_groups=Store(), images=Store()),
              types=Obj(CompositorNodeImageCoordinates=object))
    scene = Obj(name=names[0], camera=Obj(type="CAMERA", name=names[1]),
                render=Obj(use_compositing=False, use_border=False, use_multiview=False,
                           resolution_percentage=100, resolution_x=1024, resolution_y=576,
                           pixel_aspect_x=1, pixel_aspect_y=1),
                view_layers=[Obj(name="主层", use=True)], compositor_node_group=None)
    scene.objects = []
    scene.world = Obj(node_tree=Obj(as_pointer=lambda: 1, nodes=[
        Obj(mute=False, type="VOLUME", bl_idname="ShaderNodeVolumeScatter"),
        Obj(mute=False, type="OUTPUT", bl_idname="ShaderNodeOutputWorld", is_active_output=True,
            inputs=[Obj(name="Volume", is_linked=True)])]))
    scene.cycles = Obj(sample_clamp_direct=0., sample_clamp_indirect=3.)
    snapshot = P.inspect_scattering(scene)
    check(snapshot["体积输出连接"] == snapshot["散射候选"] == 1 and snapshot["光晕候选"] == 0)
    sys.modules["bpy"] = api
    try:
        original = scene.name
        scene.name = ""
        check(not P.apply(scene))
        scene.name = original
        scene.camera.name = ""
        check(not P.apply(scene))
        scene.camera.name = names[1]
        scene.render.use_border = True
        check(not P.apply(scene))
        scene.render.use_border = False
        check(scene.compositor_node_group is None and not scene.render.use_compositing)
        check(P.apply(scene) and P.verify(scene))
        tree = scene.compositor_node_group
        check(P.inspect_scattering(scene) == snapshot)
        check(P.apply(scene) and scene.compositor_node_group is tree)
        check(sum(n.bl_idname == "CompositorNodeExposure" for n in tree.nodes) == 1)
        output = evaluate(tree, y)
        _, mask = geometry(*y.shape)
        check(np.max(np.abs(output-y*expected(y, mask))) < 1e-10)
        full = np.full((54, 96), 4.)
        r2, _ = geometry(*full.shape)
        linear = evaluate(tree, full)
        check(np.allclose(linear[r2 < .16], 3.4) and np.all(linear[r2 >= 1] == 4))
        check(np.allclose(evaluate(tree, full*.01), .04))
        check(np.all(evaluate(tree, full*0) == 0))
        scene.render.use_compositing = False
        check(not P.verify(scene) and not P.apply(scene))
        check(P.restore(scene) and not scene.render.use_compositing)
        check(not P.restore(scene))
        scene.render.use_compositing = True
        old = Tree()
        scene.compositor_node_group = old
        try:
            P.apply(scene)
        except RuntimeError:
            pass
        else:
            raise AssertionError("应拒绝无效输出")
        check(scene.compositor_node_group is old and scene.render.use_compositing)
        source = old.nodes.new("CompositorNodeRLayers")
        dest = old.nodes.new("NodeGroupOutput")
        old.links.new(source.outputs[0], dest.inputs[0])
        old.as_pointer = lambda: 2
        old.nodes.append(Obj(mute=False, type="GLARE", name="光晕", bl_idname="CompositorNodeGlare"))
        check(P.inspect_scattering(scene)["光晕候选"] == 1)
        check(P.apply(scene) and P.verify(scene))
        check(P.inspect_scattering(scene)["光晕候选"] == 1)
        check(len(old.nodes) == 3 and P._out(old).links[0].from_node is source)
        check(P.restore(scene) and scene.compositor_node_group is old and scene.render.use_compositing)
        scene.render.use_compositing = False
        scene.render.resolution_x, scene.render.resolution_y = 96, 54
        del api.types.CompositorNodeImageCoordinates
        check(P.apply(scene) and P.verify(scene))
        check(np.allclose(evaluate(scene.compositor_node_group, full), linear, atol=1e-6))
        check(P.restore(scene) and scene.compositor_node_group is old and not scene.render.use_compositing)
        check(not api.data.node_groups and not api.data.images)
        return output
    finally:
        sys.modules.pop("bpy", None)

def measurements():
    names, raw = inputs()
    rgb = raw.astype(np.float64)/255.
    rgb = np.where(rgb <= .04045, rgb/12.92, ((rgb+.055)/1.055)**2.4)
    y = rgb @ np.array([.2126, .7152, .0722])
    after = run_graph(names, y)
    r2, mask = geometry(*y.shape)
    core, ring, far = r2 < .16, (r2 > .38) & (r2 < .82), r2 >= 1
    yy, xx = np.ogrid[:y.shape[0], :y.shape[1]]
    vertical = (abs(xx-484)<=2) & (yy>=284) & (yy<=306)
    horizontal = (abs(yy-418)<=2) & (xx>417) & (xx<480)
    bright = core & (y >= .80)
    gain = expected(y, mask)
    check(abs(after[core].sum()/y[core].sum()-.85) < .002)
    check(np.all(after[far] == y[far]) and np.all(gain <= 1.0000001))
    check(np.all((gain >= .79) & (gain <= 1.0000001)))
    def stat(chan, light):
        # 固定区域，通道饱和按重新编码并取整到八位计算。
        clipped = chan >= ((254.5/255+.055)/1.055)**2.4
        gx, gy = np.gradient(light)
        slope = np.hypot(gx, gy)
        def contrast(m):
            return float(slope[m].sum()/light[m].sum())
        def mean(m):
            return float(light[m].mean())
        def count(m):
            return int(np.count_nonzero(m))
        return {
            "核心均值": mean(core), "核心峰值": float(light[core].max()),
            "亮部均值": mean(bright), "雾环均值": mean(ring),
            "核心单通道触顶": count(clipped.any(-1) & core),
            "核心三通道触顶": count(clipped.all(-1) & core),
            "内区单通道触顶": count(clipped.any(-1) & ~far),
            "全图单通道触顶": count(clipped.any(-1)),
            "全图三通道触顶": count(clipped.all(-1)),
            "竖边相对梯度": contrast(vertical), "横边相对梯度": contrast(horizontal),
            "竖边绝对梯度": float(slope[vertical].mean()),
            "横边绝对梯度": float(slope[horizontal].mean()),
        }
    before, post = stat(rgb, y), stat(rgb*gain[:, :, None], after)
    check(post["核心单通道触顶"] == 0 and post["全图单通道触顶"] <= before["全图单通道触顶"])
    for k in ["竖边相对梯度", "横边相对梯度"]:
        check(post[k] > before[k])
    result = {k: [before[k], post[k]] for k in before}
    borders = (0., .16, .28, .38, .56, .82, 1., 1.2)
    for name, values in [("调整前环带均值", y), ("调整后环带均值", after)]:
        levels = [float(values[(r2>=a)&(r2<b)].mean()) for a,b in zip(borders,borders[1:])]
        check(np.all(np.diff(levels) < 0))
        result[name] = levels
    result["核心像素总数"] = int(core.sum())
    result["核心亮度比例"] = post["核心均值"]/before["核心均值"]
    result["核心等效档数"] = math.log2(result["核心亮度比例"])
    result["外区最大绝对差"] = float(np.max(abs(after[far]-y[far])))
    result["外区占比"] = float(far.mean())
    result["核心亮度质心位移像素"] = float(np.hypot(*[
        np.sum(c*(after*core))/after[core].sum()-np.sum(c*(y*core))/y[core].sum()
        for c in (xx, yy)]))
    result["线性均匀高光测试"] = [4.0, 3.4]
    return result


if __name__ == "__main__":
    try:
        stats = measurements()
        for label, val in stats.items():
            seq = val if isinstance(val, list) else [val]
            print(label, "、".join(str(round(x, 7)) for x in seq))
        print("通过离线检查，尚未通过画面验收")
    except Exception:
        print("离线检查未通过")
        sys.exit(1)
