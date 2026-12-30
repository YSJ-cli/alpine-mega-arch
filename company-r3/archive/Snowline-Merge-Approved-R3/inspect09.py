import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()))
from host import *
s=start(B)
sun=s.objects[c.SUN];t=s.world.node_tree
plan={'sun':ad(sun),'data':ad(sun.data),'world':ad(t),'world_name':s.world.name,'world_nodes':len(t.nodes),'markers':sorted([m.frame,m.camera.name if m.camera else ''] for m in s.timeline_markers),'deps':deps(),'flow':[[x.name,len(x.all_objects),x.hide_render,x.hide_viewport] for x in db.collections if x.name.startswith('SL_AIR_')],'fps':s.render.fps,'time':[s.frame_start,s.frame_end,s.frame_current],'exp':s.view_settings.exposure,'shutter':s.render.motion_blur_shutter,'lights':[]}
write(D/'check/inspect.json',plan)
stage('initial',len(t.nodes),len(plan['deps']['external']),len(plan['deps']['unpacked']))
for f in (240,241,313,600,601,752,1006,1392,1393,1486,1578,1579,1632,1633,1858,2082):
    starttime=time.time()
    s.frame_set(f)
    r=dict(f=f,cam=s.camera.name,energy=sun.data.energy,delta=list(sun.delta_rotation_euler),rot=list(sun.rotation_euler),rgb=list(sun.data.color))
    if f in (313,1858):
        shot='03' if f==313 else '13'
        v,t,r['weather']=surface(s,shot,f)
        np.savez(D/f'check/surface{shot}.npz',v=v,t=t)
    plan['lights'].append(r)
    stage('f',f,sun.data.energy,round(time.time()-starttime,3))
    write(D/'check/inspect.json',plan)
stage('ok')
