"""只调已核实的四种云体。入口只接收场景，不访问磁盘、相机、天空或队列。"""
from math import isclose

# 散射各向异性、原色、密度系数、映射下上界、局部步进倍率。
# 直连体积的系数取密度插口，带噪声的取连接到密度的乘数。
PROFILES = (
    (.43, (.950, .978, 1.), .001512, None, None, .70),
    (.42, (.780, .850, .940), .016, .070, 1.25, .75),
    (.50, (.780, .850, .940), .006, .050, 1.30, .92),
    (.45, (.780, .850, .940), .028, .055, 1.25, .80),
)

def _same(a, b):
    return isclose(a, b, abs_tol=0.000002, rel_tol=0.000012)

def _up(socket, expected):
    if len(socket.links) != 1:
        raise ValueError("云材质连线不符")
    node = socket.links[0].from_node
    if node.bl_idname != expected or getattr(node, "mute", False):
        raise ValueError("云材质节点不符")
    return node

def _scalar(socket):
    if socket.is_linked:
        raise ValueError("目标参数已被外部控制")
    return float(socket.default_value)

def _unit(mat):
    tree = mat.node_tree
    if not tree or getattr(tree, "animation_data", None) or getattr(mat, "animation_data", None):
        raise ValueError("云材质缺失或由动画控制")
    outputs = [n for n in tree.nodes
               if n.bl_idname == "ShaderNodeOutputMaterial" and n.is_active_output]
    if len(outputs) != 1:
        raise ValueError("云输出不唯一")
    vol = _up(outputs[0].inputs["Volume"], "ShaderNodeVolumePrincipled")
    attr = vol.inputs["Density Attribute"]
    if attr.is_linked or attr.default_value != "density":
        raise ValueError("体积网格不符")
    phase = _scalar(vol.inputs["Anisotropy"])
    color = vol.inputs["Color"]
    if color.is_linked:
        raise ValueError("云颜色已接入外部控制")
    density = vol.inputs["Density"]
    ramp = None
    if density.is_linked:
        gain = _up(density, "ShaderNodeMath")
        if gain.operation != "MULTIPLY":
            raise ValueError("云密度驱动不符")
        coefficient = _scalar(gain.inputs[1])
        ramp = _up(gain.inputs[0], "ShaderNodeMapRange")
        noise = _up(ramp.inputs["Value"], "ShaderNodeTexNoise")
        _up(noise.inputs["Vector"], "ShaderNodeNewGeometry")
    else:
        coefficient = _scalar(density)
    for index, row in enumerate(PROFILES):
        phase0, color0, coeff0, lo, hi, rate = row
        if not (_same(phase, phase0) and _same(coefficient, coeff0)):
            continue
        if not all(_same(color.default_value[k], color0[k]) for k in range(3)):
            continue
        if (ramp is None) != (lo is None):
            continue
        if ramp is not None and not _same(_scalar(ramp.inputs["To Min"]), lo):
            continue
        target = None if ramp is None else ramp.inputs["To Max"]
        if target is not None:
            if not _same(_scalar(target), hi):
                continue
        return index, target
    raise ValueError("云参数已变化，需重新比对")

def _collect(scene):
    # 只用有明确云归属的体积作锚点，复用体积数据的副本随共享材质一起生效。
    candidates = {}
    for obj in scene.objects:
        if obj.type != "VOLUME" or "cloud" not in obj.name.casefold():
            continue
        mats = obj.data.materials
        if len(mats) != 1 or mats[0] is None:
            raise ValueError("云材质槽不符")
        mat = mats[0]
        if not mat.node_tree:
            raise ValueError("缺少云节点树")
        if getattr(mat, "library", None) or getattr(obj.data, "library", None):
            raise ValueError("不修改外部链接材质")
        if getattr(obj, "material_slots", None) and obj.material_slots[0].material != mat:
            raise ValueError("存在对象级覆盖")
        # 此版有部分天气体积未连接输出，维持原状。
        outputs = [n for n in mat.node_tree.nodes
                   if n.bl_idname == "ShaderNodeOutputMaterial" and n.is_active_output]
        if len(outputs) == 1 and not outputs[0].inputs["Volume"].is_linked:
            continue
        idx, target = _unit(mat)
        if idx in candidates and candidates[idx][0] != mat:
            raise ValueError("云材质匹配不唯一")
        candidates[idx] = (mat, target, obj.data)
    if len(candidates) != len(PROFILES):
        raise ValueError("场景中四组目标云未全部匹配，不做部分修改")
    for obj in scene.objects:
        if obj.type != "VOLUME":
            continue
        for mat, _, data in candidates.values():
            if obj.data != data and any(m == mat for m in obj.data.materials):
                raise ValueError("目标云材质另有数据块引用")
    return candidates

def _change(scene, restore):
    candidates = _collect(scene)
    pending = []
    for idx, (mat, _, _) in candidates.items():
        row = PROFILES[idx]
        rate = row[5]
        settings = mat.cycles
        if not hasattr(settings, "volume_step_rate"):
            raise ValueError("当前引擎缺少材质体积步进设置")
        changes = [(settings, "volume_step_rate", 1.0, rate)]
        for owner, key, original, new in changes:
            live = float(getattr(owner, key))
            goal, other = (original, new) if restore else (new, original)
            if _same(live, goal):
                continue
            if not _same(live, other):
                raise ValueError("已有局部改动，停止写入")
            pending.append((owner, key, live, goal))
    done = []
    try:
        for owner, key, old, new in pending:
            setattr(owner, key, new)
            done.append((owner, key, old))
            if not _same(getattr(owner, key), new):
                raise ValueError("云参数超出引擎范围")
    except Exception:
        for owner, key, old in reversed(done):
            setattr(owner, key, old)
        raise
    return {"云材质数": len(candidates), "变化参数数": len(done), "撤回": restore}

def apply(scene):
    """完成场景装载和常规材质设置后调用。无逐帧处理。"""
    return _change(scene, False)

def revert(scene):
    """撤回本项参数，保留其他专项修改。"""
    return _change(scene, True)

