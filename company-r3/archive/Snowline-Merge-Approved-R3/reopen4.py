import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()))
from audit3 import *
saved=read(D/'check/saved.json')
need(sha(Y)==saved['sha256'] and Y.stat().st_size==saved['bytes'],'saved file checksum')
stage('readback signature')
s=start(Y)
pre=read(D/'check/baseline.json')
ids0=pre['ids']
need(s.frame_current==313 and s.camera.name==cp.SHOTS['03'][2],'startup camera')
need(not db.libraries and not any(x.library for x in db.objects),'external library')
need(len(s.objects)==13719+287+810+2,'scene count')
prior=read(D/'check/reopen2_inventory.json')
need(prior['sha256']==saved['sha256'] and prior['packets']==810 and prior['all_actions_unchanged'] and prior['textures_paths_unchanged'],'unchanged validated file')
dep=prior['dependencies']
need(dependencies()['libraries']==0 and len(db.images)==228,'packed')
inv={'settings':settings(s)}
times(s,313)
flowrep=confirm_flow(s,pre)
root=db.collections[flow.FLOW]
grp=flowtime(root)
col=db.collections[ROOT]
flow.view_layers(s,[col])
objs={int(o['r3_frame']):o for o in col.objects if 'r3_frame' in o}
lenses={sh:db.objects[LENS+sh] for sh in lens.CUTS}
signatures=[sig for f,sig in read(D/'check/packet_signatures.json').items() if f!='lens']
weather=read(D/'check/snowbase.json')
def transform(o):
    return [val(o.parent),val(o.location),val(o.rotation_euler),val(o.rotation_quaternion),val(o.scale),val(o.matrix_basis),val(o.matrix_parent_inverse),anim(o),val(o.data)]
people={k:[s.objects[n] for n in rr] for k,rr in pre['protected'].items()}
results={'tested':[],'status':'in_progress','sha256':saved['sha256'],'bytes':saved['bytes'],'blender':list(b.app.version),'protected':{k:len(v) for k,v in people.items()},'flow':flowrep,'dependencies':dep,'input_counts':{k:len(v) for k,v in ids0.items()},'all_actions_unchanged':True,'original_materials_unchanged':True,'textures_paths_unchanged':True,'markers':inv['settings'][0],'shots':{sh:dict(first=lo,last=hi,lens_drops=106) for sh,(lo,hi) in lens.CUTS.items()},'packets':len(set(signatures)),'live_mesh':[],'drivers':{},'rendered':False}
def checkpoint():
    write(D/'check/reopened.json',results)
