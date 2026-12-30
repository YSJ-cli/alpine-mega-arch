"""Blender 5.3.1 | 09B + R1 Review adapter. No rendering or file save."""
import sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Matrix
sys.dont_write_bytecode=True
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
from bridge import base,host,check
from caps import generate
TAG='R2 / HUD contact / '
NAME=TAG+'water'
IOR=1.333
ROUGH=.048
EPS=.00033
THIN=.00038
CUTS={'03':(241,600),'13':(1633,2082)}

def water():
    """Collapse the two water bends at the cap into one camera portal. No painted highlights."""
    mat=bpy.data.materials.new(NAME)
    mat.use_nodes=True
    t=mat.node_tree
    t.nodes.clear()
    def node(key,kind,x,y,op=None):
        n=t.nodes.new('ShaderNode'+kind)
        n.name=n.label=key
        n.location=(x,y)
        if op:n.operation=op
        return n
    def plug(n,key,v):
        if isinstance(v,bpy.types.NodeSocket):t.links.new(v,n.inputs[key])
        else:n.inputs[key].default_value=v
    def vec(key,op,x,y,u,v=None,k=None):
        n=node(key,'VectorMath',x,y,op)
        plug(n,0,u)
        if v is not None:plug(n,1,v)
        if k is not None:plug(n,'Scale',k)
        return n.outputs['Value' if op=='LENGTH' else 'Vector']
    def math(key,op,x,y,u,v):
        n=node(key,'Math',x,y,op);plug(n,0,u);plug(n,1,v)
        return n.outputs[0]
    def mix(key,x,y,weight,a,b):
        n=node(key,'MixShader',x,y)
        for j,v in enumerate((weight,a,b)):plug(n,j,v)
        return n.outputs[0]
    geo=node('Surface','NewGeometry',-1900,580).outputs
    lp=node('Camera only','LightPath',100,-530).outputs
    attr=node('Foot normal','Attribute',-1890,80)
    attr.attribute_name='r2_contact_normal'
    local=node('World normal','VectorTransform',-1640,100)
    local.vector_type='NORMAL';local.convert_from='OBJECT';local.convert_to='WORLD'
    plug(local,0,attr.outputs['Vector'])
    nn=vec('Foot unit','NORMALIZE',-1440,60,local.outputs[0])
    d=vec('Incident','SCALE',-1660,610,geo['Incoming'],k=-1.)
    inside=vec('Air to water','REFRACT',-1420,590,d,geo['Normal'],1/IOR)
    out=vec('Water to air','REFRACT',-1210,480,inside,nn,IOR)
    mag=vec('Exit length','LENGTH',-950,50,out)
    tir=math('Internal reflection','LESS_THAN',-740,20,mag,.5)
    delta=vec('Bias','SCALE',-960,670,out,k=EPS)
    src=vec('Portal start','ADD',-740,670,geo['Position'],delta)
    portal=node('Wet transmitted ray','BsdfRayPortal',-510,550)
    plug(portal,'Position',src);plug(portal,'Direction',out)
    plug(portal,'Color',(.986,.996,1.,1.))
    fres=node('Water Fresnel','Fresnel',-705,-230)
    plug(fres,'IOR',IOR)
    refl=math('Specular weight','MAXIMUM',-475,5,tir,fres.outputs['Fac'])
    glossy=node('Sky reflection','BsdfAnisotropic',-220,-190)
    plug(glossy,'Roughness',ROUGH)
    plug(glossy,'Color',(.985,.996,1.,1.))
    clear=node('Clear','BsdfTransparent',-720,1000).outputs[0]
    height=node('Cap depth','Attribute',-1050,1060)
    height.attribute_name='r2_depth'
    valid=math('Safe interior','GREATER_THAN',-510,910,height.outputs['Fac'],THIN)
    transmitted=mix('Thin lip',-245,710,valid,clear,portal.outputs[0])
    wet=mix('Water',30,390,refl,transmitted,glossy.outputs[0])
    front=math('Front side','SUBTRACT',45,80,1.,geo['Backfacing'])
    permitted=math('Primary front','MULTIPLY',275,50,front,lp['Is Camera Ray'])
    result=mix('Keep other paths',510,460,permitted,clear,wet)
    plug(node('Output','OutputMaterial',760,460),'Surface',result)
    return mat

def clear_back():
    mat=bpy.data.materials.new(TAG+'foot')
    mat.use_nodes=True
    t=mat.node_tree
    t.nodes.clear()
    c=t.nodes.new('ShaderNodeBsdfTransparent')
    out=t.nodes.new('ShaderNodeOutputMaterial')
    out.location=(260,0)
    t.links.new(c.outputs[0],out.inputs[0])
    return mat

