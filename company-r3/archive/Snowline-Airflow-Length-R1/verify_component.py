"""Verify a fresh append and native reopen. Only inspect datablock values, no media generation."""
import sys
sys.dont_write_bytecode=True
import os,hashlib,json,math,collections
import bpy as b
import numpy as np
from pathlib import Path
P=Path(os.environ['AF_ROOT']);D=Path(os.environ['AF_DATA']);SRC=Path(os.environ['AF_V7'])
f=P/os.environ.get('AF_OUTPUT','贴壁气流_四档长度_R1.blend')
report=P/'audit'/os.environ.get('AF_REPORT','reopen.json')
assert not report.exists() and report.resolve().parent==(P/'audit').resolve() and f.resolve().parent==P.resolve()
assert b.app.background and not b.context.preferences.filepaths.use_scripts_auto_execute
assert b.app.version[:3]==(5,3,1)
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as fp:
        for a in iter(lambda:fp.read(1048576),b''):h.update(a)
    return h.hexdigest()
def digest(m):return hashlib.sha256(m).hexdigest()
def mesh(o):
    v=np.empty((len(o.data.vertices),3),np.float32)
    o.data.vertices.foreach_get('co',v.ravel())
    loop=np.empty(len(o.data.loops),np.int32)
    o.data.loops.foreach_get('vertex_index',loop)
    return digest(v),digest(loop)
def pack():
    assert len(b.data.images)==2 and all(i.packed_file and i.colorspace_settings.name=='Non-Color' and i.alpha_mode=='CHANNEL_PACKED' for i in b.data.images)
    return {i.name:digest(i.packed_file.data) for i in b.data.images}
def records(o):
    return (dict(o.items()),[list(r) for r in o.matrix_world],o.hide_render,o.hide_viewport,o.visible_camera,
            o.visible_shadow,o.visible_transmission,o.visible_diffuse,o.visible_glossy,o.visible_volume_scatter)
def ctrl():
    groups=[g for g in b.data.node_groups if '横风积分' in g.name]
    assert len(groups)==1
    g=groups[0];assert len(g.animation_data.drivers)==1
    d=g.animation_data.drivers[0].driver
    assert d.expression=='frame' and d.type=='SCRIPTED' and not d.variables
    ret={k:g.nodes[k].outputs[0].default_value for k in ('Density','Speed','WindMS','Gust','Eddy')}
    assert ret==dict(Density=.5,Speed=6.,WindMS=31.,Gust=1.,Eddy=1.)
    return g,ret
def nodes(tree):
    def val(v):
        if not hasattr(v,'default_value'):return None
        x=v.default_value
        if isinstance(x,(int,float,str,bool)) or x is None:return x
        try:return tuple(x)
        except TypeError:return None
    result={}
    for n in tree.nodes:
        conf=tuple(getattr(n,key,None) for key in ('type','operation','interpolation','interpolation_type','attribute_type','attribute_name','vector_type','convert_from','convert_to','extension','clamp','mute'))
        src=[(k.name,val(k),[(l.from_node.name,l.from_socket.identifier) for l in k.links]) for k in n.inputs]
        result[n.name]=(conf,src,[val(z) for z in n.outputs] if n.type=='VALUE' else [],getattr(getattr(n,'image',None),'name',None))
    return result
def snapshot():
    return {g.name.split(' · ',1)[1]:nodes(g) for g in b.data.node_groups}
