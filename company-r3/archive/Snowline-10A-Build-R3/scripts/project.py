"""09B -> independent candidate. Source never saved. No render operations."""
from common import *
from material import material,textures,validate_mat
import snapshot,bpy

def local(obj):
    a=np.empty((len(obj.data.vertices),3),'f')
    obj.data.vertices.foreach_get('co',a.ravel())
    return a

def get_data(key):
    meta=read(DATA/'terrain.json')[key]
    path=DATA/f'{key}_r3.npz'
    check(meta['file_sha256']==sha(path),'cache changed')
    with np.load(path,allow_pickle=False) as d:
        return {k:d[k] for k in d.files}

def base_for(key,obj):
    g=np.load(DATA/f'base_{key}.npy')
    base,snow=original(key)
    check(g.shape==SHAPES[key]+(3,) and np.max(abs(g-base))<.0002,'geometry reference')
    if key=='far':check(np.array_equal(g,base),'far original')
    else:check(arrhash(g)==read(DATA/'terrain.json')[key]['base_sha256'],'array reference')
    a=np.empty(g.shape[:2],'f')
    obj.data.attributes['S02_snow'].data.foreach_get('value',a.ravel())
    check(np.array_equal(a.ravel(),snow.ravel()),'original snow protection')
    check(obj.data.users==1 and not obj.modifiers and len(obj.data.vertices)==a.size,'mesh')
    matrix=np.array(obj.matrix_world,dtype='f')
    check(np.array_equal(matrix,read(DATA/'inspect.json')[key]['matrix']) and
          np.array_equal(matrix[:3,:3],np.eye(3)) and (matrix[:2,3]==0).all(),'transform')
    return g,matrix[2,3]

def topology(mesh,shape):
    rows,cols=shape
    count=(rows-1)*(cols-1)
    check(len(mesh.polygons)==count and len(mesh.loops)==4*count,'mesh topology')
    order=np.empty(4*count,'i')
    mesh.loops.foreach_get('vertex_index',order)
    values=order.reshape(rows-1,cols-1,4)
    expected=np.arange(rows-1,dtype='i')[:,None]*cols+np.arange(cols-1,dtype='i')[None,:]
    for i,offset in enumerate((0,1,cols+1,cols)):
        check(np.array_equal(values[...,i],expected+offset),'grid order')
    return arrhash(order)

def write_obj(key,obj,base,offset,fields,tar,imgs):
    mesh=obj.data
    raw=local(obj).reshape(base.shape)
    world=raw.copy()
    world[...,2]+=offset
    check(np.array_equal(world,base) and not mesh.shape_keys,'exact source')
    changed=raw.copy()
    if key=='far':
        changed[...,2]=tar[...,2]
    else:
        changed[...,2]+=fields['thickness']
        for name,values in fields.items():
            check('10A_'+name not in mesh.attributes,'second application')
            attr=mesh.attributes.new('10A_'+name,'FLOAT','POINT')
            attr.data.foreach_set('value',np.ascontiguousarray(values).ravel())
        material(key,obj,imgs)
    mesh.vertices.foreach_set('co',changed.ravel())
    mesh.update()
    if key in ('near','far'):
        basis=obj.shape_key_add(name='10A R3',from_mix=False)
        back=obj.shape_key_add(name='09B',from_mix=False)
        back.data.foreach_set('co',raw.ravel())
        keys=mesh.shape_keys
        keys.use_relative=False
        basis.interpolation=back.interpolation='KEY_LINEAR'
        check(basis.frame==0 and back.frame>0,'shape time')
        gate(keys,'eval_time',basis.frame,back.frame,'近坡高度' if key=='near' else '远山高度')
        mesh.update()

def verify_geometry(key,obj,g,offset,fields,tar):
    mesh=obj.data
    world=local(obj).reshape(g.shape)
    world[...,2]+=offset
    check(np.isfinite(world).all() and np.array_equal(world[...,:2],g[...,:2]),'horizontal drift')
    check(len(mesh.materials)==1,'slots')
    result=dict(vertices=len(mesh.vertices),topology=topology(mesh,SHAPES[key]),xyz_sha256=arrhash(world),
                changed=int((world[...,2]!=g[...,2]).sum()))
    if key=='far':
        check(np.array_equal(world,tar),'far not exact')
        check(obj.active_material.name==read(DATA/'inspect.json')['far']['materials'][0],'far material')
        sides=read(DATA/'far_tree.json')
        tree=obj.active_material.node_tree
        check(len(tree.nodes)==len(sides),'original far graph')
        for name,label,kind,att,op,inputs in sides:
            n=tree.nodes[name]
            check([[q.name,q.links[0].from_node.name] for q in n.inputs if q.is_linked]==inputs,'far wiring')
        ids=world[...,2]!=g[...,2]
        delta=world[...,2]-g[...,2]
        if ids.any():
            p=world[ids,:2]
            min_center=float(np.linalg.norm(p,axis=1).min())
            check(min_center>3100,'far relief approaches flight envelope')
            result.update(min_change_radius=min_center,range=[float(world[...,2].min()),float(world[...,2].max())],
                          dz=[float(delta.min()),float(delta.max())])
    else:
        for name,vals in fields.items():
            a=mesh.attributes['10A_'+name]
            v=np.empty_like(vals,order='C')
            a.data.foreach_get('value',v.ravel())
            check(a.domain=='POINT' and a.data_type=='FLOAT' and np.array_equal(vals,v),'attribute '+name)
        protected=fields['protected']>0
        hard=np.load(R2/f'{key}_10a.npz')['protected']>0
        check(not fields['transition'][protected].any() and np.all(protected[hard]),'zone protection')
        check(np.array_equal(world[protected],g[protected]),'locked points')
        err=float(abs(world[...,2].astype('d')-g[...,2]-fields['thickness']).max())
        check(err<.0002,'single delta')
        check(np.array_equal(fields['cover'],np.load(BASE/f'{key}_cover.npy')),'cover')
        result.update(hard=int(hard.sum()),protected=int(protected.sum()),max_error=err,locked_error=0.,
                      graph=validate_mat(key,obj,fields,world))
        if key=='near':
            result['B_real']=(world[202:206,403,2]-g[202:206,403,2]).tolist()
            check(all(not fields['ice'][i-12:i+13,j-12:j+13].any() for i,j in POINTS),'anchor ice')
    return result

