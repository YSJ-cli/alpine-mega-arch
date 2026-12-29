"""Standalone SL_AIR_01 direction schedule, independent of the master and snow rig.
Run python -B air21.py to rebuild air21.json and run numerical checks.
In a scene where the original SL_AIR_01 kit already exists, apply(scene) adjusts
only its local Z yaws and excessively strong lateral slips. It never appends a kit.
"""
import json,math,copy,collections
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT.parents[1]/'贴壁气流-5857916'
CFG=json.loads((ROOT/'axis.json').read_text('utf-8-sig'))
NAME='SL_AIR_01 | 贴壁流雾'
# Pair the exposed spans, then vary the shelter of tower edges and the base.
# Entries in each row sum to zero. Local +Y is left of downwind local +X.
BIAS=(1.2,0.4,-0.4,-1.2,0.0,0.8,-0.8,1.5,-1.5,
      -1.5,1.5,0.6,-1.4,1.4,-0.6,-1.0,1.0,
      -1.2,1.2,-0.5,0.5)

def yaw_of(row):
    a,b=row['corners'][0],row['corners'][4]
    return math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))

def rot(point,origin,degrees):
    x=point[0]-origin[0];y=point[1]-origin[1]
    q=math.radians(degrees);c,s=math.cos(q),math.sin(q)
    return [origin[0]+c*x-s*y,origin[1]+s*x+c*y,point[2]]

def schedule(source):
    out=copy.deepcopy(source);out.update(axis=CFG['axis'],yaw_deg=CFG['yaw_deg'],bridge_axis=CFG['bridge_axis'],
        angle_limits_deg=CFG['angle_limits_deg'],collection=NAME,
        note='局部 +X 为体积域输运轴。xyz 为固定源点，corners 是转向后包围盒。目标平面夹角 75°。')
    # Target the chord after lateral slip. Reserve 2.2° on either side for curvature.
    for row,bias in zip(out['items'],BIAS,strict=True):
        p=row['values'];m=p['长度'];old_side=p['侧向偏移'];old=yaw_of(row)
        side=math.copysign(min(abs(old_side),m*math.tan(math.radians(2.2))),old_side)
        p['侧向偏移']=side
        chord=CFG['yaw_deg']+bias;yaw=chord-math.degrees(math.atan2(side,m))
        def direction(deg):return [math.cos(math.radians(deg)),math.sin(math.radians(deg)),0.0]
        axis=direction(yaw);actual=direction(chord)
        row.update(source_yaw_deg=round(old,4),source_side_m=old_side,yaw_deg=yaw,
                   axis=axis,bridge_angle_deg=-yaw,chord_axis=actual,chord_angle_deg=-chord,
                   rotation_z_rad=math.radians(yaw),velocity_xy_mps=[row['mps']*v for v in axis[:2]],
                   corners=[rot(pt,row['xyz'],yaw-old) for pt in row['corners']])
    return out

