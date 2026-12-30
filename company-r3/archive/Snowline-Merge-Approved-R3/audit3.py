from cockpit import *
import twilight as tw
from collections import Counter
import math
TEST=[313,1,180,181,240,241,242,312,314,474,599,600,601,690,691,751,752,753,780,781,930,931,1005,1006,1007,1080,1081,1179,1180,1318,1319,1392,1392.75,1393,1486,1578,1578.75,1579,1632,1633,1634,1857,1858,1859,1868,2081,2082,1579,1578,1486,1393,1392,1006,752,313]
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def val(x):
    if x is None or isinstance(x,(str,int,bool)):return x
    if isinstance(x,float):return round(x,6) or 0.
    if hasattr(x,'name'):return x.name
    return [val(v) for v in x]
def times(s,f):
    s.frame_set(int(f),subframe=float(f-int(f)))
    need(abs(s.frame_current_final-f)<.0001,'frame')
def anim(x,omit=False):
    a=getattr(x,'animation_data',None)
    if not a:return None
    return [val(a.action),getattr(a.action_slot,'identifier',None),[[t.name,t.mute,[q.name for q in t.strips]] for t in a.nla_tracks],[] if omit else sorted([d.data_path,d.array_index,d.driver.expression,d.mute,[[v.name,[(val(t.id),t.data_path) for t in v.targets]] for v in d.driver.variables]] for d in a.drivers)]
def keyhash(a):
    rows=[]
    for lay in a.layers:
        for st in lay.strips:
            for bag in st.channelbags:
                for fc in bag.fcurves:
                    h=hashlib.sha256()
                    points=fc.keyframe_points
                    pts=np.empty(len(points)*2,'f')
                    if len(points):
                        for field in ('co','handle_left','handle_right'):
                            points.foreach_get(field,pts)
                            h.update(pts.tobytes())
                        h.update(','.join(x.interpolation for x in points).encode())
                    rows.append([lay.name,bag.slot.identifier,fc.data_path,fc.array_index,len(points),fc.extrapolation,h.hexdigest()])
    return digest(sorted(rows))
def graph(t):
    if not t:return None
    rows=[]
    for n in sorted(t.nodes,key=lambda x:x.name):
        items=[]
        for sock in n.inputs:
            links=[(l.from_node.name,l.from_socket.identifier) for l in sock.links]
            items.append([sock.identifier,val(getattr(sock,'default_value',None)),links])
        rows.append([n.name,n.bl_idname,n.mute,val(getattr(n,'image',None)),light.option_values(n),items])
    return digest([rows,anim(t)])
def settings(s):
    r=s.render;v=s.view_settings;y=s.cycles
    return [[m.frame,m.name,val(m.camera)] for m in sorted(s.timeline_markers,key=lambda x:x.frame)],[s.frame_start,s.frame_end,s.frame_step,r.fps,r.fps_base,r.engine,r.resolution_x,r.resolution_y,r.resolution_percentage,r.pixel_aspect_x,r.pixel_aspect_y,r.use_motion_blur,r.use_sequencer,r.filepath,r.image_settings.file_format,r.image_settings.color_depth,y.samples,y.preview_samples,y.max_bounces,y.use_denoising,y.device,v.view_transform,v.look,v.gamma,v.exposure,r.motion_blur_shutter,s.world.name,anim(s),[[l.name,l.use,val(l.material_override)] for l in s.view_layers]]
def imginfo(i):
    return [i.filepath,i.source,i.colorspace_settings.name,i.alpha_mode,[p.packed_file.size for p in i.packed_files]]
def assets():
    return {'images':{i.name:imginfo(i) for i in db.images},'volumes':{i.name:[i.filepath,i.packed_file.size if i.packed_file else 0] for i in db.volumes}}
