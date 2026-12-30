"""Single-use in-memory installation for shot 07, frame 1006. Import explicitly in a clean Blender."""
import sys
sys.dont_write_bytecode=True
import os, math, hashlib, json, csv, collections, ctypes
from pathlib import Path
import bpy as b
import numpy as np
from mathutils import Matrix
import check as launch

ROOT=Path(__file__).resolve().parent
WD=ROOT.parent/'Snowline-Receipt'
SRC=WD/'received-99b4618/checkpoint-1229'
R3=ROOT.parent/'Snowline-10A-Build-R3'
AIR=ROOT.parent/'Snowline-Airflow-Length-R1'
E=AIR/'evidence'
V7=SRC/'巨构/贴壁气流-V7'
FLANK=V7.parent/'贴壁气流-V4/flank.json'
EXP=SRC/'巨构-云海穿拱实验'
HOST=R3/'Snowline_10A_Build_R3_Candidate.blend'
KIT=AIR/'贴壁气流_四档长度_R1.blend'
CLOUD=EXP/'雪线巨拱_联合08_云海穿拱_07.blend'
TERRAIN={'near':'Traverse / wind cornice','low':'09 / 西侧低脊 · 薄雪与裸岩','far':'Snow range  /  42 km'}
BOTTOM='Stratocumulus · opaque multiple scatter core'
BANK='07 云海穿拱 | 931–1080'
SWITCH='07 云海 | 总控'
BANK_GROUP='07 云海 | 镜头区间和浓度'
FLOW='SL_AIR_07_L4_R1 | 贴壁气流 · 四档长度'
SUN='Stormlight · 10°'
FRAME=1006
check=launch.demand
db=b.data

def phase(name):
    print('CHECK',name,'free_GiB',launch.resources(),flush=True)

def read(path):
    return path.read_text(encoding='utf-8-sig')

def load(path):
    return json.loads(read(path))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a) if isinstance(a,np.ndarray) else a).hexdigest()

def mesh_arrays(mesh,triangles=True):
    v=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',v.ravel())
    t=np.empty((len(mesh.loop_triangles),3),'i') if triangles else np.empty(len(mesh.loops),'i')
    if triangles:mesh.loop_triangles.foreach_get('vertices',t.ravel())
    else:mesh.loops.foreach_get('vertex_index',t)
    return v,t

def verify_files(report,full):
    receipt=load(R3/'data/receipt.json')
    check(receipt['verified'] and receipt['bytes']==HOST.stat().st_size,'candidate receipt')
    files={HOST:receipt['sha256']}
    if full:
        cloud,=[z for z in csv.DictReader(read(WD/'Control/99b4618/工程接收.csv').splitlines()) if z['文件名']==CLOUD.name]
        check(int(cloud['字节'])==CLOUD.stat().st_size,'experimental scene size')
        files[CLOUD]=cloud['SHA256'].lower()
        for line in read(AIR/'交付校验.sha256').splitlines():
            h,p=line.split(None,1)
            p=p.strip().replace(chr(92),'/')
            if p in (KIT.name,'profile.json','audit/inputs.json','audit/mesh.json','audit/reopen.json'):
                files[AIR/p]=h.lower()
        check(KIT in files and files[KIT]==load(AIR/'audit/reopen.json')['sha256'],'airflow manifest')
        inputs=load(AIR/'audit/inputs.json')
        for k,p in [('index',E/'solid.json'),('solids',E/'solid.npz'),('routes',V7/'routes.npy'),
                    ('domains',V7/'domains.json'),('profile',AIR/'profile.json')]:
            files[p]=inputs[k]
        manifest=load(SRC/'manifest.json')
        for p in [FLANK,EXP/'基底核对.json']:
            files[p]=manifest[p.relative_to(SRC).as_posix()]['sha256']
    for p,expected in files.items():
        check(p.is_file() and sha(p)==expected,'input digest '+p.name)
    report['verified_files']=len(files)
    return {p:(p.stat().st_size,p.stat().st_mtime_ns) for p in files}