def validate(src,out):
    observed=[];chords=[];tangents=[];corners=[]
    assert [r['id'] for r in out['items']]==list(range(1,22))
    assert collections.Counter(r['region'] for r in out['items'])=={'拱肋':9,'桥塔':8,'承台':4}
    for a,b in zip(src['items'],out['items'],strict=True):
        assert all(a[k]==b[k] for k in ['id','xyz','mps','name','region','display'])
        assert all(a['values'][k]==b['values'][k] for k in a['values'] if k!='侧向偏移')
        assert b['values']['流速']==b['mps']
        for p,q in zip(a['corners'],b['corners'],strict=True):
            assert p[2]==q[2];corners.append(abs(math.dist(p,a['xyz'])-math.dist(q,b['xyz'])))
        yaw=yaw_of(b);observed.append(-yaw)
        u=b['axis'];assert u[0]>0>u[1] and abs(math.hypot(*u)-1)<1e-10 and u[2]==0
        assert abs(yaw-b['yaw_deg'])<1e-7 and abs(math.hypot(*b['velocity_xy_mps'])-b['mps'])<1e-8
        m=b['values']['长度'];side=b['values']['侧向偏移']
        assert side*a['values']['侧向偏移']>=0 and abs(side)<=abs(a['values']['侧向偏移'])
        chord=-(yaw+math.degrees(math.atan2(side,m)));chords.append(chord)
        assert abs(chord-b['chord_angle_deg'])<1e-6
        # Conservative numerical envelope of linear or smooth lateral interpolation.
        # This checks slope multipliers in [0,2], not a sample of the volume shader.
        for j in range(101):tangents.append(-(yaw+math.degrees(math.atan2(2*j*side/100,m))))
    lo,hi=CFG['angle_limits_deg'];angles=observed+chords+tangents
    assert min(angles)>=lo and max(angles)<=hi and max(corners)<1e-8
    assert abs(sum(chords)/len(chords)-75)<1e-6
    return dict(segments=len(observed),corners=len(corners),max_radius_error_m=max(corners),
                axis_range_deg=[min(observed),max(observed)],chord_range_deg=[min(chords),max(chords)],
                mean_chord_deg=sum(chords)/len(chords),slope_envelope_deg=[min(tangents),max(tangents)],
                slope_checks=len(tangents),unchanged='origin, length, speed, width, thickness, vertical fall, lift, phase, extinction, Z bounds',
                side_capped=[b['id'] for b in out['items'] if b['values']['侧向偏移']!=b['source_side_m']])

def apply(scene):
    """Optional independent pass. Reject partial/ambiguous kits before the first edit."""
    root=next((c for c in scene.collection.children_recursive if c.name==NAME),None)
    if root is None:return dict(status='absent',changed=[],axis=CFG['axis'])
    schedule_data=json.loads((ROOT/'air21.json').read_text('utf8'))
    obs={o.get('编号'):o for o in root.all_objects}
    if len(root.all_objects)!=21 or set(obs)!=set(range(1,22)):raise ValueError('Expected a single complete SL_AIR_01')
    plan=[]
    for r in schedule_data['items']:
        o=obs[r['id']];mat=o.active_material
        if (o.parent or o.constraints or o.animation_data or o.library or not mat or mat.users!=1
            or o.rotation_mode!='XYZ' or max(map(abs,o.rotation_euler[:2]))>1e-6
            or math.dist(o.location,r['xyz'])>.001 or o.get('源区')!=r['region']
            or o.get('速度 m/s')!=r['mps'] or any(abs(x-1)>1e-5 for x in o.scale)):
            raise ValueError('Air source mismatch: '+o.name)
        theta=math.degrees(o.rotation_euler.z)
        if min(abs(theta-r['source_yaw_deg']),abs(theta-r['yaw_deg']))>.001:raise ValueError(o.name)
        groups=[n for n in mat.node_tree.nodes if n.type=='GROUP' and n.node_tree and n.node_tree.name==schedule_data['node']]
        if len(groups)!=1:raise ValueError('Unexpected transport group: '+o.name)
        inputs=groups[0].inputs
        for k,v in r['values'].items():
            x=inputs[k].default_value
            if inputs[k].is_linked or (abs(x-v)>1e-5 and not (k=='侧向偏移' and abs(x-r['source_side_m'])<1e-5)):
                raise ValueError('Unexpected parameter: '+o.name+' '+k)
        plan.append((o,inputs['侧向偏移'],r))
    changed=[]
    for ob,socket,row in plan:
        q=row['rotation_z_rad'];side=row['values']['侧向偏移']
        if abs(ob.rotation_euler.z-q)>1e-6 or abs(socket.default_value-side)>1e-5:
            ob.rotation_euler.z=q;socket.default_value=side;changed.append(row['id'])
    return dict(status='verified_inputs',changed=changed,axis=CFG['axis'])

if __name__=='__main__':
    src=json.loads((SOURCE/'scene-air.json').read_text('utf8'))
    model=json.JSONDecoder().raw_decode((SOURCE/'viewer/model.js').read_text('utf8').split('const AIR=',1)[1])[0]
    assert src==model==json.loads((SOURCE/'kit-air.json').read_text('utf8'))
    out=schedule(src);out['checks']=validate(src,out)
    (ROOT/'air21.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n','utf8')
    print(out['checks'])
