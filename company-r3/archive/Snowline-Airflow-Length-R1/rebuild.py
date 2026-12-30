"""Blender 5.3.1 background only. Rebuild a stand-alone appendable Collection from V7 and the verified shell cache."""
import sys
sys.dont_write_bytecode=True
import os,hashlib,json,math
import bpy as b
import numpy as np
from pathlib import Path
P=Path(os.environ['AF_ROOT']).resolve()
D=Path(os.environ['AF_DATA'])
SRC=Path(os.environ['AF_V7'])
OUT=P/os.environ.get('AF_OUTPUT','贴壁气流_四档长度_R1.blend')
assert b.app.background and not b.context.preferences.filepaths.use_scripts_auto_execute
assert b.app.version[:3]==(5,3,1)
assert P.drive.upper()=='D:' and P==Path.cwd().resolve() and OUT.resolve().parent==P
assert OUT.suffix=='.blend' and not OUT.exists()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
        return h.hexdigest()
checks=read(P/'audit/inputs.json')
for key,f in [('kit',SRC),('profile',P/'profile.json'),('contacts',P/'contacts.npz'),
              ('routes',D/'routes.npy'),('domains',D/'domains.json')]:
    assert sha(f)==checks[key],key
b.context.preferences.filepaths.file_preview_type='NONE'
b.context.preferences.filepaths.save_version=0
b.ops.wm.open_mainfile(filepath=str(SRC),load_ui=False,use_scripts=False)
s=b.context.scene;d=b.data
assert len(s.objects)==287 and len(d.materials)==1 and len(d.images)==2
assert all(i.packed_file for i in d.images) and not d.libraries and not d.texts
assert s.frame_current==752 and s.render.fps==30
s.render.threads_mode='FIXED';s.render.threads=2;s.render.filepath='//'
s.cycles.device='CPU'
root=next(c for c in d.collections if c.name.startswith('SL_AIR_07'))
root.name='SL_AIR_07_L4_R1 | 贴壁气流 · 四档长度'
root['说明']='按原坐标整组追加，关闭其他气流版。V7 六档横截面保留。四档有效弧长 36%、56%、78%、100%。离壁段、纹理输运和相位沿用 V7。近景保护区平滑回原长。接触边界按静态建筑裁切。'
root['几何基准']='V5 结构子集，世界坐标，第 752 帧。改建筑或移动气流时重核防穿。'
root['版本']='R1';root['四档数量']=[51,51,51,51]
for c in root.children:c.name=c.name.replace('SL07 |','SL07L4 |')
mat=d.materials[0];mat.name='SL07L4 · 雪雾 | 保留 V7 卷吸与输运'
for group in d.node_groups:group.name=group.name.replace('SL07 ·','SL07L4 ·')
g=mat.node_tree
fade=g.nodes['消散']
u=fade.inputs[0].links[0].from_socket
assert u.node.operation=='DIVIDE' and g.nodes['迎风与尾迹'].inputs[0].links[0].from_socket==u
weight=g.nodes['近景保护'].outputs[0]
def link(what,socket):
    if isinstance(what,b.types.NodeSocket):g.links.new(what,socket)
    else:socket.default_value=what
def binary(label,op,a,b,x,y):
    n=g.nodes.new('ShaderNodeMath');n.name=label;n.label=label;n.operation=op
    n.location=(x,y);n.width=205;n.select=False
    link(a,n.inputs[0]);link(b,n.inputs[1]);return n.outputs[0]
# The original u must feed the path atlas, the vortex, and the head/tail weight unchanged.
# Only the argument to the extinction ramp uses the new coordinate.
low=min(n.location.y-n.height for n in g.nodes)-480
attr=g.nodes.new('ShaderNodeAttribute');attr.attribute_type='OBJECT'
attr.attribute_name='sl_r1_end';attr.name='R1 · 路径终点';attr.label='四档 · 固定终点'
attr.location=(-4350,low);attr.select=False
delta=binary('R1 · 缩短量','SUBTRACT',1.,attr.outputs['Fac'],-4050,low)
amount=binary('R1 · 近景回原长','MULTIPLY',weight,delta,-3780,low)
end=binary('R1 · 有效终点','SUBTRACT',1.,amount,-3510,low)
urn=binary('R1 · 只改消散','DIVIDE',u,end,-3240,low)
g.links.remove(fade.inputs[0].links[0]);link(urn,fade.inputs[0])
fade.label='消散 · 四档平滑收尾'
obs={o['编号']:o for o in root.all_objects}
profiles=read(P/'profile.json')
assert len(obs)==len(profiles)==287
m=0;count=0
with np.load(P/'contacts.npz',allow_pickle=False) as cache:
    for e in profiles:
        no=e['no'];o=obs[no];assert o['宽度档']==e['width']
        o.name=o.name.replace('V7 雾','R1 雾')
        o['长度档']=int(e['level']);o['长度名称']=e['label']
        o['有效弧长比例']=float(e['fraction']);o['消散前有效弧长m']=float(e['arc_m'])
        o['sl_r1_end']=float(e['x_ratio']);o['静态防穿裁切']=bool(e['guard'])
        o.id_properties_ui('sl_r1_end').update(min=.05,max=1.,description='固定轴向消散终点。已按离壁后有效弧长反查路径，勿改 sl_length。')
        if not e['guard']:
            o.data.name=o.name;continue
        v=cache['v%d'%no];t=cache['t%d'%no]
        old=o.data;me=d.meshes.new(o.name)
        me.vertices.add(len(v));me.vertices.foreach_set('co',v.ravel())
        me.loops.add(t.size);me.loops.foreach_set('vertex_index',t.ravel())
        me.polygons.add(len(t));me.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype='i4'))
        me.update(calc_edges=True)
        assert len(me.vertices)==len(v) and len(me.polygons)==len(t)
        me.materials.append(mat);o.data=me
        if not old.users:d.meshes.remove(old)
        m+=1;count+=len(t)
assert m==137 and count==3642374 and len(d.meshes)==287
s.frame_set(752);b.context.view_layer.update()
assert len(root.children)==15 and all(o.active_material==mat and o.display_type=='WIRE' for o in obs.values())
print('AF assembled',len(obs),m,count,flush=True)
assert not OUT.exists() and b.context.preferences.filepaths.file_preview_type=='NONE'
result=b.ops.wm.save_as_mainfile(filepath=str(OUT),check_existing=True,relative_remap=False,compress=True,copy=True)
assert 'FINISHED' in result and OUT.is_file() and sha(SRC)==checks['kit']
print('AF saved',OUT.stat().st_size,flush=True)
