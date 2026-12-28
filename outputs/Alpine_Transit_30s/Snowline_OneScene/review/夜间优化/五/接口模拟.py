"""场景接口模拟回归。只调用候选，不启动三维程序。"""
import sys
sys.dont_write_bytecode=True
import ast,runpy,types,inspect
from types import SimpleNamespace as Record
from pathlib import Path
import numpy as np
import hashlib

HOME=Path(__file__).resolve().parent
if 'bpy' in sys.modules:raise RuntimeError('只允许普通离线解释器')
ctx=runpy.run_path(str(HOME/'离线复测.py'),run_name='第五项验证工具')
require=ctx['require'];optics=ctx['optics'];candidate=ctx['api'];settings=candidate['_CFG']

class Object(dict):
    def __init__(self,name,data=None):
        super().__init__()
        self.name=name;self.data=data;self.hide_render=False;self.hide_viewport=False
        self.parent=None;self.type='MESH';self.users=0
        self.cycles=Record(use_deform_motion=True,use_motion_blur=True)
    def __eq__(self,o):return self is o
    def __ne__(self,o):return not self is o

class Mesh(Object):
    def __init__(self,name):
        super().__init__(name);self.materials=[]
        self.polygons=Record(foreach_set=self.assign)
    def clear_geometry(self):self.vertices=[];self.faces=[]
    def from_pydata(self,verts,edges,faces):
        self.vertices=verts;self.faces=faces
    def assign(self,label,values):
        require(len(values)==len(self.faces),'面数不符')
        self.levels=values
    def update(self):pass

class Pool(list):
    def __init__(self,builder):self.builder=builder
    def get(self,name):return next((x for x in self if x.name==name),None)
    def new(self,*args):
        v=self.builder(*args);self.append(v);return v
    def remove(self,x,do_unlink=False):super().remove(x)
    def link(self,x):require(x in self,'未登记网格')

class Material(Object):
    def __init__(self,name):
        super().__init__(name)
        def new(key):
            return Record(inputs=[Record() for i in range(3)],outputs=[Record()])
        self.node_tree=Record(nodes=Record(clear=lambda:None,new=new),links=Record(new=lambda *_:None))

class Camera:
    type='PERSP'
    def __init__(self,f):
        pos,r,self.f,c=optics(f)
        self.matrix_world=Record(translation=pos,to_quaternion=lambda:
                                      Record(normalized=lambda:Record(to_matrix=lambda:r)))
        self.data=self
    def view_frame(self,scene):
        return [(x/self.f,y/self.f,-1) for x in (-512.,512.) for y in (-288.,288.)]

