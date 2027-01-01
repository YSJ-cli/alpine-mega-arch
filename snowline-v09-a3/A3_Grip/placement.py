import bpy, math, json, pathlib, sys, re
from mathutils import Vector, Quaternion, Matrix
from bpy_extras.object_utils import world_to_camera_view
root=pathlib.Path(__file__).resolve().parent
scene=bpy.context.scene
scene.frame_set(37)
rig=bpy.data.objects['EX | Mixamo · 65']
cam=scene.camera
origin=rig.matrix_world.translation.copy()
world=rig.matrix_world.copy()
axis=world.to_3x3()
objects=bpy.data.objects
update=bpy.context.view_layer.update

def fmt(vec):return [round(num,5) for num in vec]
def info(*args):print(*args,flush=True)
def center(obj):return obj.matrix_world @ (sum((Vector(point) for point in obj.bound_box),Vector()) / 8)
def ray(obj,start,direction):
    inverse=obj.matrix_world.inverted()
    hit,point,normal,face=obj.ray_cast(inverse@start,(inverse.to_3x3()@direction).normalized())
    return obj.matrix_world@point if hit else None

def tower_focus():
    eye=cam.matrix_world.translation.copy()
    forward=cam.matrix_world.to_quaternion()@Vector((0,0,-1))
    for part,target in [('MX / Steel / Weathering plate × 24',(0,0,277)),('MX / Steel / Gunmetal saddles × 448',(0,0,275)),('skin · box × 96',(0,0,281)),('MX / Steel / Weathering plate × 128',(0,0,393))]:
        obj=objects.get(part)
        if not obj or obj.hide_render:continue
        for step in (0,12,-12,22,-22,32,-32,44,-44,59,-59,68,-68):
            for pitch in (0,15,-15,32,-32,48,-48):
                direction=(Vector(target)+Vector((0,step,pitch))-eye).normalized()
                point=ray(obj,eye,direction)
                if point is None:continue
                focus=(point-eye).dot(forward)
                coords=world_to_camera_view(scene,cam,point)
                if 1100<focus<1500 and .45<coords.x<.67 and .28<coords.y<.65:
                    return {'part':part,'point':fmt(point),'depth':focus,'view':fmt(coords)}
    for obj in scene.objects:
        if obj.type!='MESH' or obj.hide_render or not obj.name.startswith(('MX / Steel / Weathering plate × 24','MX / Steel / Gunmetal saddles × 448','skin · box × 96')):continue
        target=Vector((0,0,277))
        candidates=[obj.matrix_world @ polygon.center for polygon in obj.data.polygons]
        if not candidates:continue
        point=min(candidates,key=lambda hit:(hit-target).length + .35*(hit-eye).length)
        depth=(point-eye).dot(forward)
        screen=world_to_camera_view(scene,cam,point)
        if 1100<depth<1500 and .45<screen.x<.67 and .28<screen.y<.65:
            return {'part':obj.name,'point':fmt(point),'depth':depth,'view':fmt(screen)}
    raise ValueError('No tower face')

def ground(position):
    hits=[]
    for name in ['R21 / OTS Sastrugi Ridge','Traverse / wind cornice','10A R5 / 近坡 · 岩肩收脚']:
        obj=objects.get(name)
        if obj and not obj.hide_render:
            point=ray(obj,position+Vector((0,0,1)),Vector((0,0,-1)))
            if point is not None and abs(point.z-origin.z)<0.7:hits.append((point.z,name))
    if not hits:raise ValueError('No snow contact '+str(position))
    return max(hits)

if __name__=='__main__':
    try:info('tower',tower_focus())
    except ValueError as exc:info(exc)
    for letter,side,sign in [('R','Right',1),('L','Left',-1)]:
        pole=objects['EX | grip origin '+letter]
        inverse=pole.matrix_world.inverted()
        info('root',pole.name,pole.matrix_world,dict(pole.items()))
        for target in [pole,objects['EX | tube II '+letter],objects['EX | tube III '+letter]]:
            anim=target.animation_data
            info('parent',target.name,[(con.name,con.type,con.influence) for con in target.constraints],[(curve.data_path,curve.driver.expression) for curve in anim.drivers] if anim else [],anim.action.name if anim and anim.action else '-',len(anim.nla_tracks) if anim else -1)
        for child in pole.children_recursive:
            if any(word in child.name for word in ('carbon','ergonomic','cap','sling','carbide','basket hub','ferrule')):
                info('geo',child.name,child.parent.name,fmt(inverse@center(child)),fmt(child.dimensions),[(con.name,con.influence) for con in child.constraints])
        for joint in ('Arm','ForeArm','Hand','HandIndex1','HandPinky1','HandMiddle1','HandThumb3'):
            bone=rig.pose.bones['mixamorig:'+side+joint]
            info('bone',bone.name,fmt(bone.head),fmt(bone.tail),fmt(bone.matrix.to_quaternion()))
        try:info('ground',ground(world@Vector((sign*.355,.31,0))))
        except ValueError as exc:info(exc)
    info('NLA',[(strip.use_animated_time,strip.strip_time,strip.use_animated_influence,strip.influence,strip.extrapolation,strip.action.users) for track in rig.animation_data.nla_tracks for strip in track.strips])
    info('Compositor',[(node.type,node.name) for node in scene.compositing_node_group.nodes if not node.mute][:30] if scene.compositing_node_group else None)