audit=read(P/'audit/inputs.json')
assert sha(SRC)==audit['kit'] and sha(P/'profile.json')==audit['profile'] and sha(D/'routes.npy')==audit['routes']
profile={p['no']:p for p in read(P/'profile.json')}
domain={e['no']:e for e in read(D/'domains.json')}
routes=np.load(D/'routes.npy',allow_pickle=False)
meta=read(P/'audit/mesh.json')
b.ops.wm.open_mainfile(filepath=str(SRC),load_ui=False,use_scripts=False)
b.context.scene.frame_set(752)
orig={o['编号']:records(o) for o in b.context.scene.objects}
base={o['编号']:mesh(o) for o in b.context.scene.objects if not profile[o['编号']]['guard']}
packs=pack();timer=ctrl()[1];orig_graph=nodes(b.data.materials[0].node_tree);orig_groups=snapshot()
orig_timing=(b.context.scene.frame_start,b.context.scene.frame_end,b.context.scene.render.fps)
name='SL_AIR_07_L4_R1 | 贴壁气流 · 四档长度'
def check(mode):
    d=b.data;s=b.context.scene
    s.render.threads_mode='FIXED';s.render.threads=2
    s.frame_set(752);b.context.view_layer.update()
    root=d.collections[name]
    # A library load with link=False registers the append source in the current session only.
    # Reject any linked IDs, and require a completely library-free native file.
    assert not d.texts and len(d.collections)==16 and not root.hide_render
    assert all(block.library is None for family in (d.objects,d.meshes,d.collections,d.images,d.node_groups,d.materials) for block in family)
    if mode=='append':
        assert len(d.libraries)<=1 and all(Path(b.path.abspath(lib.filepath)).resolve()==f.resolve() for lib in d.libraries)
    else:assert not d.libraries
    assert len(root.children)==15 and len(root.all_objects)==len(s.objects)==287 and len(d.meshes)==287
    assert pack()==packs and len(d.materials)==1
    assert snapshot()==orig_groups
    g,t=ctrl();assert t==timer
    mat=d.materials[0]
    graph=nodes(mat.node_tree)
    changed=[n for n in orig_graph if graph.get(n)!=orig_graph[n]]
    assert changed==['消散'] and len(graph)==len(orig_graph)+5,changed
    n=mat.node_tree.nodes;fade=n['消散']
    assert fade.interpolation_type=='SMOOTHSTEP' and fade.clamp
    assert abs(fade.inputs[1].default_value-.39)<1e-5 and fade.inputs[2].default_value==1.
    def link(socket):return socket.links[0].from_socket
    a=link(fade.inputs[0]).node
    assert a.operation=='DIVIDE' and link(a.inputs[0])==link(n['迎风与尾迹'].inputs[0])
    end=link(a.inputs[1]).node;assert end.operation=='SUBTRACT' and end.inputs[0].default_value==1
    w=link(end.inputs[1]).node;assert w.operation=='MULTIPLY' and link(w.inputs[0]).node==n['近景保护']
    dlt=link(w.inputs[1]).node;assert dlt.operation=='SUBTRACT' and dlt.inputs[0].default_value==1
    attr=link(dlt.inputs[1])
    assert attr.identifier=='Fac' and attr.type=='VALUE' and attr.node.attribute_name=='sl_r1_end' and attr.node.attribute_type=='OBJECT'
    levels=collections.Counter();cross=np.zeros((6,4),int)
    num=0;maxerr=0.;total=0;guard=0
    objects={o['编号']:o for o in s.objects};assert set(objects)==set(orig)==set(profile)==set(domain)
    for k,o in objects.items():
        old=orig[k];rec=records(o);z=profile[k];e=domain[k];q=e['idx']
        assert old[1:]==rec[1:] and all(o[prop]==v for prop,v in old[0].items())
        assert o.active_material==mat and not o.hide_render and o.display_type=='WIRE'
        assert bool(o['静态防穿裁切'])==z['guard']
        if z['guard']:
            m=meta[str(k)];assert mesh(o)==(m['vertices_hash'],m['faces_hash'])
            assert len(o.data.polygons)==m['triangles'] and len(o.data.loops)==3*m['triangles']
            assert not o.data.validate(verbose=False)
            guard+=1;total+=len(o.data.polygons)
        else:assert mesh(o)==base[k]
        assert o['长度档']==z['level'] and abs(o['sl_r1_end']-z['x_ratio'])<1e-6
        assert o['宽度档']==e['tier']==z['width']
        assert abs(o['sl_rate']-e['v3'])<1.e-4 and abs(o['sl_row']-(q+.5)/287)<1.e-6
        assert abs(o['sl_length']-e['L'])<.0001
        for key in ('width','height','texture'):assert abs(o['sl_'+key]-e[key])<.00001
        u=np.linspace(0,1,512);ss=routes[q,:,0];start=np.interp(o['sl_lag']/o['sl_length'],u,ss)
        endarc=np.interp(o['sl_r1_end'],u,ss)
        ratio=(endarc-start)/(ss[-1]-start)
        maxerr=max(maxerr,abs(ratio-z['fraction']))
        assert abs(ratio-z['fraction'])<1e-5
        assert o['sl_r1_end']<=1 and o['sl_r1_end']>0
        levels[z['level']]+=1
        if e['tier']:cross[e['tier']-1,z['level']-1]+=1
        else:assert z['level']==0 and o['sl_r1_end']==1.
        num+=1
    assert cross.tolist()==read(P/'audit/final.json')['cross'] and (cross.max(1)-cross.min(1)).max()<=1
    assert levels=={0:83,1:51,2:51,3:51,4:51} and guard==137 and total==3642374
    fixed=[o['sl_r1_end'] for o in objects.values()]
    frames=[1,62,179,180,181,697,713,751,752,753,800,847,856,1006,1486,2082]
    for frame in frames:
        s.frame_set(frame);b.context.view_layer.update()
        assert g.animation_data.drivers[0].driver.is_valid and g.nodes['Time'].outputs[0].default_value==frame
        assert fixed==[o['sl_r1_end'] for o in objects.values()]
    print('AF verified',mode,num,guard,total,'frames',len(frames),'max err',maxerr,flush=True)
    return dict(mode=mode,source_library_records=len(d.libraries),objects=num,sections=len(root.children),packed=len(packs),external_libraries=0,levels=dict(levels),
                controls=t,frames=frames,fixed=True,protected_unchanged_length=83,cutouts=guard,checked_triangles=total,
                max_ratio_error=maxerr,source_meshes=len(base),all_old_properties_equal=True,changed_original_nodes=changed)
b.ops.wm.read_factory_settings(use_empty=True)
with b.data.libraries.load(str(f),link=False) as (given,receive):
    assert given.collections.count(name)==1
    receive.collections=[name]
b.context.scene.collection.children.link(receive.collections[0])
b.context.scene.render.fps=30
append=check('append')
b.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
sc=b.context.scene
assert (sc.frame_start,sc.frame_end,sc.render.fps)==orig_timing and sc.frame_current==752
assert abs(sc.cycles.volume_step_rate-.75)<1e-6 and sc.cycles.volume_max_steps>=384 and sc.cycles.volume_biased
native=check('reopen')
assert sha(SRC)==audit['kit'] and sha(Path(os.environ['AF_V5']))==audit['base']
with report.open('x',encoding='utf8') as dst:json.dump(dict(append=append,native=native,version=list(b.app.version),size=f.stat().st_size,sha256=sha(f)),dst,ensure_ascii=False,indent=1)