def environment():
    check(b.app.background and b.app.version==(5,3,1) and Path(b.app.binary_path).samefile(launch.EXE),'background version')
    check(not db.filepath and Path.cwd().resolve()==WD and ROOT==launch.ROOT,'fresh process only')
    args=sys.argv[1:sys.argv.index('--')] if '--' in sys.argv else sys.argv[1:]
    check(all(x in args for x in ('--factory-startup','--disable-autoexec','--offline-mode','-t'))
          and 0<int(args[args.index('-t')+1])<=4 and not b.app.online_access,'launch flags')
    check(launch.cpu_mask().bit_count()<=4 and launch.K.GetPriorityClass(launch.w.HANDLE(-1))==launch.sp.IDLE_PRIORITY_CLASS,'priority')
    check(all(Path(os.environ[k]).resolve()==launch.RUN/v for k,v in launch.FOLDERS.items()),'user data isolation')
    prefs=b.context.preferences.filepaths
    prefs.use_auto_save_temporary_files=False
    prefs.use_scripts_auto_execute=False
    prefs.use_load_ui=False
    prefs.file_preview_type='NONE'
    prefs.save_version=0
    if hasattr(prefs,'use_save_preview_images'):prefs.use_save_preview_images=False
    prefs.temporary_directory=str(launch.RUN/'tmp')
    check(Path(b.app.tempdir).resolve().is_relative_to(ROOT),'temp location')
    check(launch.resources()>=11,'free memory')

def at_frame(scene):
    scene.frame_set(FRAME,subframe=0.0)
    b.context.view_layer.update()
    check(scene.frame_current==1006 and scene.frame_subframe==0 and scene.render.fps==30 and
          scene.render.fps_base==scene.unit_settings.scale_length==1,'units and time')

def metering(s):
    sun=s.objects[SUN]
    view=s.view_settings
    return dict(camera=s.camera.name,matrix=[list(row) for row in s.camera.matrix_world],
                lens=s.camera.data.lens,world=s.world.name,sun=[list(row) for row in sun.matrix_world],
                energy=sun.data.energy,color=list(sun.data.color),
                view=[view.view_transform,view.look,view.exposure,view.gamma],
                markers=sorted([[m.frame,m.camera.name] for m in s.timeline_markers if m.camera]))

def enter(report,full):
    environment()
    phase('input-check')
    files=verify_files(report,full)
    phase('open-R3')
    check('FINISHED' in b.ops.wm.open_mainfile(filepath=str(HOST),load_ui=False,use_scripts=False),'host open')
    check(Path(db.filepath).samefile(HOST) and len(db.scenes)==1 and len(db.objects)==18821,'candidate identity')
    p=b.context.preferences.filepaths
    check(not p.use_scripts_auto_execute and not p.use_auto_save_temporary_files and p.file_preview_type=='NONE','safety')
    s=b.context.scene
    s.render.threads_mode='FIXED'
    s.render.threads=4
    s.render.use_compositing=s.render.use_sequencer=False
    at_frame(s)
    phase('frame-1006')
    ref=load(EXP/'基底核对.json')
    meter=report['meter']=metering(s)
    report['matches_cloud']={k:(bool(np.allclose(v,ref[k],atol=.000006,rtol=0)) if k in ('matrix','sun','color')
                              else v==ref[k]) for k,v in meter.items()}
    report['matched_mesh_counts_08']=sum(o.type=='MESH' and o.name in ref['meshes'] and
        [len(o.data.vertices),len(o.data.polygons)]==ref['meshes'][o.name][1:] for o in s.objects)
    report['mesh_counts_08']=len(ref['meshes'])
    report['host']=dict(objects=len(s.objects),images=len(db.images),volumes=len(db.volumes),actions=len(db.actions),
                        layers=len(s.view_layers),sampling=[s.cycles.volume_biased,s.cycles.volume_step_rate,s.cycles.volume_max_steps])
    return s,files