def confirm_scope(s):
    # Check evaluated geometry on both sides of every cut with original
    # animation and full scene evaluation. No mesh conversions or rendering.
    out={}
    for f,on in CUTS:
        s.frame_set(f)
        deps=bpy.context.evaluated_depsgraph_get()
        rec={}
        for k in ('near','far'):
            obj=s.objects[NAMES[k]]
            actual=obj.evaluated_get(deps)
            g=np.load(DATA/f'base_{k}.npy')
            a=local(actual).reshape(g.shape)
            a[...,2]+=actual.matrix_world[2][3]
            expected=g.copy()
            if on:
                expected=local(obj).reshape(g.shape)
                expected[...,2]+=obj.matrix_world[2][3]
            rec[k]=float(np.max(abs(a-expected)))
            check(rec[k]==0,'evaluated '+k+' '+str(f))
        val=s.objects[NAMES['near']].active_material.node_tree.nodes['R3_toggle'].outputs[0].default_value
        check(val==int(on) and s.objects[NAMES['low']].hide_render!=on,'switch '+str(f))
        rec['color']=val
        out[f]=rec
    s.frame_set(313)
    return out

def check_pictures():
    check(len(bpy.data.images)==229 and all(i.packed_file for i in bpy.data.images),'packed')
    out={}
    for k,p in PICS.items():
        im=bpy.data.images[p.name]
        check(im.colorspace_settings.name=='sRGB' and tuple(im.size)==(1024,1024),'image color')
        check(im.packed_file.data==p.read_bytes(),'image bytes')
        out[k]=dict(name=p.name,sha256=sha(p),size=p.stat().st_size)
    return out

def compare(base,new):
    changed=[k for k in base['identity'] if base['identity'][k]!=new['identity'][k]]
    changed_paths=[k for k in base['external'] if base['external'][k]!=new['external'][k]]
    frames=[f for f,r in base['samples'].items() if new['samples'].get(f)!=r]
    dump('differences.json',dict(identity=changed,external=changed_paths,camera=frames))
    check(not changed and not changed_paths and not frames,'reopen differences')
    check(new['external']['libraries']==0 and not new['external']['media'] and new['external']['non_weak_missing']==0,'linked media')
    return dict(objects=new['identity']['n'],actions=new['identity']['animation'],external=new['external'],
                checked_frames=len(base['samples']),original_objects_match=True)

def execute(mode):
    s=bpy.context.scene
    baseline=read(DATA/'baseline.json')
    check(s.frame_current==313 and len(bpy.data.objects)==18821,'scene')
    check(sha(FC)==read(DATA/'terrain.json')['camera_csv'],'flight file')
    check(not any(o.name.startswith('10A /') for o in bpy.data.objects),'R2 objects')
    check(read(DATA/'inspect_inputs.json')==read(DATA/(mode+'_inputs.json')),'inputs')
    if mode=='test':
        tar,sig=original('far')[0],None
    else:
        tar,sig=horizon()
    writing=mode in ('test','build')
    result={'horizon_sha256':sig,'version':list(bpy.app.version),'rendered':False}
    if writing:imgs=textures()
    for key in ['near','low','far']:
        obj=s.objects[NAMES[key]]
        fields=get_data(key) if key!='far' else {}
        g,z=base_for(key,obj)
        topology(obj.data,SHAPES[key])
        if writing:write_obj(key,obj,g,z,fields,tar,imgs)
        result[key]=verify_geometry(key,obj,g,z,fields,tar)
        print('R3 verified',key,flush=True)
    result['pictures']=check_pictures()
    check(sum(a.name.startswith('R3 / ') for a in bpy.data.actions)==3,'scope animation')
    check(not bpy.data.libraries,'external libraries')
    check(snapshot.animation()==baseline['identity']['animation'],'original animation changed')
    for action in bpy.data.actions:
        if action.name.startswith('R3 / '):
            check(action.users==1 and len(action.slots)==1,'mountain animation slot')
    if mode=='build':
        check(sig and horizon()[1]==sig and not OUT.exists(),'ready')
        check(bpy.context.preferences.filepaths.file_preview_type=='NONE','thumbnail')
        check(Path(bpy.data.filepath).samefile(BLEND),'source')
        dump('before_save.json',result)
        # Nonempty, verified inputs only. Save once in R3, preserve original.
        ret=bpy.ops.wm.save_as_mainfile(filepath=str(OUT),compress=True,relative_remap=False,copy=True)
        check('FINISHED' in ret and OUT.stat().st_size>0,'save')
        result['candidate_sha256']=sha(OUT)
    elif mode=='verify':
        first=read(DATA/'build.json')
        check(first['horizon_sha256']==sig and first['candidate_sha256']==sha(OUT),'candidate hash')
        for key in SHAPES:check(first[key]==json.loads(json.dumps(result[key])),'saved geometry')
        new=snapshot.capture('verify')
        result['consistency']=compare(baseline,new)
        result['cut_tests']=confirm_scope(s)
        result['ok']=True
    else:
        result['test_only']=True
        result['cut_tests']=confirm_scope(s)
    dump(mode+'.json',result)
    print('R3 complete',mode,flush=True)
