"""Manual R1 still setup in an isolated, disposable Blender session. No handlers, saving or output."""
from pathlib import Path
import csv, hashlib, importlib.util, json, sys
import bpy
import numpy as np
from mathutils import Matrix
from inspect_host import BASE,REC,ORIG,R1,GLASS,HUD,SNOW,mesh_arrays,readonly_open

SHOTS={'03':(313,241,'S02B | 舱内参考 · 停渲','S01B  /  Raptor datum'),
       '13':(1865,1633,'V5L | 01 座舱','V5L | 机身动作')}
KINDS=('arrival','impact','powder','bead','trail')
LABEL='R1 / cockpit review / '
ATTR='r1_opacity'
EVENT='r1_event'
def require(ok,reason):
    if not ok:raise ValueError(reason)

def validate_files():
    import os
    require(BASE.drive.upper()=='D:' and Path.cwd().resolve()==BASE,'isolated directory')
    require(all(Path(os.environ[x]).resolve()==(REC/'Control/Temp').resolve() for x in ('TEMP','TMP','TMPDIR')),'temporary paths')
    with (REC/'Control/99b4618/工程接收.csv').open(encoding='utf-8-sig') as f:
        row,=[x for x in csv.DictReader(f) if x['文件名']==ORIG.name]
    require(ORIG.stat().st_size==int(row['字节']),'scene size')
    h=hashlib.sha256()
    with ORIG.open('rb') as f:
        for block in iter(lambda:f.read(2**22),b''):h.update(block)
    require(h.hexdigest()==row['SHA256'].lower(),'scene digest')
    manifest=json.loads((R1/'manifest.json').read_text(encoding='utf-8-sig'))
    files=manifest['files']
    require(len(files)==30 and manifest['ready']=='numerical_component_only','component manifest')
    for name,entry in files.items():
        path=(R1/name).resolve()
        require(path.parent==R1 and path.stat().st_size==entry['bytes'] and
                hashlib.sha256(path.read_bytes()).hexdigest()==entry['sha256'],'component digest')
    return {'verified_files':len(files),'source_verified':True,'source_size':ORIG.stat().st_size}

def load_api():
    sys.dont_write_bytecode=True
    spec=importlib.util.spec_from_file_location('isolated_canopy_r1',R1/'__init__.py',submodule_search_locations=[str(R1)])
    api=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=api
    spec.loader.exec_module(api)
    return api

def matrix(m):
    return np.asarray(m,dtype=float).copy()

def apply_points(m,v):
    return v @ m[:3,:3].T+m[:3,3]

def active_optics(dg):
    found={GLASS:[],HUD:[]}
    for it in dg.object_instances:
        o=it.object
        if o.name in found and it.show_self and not o.hide_render and (not it.parent or not it.parent.hide_render):
            require(o.visible_camera and (o.name==HUD or o.visible_transmission),'optical ray visibility')
            found[o.name].append((it.parent.name if it.parent else '',matrix(it.matrix_world)))
    require(all(len(v)==1 for v in found.values()),'instance count')
    return {k:v[0] for k,v in found.items()}

def native_weather(s,dg,frame,shot,cam):
    source=s.objects[SNOW]
    require(not source.hide_render and source.visible_camera and source.visible_transmission,'world visibility')
    info=json.loads(source['sl06_manifest'])
    active_old=[k for k in info['retired'] if k in s.objects and not s.objects[k].hide_render and s.objects[k].visible_camera]
    require(not active_old,'legacy layer conflict')
    band=tuple(source.data.attributes['sl_spin'].data[frame].vector)
    require(int(band[0])==int(shot) and band[2]==13.,'near exclusion')
    ob=source.evaluated_get(dg)
    me=ob.data
    p=np.empty((len(me.vertices),3),'f')
    me.vertices.foreach_get('co',p.ravel())
    require(len(p)>0 and len(me.polygons)*4==len(p),'evaluated world mesh')
    p=apply_points(matrix(ob.matrix_world),p.astype(float))
    dist=float(np.linalg.norm(p-cam[:3,3],axis=1).min())
    require(dist>=13.,'world clearance')
    return dict(exclusion_m=band[2],closest_world_vertex_m=dist,world_quads=len(me.polygons),retired_active=len(active_old))