def inspect_host(report):
    s,_=enter(report,False)
    report['prospective']={}
    for key,n in {**TERRAIN,'bottom':BOTTOM}.items():
        o=s.objects[n]
        a=o.animation_data
        report['prospective'][key]=dict(visible=o.visible_get(),hidden=[o.hide_viewport,o.hide_render],camera=o.visible_camera,
             groups=[c.name for c in o.users_collection],m=o.active_material.name,mat_users=o.active_material.users,
             key_time=o.data.shape_keys.eval_time if o.data.shape_keys else None,
             action_slots=len(a.action.slots) if a and a.action else 0)
    report['branches']=[dict(name=c.name,n=len(c.all_objects),hidden=[c.hide_viewport,c.hide_render],
            meshes=sum(o.type=='MESH' for o in c.all_objects)) for c in db.collections
            if any(word in c.name for word in ('SL_AIR_','SL05','SL06','SL07','气流','沿壁','贴壁','横风','风雪','云海'))]
    report['volume_materials']=dict(collections.Counter(o.active_material.name for o in s.objects
        if o.active_material and o.active_material.node_tree and o.visible_get() and not o.hide_render
        and any(n.type=='OUTPUT_MATERIAL' and n.inputs['Volume'].is_linked for n in o.active_material.node_tree.nodes)))
    report['core_nodes']={n.name:n.type for n in s.objects[BOTTOM].active_material.node_tree.nodes
                          if n.name in ('Bump','Math.008','Mix (Legacy).001')}
    names=set((c,n) for c,n in load(E/'solid.json')['ref'])
    obj=[s.objects.get(n) for c,n in names]
    report['bridge']={'reference_pairs':len(names),'missing':sum(o is None for o in obj),
        'hidden':sum(o is not None and (o.hide_render or not o.visible_get()) for o in obj),
        'groups':len({c for c,n in names if c in db.collections})}
    phase('inspected')

OLD='SL_AIR_01 | 贴壁流雾'

def tree_nodes(tree,kind='OUTPUT_MATERIAL'):
    stack=[n for n in tree.nodes if n.type==kind and n.is_active_output]
    seen=set()
    while stack:
        node=stack.pop()
        if node in seen:continue
        seen.add(node)
        for socket in node.inputs:
            if socket.enabled:
                stack.extend(l.from_node for l in socket.links if l.is_valid and not l.is_muted)
    return seen

def volume(mat):
    tree=mat.node_tree
    return any(n.type=='OUTPUT_MATERIAL' and n.is_active_output and n.inputs['Volume'].is_linked and
               not n.inputs['Surface'].is_linked for n in tree.nodes)

def no_other_paths(c):
    family={c,*c.children_recursive}
    check(not any(o.instance_collection in family for o in db.objects),'nested collection instance')
    check(all(set(o.users_collection)<=family for o in c.all_objects),'multi-linked object')
    for child in family:
        parents=[x for x in (b.context.scene.collection,*db.collections) if child.name in x.children]
        check(len(parents)==1 and (child==c or parents[0] in family),'multi-linked collection')

def visible(o):
    return o.visible_get() and not o.hide_render and not o.hide_viewport and o.visible_camera

def block_gates(owner,paths):
    # Only disconnect a verified, single-purpose action on the in-memory owner.
    # No Action, slot, FCurve, driver or keyframe is edited.
    a=owner.animation_data
    check(a and a.action and not a.drivers and not a.nla_tracks,'unexpected gate')
    ac=a.action
    animated={f.data_path for la in ac.layers for st in la.strips for ch in st.channelbags for f in ch.fcurves}
    check(len(ac.slots)==1 and animated==paths,'gate has other channels')
    a.action=None

def activate(s):
    t={k:s.objects[n] for k,n in TERRAIN.items()}
    for key in ('near','far'):
        sk=t[key].data.shape_keys
        check(not sk.use_relative and sk.eval_time==sk.key_blocks['09B'].frame,'unexpected host shape')
        block_gates(sk,{'eval_time'})
        sk.eval_time=sk.key_blocks['10A R3'].frame
        sk.update_tag()
    tree=t['near'].active_material.node_tree
    sock=tree.nodes['R3_toggle'].outputs[0]
    check(sock.default_value==0 and t['low'].hide_render,'R3 already active')
    block_gates(tree,{sock.path_from_id('default_value')})
    sock.default_value=1.
    tree.update_tag()
    block_gates(t['low'],{'hide_viewport','hide_render'})
    t['low'].hide_render=t['low'].hide_viewport=False
    t['low'].update_tag()
    return t

