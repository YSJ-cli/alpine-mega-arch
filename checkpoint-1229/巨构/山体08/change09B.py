import bpy,numpy as np,runpy,sys,os
from pathlib import Path
from mathutils import Vector
r=Path(__file__).parent;s=bpy.context.scene
low=s.objects['09 / 西侧低脊 · 薄雪与裸岩'];mt=low.active_material
ns=mt.node_tree.nodes
find=lambda x:next(n for n in ns if n.label.startswith(x))
find('留雪量').inputs['From Min'].default_value=.691;find('留雪量').inputs['From Max'].default_value=1.046
find('暗部反照率下限').inputs[2].default_value=(.135,.155,.175,1)
find('雪面对天光').inputs[1].default_value=.046;find('雪面对天光').inputs[2].default_value=.097
find('迎天程度').inputs[1].default_value=.47;find('迎天程度').inputs[2].default_value=.53
find('08B / 雪壳').inputs[2].default_value=(1.35,1.29,1.22,1)
find('远峰冷灰').inputs[1].default_value=(.167,.232,.315,1)
# Keep the shadowed rock legible under a restrained atmospheric fill for camera rays.
fac=find('空气透视');src=fac.inputs[0].links[0].from_socket
m=ns.new('ShaderNodeMath');m.operation='MAXIMUM';m.label='09B / 低谷散射保底';m.location=(1060,2570);m.inputs[1].default_value=.092;mt.node_tree.links.new(src,m.inputs[0]);mt.node_tree.links.new(m.outputs[0],fac.inputs[0]);assert all(l.is_valid for l in mt.node_tree.links)
# Lower the local relief of the exposed ridge for softer broader snow pockets, retain the measured grooves.
xyz=np.load(r/'low09.npz')['xyz'];z=xyz[:,:,2].copy();avg=z.copy()
for i in range(15):
 avg[1:-1,1:-1]=.25*(avg[1:-1,:-2]+avg[1:-1,2:]+avg[:-2,1:-1]+avg[2:,1:-1])
xyz[:,:,2]+=(avg-z)*.54*np.clip((z-25.)/55.,0.,1.)
low.data.vertices.foreach_set('co',np.ascontiguousarray(xyz,dtype='f').ravel());low.data.update();print('new top',xyz[:,:,2].max(),flush=True)
for f in [313,474]:
 s.frame_set(f);cam=s.camera;corners=[cam.matrix_world.inverted()@Vector(c) for c in low.bound_box];print('DEPTH',f,min(-v.z for v in corners),max(-v.z for v in corners),flush=True)
 if f==474:
  arr=np.array(cam.matrix_world.inverted());infront=xyz.reshape(-1,3)@arr[2,:3]+arr[2,3];print('low ridge ahead of camera at 474',(infront<0).sum(),flush=True)
assert runpy.run_path(str(r/'art.py'))['verify'](mt)==2
s.frame_set(313);s['联合09B']='低脊岩沟留雪增厚，缓和低脊碎岩，谷底冷色散射下限。上坡与 09 相同。';bpy.context.preferences.filepaths.save_version=0
outfile=r/'雪线巨拱_联合09B_高低雪线.blend';assert not outfile.exists();assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(outfile),compress=True,relative_remap=True);print('SAVE09B',outfile.stat().st_size,flush=True)
