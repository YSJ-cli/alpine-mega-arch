"""Blender read-only master check. Effects live only in this background process."""
import bpy,sys,math,pathlib,importlib.util,json
from mathutils import Vector
sys.dont_write_bytecode=True
w=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('wind06',w/'patch.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
s=bpy.context.scene
assert bpy.app.version[:3]==(5,3,1)
assert pathlib.Path(bpy.data.filepath).name=='合并实装.blend'

def snapshot():
    return dict(count=len(s.objects),frames=[s.frame_start,s.frame_current,s.frame_end,s.frame_subframe],camera=s.camera.name,
                markers=[(x.name,x.frame,x.camera and x.camera.name) for x in s.timeline_markers],
                materials={m.name:(len(m.node_tree.nodes),len(m.node_tree.links)) for m in bpy.data.materials if m.node_tree},
                state={o.name:(tuple(o.location),tuple(o.rotation_euler),tuple(o.scale),o.hide_render,o.hide_viewport,tuple(o.modifiers.keys()),o.animation_data and o.animation_data.action and o.animation_data.action.name) for o in s.objects},
                rigs={o.name:(o.data.lens if o.type=='CAMERA' else o.data.energy) for o in s.objects if o.type in ('CAMERA','LIGHT')})
for key,m in mod.MISTS.items():
    o=s.objects[key];mat=o.active_material;print('MIST',key,mat.users,mat.name,o.data.users,len(o.children),[(n.type,n.name) for n in mat.node_tree.nodes],flush=True)
pre=snapshot();res=mod.apply(s);print('REPORT',res['changed'],res['skipped'],flush=True)
post=snapshot();again=mod.apply(s)
assert not again['changed'] and snapshot()==post
ob_delta={k for k,v in pre['state'].items() if v!=post['state'][k]}
mat_delta={k for k,v in pre['materials'].items() if v!=post['materials'][k]}
assert all(pre[k]==post[k] for k in ['frames','camera','count','markers','rigs'])
assert ob_delta=={r['name'] for r in res['volumes']}
assert mat_delta=={mod.MISTS[k] for k in res['static_mist']}
for r in res['volumes']:
    o=s.objects[r['name']];rot=o.rotation_euler.to_matrix();ax=rot@Vector((1,0,0))
    assert ax.x>0 and ax.y<0 and 70<=-math.degrees(math.atan2(ax.y,ax.x))<=80
    assert abs(pre['state'][o.name][0][2]-o.location.z)<1e-6
    assert pre['state'][o.name][2:]==post['state'][o.name][2:]
    assert o.name in bpy.context.view_layer.objects
    origin=o.location+rot@Vector((0,mod.HALF[o.data.name]*o.scale.y,0))
    r['inlet_error_m']=math.dist(tuple(origin.xy),r['inlet_xy'])
for k in res['static_mist']:
    nt,m,src,rot=mod.mist_plan(s.objects[k],mod.MISTS[k]);q=rot.inputs['Angle'].default_value
    assert abs(math.cos(q)*mod.AXIS[1]+math.sin(q)*mod.AXIS[0])<1e-6
    assert math.cos(q)*mod.AXIS[0]-math.sin(q)*mod.AXIS[1]>.99999
    assert len(rot.outputs['Vector'].links)==1
    assert k in bpy.context.view_layer.objects
res['checks']=dict(blender=bpy.app.version_string,scene_objects=pre['count'],unchanged_object_transforms=pre['count']-len(ob_delta),unchanged_camera_light_data=len(pre['rigs']),frames=pre['frames'],timeline_markers=len(pre['markers']),second_apply_changes=len(again['changed']),material_deltas=sorted(mat_delta),max_inlet_error_m=max((r['inlet_error_m'] for r in res['volumes']),default=0.0))
print('CHECKS',res['checks'],flush=True)
assert res['checks']['max_inlet_error_m']<0.0005 and len(ob_delta)==15 and len(mat_delta)==2 and not res['air_collection_present'] and not res['skipped']
(w/'verified_master.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n','utf8')
print('PASS',flush=True)