def add_banks(s):
    # A single library transaction keeps both consumers on the same driver group.
    core=s.objects[BOTTOM]
    old=core.active_material
    check(old.name=='cloud' and old.users==1 and not any(x in db.collections for x in (BANK,FLOW)),'cloud base')
    check(SWITCH not in db.objects and BANK_GROUP not in db.node_groups,'cloud already present')
    with db.libraries.load(str(CLOUD),link=False) as (src,dst):
        check(BANK in src.collections and old.name in src.materials,'missing B assets')
        dst.collections=[BANK]
        dst.materials=[old.name]
    col=dst.collections[0]
    new=dst.materials[0]
    check(col.name==BANK and new and not new.library and new!=old,'B append')
    # The original 08 base and 09B host must agree at all three unlinked fallback sockets.
    nt=new.node_tree
    base=old.node_tree
    for node,target,channel in [('07 · 起伏','Bump','Strength'),('07 · 冷灰回光','Math.008',0),('07 · 深部冷灰','Mix (Legacy).001',1)]:
        src=base.nodes[target].inputs[channel]
        dest=nt.nodes[target].inputs[channel]
        check(not src.is_linked and dest.is_linked and dest.links[0].from_node==nt.nodes[node],'B wiring')
        fallback=nt.nodes[node].inputs[1 if channel==1 else 2].default_value
        check(np.allclose(src.default_value,fallback,atol=1e-6),'B fallback differs')
    core.active_material=new
    s.collection.children.link(col)
    return col

def add_flow(s):
    c=db.collections[OLD]
    check(len(c.all_objects)==21 and not c.hide_render and all(visible(o) and
          o.active_material.name.startswith('SL_AIR_01') and volume(o.active_material) for o in c.all_objects),'unexpected old layer')
    check({x for x in db.collections if x.name.startswith('SL_AIR_')}=={c,*c.children_recursive},'another airflow version')
    no_other_paths(c)
    c.hide_render=c.hide_viewport=True
    imgs=set(db.images)
    with db.libraries.load(str(KIT),link=False) as (src,dst):
        check(FLOW in src.collections,'missing airflow root')
        dst.collections=[FLOW]
    root=dst.collections[0]
    check(root.name==FLOW and not root.library,'airflow append')
    s.collection.children.link(root)
    packed=set(db.images)-imgs
    check(len(packed)==2 and all(i.packed_file and i.colorspace_settings.name=='Non-Color' and
          i.alpha_mode=='CHANNEL_PACKED' and not i.library for i in packed),'R1 image data')
    return root,packed

def audit_cloud(s,bank):
    nt=s.objects[BOTTOM].active_material.node_tree
    ctrl=s.objects[SWITCH]
    g=db.node_groups[BANK_GROUP]
    group=g.nodes
    enabled=group['07 镜 · 总开关'].outputs[0].default_value
    density=group['总控 · 云雾密度'].outputs[0].default_value
    check(visible(s.objects[BOTTOM]) and ctrl['启用'] and ctrl['云雾密度']==enabled==density==1,'control values')
    check(nt.nodes['07 · 云底开关'].node_tree==g and all(n in tree_nodes(nt) for n in
          [nt.nodes[k] for k in ('07 · 云底开关','07 · 起伏','07 · 冷灰回光','07 · 深部冷灰')]),'cloud core group')
    weights=[]
    for key in ('07 · 起伏','07 · 冷灰回光'):
        n=nt.nodes[key]
        check(n.operation=='MULTIPLY_ADD' and n.inputs[0].links[0].from_node.node_tree==g,'B gate')
        weights.append(enabled*n.inputs[1].default_value+n.inputs[2].default_value)
    mix=nt.nodes['07 · 深部冷灰']
    check(mix.inputs[0].links[0].from_node.node_tree==g,'B color gate')
    rgb=list(mix.inputs[2].default_value)[:3]
    check(np.allclose(weights+rgb,[.123,.146,.192,.234,.282],atol=1e-6),'B values')
    clouds=[o for o in bank.all_objects if o.type=='MESH']
    check(len(bank.all_objects)==19 and len(clouds)==18 and all(o.parent==ctrl and visible(o) and
        o.active_material.name=='07 云海 | 凝结、风切与透光' and volume(o.active_material) and
        o.delta_location.length<1e-4 and 0<o.color[3]<=1 for o in clouds),'bank visibility')
    t=clouds[0].active_material.node_tree
    check(t.nodes['07 · 调节'].node_tree==g and t.nodes['07 · 调节'] in tree_nodes(t) and
        len(g.animation_data.drivers)==2 and all(f.driver.is_valid for f in g.animation_data.drivers),'cloud drivers')
    for o in clouds:
        check(len(o.animation_data.drivers)==2 and all(f.driver.is_valid for f in o.animation_data.drivers),'bank drivers')
    return dict(banks=len(clouds),enabled=enabled,density=density,base=weights,deep=rgb,
                alphas=[round(o.color[3],4) for o in sorted(clouds,key=lambda o:o.name)],same_control=True)