def node(tree,kind,x,y):
    n=tree.nodes.new('ShaderNode'+kind)
    n.location=(x,y)
    return n

def shade(part):
    mat=bpy.data.materials.new(LABEL+part['kind'])
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    link=tree.links.new
    alpha=node(tree,'Attribute',-550,300)
    alpha.attribute_type='GEOMETRY'
    alpha.attribute_name=ATTR
    transparent=node(tree,'BsdfTransparent',-290,150)
    physical=node(tree,'BsdfPrincipled',-300,-40)
    cfg=part['finish']
    physical.inputs['Base Color'].default_value=(*cfg['tint'],1)
    physical.inputs['Roughness'].default_value=cfg['roughness']
    physical.inputs['Transmission Weight'].default_value=cfg['transmission']
    if 'ior' in cfg:physical.inputs['IOR'].default_value=cfg['ior']
    mix=node(tree,'MixShader',30,180)
    out=node(tree,'OutputMaterial',250,180)
    link(alpha.outputs['Fac'],mix.inputs[0])
    link(transparent.outputs[0],mix.inputs[1])
    link(physical.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs['Surface'])
    return mat

def install(collection,rig,frame,part):
    # One local-to-world transform, inherited from the original evaluated airframe.
    key=part['kind']
    v,t=part['vertices'],part['triangles']
    me=bpy.data.meshes.new(LABEL+key)
    me.vertices.add(len(v))
    me.vertices.foreach_set('co',np.ascontiguousarray(v,dtype='f').ravel())
    me.loops.add(t.size)
    me.loops.foreach_set('vertex_index',np.ascontiguousarray(t,dtype='i4').ravel())
    me.polygons.add(len(t))
    me.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype='i4'))
    me.update(calc_edges=True)
    if key=='bead':me.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=bool))
    for name,kind,field,dtype in ((ATTR,'FLOAT','opacity','f'),(EVENT,'INT','event_id','i4')):
        a=me.attributes.new(name,kind,'POINT')
        values=np.ascontiguousarray(part[field],dtype=dtype)
        a.data.foreach_set('value',values)
        test=np.empty_like(values)
        a.data.foreach_get('value',test)
        require(np.array_equal(test,values),'attribute transfer')
    me.materials.append(shade(part))
    obj=bpy.data.objects.new(LABEL+key,me)
    collection.objects.link(obj)
    obj.parent=rig
    obj.matrix_parent_inverse=Matrix.Identity(4)
    obj.matrix_basis=Matrix.Identity(4)
    for target in (obj,obj.cycles):
        if hasattr(target,'use_motion_blur'):target.use_motion_blur=False
    # Never retain the instantaneous geometry on any other integer frame.
    for prop in ('hide_render','hide_viewport'):
        for offset in (-1,1,0):
            setattr(obj,prop,offset!=0)
            obj.keyframe_insert(data_path=prop,frame=frame+offset)
    return obj

def diffuse(name):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    t=mat.node_tree
    t.nodes.clear()
    d=node(t,'BsdfDiffuse',-260,0)
    d.inputs['Color'].default_value=(.74,.74,.74,1.)
    d.inputs['Roughness'].default_value=.25
    o=node(t,'OutputMaterial',0,0)
    t.links.new(d.outputs[0],o.inputs['Surface'])
    return mat

