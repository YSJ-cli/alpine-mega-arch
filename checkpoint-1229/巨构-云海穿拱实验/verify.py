"""Run in a fresh, auto-execution-disabled Blender on the saved branch."""
from pathlib import Path
import bpy as b,runpy,sys,json,math
p=Path(__file__).resolve().parent
m=runpy.run_path(str(p/'cloud_arch.py'))
s=b.context.scene
assert Path(b.data.filepath).name==m['NAME']
assert s.frame_current==1006
b.context.view_layer.update()
control=s.objects[m['CTRL']]
bank=sorted([o for o in s.objects if o.name.startswith('07 雾 / ')],key=lambda o:o.name)
t=b.data.node_groups[m['GROUP']]
src=json.loads((p/'基底核对.json').read_text(encoding='utf8'))
current=m['metering']()
print('ORIGINAL CHECK',[(k,len(str(src[k])),len(str(v))) for k,v in current.items() if v!=src[k]],flush=True)
for k,v in current.items():
    if k in ('matrix','sun'):
        assert max(abs(a-b0) for ar,br in zip(src[k],v) for a,b0 in zip(ar,br))<.0002
    else:assert src[k]==v,k
assert len(bank)==len(m['BANKS'])
assert not b.data.libraries
assert all(o.active_material.name==m['CLOUD'] and o.parent==control for o in bank)
assert len(t.animation_data.drivers)==2
assert all(d.driver.is_valid for d in t.animation_data.drivers)
for node in ['Bump','Math.008','Mix (Legacy).001']:
    mat=s.objects[m['CORE']].active_material
    assert any(i.is_linked and i.links[0].from_node.name.startswith('07 ·') for i in mat.node_tree.nodes[node].inputs)
info=dict(blender=b.app.version_string,file=b.data.filepath,objects=len(s.objects),meshes_unchanged=len(current['meshes']),
          file_images=len(current['packed']),packed_file_images=sum(bool(x) for x in current['packed'].values()),
          unchanged_unpacked=[k for k,v in current['packed'].items() if not v],
          preserved_packed_bytes=sum(sum(x) for x in current['packed'].values()),clouds=len(bank),
          camera=current['camera'],lens=current['lens'],world=current['world'],sun=current['energy'],view=current['view'],tests={})
print('BASE OK',info,flush=True)
def check(f,enabled,expect):
    control['启用']=enabled;control.update_tag()
    s.frame_set(f);b.context.view_layer.update()
    n=sum(not o.hide_render for o in bank)
    v=t.nodes['07 镜 · 总开关'].outputs[0].default_value
    info['tests'][str(f)+'_'+str(enabled)]=[n,v]
    print('CHECK',f,enabled,n,v,flush=True)
    assert n==int(expect)*len(bank) and v==float(expect)
    return bank[0].matrix_world.translation.copy()
start=check(930,True,False)
p0=check(931,True,True)
p1=check(1080,True,True)
check(1081,True,False)
check(1006,False,False)
check(1006,True,True)
wind=p1-p0
info['yaw']=math.degrees(math.atan2(wind.y,wind.x))
assert abs(info['yaw']+75)<.005
control['云雾密度']=.65;control.update_tag();b.context.view_layer.update()
assert abs(t.nodes['总控 · 云雾密度'].outputs[0].default_value-.65)<.001
control['云雾密度']=1.;control.update_tag();s.frame_set(1006);b.context.view_layer.update()
assert t.nodes['总控 · 云雾密度'].outputs[0].default_value==1.
(p/'工程复核.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf8')
print("REOPEN OK",flush=True)
if '--' in sys.argv:
    args=sys.argv[sys.argv.index('--')+1:]
    if args:
        render=runpy.run_path(str(p/'plate.py'))
        device=args[2]
        if device=='AUTO':
            import subprocess,time
            device='CPU'
            for _ in range(10):
                try:
                    free,busy=[int(k.strip()) for k in subprocess.check_output(['nvidia-smi','--query-gpu=memory.free,utilization.gpu','--format=csv,noheader,nounits'],creationflags=subprocess.CREATE_NO_WINDOW).decode().split(',')]
                    print('GPU',free,busy,flush=True)
                    if free>=5250 and busy<40:
                        device='OPTIX';break
                except Exception:break
                time.sleep(10)
        render['preview']('实验',int(args[0]),int(args[1]),device,4)