def audit_flow(root,packed,geometry):
    rows={p['no']:p for p in load(AIR/'profile.json')}
    domains={p['no']:p for p in load(V7/'domains.json')}
    shell=load(AIR/'audit/mesh.json')
    obs={o['编号']:o for o in root.all_objects}
    check(len(root.children)==15 and len(root.all_objects)==len(obs)==287 and set(obs)==set(rows)==set(domains),'flow inventory')
    mat,={o.active_material for o in obs.values()}
    check(mat.name.startswith('SL07L4') and volume(mat),'air volume path')
    group,={n.node_tree for n in tree_nodes(mat.node_tree) if n.type=='GROUP' and '横风积分' in n.node_tree.name}
    check(not group.library and group.nodes['Time'].outputs[0].default_value==FRAME and
          all(f.driver.is_valid for f in group.animation_data.drivers),'wind clock')
    live=tree_nodes(mat.node_tree)
    check(any(getattr(n,'attribute_name','')=='sl_r1_end' for n in live),'endpoint input')
    controls={k:group.nodes[k].outputs[0].default_value for k in ('Density','Speed','WindMS','Gust','Eddy')}
    check(controls==load(AIR/'audit/reopen.json')['append']['controls'],'wind controls')
    active=set(live)
    todo=[n.node_tree for n in active if n.type=='GROUP']
    walked=set()
    while todo:
        sub=todo.pop()
        if sub in walked:continue
        walked.add(sub)
        nodes=tree_nodes(sub,'GROUP_OUTPUT')
        active.update(nodes)
        todo.extend(n.node_tree for n in nodes if n.type=='GROUP')
    check(packed<={n.image for n in active if n.type=='TEX_IMAGE'},'air image linkage')
    bins=collections.Counter()
    tri=0
    for i,o in obs.items():
        p,d=rows[i],domains[i]
        check(o.type=='MESH' and o.parent is None and visible(o) and not (o.library or o.data.library or o.modifiers),'air object')
        check(o['宽度档']==p['width']==d['tier'] and o['长度档']==p['level'] and bool(o['静态防穿裁切'])==p['guard'],'length classes')
        for key,v in [('sl_r1_end',p['x_ratio']),('有效弧长比例',p['fraction']),('消散前有效弧长m',p['arc_m']),
                      ('sl_length',d['L']),('sl_width',d['width']),('sl_height',d['height']),('sl_texture',d['texture']),('sl_rate',d['v3'])]:
            check(math.isclose(o[key],v,rel_tol=1e-6,abs_tol=1e-6),'air parameter')
        x,y,_=d['axis']
        check(np.allclose(o.matrix_world.to_3x3(),((x,-y,0),(y,x,0),(0,0,1)),atol=1e-5,rtol=0)
              and math.dist(o.matrix_world.translation,d['origin'])<.001,'air registration')
        bins[p['level']]+=1
        if p['guard']:
            rec=shell[str(i)]
            tri+=len(o.data.polygons)
            if geometry:
                v,t=mesh_arrays(o.data,False)
                check(digest(v)==rec['vertices_hash'] and digest(t)==rec['faces_hash'],'air shell mismatch')
    check(bins=={0:83,1:51,2:51,3:51,4:51} and tri==3642374 and len(shell)==137,'R1 geometry')
    return dict(branches=len(root.children),domains=len(obs),levels=[bins[i] for i in range(5)],controls=controls,
                time=FRAME,packed=len(packed),verified_shells=len(shell),shell_triangles=tri)

