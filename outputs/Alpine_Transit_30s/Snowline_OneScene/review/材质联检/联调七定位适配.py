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
    body=audit_rejects(body,vars(m),note)
    exec(compile(body,m.__file__,'exec'),vars(m))
    return m
