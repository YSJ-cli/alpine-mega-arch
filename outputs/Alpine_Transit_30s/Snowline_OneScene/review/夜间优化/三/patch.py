"""第九镜独立合成。调用前选定相机、源帧并完成全场太阳设置，离镜时恢复。"""
import hashlib
import math

# 由制作映射、审阅记录和源场景交叉核对生成。名称不写入交件。
_BINDING = "ba70076c98f1374c5d28b02d9f800ccaad7ceca7060ee75ee6539482262039aa"
_MARK = "_backlight_local_grade_v1"
_PREV = _MARK + "_prior"
_ENABLED = _MARK + "_enabled"
_MASK = _MARK + "_mask"
_OWNER = _MARK + "_owner"
_FINAL = _MARK + "_out"
_CORE_EV = math.log2(0.85)
CENTER = (0.414, 0.603)  # 左上原点
RADII = (0.245, 0.375)
SOFT_PASSES = 3


def _matches(scene):
    camera = getattr(scene, "camera", None)
    if getattr(camera, "type", "") != "CAMERA":
        return False
    key = (getattr(scene, "name", "") + "\0" + camera.name).encode("utf8")
    return hashlib.sha256(key).hexdigest() == _BINDING


def _extent(scene):
    r = scene.render
    f = r.resolution_percentage
    return max(1, r.resolution_x * f // 100), max(1, r.resolution_y * f // 100)


def _valid_domain(scene):
    if not _matches(scene):
        return False
    r = scene.render
    w, h = _extent(scene)
    return (not r.use_border and not r.use_multiview and
            abs(w * r.pixel_aspect_x / (h * r.pixel_aspect_y) - 16 / 9) < .01)


def _graded(tree):
    return tree is not None and bool(tree.get(_MARK, False))


def _socket(ports, *names):
    for port in ports:
        if port.enabled and (port.name in names or port.identifier in names):
            return port
    raise RuntimeError("未找到兼容的合成插口")


def _feed(tree, socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    else:
        tree.links.new(value, socket)


class _Graph:
    def __init__(self, tree, source, dest):
        self.tree = tree
        self.x = source.node.location[0] + 300
        self.y = source.node.location[1]
        self.row = {}
        self.dest = dest

    def node(self, kind, label, col):
        n = self.tree.nodes.new(kind)
        n.label = label
        n.location = (self.x + col * 215, self.y - self.row.get(col, 0) * 260)
        self.row[col] = self.row.get(col, 0) + 1
        return n

    def op(self, mode, a, b, col, clamp=False):
        n = self.node("ShaderNodeMath", "", col)
        n.operation = mode
        n.use_clamp = clamp
        _feed(self.tree, n.inputs[0], a)
        _feed(self.tree, n.inputs[1], b)
        return n.outputs[0]

    def smooth(self, t, col):
        sq = self.op("MULTIPLY", t, t, col)
        m = self.op("MULTIPLY", t, -2, col)
        f = self.op("ADD", m, 3, col + 1)
        return self.op("MULTIPLY", sq, f, col + 2)

    def mask(self, source, scene, bpy):
        # 原生坐标以画面左下为原点。仅使用明确声明归一化的输出。
        coord = None
        if hasattr(bpy.types, "CompositorNodeImageCoordinates"):
            coord = self.node("CompositorNodeImageCoordinates", "画幅坐标", 0)
            if len(coord.inputs):
                _feed(self.tree, coord.inputs[0], source)
            uv = next((s for s in coord.outputs if s.enabled and
                       (s.name in ("Normalized", "UV", "Normalized Coordinates") or
                        s.identifier in ("Normalized", "UV", "Normalized Coordinates"))), None)
            if uv is not None:
                sep = self.node("ShaderNodeSeparateXYZ", "归一化位置", 1)
                _feed(self.tree, sep.inputs[0], uv)
                q = []
                for port, center, radius in zip(sep.outputs, (CENTER[0], 1 - CENTER[1]), RADII):
                    d = self.op("SUBTRACT", port, center, 2)
                    d = self.op("DIVIDE", d, radius, 3)
                    q.append(self.op("MULTIPLY", d, d, 4))
                r2 = self.op("ADD", q[0], q[1], 5)
                t = self.op("DIVIDE", self.op("SUBTRACT", 1, r2, 6), .72, 7, True)
                return self.smooth(t, 8)
            self.tree.nodes.remove(coord)

        # 兼容没有归一化输出的构建。仅分配临时单色数据，不读取或写出图像文件。
        import numpy as np
        w, h = _extent(scene)
        image = bpy.data.images.new("局部亮区权重", width=w, height=h,
                                    alpha=True, float_buffer=True, is_data=True)
        self.tree[_MASK] = image
        x = ((np.arange(w, dtype=np.float32) + .5) / w - CENTER[0]) / RADII[0]
        y = ((np.arange(h, dtype=np.float32) + .5) / h - (1 - CENTER[1])) / RADII[1]
        t = np.clip((1 - x[None, :]**2 - y[:, None]**2) / .72, 0, 1)
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[:, :, :3] = (t*t*(3-2*t))[:, :, None]
        image.pixels.foreach_set(rgba.ravel())
        image.update()
        node = self.node("CompositorNodeImage", "临时画幅权重", 8)
        node.image = image
        return _socket(node.outputs, "Image")

    def build(self, source, scene, bpy):
        op = self.op
        gray = self.node("CompositorNodeRGBToBW", "线性亮度", 0)
        _feed(self.tree, gray.inputs[0], source)
        lum = gray.outputs[0]
        # 只平滑取样支路，原始影像直达唯一的曝光节点。
        soft = lum
        for i in range(SOFT_PASSES):
            blur = self.node("CompositorNodeFilter", "局部亮度参考", 1+i)
            if hasattr(blur, "filter_type"):
                blur.filter_type = "SOFTEN"
            else:
                _socket(blur.inputs, "Filter", "Type", "Filter Type").default_value = "SOFTEN"
            _feed(self.tree, _socket(blur.inputs, "Fac", "Factor"), 1)
            _feed(self.tree, _socket(blur.inputs, "Image"), soft)
            soft = _socket(blur.outputs, "Image")
        diff = op("SUBTRACT", soft, lum, 4)
        high = op("MAXIMUM", diff, 0, 5)
        support = op("ADD", lum, op("MULTIPLY", high, 3, 6), 7)
        shoulder = op("DIVIDE", op("SUBTRACT", support, .10, 8), .58, 9, True)
        gate = self.smooth(shoulder, 10)
        denom = op("ADD", op("ADD", soft, lum, 4), .02, 5)
        ratio = op("DIVIDE", diff, op("MAXIMUM", denom, .02, 6), 7)
        relief = op("MINIMUM", op("MAXIMUM", ratio, -.10, 8), .10, 9)
        ev = op("SUBTRACT", _CORE_EV, relief, 10)
        mask = self.mask(source, scene, bpy)
        stop = op("MULTIPLY", op("MULTIPLY", gate, mask, 13), ev, 14)
        result = self.node("CompositorNodeExposure", "逆光亮部与轮廓", 15)
        result.name = _FINAL
        _feed(self.tree, _socket(result.inputs, "Image"), source)
        _feed(self.tree, _socket(result.inputs, "Exposure"), stop)
        _feed(self.tree, self.dest, _socket(result.outputs, "Image"))
        self.dest.node.location = (self.x + 16 * 215, self.y)


def _out(tree):
    outputs = [n for n in tree.nodes if n.bl_idname == "NodeGroupOutput" and n.is_active_output]
    if len(outputs) != 1:
        raise RuntimeError("合成输出不唯一")
    sockets = [s for s in outputs[0].inputs if s.type == "RGBA" and s.enabled]
    if not sockets or len(sockets[0].links) != 1:
        raise RuntimeError("缺少已连接的主图像输出")
    return sockets[0]


def _release(bpy, tree):
    mask = tree.get(_MASK)
    bpy.data.node_groups.remove(tree)
    if mask is not None and mask.users == 0:
        bpy.data.images.remove(mask)


def inspect_scattering(scene):
    """只读统计候选散射来源、合成光晕与采样截断。计数不代表实际能量。"""
    if not _matches(scene):
        return {}
    tree = getattr(scene, "compositor_node_group", None)
    if _graded(tree):
        active = bool(tree.get(_ENABLED))
        tree = tree.get(_PREV)
    else:
        active = bool(scene.render.use_compositing)
    seen = set()
    counts = {"体积输出连接": 0, "散射候选": 0, "光晕候选": 0}
    def walk(group):
        if group is None or group.as_pointer() in seen:
            return
        seen.add(group.as_pointer())
        for n in group.nodes:
            if n.mute:
                continue
            kind = n.bl_idname
            if kind in ("ShaderNodeOutputWorld", "ShaderNodeOutputMaterial"):
                if n.is_active_output and any(s.name == "Volume" and s.is_linked for s in n.inputs):
                    counts["体积输出连接"] += 1
            elif kind in ("ShaderNodeVolumeScatter", "ShaderNodeVolumePrincipled"):
                counts["散射候选"] += 1
            elif kind == "CompositorNodeGlare":
                counts["光晕候选"] += 1
            if n.type == "GROUP":
                walk(n.node_tree)
    if active:
        walk(tree)
    walk(getattr(scene.world, "node_tree", None))
    for obj in scene.objects:
        if not obj.hide_render:
            for slot in obj.material_slots:
                walk(getattr(slot.material, "node_tree", None))
    cycles = getattr(scene, "cycles", None)
    counts["直接光限幅"] = getattr(cycles, "sample_clamp_direct", None)
    counts["间接光限幅"] = getattr(cycles, "sample_clamp_indirect", None)
    return counts


def verify(scene):
    """只读核查，返回真假。"""
    if not _valid_domain(scene) or not scene.render.use_compositing:
        return False
    tree = getattr(scene, "compositor_node_group", None)
    if not _graded(tree) or tree.get(_OWNER) != _BINDING:
        return False
    try:
        node = _out(tree).links[0].from_node
        if node.name != _FINAL or node.bl_idname != "CompositorNodeExposure" or node.mute:
            return False
        if len(_socket(node.inputs, "Exposure").links) != 1 or len(_socket(node.inputs, "Image").links) != 1:
            return False
        mask = tree.get(_MASK)
        return mask is None or tuple(mask.size) == _extent(scene)
    except (RuntimeError, AttributeError, IndexError):
        return False


def apply(scene):
    """仅用于第九镜独立副本。成功或已接入返回真，镜头不符时无副作用地返回假。"""
    if not _valid_domain(scene) or not hasattr(scene, "compositor_node_group"):
        return False
    old = scene.compositor_node_group
    if _graded(old):
        return verify(scene)
    enabled = scene.render.use_compositing
    import bpy
    if old is not None and enabled:
        if any(n.name == _FINAL for n in old.nodes):
            return False
        tree = old.copy()
        tree.use_fake_user = False
    else:
        tree = bpy.data.node_groups.new("逆光建筑局部处理", "CompositorNodeTree")
    try:
        tree[_MARK] = True
        tree[_OWNER] = _BINDING
        tree[_ENABLED] = bool(enabled)
        if old is not None:
            tree[_PREV] = old
        if enabled and old is not None:
            dest = _out(tree)
            source = dest.links[0].from_socket
            tree.links.remove(dest.links[0])
        else:
            layers = [vl for vl in scene.view_layers if vl.use]
            if len(layers) != 1:
                raise RuntimeError("无法唯一确定渲染层")
            tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            dest = _socket(tree.nodes.new("NodeGroupOutput").inputs, "Image")
            layer = tree.nodes.new("CompositorNodeRLayers")
            layer.scene = scene
            layer.layer = layers[0].name
            source = _socket(layer.outputs, "Image")
        _Graph(tree, source, dest).build(source, scene, bpy)
        scene.compositor_node_group = tree
        scene.render.use_compositing = True
        if not verify(scene):
            raise RuntimeError("接入自检失败")
        return True
    except Exception:
        scene.compositor_node_group = old
        scene.render.use_compositing = enabled
        _release(bpy, tree)
        raise RuntimeError("局部处理未接入，已回退") from None


def restore(scene):
    """单镜结束后恢复先前合成开关、原节点树并释放临时数据。"""
    tree = getattr(scene, "compositor_node_group", None)
    if not _graded(tree) or tree.get(_OWNER) != _BINDING:
        return False
    import bpy
    scene.compositor_node_group = tree.get(_PREV)
    scene.render.use_compositing = bool(tree[_ENABLED])
    if tree.users == 0:
        _release(bpy, tree)
    return True