def terrain_report(t):
    ref=load(R3/'data/verify.json')
    check(ref['ok'] and all(visible(o) for o in t.values()),'terrain visibility')
    pictures=ref['pictures']
    for d in pictures.values():
        img=db.images[d['name']]
        check(img.packed_file and img.packed_file.size==d['size'] and img.colorspace_settings.name=='sRGB' and
              digest(img.packed_file.data)==d['sha256'],'terrain texture')
    dg=b.context.evaluated_depsgraph_get()
    result={}
    for k,o in t.items():
        ev=o.evaluated_get(dg)
        v,idx=mesh_arrays(ev.data,False)
        m=np.array(ev.matrix_world,dtype='f')
        check(np.array_equal(m[:3,:3],np.eye(3)) and not m[:2,3].any(),'terrain matrix')
        v[:,2]+=m[2,3]
        check(digest(v)==ref[k]['xyz_sha256'] and digest(idx)==ref[k]['topology'],'evaluated R3 mismatch '+k)
        graph=tree_nodes(ev.active_material.node_tree)
        ntex=collections.Counter(n.image.name for n in graph if n.type=='TEX_IMAGE' and n.image)
        if k!='far':
            check(all(ntex[d['name']]==2 for d in pictures.values()),'R3 base-color path')
        if k=='near':
            check(ev.active_material.node_tree.nodes['R3_toggle'].outputs[0].default_value==1,'R3 material gate')
        result[k]=dict(vertices=len(v),changed=ref[k]['changed'],geometry_match=True,
                       image_nodes=sum(ntex[d['name']] for d in pictures.values()),visible=True)
    return result

def view_layers(s,roots):
    layers=[v for v in s.view_layers if v.use]
    check(layers,'no view layer')
    for v in layers:
        check(not v.material_override,'material override')
        for r in roots:
            loc=v.layer_collection.children[r.name]
            todo=[loc]
            while todo:
                n=todo.pop()
                check(not(n.exclude or n.holdout or n.indirect_only or n.hide_viewport or
                    n.collection.hide_render or n.collection.hide_viewport),'hidden branch')
                todo.extend(n.children)

def tower_camera(s):
    data=load(FLANK)
    check(data['lens']==43 and data['sensor']==36,'flank lens')
    camdata=db.cameras.new('1006 / tower 43')
    camdata.type='PERSP'
    camdata.lens=43
    camdata.sensor_width=36
    camdata.sensor_fit='HORIZONTAL'
    camdata.clip_start=.3
    camdata.clip_end=60000.
    cam=db.objects.new('1006 / 侧看塔腰',camdata)
    s.collection.objects.link(cam)
    cam.matrix_world=Matrix(data['matrix'])
    return cam

def untouched(s):
    # Keep all original object transforms, material assignments and visibility except the two explicit changes.
    h=hashlib.sha256()
    original=[o for o in s.objects if not o.name.startswith(('07 雾 / ','1006 / ')) and o.name!=SWITCH]
    for o in sorted(original,key=lambda x:x.name):
        if o.get('编号') is not None and o.get('sl_r1_end') is not None:continue
        h.update(o.name.encode('utf8'))
        h.update(np.ascontiguousarray(o.matrix_world,dtype='f'))
        if o.name!=TERRAIN['low']:h.update(bytes([o.hide_render,o.hide_viewport,o.visible_camera]))
        if o.name!=BOTTOM and o.active_material:h.update(o.active_material.name.encode('utf8'))
    return h.digest()

