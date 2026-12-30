"""Metadata inventory, independent of the R1 meshes. No saving and no render operator."""
from pathlib import Path
import csv, json, sys, bpy, numpy as np, collections
from mathutils import Matrix
from time import monotonic
BASE=Path(__file__).resolve().parent
REC=BASE.parent/'Snowline-Receipt'
ORIG=REC/'received-99b4618/checkpoint-1229/巨构/山体08/雪线巨拱_联合09B_高低雪线.blend'
R1=BASE.parent/'Snowline-Canopy-Storm-R1'
GLASS='MX  /  Single piece smoke canopy'
HUD='HUD • sapphire combiner'
SNOW='SL06 · 世界风雪 R2'
sys.dont_write_bytecode=True

def readonly_open():
    assert bpy.app.background and bpy.app.version[:3]==(5,3,1)
    p=bpy.context.preferences
    p.use_preferences_save=False
    p.filepaths.use_auto_save_temporary_files=False
    p.filepaths.file_preview_type='NONE'
    p.filepaths.save_version=0
    p.filepaths.temporary_directory=str(BASE/'runtime/temp')
    if hasattr(p.system,"use_gpu_subdivision"):p.system.use_gpu_subdivision=False
    bpy.ops.wm.open_mainfile(filepath=str(ORIG),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    scene.render.threads_mode='FIXED'
    scene.render.threads=4
    scene.cycles.device='CPU'
    return scene

def mesh_arrays(me):
    v=np.empty((len(me.vertices),3),np.float32)
    me.vertices.foreach_get('co',v.ravel())
    me.calc_loop_triangles()
    f=np.empty((len(me.loop_triangles),3),np.int32)
    me.loop_triangles.foreach_get('vertices',f.ravel())
    return v.astype(float),f

def material_info(o):
    out=[]
    for slot in o.material_slots:
        m=slot.material
        if not m:continue
        out.append([m.name, [n.type for n in m.node_tree.nodes] if m.node_tree else []])
    return out

def inventory(s):
    with np.load(R1/'canopy.npz',allow_pickle=False) as arrays:
        res={}
        for key,frame,first in [('03',313,241),('13',1865,1633)]:
            s.frame_set(frame)
            dg=bpy.context.evaluated_depsgraph_get()
            cam=s.camera.evaluated_get(dg)
            data=cam.data
            real=arrays['pos'+key][frame-first]
            hosts=[o for o in s.objects if o.instance_collection and GLASS in o.instance_collection.all_objects]
            transforms=[]
            for dup in dg.object_instances:
                if dup.object.name in (GLASS,HUD) and dup.show_self:
                    transforms.append(dict(kind='glass' if dup.object.name==GLASS else 'hud',
                        parent=dup.parent.name if dup.parent else None,delta=(np.array(dup.matrix_world.translation)-real).round(5).tolist(),
                        hide=dup.object.hide_render,geometry=[len(dup.object.data.vertices),len(dup.object.data.polygons)]))
            near=[]
            for o in [*hosts,*[x for x in s.objects if x.type=='EMPTY'],s.camera.parent]:
                if o is None:continue
                dist=np.linalg.norm(np.array(o.matrix_world.translation)-real)
                if dist<.10 or o in hosts or o==s.camera.parent:
                    near.append([o.name,o.parent.name if o.parent else '-',o.hide_render,o.visible_get(),round(dist,6)])
            g=bpy.data.objects[GLASS]
            v,f=mesh_arrays(g.data)
            ice=s.objects[SNOW].evaluated_get(dg)
            res[key]=dict(camera=cam.name,frustum=[data.lens,data.sensor_width,data.sensor_fit,data.dof.use_dof,data.clip_start,data.clip_end],
                mounts=transforms,candidates=near[:12],local_dist=round(float(np.max(np.linalg.norm(v-arrays['v'],axis=1))),6),
                tris=np.array_equal(f,arrays['t']),mods=[m.type for m in g.modifiers],
                slots=material_info(g),hud=material_info(bpy.data.objects[HUD]),snow=[ice.hide_render,len(ice.data.vertices)],
                view_layers=[(l.use,bool(l.material_override)) for l in s.view_layers],
                cy=[s.cycles.max_bounces,s.cycles.transmission_bounces,s.cycles.transparent_max_bounces,s.render.use_motion_blur],
                camera_visible=[g.visible_camera,g.visible_transmission],missing=sum(1 for i in [*bpy.data.images,*bpy.data.volumes] if i.filepath and not i.packed_file and not Path(bpy.path.abspath(i.filepath)).exists()))
    return res

if __name__=='__main__':
    t=monotonic()
    info=inventory(readonly_open())
    info['seconds']=round(monotonic()-t,3)
    (BASE/'host.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')