def mount(scene,shot,collection):
    """Install one rigid local mesh for the full shot. Use on a prepared matching 09B scene."""
    first,last=CUTS[shot]
    check(scene==bpy.context.scene and first<=scene.frame_current<=last,'cut')
    check(bpy.data.objects.get(NAME) is None,'duplicate lens')
    rig=scene.objects[base.SHOTS[shot][3]]
    dg=bpy.context.evaluated_depsgraph_get()
    world=base.active_optics(dg)[host.HUD][1]
    delta=np.linalg.inv(base.matrix(rig.evaluated_get(dg).matrix_world))@world
    check(np.max(abs(delta-np.eye(4)))<1e-5,'HUD mount changed')
    hud=bpy.data.objects[host.HUD].evaluated_get(dg)
    pack=generate(hud.data)
    me=bpy.data.meshes.new(NAME)
    me.from_pydata(pack['vertices'].tolist(),[],pack['triangles'].tolist())
    me.materials.append(water())
    me.materials.append(clear_back())
    me.polygons.foreach_set('material_index',pack['underside'].astype('i4'))
    me.polygons.foreach_set('use_smooth',~pack['underside'])
    for key,typ,field in [('contact_normal','FLOAT_VECTOR','vector'),('depth','FLOAT','value'),('bead_id','INT','value')]:
        a=me.attributes.new('r2_'+key,typ,'POINT')
        a.data.foreach_set(field,pack[key].ravel())
    me.update(calc_edges=True)
    ob=bpy.data.objects.new(NAME,me)
    collection.objects.link(ob)
    ob.parent=rig
    ob.matrix_parent_inverse=Matrix.Identity(4)
    ob.matrix_basis=Matrix.Identity(4)
    ob['r2_shot']=shot
    ob['r2_surface']='HUD / optical / pilot'
    ob.visible_shadow=False
    for prop in ('hide_render','hide_viewport'):
        for f,hidden in ((first-1,True),(last+1,True),(last,False),(first,False)):
            setattr(ob,prop,hidden)
            ob.keyframe_insert(data_path=prop,frame=f)
    bpy.context.view_layer.update()
    return ob

def remove_lens(ob):
    check(ob.name==NAME and ob.get('r2_shot') in CUTS,'lens ownership')
    me=ob.data
    materials=list(me.materials)
    action=ob.animation_data.action
    bpy.data.objects.remove(ob,do_unlink=True)
    if action and action.users==0:bpy.data.actions.remove(action)
    if not me.users:bpy.data.meshes.remove(me)
    for m in materials:
        if m and not m.users:bpy.data.materials.remove(m)

class Review(base.Review):
    """Same still Review interface and five R1 groups. The R2 lens is separate."""
    def __init__(self):
        super().__init__()
        self.lens_collection=bpy.data.collections.new(TAG+'isolated')
        self.scene.collection.children.link(self.lens_collection)
        self.lens=None

    def prepare(self,shot):
        check(shot in CUTS and not self.is_white,'material stage')
        if self.lens is not None:
            remove_lens(self.lens)
            self.lens=None
        scene=super().prepare(shot)
        self.lens=mount(scene,shot,self.lens_collection)
        self.verify()
        return scene

    def verify(self):
        super().verify()
        if self.lens is None:return
        ob=self.lens
        check(len(self.lens_collection.objects)==1 and ob.get('r2_shot')==self.shot and
            ob.parent==self.scene.objects[base.SHOTS[self.shot][3]],'rig attachment')
        check(ob.visible_get() and ob.visible_camera and not ob.hide_render and not ob.visible_shadow,'water visibility')
        check(np.max(abs(base.matrix(ob.matrix_world)-self.rig))<1e-6,'lens registration')
        check(ob.data.materials[0].name==NAME and ob.data.materials[1].name==TAG+'foot','water slots')
        t=ob.active_material.node_tree
        check(t.nodes['Wet transmitted ray'].type=='BSDF_RAY_PORTAL' and
              t.nodes['Water'].type=='MIX_SHADER','water preserved')

    def white(self):
        check(self.shot in CUTS and not self.is_white and self.lens is not None,'white stage')
        # Keep both water and original glass, use the original R1 clay remap.
        # The back material is direct Transparent and is skipped by white_surfaces.
        self.white_info=base.white_surfaces(dict(self.parts,lens=self.lens))
        self.is_white=True
        bpy.context.view_layer.update()
        self.verify()
        return self.scene