def attach_once(*,result=None):
    """In a fresh isolated Blender process only. Returns select('s06'|'flank'). Never changes frame after installation."""
    report={} if result is None else result
    s,files=enter(report,True)
    check(all(report['matches_cloud'].values()) and report['mesh_counts_08']==report['matched_mesh_counts_08']==11823,'host and B mismatch')
    before=untouched(s)
    original=(set(s.objects),set(db.images),set(db.volumes),set(db.actions),s.world)
    initial={x:(x.hide_render,x.hide_viewport) for x in db.collections}
    s06=s.camera
    phase('activate-R3')
    t=activate(s)
    phase('append-B')
    bank=add_banks(s)
    phase('append-R1')
    root,packed=add_flow(s)
    tower=tower_camera(s)
    r=s.render
    r.resolution_x,r.resolution_y,r.resolution_percentage=1280,720,100
    r.pixel_aspect_x=r.pixel_aspect_y=1.
    r.use_border=r.use_crop_to_border=r.use_multiview=r.film_transparent=False
    check(r.engine=='CYCLES','host engine')
    s.cycles.volume_biased=True
    s.cycles.volume_step_rate=.75
    s.cycles.volume_max_steps=max(384,s.cycles.volume_max_steps)
    at_frame(s)
    phase('audit-joined')
    check(untouched(s)==before and set(db.volumes)==original[2] and original[3]<=set(db.actions),'host data drift')
    check(set(s.objects)==original[0]|set(bank.all_objects)|set(root.all_objects)|{tower},'unexpected linked objects')
    check(set(db.images)==original[1]|packed and len(original[1])==229,'unexpected image change')
    check(all(i.packed_file for i in db.images if i.source=='FILE') and
          all(v.packed_file or not v.filepath or Path(b.path.abspath(v.filepath)).is_file() for v in db.volumes),'media dependency')
    check(len(db.scenes)==1 and len(db.images)==231,'unexpected scene')
    for group in [bank,root]:no_other_paths(group)
    report['after']=dict(objects=len(s.objects),packed_files=sum(i.source=='FILE' and bool(i.packed_file) for i in db.images),
         original_actions_preserved=len(original[3]),volumes=len(db.volumes),sampling=[s.cycles.volume_biased,s.cycles.volume_step_rate,s.cycles.volume_max_steps],
         old_hidden=OLD,old_count=len(db.collections[OLD].all_objects),added=[bank.name,root.name,tower.name],
         original_transforms_match=True,unchanged_other_collections=len(initial)-1,
         location={k:[c.name for c in s.objects[n].users_collection] for k,n in {**TERRAIN,'bottom':BOTTOM}.items()})
    report['terrain']=terrain_report(t)
    report['cloud']=audit_cloud(s,bank)
    report['air']=audit_flow(root,packed,True)
    report['views']={}
    cameras={'s06':s06,'flank':tower}
    def select(key):
        check(key in cameras and s.frame_current==FRAME and s.frame_subframe==0,'shot lock')
        s.camera=cameras[key]
        b.context.view_layer.update()
        cam=cameras[key]
        ref=report['meter'] if key=='s06' else load(FLANK)
        check(s.camera==cam and abs(cam.data.lens-ref['lens'])<1e-5 and
              np.allclose(cam.matrix_world,ref['matrix'],atol=.0001,rtol=0) and
              cam.data.sensor_fit in ('AUTO','HORIZONTAL') and cam.data.sensor_width==36 and
              cam.data.shift_x==cam.data.shift_y==0 and cam.data.type=='PERSP','camera changed')
        check(s.world==original[4] and all(v==report['meter'][k] for k,v in metering(s).items()
                    if k not in ('camera','matrix','lens')),'lighting or shot markers changed')
        check((r.resolution_x,r.resolution_y,r.resolution_percentage)==(1280,720,100) and
              not (r.use_border or r.use_compositing or r.use_sequencer or r.use_multiview or r.film_transparent)
              and r.pixel_aspect_x==r.pixel_aspect_y,'frame settings')
        check(all((c.hide_render,c.hide_viewport)==((True,True) if c.name==OLD else v)
                  for c,v in initial.items()),'collection drift')
        check(not any(o.visible_get() for o in db.collections[OLD].all_objects),'old airflow visible')
        view_layers(s,[root,bank])
        check(all(visible(o) for o in t.values()) and all(t[k].data.shape_keys.eval_time==0 for k in ('near','far'))
              and t['near'].active_material.node_tree.nodes['R3_toggle'].outputs[0].default_value==1,'R3 gate changed')
        check(audit_cloud(s,bank)==report['cloud'] and audit_flow(root,packed,False)==report['air'],'volume changed')
        shot=dict(eye=list(cam.matrix_world.translation),matrix=[list(row) for row in cam.matrix_world],
             lens=cam.data.lens,clip=[cam.data.clip_start,cam.data.clip_end],sensor=cam.data.sensor_width,
             hfov=math.degrees(cam.data.angle_x),vfov=math.degrees(2*math.atan(18*9/16/cam.data.lens)))
        report['views'].setdefault(key,{}).update(shot)
        return cam
    select('s06')
    check(all((p.stat().st_size,p.stat().st_mtime_ns)==stamp for p,stamp in files.items()),'input changed')
    phase('attached')
    return select

def verify_scene(select,result):
    import geometry
    select('flank')
    select('s06')
    geometry.measure(result)
    result['return_camera']=select('s06').name
    check(set(result['views'])=={'s06','flank'} and all('terrain' in x and 'flow' in x for x in result['views'].values()),'incomplete camera data')
    result['input_digest_recheck']={k:sha(p)==h for k,p,h in [
        ('R3',HOST,load(R3/'data/receipt.json')['sha256']),
        ('B',CLOUD,load(SRC/'manifest.json')[CLOUD.relative_to(SRC).as_posix()]['sha256']),
        ('R1',KIT,load(AIR/'audit/reopen.json')['sha256'])]}
    check(all(result['input_digest_recheck'].values()),'source changed')
    phase('verified')