def dependencies():
    d=deps()
    paths=Counter(d['external'])
    need(not d['unpacked'] and d['packed']>=226 and not any(i.library for i in db.objects),'texture/linked objects')
    need(not db.sounds and not db.movieclips and not db.cache_files and all(i.packed_file for i in db.volumes),'volume/cache deps')
    need(all(p.lower().endswith('.blend') for p in paths),'unpacked asset')
    return dict(packed=d['packed'],packed_volumes=len(db.volumes),libraries=len(db.libraries),unpacked_images=len(d['unpacked']),weak_refs=len(paths),weak_paths_missing=sum(not Path(p).is_file() for p in paths))
def ids():
    return {k:sorted(getattr(db,k).keys()) for k in ('objects','meshes','actions','materials','cameras','worlds','lights','collections','shape_keys','node_groups','texts','scenes')}
def inventory(s,base):
    times(s,313)
    need(len(db.scenes)==1 and len(s.timeline_markers)==13,'scene')
    result={}
    objects=[]
    for key in base['objects']:
        o=db.objects[key]
        d=o.data
        objects.append([key,o.type,val(d),val(o.parent),sorted(x.name for x in o.users_collection),[(m.name,m.type,m.show_render,m.show_viewport) for m in o.modifiers],[(slot.link,val(slot.material)) for slot in o.material_slots],anim(o,key==c.SUN),anim(d,key==c.SUN)])
    result['objects']=digest(objects)
    result['mesh_counts']=digest([[k,len(db.meshes[k].vertices),len(db.meshes[k].polygons),val(db.meshes[k].shape_keys)] for k in base['meshes']])
    result['actions']={k:keyhash(db.actions[k]) for k in base['actions']}
    result['shapes']=digest([[k,anim(db.shape_keys[k])] for k in base['shape_keys']])
    result['materials']={k:digest([graph(db.materials[k].node_tree),anim(db.materials[k])]) for k in base['materials']}
    result['world_action']=anim(s.world.node_tree,True)
    result['composite']=graph(getattr(s,'compositing_node_group',None))
    result['gates']={k:[db.collections[k].hide_viewport,db.collections[k].hide_render] for k in base['collections'] if k!=flow.OLD}
    result['settings']=settings(s)
    result['original_flow']=[db.collections[flow.OLD].hide_viewport,db.collections[flow.OLD].hide_render]
    return result
def compare_records(pre,post,desc):
    diff=[]
    for k in pre:
        if digest(pre[k])!=digest(post.get(k)):
            extra=[]
            if isinstance(pre[k],dict):
                extra=[key for key in pre[k] if pre[k][key]!=post.get(k,{}).get(key)][:20]
            diff.append([k,extra])
    if diff:
        write(D/'check'/('issues-'+desc+'.json'),diff)
        raise ValueError(desc+' '+str([x[0] for x in diff])[:180])
def get_people(s):
    cars=[];lights=[];snow=[]
    for o in sorted(s.objects,key=lambda x:x.name):
        if o.name.startswith('SL ') or any(k in o.name.lower() for k in ('snowcat','convoy','车队','车体')):cars.append(o)
        if o.type=='LIGHT' and o.name!=c.SUN:lights.append(o)
        if any(k in o.name.lower() for k in ('实装雪','wind / snow','spindrift','风雪','雪场','雪层')):snow.append(o)
    return {'cars':cars,'lights':lights,'snow':snow}