def run():
    pool=Pool(Object);meshes=Pool(Mesh);materials=Pool(Material)
    api=Record(data=Record(objects=pool,meshes=meshes,materials=materials),
               app=Record(handlers=Record(frame_change_post=[])))
    sys.modules['bpy']=api
    g=candidate['apply'].__globals__
    # 模拟对象的匿名别名由真实绑定指纹代替，正式候选不修改。
    table={};digest=g['_digest']
    for i,sig in enumerate(settings['legacy']):
        obj=pool.new('模拟旧层'+str(i));obj.hide_render=bool(i%2);table[obj.name]=sig
    g['_digest']=lambda s:table.get(s,digest(s))
    other=pool.new('保留的非风雪物体')
    saved=[(o.hide_render,o.hide_viewport) for o in pool]
    scene=Record(objects=pool,frame_end=2082,render=Record(fps=30,fps_base=1.),
                 collection=Record(objects=pool),as_pointer=lambda:123)
    def go(frame,offset=0,sub=0.):
        scene.frame_current=frame-offset;scene.frame_subframe=sub;scene.camera=Camera(frame)
    def fail(fn):
        try:fn()
        except ValueError:return
        raise AssertionError('应拒绝不匹配的现场')
    try:
        go(211)
        first=pool.pop(0)
        fail(lambda:candidate['apply'](scene))
        require(not api.app.handlers.frame_change_post and not meshes,'缺层时有残留')
        pool.insert(0,first);scene.render.fps=25
        fail(lambda:candidate['apply'](scene));scene.render.fps=30
        info=candidate['apply'](scene)
        require(info['替换层数']==12 and info['镜序']==2,'接管不全')
        first_shape=np.array(meshes[0].vertices)
        candidate['apply'](scene)
        require(len(api.app.handlers.frame_change_post)==len(meshes)==1 and len(materials)==5,'重复挂接')
        callback=api.app.handlers.frame_change_post[0]
        hold=None
        for f,sub in [(180,0.),(181,.25),(240,0.),(241,0.),(474,0.),(1632,0.),(1633,0.),
                      (1868,0.),(1992,0.),(1993,0.),(2082,0.),(211,0.)]:
            go(f,sub=sub);callback(scene,None);r=candidate['verify'](scene)
            require(r['全局帧']==f+sub and r['粒子数']>0,'时间戳不符')
            if f==1868:hold=np.array(meshes[0].vertices)
        require(np.array_equal(first_shape,np.array(meshes[0].vertices)),'跳帧后状态不一致')
        require(not other.hide_render and not other.hide_viewport,'改变了无关对象')
        require(candidate['remove'](scene) and not candidate['remove'](scene),'卸载不幂等')
        require(saved==[(o.hide_render,o.hide_viewport) for o in pool],'原状态未恢复')
        require(not api.app.handlers.frame_change_post and not meshes and not materials,'场景资源残留')
        go(1868,1632);scene.frame_end=450
        candidate['apply'](scene,offset=1632)
        require(np.array_equal(np.array(meshes[0].vertices),hold),'独立段与全局几何不一致')
        candidate['remove'](scene)
        require(saved==[(o.hide_render,o.hide_viewport) for o in pool],'局部卸载失败')
    finally:
        g['_digest']=digest
        del sys.modules['bpy']
    return True

def postcheck(source):
    """只编译实际后期函数，不调用其图片读写分支。"""
    node=ast.parse(source).body[0]
    out=candidate['adapt_post'](source,474)
    compile(out,'<离线核查>','exec')
    changed=[a.lineno-node.lineno+211 for a,b in zip(node.body,out.body[0].body)
             if ast.dump(a)!=ast.dump(b)]
    require(changed==[243,246,268],'后期变更超出风雪范围')
    require(len(node.body)==len(out.body[0].body),'后期语句缺失')
    for fn in (lambda:candidate['adapt_post'](source,211),
               lambda:candidate['adapt_post'](source.replace('0.086','0.756') if '0.086' in source
                    else source.replace('220301','220302'),474)):
        try:fn()
        except ValueError:pass
        else:raise AssertionError('后期保护未生效')
    return True

def actual_postcheck():
    """在工程根的直属脚本组内只读匹配标定函数。仅创建函数定义，不导入生产程序。"""
    sourcefile=None;source=None
    for file in sorted(HOME.parents[2].glob('*/*.py')):
        if file.parent==HOME.parents[1] or file.stat().st_size>500000:continue
        lines=file.read_text(encoding='utf-8-sig').splitlines()
        if len(lines)<307:continue
        part='\n'.join(lines[210:307])
        key=hashlib.sha256('\n'.join(q.rstrip() for q in part.splitlines()).encode()).hexdigest()
        if key==settings['pre']:
            sourcefile=file;source=part;break
    require(source is not None,'未找到当前标定的后期版本')
    postcheck(source)
    module=types.ModuleType('离线候选后期')
    tree=ast.parse('\n'*210+source);func=tree.body[0]
    require(len(tree.body)==1 and isinstance(func,ast.FunctionDef) and not func.decorator_list
            and not func.returns and not any(a.annotation for a in func.args.args)
            and all(isinstance(q,ast.Constant) for q in func.args.defaults),'定义含外部动作')
    exec(compile(tree,str(sourcefile),'exec'),vars(module))
    original=getattr(module,func.name)
    undo=candidate['bind_post'](module,474)
    require(getattr(module,func.name) is not original,'后期未挂接')
    undo()
    require(getattr(module,func.name) is original,'后期未恢复')
    return True

if __name__=='__main__':
    run();actual_postcheck()
    print('场景接口模拟通过，未做三维运行和画面验收')