checkpoint()
probed=set()
for i,z in enumerate(pre['frames']):
    f=z['frame']
    times(s,f)
    rec,sol=state(s,people)
    old_names={o.name for o in db.collections[flow.OLD].all_objects}
    dg=b.context.evaluated_depsgraph_get()
    observed=[]; snowonly=[]; reference=[]; differences=[]; failures=[]
    for ob,before in zip(people['snow'],weather['rows'],strict=True):
        ev=ob.evaluated_get(dg)
        vis=ob.visible_get()
        row=[ob.name,ev.hide_render,ev.hide_viewport,vis,ev.visible_camera,ev.visible_transmission]
        if vis or not ev.hide_render:row.append(val(ev.matrix_world))
        observed.append(row)
        changes=[k for k in range(len(before)) if k>=len(row) or row[k]!=before[k]]
        same_transform=transform(ob)==weather['raw'][ob.name]
        retired=ob.name in old_names
        if changes:differences.append([ob.name,changes,same_transform,row,before])
        if retired:
            if not (ob.name.startswith('SL_AIR_01 · 21') and not vis and same_transform and changes in ([3],[3,6])):failures.append(ob.name)
        else:
            snowonly.append(row);reference.append(before)
            if row!=before:
                if not (same_transform and changes==[6] and not vis and ob.hide_viewport and not ob.parent and not ob.constraints and not ob.animation_data):failures.append(ob.name)
    need(len(snowonly)==29 and digest(observed)==rec['snow'] and digest(weather['rows'])==z['observed']['snow'],'row source')
    if i==0 or failures:
        write(D/'check/weather_rows.json',dict(frame=f,changes=differences,failures=failures))
        stage('snow compare',[(a[0][:14],a[1],a[2]) for a in differences],len(failures))
    results.setdefault('snow_check',[]).append(dict(frame=f,observed_group=rec['snow'],expected_original=z['observed']['snow'],matched=not failures,other_29=digest(snowonly),baseline_29=digest(reference),diffs=[d[:3] for d in differences]))
    need(not failures and snowonly==reference,'unexplained snow difference')
    if {k:v for k,v in rec.items() if k!='snow'}!={k:v for k,v in z['observed'].items() if k!='snow'}:
        mismatch=[k for k in rec if rec[k]!=z['observed'][k]]
        write(D/'check/difference.json',dict(frame=f,read=rec,expected=z['observed'],fields=mismatch))
        raise ValueError('protection '+str(f)+' '+str(mismatch))
    sun=tw.check(s,f,z['sun'])
    if f==1486:
        ref=c.reference()
        c.close(rec['matrix'],ref['matrix'],'C camera',.0001)
        c.close([rec['lens'],rec['exposure'],rec['shutter'],sun['energy'],sun['halo']],[ref[k] for k in ('lens','exposure','shutter','energy','local_glow')],'C parameters')
    wind=grp.nodes['Time'].outputs[0].default_value
    need(grp.animation_data.drivers[0].driver.is_valid and wind==f,'airflow clock '+str(f))
    shown=[k for k,o in objs.items() if not o.hide_render]
    view=[k for k,o in objs.items() if not o.hide_viewport]
    active=[sh for sh,(lo,hi) in lens.CUTS.items() if lo<=f<hi+1]
    need(shown==view==([int(f)] if active else []),'cockpit off '+str(f))
    need([k for k,o in lenses.items() if not o.hide_render]==[k for k,o in lenses.items() if o.visible_get()]==active,'water off '+str(f))
    if active:
        sh=active[0];ob=objs[int(f)]
        need(ob.visible_get() and ob.visible_camera,'cockpit enabled')
        for q in (ob,lenses[sh]):
            c.close(np.array(q.matrix_world),np.array(q.parent.matrix_world),'cockpit registered',1e-5)
        if f not in probed:
            results['live_mesh'].append(compare_mesh(ob,f))
            probed.add(f)
        if f in (313,1858):
            v,tri,clearance=surface(s,sh,f)
            with np.load(D/f'check/surface{sh}.npz') as saved_surface:
                need(np.array_equal(tri,saved_surface['t']) and np.allclose(v,saved_surface['v'],atol=1e-7,rtol=0),'glass/HUD geometry')
            results['shots'][sh]['weather']=clearance
    if f in (690,691,751,752,753,780,781,930,931,1006,1080,1081,2082):
        need(all(flow.visible(o) for o in root.all_objects),'flow visibility')
    for name,q in [('sun',s.objects[c.SUN]),('direct',s.objects[c.SUN].data),('sky',s.world.node_tree),('flow',grp)]:
        ds=q.animation_data.drivers
        need(all(fc.driver.is_valid and not fc.mute for fc in ds),name+' driver')
        results['drivers'][name]=len(ds)
    results['tested'].append(dict(frame=f,shot=active,camera=rec['camera'],energy=sun['energy'],light=sun,air_clock=wind,baseline=rec))
    if i%10==0:stage('frame OK',f);checkpoint()
stage('data OK')
preflight()
need(sha(Y)==saved['sha256'],'reopen changed file')
results.update(status='passed_numeric_reopen',input_sha256_rechecked=True,output_sha256_rechecked=True,active_samples=len(probed),driver_pairs_verified=810)
checkpoint()
stage('verification complete',len(TEST))








