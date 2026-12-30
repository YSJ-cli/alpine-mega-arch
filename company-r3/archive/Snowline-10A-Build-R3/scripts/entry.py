import os,sys,bpy
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from common import *

mode=sys.argv[-1]
check(bpy.app.background and bpy.app.version==(5,3,1),'binary')
prefs=bpy.context.preferences
prefs.filepaths.file_preview_type='NONE'
prefs.filepaths.save_version=0
prefs.filepaths.use_auto_save_temporary_files=False
prefs.filepaths.use_scripts_auto_execute=False
prefs.filepaths.temporary_directory=str(ROOT/'Control/Temp')
prefs.filepaths.use_load_ui=False
if hasattr(prefs.filepaths,'use_save_preview_images'):
    prefs.filepaths.use_save_preview_images=False
check(prefs.filepaths.file_preview_type=='NONE' and not prefs.filepaths.use_scripts_auto_execute,'preferences')
p=OUT if mode=='verify' else BLEND
check(mode in ['inspect','baseline','test','build','verify','diagnose'] and Path(bpy.app.tempdir).drive=='D:','isolation')
if mode=='build':
    check(not OUT.exists(),'candidate exists')
    horizon()
print('R3 opening',mode,flush=True)
check('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False),'open')
check(Path(bpy.data.filepath).samefile(p) and bpy.data.version<=bpy.app.version[:2]+(999,),'opened version')
scene=bpy.context.scene
check(prefs.filepaths.file_preview_type=='NONE' and not prefs.filepaths.use_scripts_auto_execute,'settings')
if mode=='inspect':
    out={'version':list(bpy.data.version),'frame':scene.frame_current,'units':scene.unit_settings.scale_length,
         'objects':len(bpy.data.objects),'images':len(bpy.data.images),'materials':len(bpy.data.materials),
         'markers':[(x.frame,x.camera.name if x.camera else None) for x in scene.timeline_markers],
         'packed':sum(bool(i.packed_file) for i in bpy.data.images),'paths':len(bpy.utils.blend_paths(absolute=True,packed=False)),
         'cameras':[(o.name, o.parent.name if o.parent else None,o.data.lens,o.data.clip_end) for o in scene.objects if o.type=='CAMERA']}
    for key,name in NAMES.items():
        obj=scene.objects[name]
        mesh=obj.data
        matrix=np.asarray(obj.matrix_world,dtype='f')
        co=np.empty((len(mesh.vertices),3),'f')
        mesh.vertices.foreach_get('co',co.ravel())
        co=co@matrix[:3,:3].T+matrix[:3,3]
        item=out[key]=dict(n=len(co),matrix=matrix.tolist(),mesh_users=mesh.users,
            attrs=[a.name for a in mesh.attributes],materials=[ma.name for ma in mesh.materials],
            users=[ma.users for ma in mesh.materials],modifiers=[m.type for m in obj.modifiers],
            polys=len(mesh.polygons),first=list(mesh.polygons[0].vertices),last=list(mesh.polygons[-1].vertices))
        if key=='camp':
            continue
        base,snow=original(key)
        co=co.reshape(base.shape)
        item['drift']=np.max(np.abs(co-base),axis=(0,1)).tolist()
        item['bounds']=[co.min(axis=(0,1)).tolist(),co.max(axis=(0,1)).tolist()]
        if key!='far':
            old=np.load(R2/f'source_{key}_actual_xyz.npy')
            item['r2_drift']=float(np.max(abs(co-old)))
        if 'S02_snow' in mesh.attributes:
            a=np.empty(len(mesh.vertices),'f')
            mesh.attributes['S02_snow'].data.foreach_get('value',a)
            item['snowdrift']=float(np.max(abs(a-snow.ravel())))
        np.save(DATA/f'base_{key}.npy',co)
        for mat in mesh.materials:
            nodes=mat.node_tree.nodes
            graph=[(n.name,n.label,n.type,getattr(n,'attribute_name',''),getattr(n,'operation',''),
                    [(s.name,s.links[0].from_node.name) for s in n.inputs if s.is_linked]) for n in nodes]
            dump(key+'_tree.json',graph)
        dump('inspect.json',out)
    print('R3 inspected',flush=True)
elif mode=='diagnose':
    import diagnose
    diagnose.compare()
elif mode=='baseline':
    import snapshot
    snapshot.capture(mode)
else:
    from project import execute
    execute(mode)
