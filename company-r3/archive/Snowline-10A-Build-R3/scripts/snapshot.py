from common import *
import bpy, time, csv, collections

def hash_json(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def geom_hash(mesh,coords=True):
    h=hashlib.sha256()
    specs=[(mesh.loops,'vertex_index','i',1),(mesh.polygons,'loop_start','i',1),
           (mesh.polygons,'material_index','i',1)]
    if coords:
        specs.append((mesh.vertices,'co','f',3))
    for col,name,typ,d in specs:
        ary=np.empty(len(col)*d,dtype=typ)
        if ary.size:
            col.foreach_get(name,ary)
        h.update(ary)
    return h.hexdigest()

def get_action(o):
    return o.animation_data.action.name if o.animation_data and o.animation_data.action else None

def animation():
    h=hashlib.sha256()
    n=points=0
    for a in sorted(bpy.data.actions,key=lambda x:x.name):
        if a.name.startswith('R3 / '):continue
        h.update(a.name.encode())
        for layer in a.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        n+=1
                        h.update(str((fc.data_path,fc.array_index,fc.extrapolation,fc.mute)).encode())
                        points+=len(fc.keyframe_points)
                        for prop in ['co','handle_left','handle_right','interpolation']:
                            ar=np.empty(len(fc.keyframe_points)*(1 if prop=='interpolation' else 2),
                                        dtype='i' if prop=='interpolation' else 'f')
                            if ar.size:
                                fc.keyframe_points.foreach_get(prop,ar)
                            h.update(ar)
    return dict(actions=sum(not a.name.startswith('R3 / ') for a in bpy.data.actions),curves=n,points=points,sha256=h.hexdigest())

def external():
    paths=collections.Counter(x for x in bpy.utils.blend_paths(absolute=True,packed=False) if x)
    counts=collections.Counter()
    missing=[]
    for path,n in paths.items():
        p=Path(path)
        kind='blank' if not path.strip() else p.suffix.lower()[:10] or 'directory'
        counts[kind]+=n
        if p.suffix and not p.is_file():
            missing.append(path)
    media={}
    for typ in ('images','sounds','movieclips','fonts','volumes','cache_files','libraries','texts'):
        group=getattr(bpy.data,typ)
        unpacked=[]
        for item in group:
            if not getattr(item,'filepath',None) or item.filepath=='<builtin>':continue
            if getattr(item,'packed_file',None):continue
            unpacked.append(item.filepath)
        if unpacked:
            media[typ]=len(unpacked)
    old={i.name:hashlib.sha256(i.packed_file.data).hexdigest() for i in bpy.data.images if i.name not in TEX.values() and i.packed_file}
    weak=[]
    for prop in bpy.data.bl_rna.properties:
        if prop.type!='COLLECTION':continue
        for block in getattr(bpy.data,prop.identifier):
            ref=getattr(block,'library_weak_reference',None)
            if ref:weak.append(bpy.path.abspath(ref.filepath))
    import os
    def canonical(p):return os.path.normcase(os.path.normpath(p))
    refs={canonical(p) for p in weak}
    missing_strong=[p for p in missing if canonical(p) not in refs]
    return dict(weak_references=len(weak),all_paths_weak=all(canonical(p) in refs for p in paths),
                distinct_weak=len(refs),non_weak_missing=len(missing_strong),
                packed_originals=len(old),original_hash=hash_json(old),libraries=len(bpy.data.libraries),media=media,
                types=dict(counts),unique_missing_file_paths=len(missing),distinct=len(paths),missing_hash=hash_json(sorted(missing)))

def identity(s):
    edited={NAMES[k] for k in SHAPES}
    target={s.objects[n].data.name for n in edited}
    fields={}
    membership=collections.defaultdict(list)
    for c in [*bpy.data.collections,*[scene.collection for scene in bpy.data.scenes]]:
        for o in c.objects:membership[o.name].append(c.name)
    for o in bpy.data.objects:
        fields[o.name]=(o.type,o.data.name if o.data else '',o.parent.name if o.parent else '',
            o.hide_viewport,o.hide_render,get_action(o),list(o.location),list(o.rotation_euler),
            list(o.rotation_quaternion),list(o.scale),[x.type for x in o.modifiers],
            sorted(membership[o.name]),[] if o.name in edited else
            [slot.material.name if slot.material else '' for slot in o.material_slots])
    meshes={m.name:geom_hash(m,m.name not in target) for m in bpy.data.meshes}
    cameras={c.name:[c.type,c.lens,c.clip_start,c.clip_end,c.sensor_width,c.sensor_height,c.sensor_fit,c.shift_x,c.shift_y,
               c.dof.use_dof,c.dof.focus_distance,get_action(c)] for c in bpy.data.cameras}
    lights={l.name:(l.type,l.energy,list(l.color),get_action(l)) for l in bpy.data.lights}
    return dict(n=len(fields),objects=hash_json(fields),mesh_count=len(meshes),meshes=hash_json(meshes),
        camp=meshes[s.objects[NAMES['camp']].data.name],cameras=cameras,lights=hash_json(lights),
        markers=[(m.frame,m.camera.name if m.camera else '') for m in s.timeline_markers],
        frame=s.frame_current,range=[s.frame_start,s.frame_end,s.render.fps],world=s.world.name,
        render=[s.render.engine,s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,
                s.render.pixel_aspect_x,s.render.pixel_aspect_y,s.view_settings.view_transform,s.view_settings.exposure],
        animation=animation())

def read_cameras(s,mode):
    rows={int(r['f']):r for r in csv.DictReader(FC.open(encoding='utf-8-sig'))}
    marks=sorted(set([180,181,240,241,244,266,313,418,420,422,474,475,476,493,563,580,594,600,601,
        1632,1633,1723,1812,1867,1868,1885,2037,2043,2066,2078,2082,2083]+[m.frame for m in s.timeline_markers]))
    sample={}
    start=time.monotonic()
    def evaluate(f):
        s.frame_set(f)
        cam=s.camera
        matrix=np.array(cam.matrix_world)
        rot=matrix[:3,:3]
        rot=rot/np.linalg.norm(rot,axis=0)
        state={'cam':cam.name,'mw':matrix.tolist(),'lens':cam.data.lens,'clip': [cam.data.clip_start,cam.data.clip_end],
            'show':{k:[not s.objects[n].hide_render,not s.objects[n].hide_viewport] for k,n in NAMES.items()}}
        if f in rows:
            r=rows[f]
            vec=np.array([[float(r[c]) for c in names] for names in [('right_x','right_y','right_z'),
                ('up_x','up_y','up_z'),('dx','dy','dz')]]).T
            state['eye_err']=float(np.max(abs(matrix[:3,3]-[float(r[c]) for c in 'xyz'])))
            state['axes_err']=float(np.max(abs(rot*[1.,1.,-1.]-vec)))
            state['lens_err']=abs(cam.data.lens-float(r['lens_mm']))
            state['clip_err']=abs(cam.data.clip_end-float(r['far_bu']))
        sample[str(f)]=state
    for f in marks:
        evaluate(f)
    elapsed=time.monotonic()-start
    print('R3 camera sample',len(marks),round(elapsed,2),flush=True)
    if mode=='baseline':
        more=sorted(set(rows)-set(marks)) if elapsed/len(marks)<.105 else sorted(set(list(rows)[::24])-set(marks))
    else:
        more=sorted(int(f) for f in read(DATA/'baseline.json')['samples'] if int(f) not in marks)
    for f in more:
        evaluate(f)
    s.frame_set(313)
    return sample

def capture(mode):
    s=bpy.context.scene
    obj={'identity':identity(s),'external':external()}
    dump(mode+'_initial.json',obj)
    print('R3 objects checked',flush=True)
    obj['samples']=read_cameras(s,mode)
    dump(mode+'.json' if mode=='baseline' else 'reopened.json',obj)
    return read(DATA/(mode+'.json' if mode=='baseline' else 'reopened.json'))
