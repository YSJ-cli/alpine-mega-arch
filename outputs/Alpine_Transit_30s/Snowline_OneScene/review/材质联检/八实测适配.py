"""第四次兼容。只处理已核实的实机差异。"""
import ast,sys
from pathlib import Path
from 联调适配 import install as base
def soften(menu):
    for value in ('Soften','SOFTEN'):
        try:
            menu.default_value=value
            if str(menu.default_value).upper()=='SOFTEN':return
        except (ValueError,TypeError):continue
    raise RuntimeError('滤镜柔化菜单不可用')
def audit_rejects(body, namespace, bus):
    # 只按守卫条件计数。返回条件的原值，保持短路顺序和原有验收。
    import ast
    func=next(n for n in body.body if isinstance(n,ast.FunctionDef) and n.lineno==143)
    bins=bus['匹配旁路诊断']={}
    def mark(line,position,positive,value,who):
        if bool(value)==positive:
            k=str(line)+'_'+str(position)
            bins.setdefault(k,set()).add(who.as_pointer())
            bus['排除项数']={key:len(items) for key,items in bins.items()}
        return value
    bus.pop('匹配旁路诊断')
    namespace['_audit_match']=mark
    who=next(n.target.id for n in ast.walk(func) if isinstance(n,ast.For) and n.lineno==146)
    hits=0
    for node in ast.walk(func):
        if not isinstance(node,ast.If) or node.lineno not in (147,154,161,165):continue
        expr=node.test
        if not isinstance(expr,ast.BoolOp):raise ValueError(242)
        expr.values=[ast.copy_location(ast.Call(func=ast.Name(id='_audit_match',ctx=ast.Load()),args=[ast.Constant(node.lineno),ast.Constant(i),ast.Constant(isinstance(expr.op,ast.Or)),v,ast.Name(id=who,ctx=ast.Load())],keywords=[]),v) for i,v in enumerate(expr.values)]
        hits+=1
    if hits!=4:raise ValueError(243)
    return ast.fix_missing_locations(body)

