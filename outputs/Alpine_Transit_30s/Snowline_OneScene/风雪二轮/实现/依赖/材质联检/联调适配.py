"""仅用于内存试装。来源和十项交件均由组合入口校验；不回写交件。"""
import ast
from pathlib import Path
import math

def local_transform(obj, note):
    """在未进入活动视层的集合内部，直接按对象父级关系重建局部矩阵。"""
    import numpy as np
    raw = np.asarray(obj.matrix_local, dtype=float)
    if not np.isfinite(raw).all():
        raise ValueError('变换非有限')
    delta = float(np.abs(raw-np.eye(4)).max())
    note['local_error'] = round(delta,8)
    if delta <= 2e-5:
        return raw
    if obj.parent_type != 'OBJECT' or not obj.parent or obj.constraints or obj.animation_data:
        raise ValueError('存在无法静态求解的局部变换')
    basis = obj.matrix_basis
    corrected = np.asarray(obj.matrix_parent_inverse @ basis, dtype=float)
    if not np.isfinite(corrected).all():
        raise ValueError('局部重建失败')
    note['recomputed_error'] = round(float(np.abs(corrected-np.eye(4)).max()),8)
    note['static_parent'] = True
    return corrected

def install(module, slot, scene, note):
    if slot not in ('三','九'):
        return module
    src = Path(module.__file__).read_text(encoding='utf-8-sig')
    if slot == '三':
        attr = next((n for n in ('compositing_node_group','compositor_node_group') if hasattr(scene,n)),None)
        note['tree_api'] = 2 if attr=='compositing_node_group' else 1 if attr else 0
        if not attr or not hasattr(scene.render, 'use_compositing'):
            raise RuntimeError('未找到合成设置')
        src = src.replace('compositor_node_group',attr)
        # 保留原始异常链和回滚，在本地只登记类型与行号。
        lines=src.splitlines()
        if 'raise RuntimeError' in lines[287]:
            lines[287]=lines[287].split('raise')[0]+'raise'
        src='\n'.join(lines)
    else:
        tree=ast.parse(src)
        nodes=[n for n in ast.walk(tree) if isinstance(n,ast.Attribute) and n.attr=='matrix_local']
        if len(nodes)!=1 or not isinstance(nodes[0].value,ast.Name):
            raise RuntimeError('风挡交件接口已变更')
        node=nodes[0]
        fragment=ast.get_source_segment(src,node)
        if src.count(fragment)!=1:
            raise RuntimeError('变换读取不唯一')
        src=src.replace(fragment,'_snow_local('+node.value.id+',_snow_note)')
        module._snow_local=local_transform
        module._snow_note=note
    # 只替换受影响的函数定义，保留初始化过的离线数据和模块对象。
    body=[n for n in ast.parse(src).body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and any(w in ast.get_source_segment(src,n) for w in (('compositing_node_group','compositor_node_group') if slot=='三' else ('_snow_local',)))]
    if not body:
        raise RuntimeError('未定位兼容函数')
    exec(compile(ast.Module(body=body,type_ignores=[]),module.__file__,'exec'),vars(module))
    return module
