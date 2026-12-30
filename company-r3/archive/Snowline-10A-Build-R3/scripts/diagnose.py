"""Exact action + root object comparison, retaining only diagnostic deltas."""
from common import *
from snapshot import get_action,hash_json
from collections import Counter,defaultdict
import bpy

def state():
    actions={}
    for a in bpy.data.actions:
        if a.name.startswith('R3 / '):continue
        fcdata=[]
        for layer in a.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        coords=[]
                        for prop in ['co','handle_left','handle_right','interpolation']:
                            ar=np.empty(len(fc.keyframe_points)*(1 if prop=='interpolation' else 2),
                                        dtype='i' if prop=='interpolation' else 'f')
                            if ar.size:fc.keyframe_points.foreach_get(prop,ar)
                            coords.append(arrhash(ar))
                        fcdata.append((fc.data_path,fc.array_index,fc.extrapolation,fc.mute,coords))
        actions[a.name]=dict(users=a.users,fake=a.use_fake_user,hash=hash_json(fcdata),curves=len(fcdata),
                             channels=[f[0] for f in fcdata])
    membership=defaultdict(list)
    for c in [*bpy.data.collections,*[s.collection for s in bpy.data.scenes]]:
        for o in c.objects:membership[o.name].append(c.name)
    fields={}
    edited={NAMES[k] for k in SHAPES}
    for o in bpy.data.objects:
        fields[o.name]=dict(type=o.type,data=o.data.name if o.data else '',parent=o.parent.name if o.parent else '',
            viewport=o.hide_viewport,render=o.hide_render,action=get_action(o),location=list(o.location),rot=list(o.rotation_euler),
            quat=list(o.rotation_quaternion),scale=list(o.scale),modifiers=[x.type for x in o.modifiers],
            groups=sorted(membership[o.name]),materials=[] if o.name in edited else
            [slot.material.name if slot.material else '' for slot in o.material_slots])
    return actions,fields

def compare():
    a,f=state()
    check('FINISHED' in bpy.ops.wm.open_mainfile(filepath=str(OUT),load_ui=False,use_scripts=False),'reopen')
    b,g=state()
    d=defaultdict(list)
    for name,row in f.items():
        for k,v in row.items():
            if hash_json(v)!=hash_json(g[name][k]):
                d[k].append((name,v,g[name][k]))
    out=dict(lost={name:a[name] for name in a.keys()-b.keys()},added=sorted(b.keys()-a.keys()),
        differing_actions={name:[a[name],b[name]] for name in a.keys()&b.keys() if a[name]!=b[name]},
        changed_counts={k:len(vals) for k,vals in d.items()},examples={k:vals[:5] for k,vals in d.items()})
    dump('diagnosis.json',out)
    print('R3 diagnosis',len(out['lost']),len(out['added']),len(out['differing_actions']),out['changed_counts'],flush=True)
