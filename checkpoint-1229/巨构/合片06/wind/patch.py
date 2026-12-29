"""Wind alignment for SL06. Runs only on pre-existing wind volumes and anisotropic mist.
No operators, scene-time changes, external appends or file writes.
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT/'axis.json').read_text('utf-8-sig'))
AXIS = tuple(CONFIG['axis'])
YAW = math.degrees(math.atan2(AXIS[1], AXIS[0]))
if not (abs(YAW + 75) < 1e-7 and abs(math.hypot(*AXIS)-1) < 1e-8 and AXIS[2] == 0):
    raise ValueError('Wind direction must agree with the signed bridge axis')

WIND = '55 / Wind · slope lift, rotor and spindrift'
AIR = 'SL_AIR_01 | 贴壁流雾'
ROTATE = 'SL06 · 75° 横风采样'
# Source XY recovered from (0, half the untrimmed grid width, z) in volume space.
# Sparse VDB active bounds are cropped. They are not the original inlet plane.
# The two flues are symmetric about x=y. Preserve modest variations around -75°.
SOURCES = {
    'Flue': ((-127.279, -73.539, 1.5),(-73.539, -127.279, -1.5)),
    'SnowBanner': ((907,3011,0.5),(1028,3008,-0.5),(1117,-177,0),
                   (-724,-19,1),(-617,12,0),(-423,25,-1),(-3,-568,0.5),
                   (109,-37,-0.5),(-4,82,1.5),(-64,41,-1.5),(-11,56,0),
                   (-406,-605,0),(-1240,-666,0))}
HALF = {'SnowBanner':39.0,'Flue':29.5}
MISTS = {'R18 / B07 lip contact mist':'MX / R18 B07 Contact Mist',
         'R18 / Tower base mist':'MX / R18 Tower Base Mist'}

def inlet(obj, key):
    q = obj.rotation_euler.z
    dy = HALF[key]*obj.scale.y
    return (obj.location.x-math.sin(q)*dy, obj.location.y+math.cos(q)*dy)

def free_visible(ob, collection):
    return (ob is not None and ob.library is None and not ob.hide_render and ob.visible_camera
            and any(c.name == collection and not c.hide_render for c in ob.users_collection)
            and ob.rotation_mode == 'XYZ' and ob.parent is None and not ob.constraints
            and not ob.animation_data and not ob.modifiers and not ob.children
            and max(abs(x) for x in (*ob.delta_location,*ob.delta_rotation_euler,*ob.rotation_euler[:2])) < 1e-6
            and max(abs(x-1) for x in ob.delta_scale)<1e-6 and min(ob.scale)>0)

def mist_plan(ob, material):
    if not free_visible(ob,'R18 / Atmosphere') or ob.type!='MESH': return None
    mat=ob.active_material
    if not (mat and mat.name==material and mat.users==1 and mat.node_tree and mat.library is None
            and ob.data.users==1 and abs(ob.rotation_euler.z)<1e-6
            and max(abs(x-1) for x in ob.scale)<1e-6): return None
    nt=mat.node_tree
    maps=[n for n in nt.nodes if n.type=='MAPPING']
    if len(maps)!=1: return None
    m=maps[0]; inp=m.inputs['Vector']; sc=m.inputs['Scale']
    if m.vector_type!='POINT' or not inp.is_linked or sc.is_linked or not (0<sc.default_value[0]<sc.default_value[1]):return None
    if m.inputs['Rotation'].is_linked or max(abs(x) for x in m.inputs['Rotation'].default_value)>1e-6:return None
    if not any(link.to_node.type=='TEX_NOISE' for link in m.outputs['Vector'].links):return None
    src=inp.links[0].from_socket
    rot=nt.nodes.get(ROTATE)
    if rot:
        if rot.type!='VECTOR_ROTATE' or src.node!=rot or not rot.inputs['Vector'].is_linked:return None
        src=rot.inputs['Vector'].links[0].from_socket
    if src.node.type!='TEX_COORD' or src.name!='Object' or src.node.object:return None
    return nt,m,src,rot

def apply(scene):
    # Physical rotation of a volume about the upstream centre, never about its cropped box or the origin.
    volumes=[];mists=[];skipped=[];changed=[]
    for key,entries in SOURCES.items():
        for index,(sx,sy,deviation) in enumerate(entries):
            name='Crosswind / '+key+(('.%03d'%index) if index else '')
            ob=scene.objects.get(name)
            if ob is None:continue
            if not (free_visible(ob,WIND) and ob.type=='VOLUME' and ob.data.name==key
                    and ob.active_material and ob.active_material.name=='Ice / '+key):
                skipped.append(name);continue
            anchor=inlet(ob,key);goal=YAW+deviation
            yaw=math.degrees(ob.rotation_euler.z)
            if math.dist(anchor,(sx,sy))>0.012 or min(abs(yaw+42.08094),abs(yaw-goal))>0.001:
                skipped.append(name);continue
            if abs(yaw-goal)>0.0001:
                q=math.radians(goal);dy=HALF[key]*ob.scale.y
                ob.rotation_euler.z=q
                ob.location.x=anchor[0]+math.sin(q)*dy
                ob.location.y=anchor[1]-math.cos(q)*dy
                changed.append(name)
            error=math.dist(inlet(ob,key),anchor)
            if error>0.0005:raise RuntimeError('Inlet displaced: '+name)
            volumes.append(dict(name=name,inlet_xy=anchor,initial_deg=yaw,yaw_deg=math.degrees(ob.rotation_euler.z),inlet_error_m=error))
    # Inverse rotation of sample coordinates BEFORE anisotropic scale. The mask, density and speed stay fixed.
    for name,mat in MISTS.items():
        ob=scene.objects.get(name)
        if ob is None:continue
        plan=mist_plan(ob,mat)
        if plan is None:
            skipped.append(name);continue
        nt,m,src,rot=plan
        if rot is None:
            rot=nt.nodes.new('ShaderNodeVectorRotate');rot.name=ROTATE;rot.label=ROTATE
            rot.rotation_type='Z_AXIS';rot.invert=False
            rot.location=(m.location.x-210,m.location.y-200)
            rot.inputs['Angle'].default_value=math.radians(-YAW)
            nt.links.new(src,rot.inputs['Vector']);nt.links.new(rot.outputs['Vector'],m.inputs['Vector'])
            changed.append(name)
        if rot.rotation_type!='Z_AXIS' or rot.invert or abs(rot.inputs['Angle'].default_value+math.radians(YAW))>1e-6:
            raise ValueError('Unexpected mapping for '+name)
        mists.append(name)
    air=next((c for c in scene.collection.children_recursive if c.name==AIR),None)
    return dict(axis=list(AXIS),yaw_deg=YAW,bridge_angle_deg=-YAW,volumes=volumes,static_mist=mists,
                changed=changed,skipped=skipped,air_collection_present=air is not None,
                air_count=len(air.all_objects) if air else 0,air_reference='wind/air21.json',
                air_action='separate air21.py only',snow_objects_changed=0)