def install(module,slot,scene,note):
    m=base(module,slot,scene,note)
    if slot not in ('三','十'):return m
    src=Path(module.__file__).read_text(encoding='utf-8-sig')
    lines=src.splitlines()
    m._joint_note=note
    if slot=='三':
        m._joint_soften=soften
        line=lines[140]
        expr=ast.parse(line.strip()).body[0]
        assert isinstance(expr,ast.Assign) and expr.targets[0].attr=='default_value'
        lines[140]=line[:len(line)-len(line.lstrip())]+'_joint_soften('+ast.unparse(expr.targets[0].value)+')'
        tree=ast.parse('\n'.join(lines))
        body=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.lineno<141<n.end_lineno]
        assert len(body)==1
        exec(compile(ast.Module(body=body,type_ignores=[]),m.__file__,'exec'),vars(m))
        return m
    functions={f.lineno:f for f in ast.parse(src).body if isinstance(f,ast.FunctionDef)}
    finder=functions[143]
    arg=finder.args.args[0].arg
    identity=getattr(m,functions[110].name)
    hash_table=getattr(m,ast.parse(lines[149].strip()).body[0].value.func.value.id)
    assert len(hash_table)==94
    # 原筛选只遍历场景直连对象。使用实机计算图核对未直接链接的集合实例及唯一有效父级。
    import bpy,collections
    def candidates(scene):
        if scene!=bpy.context.scene:raise ValueError('非活动场景')
        pending={}
        counts=collections.Counter()
        for inst in bpy.context.evaluated_depsgraph_get().object_instances:
            obj=inst.object.original
            if obj.type!='MESH' or obj.hide_render or identity(obj.name) not in hash_table:continue
            ptr=obj.as_pointer()
            counts[ptr]+=1
            pending[ptr]=(obj,bool(inst.is_instance))
        note['physical_count']=len(pending)
        note['duplicate_count']=sum(v!=1 for v in counts.values())
        note['direct_count']=sum(identity(o.name) in hash_table for o in scene.objects)
        linked=set()
        entries=[]
        for ptr,(obj,instanced) in pending.items():
            if counts[ptr]!=1:continue
            owners=tuple(obj.users_scene)
            if owners!=(scene,) and not (not owners and instanced and len(bpy.data.scenes)==1):continue
            if not obj.parent or obj.parent.library or any(c.library for c in obj.users_collection):continue
            linked.add(ptr);entries.append(obj)
        note['unique_count']=len(entries)
        note['parent_count']=len(set(o.parent.as_pointer() for o in entries))
        note['single_slot']=sum(len(o.material_slots)==1 for o in entries)
        note['eligible_geometry']=sum(len(o.data.vertices)==hash_table[identity(o.name)][2] and len(o.data.polygons)==hash_table[identity(o.name)][3] for o in entries)
        if len(entries)!=94 or len(set(identity(o.name) for o in entries))!=94 or note['parent_count']!=1:
            raise ValueError('未找到唯一完整座舱')
        self_owners.clear();self_owners.update(linked)
        return entries
    self_owners=set()
    m._joint_candidates=candidates
    def owners(obj):
        if obj.as_pointer() not in self_owners:raise ValueError('对象未核实')
        return (scene,)
    # 这里的归属是上面从活动计算图得到的有效场景归属。
    m._joint_owners=owners
    class Scope(ast.NodeTransformer):
        def visit_Attribute(self,node):
            if node.attr=='objects' and isinstance(node.value,ast.Name) and node.value.id==arg:
                return ast.copy_location(ast.Call(func=ast.Name(id='_joint_candidates',ctx=ast.Load()),args=[node.value],keywords=[]),node)
            if node.attr=='users_scene':
                return ast.copy_location(ast.Call(func=ast.Name(id='_joint_owners',ctx=ast.Load()),args=[node.value],keywords=[]),node)
            return self.generic_visit(node)
    if 'raise' in lines[537]:lines[537]=lines[537].split('raise')[0]+'raise'
    installer=next(f for f in ast.parse('\n'.join(lines)).body if getattr(f,'lineno',0)==490)
    body=ast.fix_missing_locations(ast.Module(body=[Scope().visit(finder),installer],type_ignores=[]))

    # 保留原有识别、父级、网格拓扑、材质与容差。仅以原网格顶点实测局部边界。
    import math as _mx
    _metrics = dict(visited=0, cached_bad=0, mesh_bad=0, sentinel=0,
                    discrepancy=0, max_cache_error=0., max_mesh_error=0.,
                    max_mesh_offset=0., cache_ok_mesh_bad=0, nearest_error=0.,
                    min_axis=[0,0,0], max_axis=[0,0,0], bad_sizes=[], bad_delta=[],
                    comparison='vertex_bounds')
    note['boundary_validation']=_metrics
    def _measured_bounds(_o,_r):
        # 不改物体、坐标或缓存。直接从原网格取全部顶点，独立算出六个极值。
        import numpy as _np
        vv=_o.data.vertices
        if len(vv) != _r[2] or not len(vv) or len(_o.data.polygons)!=_r[3]:
            raise ValueError('网格计数异常')
        _coords=_np.empty(len(vv)*3,dtype=_np.float32)
        vv.foreach_get("co",_coords)
        _coords=_coords.reshape((-1,3))
        if not _np.isfinite(_coords).all():raise ValueError('网格坐标非有限')
        lo,hi=_coords.min(axis=0),_coords.max(axis=0)
        actual=tuple(float(x) for x in lo),tuple(float(x) for x in hi)
        cache=tuple(tuple(float(x) for x in q) for q in _o.bound_box)
        if len(cache)!=8 or not all(len(q)==3 and all(_mx.isfinite(v) for v in q) for q in cache):
            raise ValueError('边界无效')
        cc=tuple(zip(*cache))
        old=tuple(map(min,cc)),tuple(map(max,cc))
        ref=_r[4],_r[5]
        _m=_metrics
        _m['visited']+=1
        _m['sentinel']+=int(all(v==-1 for q in cache for v in q))
        def e(a,b):return max(abs(u-v) for q,r in zip(a,b) for u,v in zip(q,r))
        def passes(a,b):return all(m._near(q,r) for q,r in zip(a,b))
        oc,mc=passes(old,ref),passes(actual,ref)
        _m['cached_bad']+=int(not oc)
        _m['mesh_bad']+=int(not mc)
        _m['cache_ok_mesh_bad']+=int(oc and not mc)
        _m['discrepancy']+=int(not passes(old,actual))
        _m['max_cache_error']=max(_m['max_cache_error'],e(old,ref))
        _m['max_mesh_error']=max(_m['max_mesh_error'],e(actual,ref))
        _m['max_mesh_offset']=max(_m['max_mesh_offset'],e(old,actual))
        if not mc:
            _m['bad_sizes'].append([len(vv),len(_o.data.polygons)])
            _m['bad_delta'].append([[round(float(a-b),8) for a,b in zip(q,r)] for q,r in zip(actual,ref)])
            _m['nearest_error']=max(_m['nearest_error'],min((e(actual,(r[4],r[5])) for r in hash_table.values() if r[2:4]==_r[2:4]),default=1.e6))
            for ix,n in enumerate(('min_axis','max_axis')):
                for j in range(3): _m[n][j]+=int(not m._near((actual[ix][j],),(ref[ix][j],)))
        return [(x,y,z) for x in (actual[0][0],actual[1][0]) for y in (actual[0][1],actual[1][1]) for z in (actual[0][2],actual[1][2])]
    m._measured_bounds=_measured_bounds
    _bb=[n for n in ast.walk(body) if isinstance(n,ast.Attribute) and n.attr=='bound_box' and n.lineno==160]
    if len(_bb)!=1: raise RuntimeError('边界源发生变化')
    class _Bounds(ast.NodeTransformer):
        def visit_Attribute(self,n):
            if n is _bb[0]:
                return ast.copy_location(ast.Call(func=ast.Name(id='_measured_bounds',ctx=ast.Load()),args=[n.value,ast.Name(id='row',ctx=ast.Load())],keywords=[]),n)
            return self.generic_visit(n)
    body=ast.fix_missing_locations(_Bounds().visit(body))
    body=audit_rejects(body,vars(m),note)
    exec(compile(body,m.__file__,'exec'),vars(m))
    return m