def state(s,items):
    dg=b.context.evaluated_depsgraph_get()
    cam=s.camera.evaluated_get(dg)
    data=cam.data
    r=dict(camera=cam.name,matrix=val(cam.matrix_world),lens=data.lens,shift=[data.shift_x,data.shift_y],sensor=data.sensor_width,exposure=s.view_settings.exposure,shutter=s.render.motion_blur_shutter,world=s.world.name)
    for key,group in items.items():
        entries=[]
        for o in group:
            ev=o.evaluated_get(dg)
            visible=o.visible_get()
            row=[o.name,ev.hide_render,ev.hide_viewport,visible,ev.visible_camera,ev.visible_transmission]
            if visible or not ev.hide_render:row.append(val(ev.matrix_world))
            if key=='lights':row.extend([val(ev.data.energy),val(ev.data.color)])
            entries.append(row)
        r[key]=digest(entries)
    sun=s.objects[c.SUN]
    ns=s.world.node_tree.nodes
    r['sky']=[ns['Sky Texture'].sun_elevation,ns['Sky Texture'].sun_rotation,[val(ns[k].inputs[1].default_value) for k in light.DOT+('Background','Background.001')],[val(ns[k].inputs[2].default_value) for k in light.MIX],ns['11 · 迎塔逆光'].inputs[0].default_value]
    return r,dict(energy=sun.data.energy,color=val(sun.data.color),matrix=val(sun.matrix_world),rotation=val(sun.rotation_euler))
def baseline(s):
    base=ids()
    dep=dependencies()
    need(not dep['libraries'] and dep['packed']==226,'original data')
    stage('baseline',len(base['actions']),len(base['meshes']),len(base['materials']))
    info=inventory(s,base)
    stage('inventory OK')
    people=get_people(s)
    pre=dict(ids=base,inventory=info,dependencies=dep,assets=assets(),protected={k:[o.name for o in group] for k,group in people.items()},frames=[],worldnodes=sorted(s.world.node_tree.nodes.keys()))
    for f in TEST:
        times(s,f)
        r,sol=state(s,people)
        pre['frames'].append(dict(frame=f,observed=r,sun=sol))
    times(s,313)
    write(D/'check/baseline.json',pre)
    stage('baseline OK',len(TEST))
    return pre
def packet_signature(f,ob):
    me=ob.data
    co=np.empty((len(me.vertices),3),'f')
    me.vertices.foreach_get('co',co.ravel())
    tri=attrvals(me,'tri','vector','f')
    count=int(tri[-1,0])
    return rawhash(co,tri[:count].astype('i4'),attrvals(me,'r1_opacity',d='f'),attrvals(me,'r1_event'),attrvals(me,'r3_part'))
def rawhash(*items):
    h=hashlib.sha256()
    for x in items:h.update(np.ascontiguousarray(x))
    return h.hexdigest()
def lens_sig(o):
    v,t=flow.mesh_arrays(o.data,False)
    ids=attrvals(o.data,'r2_bead_id')
    need(len(np.unique(ids))==106 and not o.visible_shadow and o.active_material.node_tree.nodes['Wet transmitted ray'].type=='BSDF_RAY_PORTAL','106 drops')
    return rawhash(v,t,ids,attrvals(o.data,'r2_contact_normal','vector','f'),attrvals(o.data,'r2_depth',d='f'))
def confirm_flow(s,pre):
    times(s,1006)
    root=db.collections[flow.FLOW]
    packed={i for i in db.images if i.name not in pre['assets']['images']}
    need(len(packed)==2 and all(i.packed_file and not i.library for i in packed),'flow textures')
    flow.view_layers(s,[root])
    rep=flow.audit_flow(root,packed,True)
    old=db.collections[flow.OLD]
    need(old.hide_render and old.hide_viewport and len(old.all_objects)==21 and all(not o.visible_get() for o in old.all_objects),'no stacking')
    need({x for x in db.collections if x.name.startswith('SL_AIR_')}<={root,*root.children_recursive,old,*old.children_recursive} and set(db.collections.keys())-set(pre['ids']['collections'])-{ROOT}=={x.name for x in (root,*root.children_recursive)},'unexpected flow')
    return rep
def flowtime(root):
    mat=next(iter(root.all_objects)).active_material
    g,=[n.node_tree for n in flow.tree_nodes(mat.node_tree) if n.type=='GROUP' and '横风积分' in n.node_tree.name]
    need(len(g.animation_data.drivers)==1 and g.animation_data.drivers[0].driver.expression=='frame','flow time')
    return g


