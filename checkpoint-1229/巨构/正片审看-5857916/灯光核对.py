import bpy,math,json,sys,collections
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1]); s=bpy.context.scene
assert len(bpy.data.scenes)==1 and s.frame_end==2082
lights=[o for o in s.objects if o.type=='LIGHT'];world=s.world.node_tree
rec={'blender':bpy.app.version_string,'saved':bpy.data.version,'scene':s.name,'objects':len(s.objects),'lights':len(lights),'scene_keys':list(s.keys()),'version':s.get('版本',''),'note':s.get('灯光说明',''),'color':[s.view_settings.view_transform,s.view_settings.look,s.view_settings.exposure,s.view_settings.gamma],'cameras':[(m.frame,m.camera.name) for m in s.timeline_markers if m.camera],'world':[(n.name,n.label,n.type) for n in world.nodes],'aov':[(v.name,[a.name for a in v.aovs]) for v in s.view_layers],'rear_mats':sum(m.name.startswith('迎塔背光 / ') for m in bpy.data.materials),'frames':{}}
frames=json.loads((Path('D:/巨构查阅/制作交接-5857916/outputs')/'主片39张审看/审看索引.json').read_text('utf8'))['records']
for f in sorted(set([r['frame'] for r in frames]+[640,1179,1180,1392,1393,1498,1578,1579])):
 s.frame_set(f);bpy.context.view_layer.update()
 sun=[o for o in lights if o.data.type=='SUN' and not o.hide_render]; active=[o for o in lights if o.data.type!='SUN' and not o.hide_render]
 vals={'cam':s.camera.name,'sun':[[o.name,round(o.data.energy,5),round(math.degrees(math.asin(max(-1,min(1,o.matrix_world.col[2].xyz.normalized().z)))),4),[round(x,5)for x in o.data.color]] for o in sun],'lamps':len(active),'camp':[[o.name,round(o.data.energy,4)] for o in active if o.name.startswith('Refuge lamp')],'exp':round(s.view_settings.exposure,5),'dusk':world.nodes['09–11 · 暮色天光'].inputs[0].default_value if '09–11 · 暮色天光' in world.nodes else None}
 rec['frames'][f]=vals
 if f in [90,640,1179,1249,1377,1486,1498,1579]:print('OBS',f,vals,flush=True)
(out/'灯光实测.json').write_text(json.dumps(rec,ensure_ascii=False,indent=2),'utf8'); print('FINISHED-AUDIT',rec['note'],rec['rear_mats'],rec['aov'],flush=True)