def white_surfaces(parts):
    # Rebind material users only in the throwaway scene. No original shader tree is edited.
    glass,hud=[bpy.data.objects[n] for n in (GLASS,HUD)]
    keep={o.material_slots[0].material for o in (glass,hud)}
    keep.update(o.active_material for o in parts.values())
    keep.add(bpy.data.materials[SNOW])
    stats={'surfaces':0,'volume_only':0,'transparent_only':0,'mixed_volume':0,'protected':len(keep)}
    originals=list(bpy.data.materials)
    white=diffuse(LABEL+'white')
    for m in originals:
        if not m.users or m in keep:continue
        t=m.node_tree
        outputs=[n for n in t.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output] if t else []
        surface=any(n.inputs['Surface'].is_linked for n in outputs)
        volume=any(n.inputs['Volume'].is_linked for n in outputs)
        if volume and not surface:
            stats['volume_only']+=1
            continue
        if surface and all(n.inputs['Surface'].links[0].from_node.type=='BSDF_TRANSPARENT'
                            for n in outputs if n.inputs['Surface'].is_linked):
            stats['transparent_only']+=1
            continue
        dst=white
        if volume:
            dst=m.copy()
            nt=dst.node_tree
            d=node(nt,'BsdfDiffuse',-260,0)
            d.inputs['Color'].default_value=(.74,.74,.74,1.)
            d.inputs['Roughness'].default_value=.25
            for out in nt.nodes:
                if out.type=='OUTPUT_MATERIAL' and out.inputs['Surface'].is_linked:
                    nt.links.new(d.outputs[0],out.inputs['Surface'])
            stats['mixed_volume']+=1
        m.user_remap(dst)
        stats['surfaces']+=1
    require(all(o.material_slots[0].material in keep and o.material_slots[1].material==white for o in (glass,hud)),
            'white optical slots')
    return stats

