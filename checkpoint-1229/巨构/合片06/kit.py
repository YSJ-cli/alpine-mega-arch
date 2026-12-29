import bpy,sys,json,math,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'wind'));sys.dont_write_bytecode=True
import air21
s=bpy.context.scene
print(bpy.data.filepath, len(s.objects),len(bpy.data.objects), list(bpy.data.collections.keys())[:10],flush=True)
if not any(c.name==air21.NAME for c in s.collection.children_recursive):s.collection.children.link(bpy.data.collections[air21.NAME])
report=air21.apply(s);bpy.context.view_layer.update();print('AIR',report,flush=True)
assert len(report['changed'])==21
path=root/'贴壁气流_75度_可追加.blend';bpy.context.preferences.filepaths.save_version=0
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,copy=True)
assert 'FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
s=bpy.context.scene;r=air21.apply(s);assert not r['changed'] and r['status']=='verified_inputs'
report['reopened']=r;report['sha256']=hashlib.sha256(path.read_bytes()).hexdigest();(root/'air-verified.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print('OK AIR',flush=True)