class Review:
    """Call prepare('03'), prepare('13'), then white() for a comparison, or just prepare('13') and white()."""
    def __init__(self):
        self.files=validate_files()
        self.api=load_api()
        self.scene=s=readonly_open()
        require(Path(bpy.data.filepath).resolve()==ORIG and not bpy.data.libraries,'source')
        require(not any(x.name.startswith(LABEL) for x in bpy.data.objects),'duplicate')
        require(len(s.view_layers)==1 and not s.view_layers[0].material_override,'source override')
        cfg=s.render
        require(cfg.engine=='CYCLES' and cfg.pixel_aspect_x==cfg.pixel_aspect_y,'camera format')
        cfg.resolution_x,cfg.resolution_y,cfg.resolution_percentage=1280,720,100
        cfg.use_border=cfg.use_sequencer=cfg.use_compositing=cfg.use_motion_blur=False
        cfg.use_persistent_data=False
        if hasattr(cfg,'compositor_device'):cfg.compositor_device='CPU'
        s.cycles.denoising_use_gpu=False
        self.collection=bpy.data.collections.new(LABEL+'isolated')
        s.collection.children.link(self.collection)
        self.parts={}
        self.is_white=False
        self.shot=None
        self.texture_state=self.textures()
        require(self.texture_state['missing']==0,'missing image or volume')
    @staticmethod
    def textures():
        items=[i for i in [*bpy.data.images,*bpy.data.volumes] if i.filepath]
        return dict(images=len(bpy.data.images),volumes=len(bpy.data.volumes),
                    packed=sum(bool(i.packed_file) for i in items),
                    missing=sum(not i.packed_file and not Path(bpy.path.abspath(i.filepath)).exists() for i in items))
    def prepare(self,shot):
        require(shot in SHOTS and not self.is_white,'material stage')
        for o in self.parts.values():
            me=o.data
            mat=o.active_material
            require(o.name.startswith(LABEL) and me.name.startswith(LABEL) and mat.name.startswith(LABEL),'owner')
            bpy.data.objects.remove(o,do_unlink=True)
            bpy.data.meshes.remove(me)
            bpy.data.materials.remove(mat)
        self.parts={}
        self.shot=shot
        frame,cut,cam_name,rig_name=SHOTS[shot]
        self.frame=frame
        s=self.scene
        s.frame_set(frame,subframe=0.)
        dg=bpy.context.evaluated_depsgraph_get()
        require(s.frame_current==frame and s.camera.name==cam_name and
                any(m.frame==cut and m.camera==s.camera for m in s.timeline_markers),'original camera')
        mount=active_optics(dg)
        rig=s.objects[rig_name]
        self.rig=rw=matrix(rig.evaluated_get(dg).matrix_world)
        camera=s.camera.evaluated_get(dg)
        self.cam=cw=matrix(camera.matrix_world)
        data=camera.data
        require(data.type=='PERSP' and data.sensor_fit!='VERTICAL','frustum')
        self.clip=(data.clip_start,data.clip_end)
        self.params=dict(fps=s.render.fps/s.render.fps_base,lens_mm=data.lens,sensor_mm=data.sensor_width,
                         aspect=s.render.resolution_x/s.render.resolution_y,shift=(data.shift_x,data.shift_y))
        self.mounts={p[0] for p in mount.values()}
        canopy=bpy.data.objects[GLASS]
        v,f=mesh_arrays(canopy.data)
        require(len(v)==3551 and len(f)==6864 and len(canopy.data.polygons)==3432 and not canopy.modifiers,'original shell')
        v=apply_points(np.linalg.inv(rw)@mount[GLASS][1],v)
        self.binder=binder=self.api.Cockpit(shot,left_extra=.25,oblique=1.,right_rate=138.)
        binder.check_surface(v,f)
        self.calibration=dict(camera=cam_name,rig=rig_name,frame=frame,cut=cut,
            max_shell_error_mm=float(np.linalg.norm(v-binder.component.storm.glass.vertices,axis=1).max()*1000),
            vertices=len(v),triangles=len(f),indices_exact=True,optical_instances=len(mount),
            clip=self.clip,dof=data.dof.use_dof,**self.params)
        self.weather=native_weather(s,dg,frame,shot,cw)
        self.groups={p['kind']:p for p in self.api.packed(binder.evaluate(frame,rw,cw,**self.params))}
        require(tuple(self.groups)==KINDS,'five groups')
        self.parts={k:install(self.collection,rig,frame,p) for k,p in self.groups.items()}
        bpy.context.view_layer.update()
        self.verify()
        return s
    def verify(self):
        s=self.scene
        dg=bpy.context.evaluated_depsgraph_get()
        require(s.frame_current==self.frame and s.camera.name==SHOTS[self.shot][2] and
                np.array_equal(matrix(s.camera.evaluated_get(dg).matrix_world),self.cam),'camera changed')
        require(len(self.collection.objects)==5 and self.texture_state==self.textures(),'isolation')
        require(not s.render.use_motion_blur and not s.render.use_compositing and not s.render.use_sequencer,'still')
        require((s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(1280,720,100),'size')
        for key,src in self.parts.items():
            ob=src.evaluated_get(dg)
            require(not ob.hide_render and ob.visible_camera and ob.visible_transmission and src.visible_get(),'R1 visibility')
            require(np.max(np.abs(matrix(ob.matrix_world)-self.rig))<1e-6,'rig placement')
            me=ob.data
            verts,tris=mesh_arrays(me)
            require(np.array_equal(verts,self.groups[key]['vertices']) and np.array_equal(tris,self.groups[key]['triangles']),'transfer')
            t=ob.active_material.node_tree
            mix,=[n for n in t.nodes if n.type=='MIX_SHADER']
            require(mix.inputs[0].links[0].from_node.attribute_name==ATTR and mix.inputs[1].links[0].from_node.type=='BSDF_TRANSPARENT','opacity shader')
            phy=mix.inputs[2].links[0].from_node
            finish=self.groups[key]['finish']
            require(phy.type=='BSDF_PRINCIPLED' and np.allclose(phy.inputs['Base Color'].default_value[:3],finish['tint']) and
                abs(phy.inputs['Roughness'].default_value-finish['roughness'])<1.e-6 and
                abs(phy.inputs['Transmission Weight'].default_value-finish['transmission'])<1.e-6,'finish')
            if 'ior' in finish:require(abs(phy.inputs['IOR'].default_value-1.333)<1e-6,'water ior')
        optics=active_optics(dg)
        for k,mat,kind in [(GLASS,'Optics  /  clear canopy','BSDF_TRANSPARENT'),(HUD,'D / HUD / 微凸增透玻璃','BSDF_RAY_PORTAL')]:
            ob=bpy.data.objects[k]
            a=ob.material_slots[0].material
            require(a.name==mat and any(n.type==kind for n in a.node_tree.nodes) and optics[k][0] in self.mounts,'glass preserved')
        require(native_weather(s,dg,self.frame,self.shot,self.cam)==self.weather,'snow changed')
    def white(self):
        require(self.shot=='13' and self.frame==1865 and not self.is_white,'white scope')
        self.white_info=white_surfaces(self.parts)
        self.is_white=True
        bpy.context.view_layer.update()
        self.verify()
        return self.scene