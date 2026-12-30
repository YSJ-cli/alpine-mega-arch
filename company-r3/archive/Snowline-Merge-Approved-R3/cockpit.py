from host import *
import math
from mathutils import Matrix
GN='R3 | R1 三角面还原 · 五组'
SETS=('arrival','impact','powder','bead','trail')
ROOT='R3 | 罩面与合像镜'
PREFIX='R3 / R1 / '
LENS='R3 / R2 / '
def group():
    tree=db.node_groups.new(GN,'GeometryNodeTree')
    tree.is_modifier=True
    t=tree.interface
    t.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')


    t.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def new(kind,x,y,**kw):
        node=tree.nodes.new(kind)
        node.location=(x*210,-y*245)
        for k,v in kw.items():setattr(node,k,v)
        return node
    def pin(n,s):
        if type(s)==int:return n.inputs[s]
        return next(x for x in n.inputs if x.name==s and x.enabled)
    def link(n,s,v):
        socket=pin(n,s)
        if hasattr(v,'node'):tree.links.new(v,socket)
        else:socket.default_value=v
        return n
    def node(typ,x,y,inputs,**kw):
        n=new('GeometryNode'+typ,x,y,**kw)
        for k,v in inputs.items():link(n,k,v)
        return n.outputs[0]
    gi=new('NodeGroupInput',-6,0)
    go=new('NodeGroupOutput',20,0)
    data=gi.outputs['Geometry']

    def attr(name,d,x,y):
        return node('InputNamedAttribute',x,y,{'Name':name},data_type=d)
    def math1(a,mode,bv,x,y):
        n=new('ShaderNodeMath',x,y,operation=mode)
        link(n,0,a)
        if bv is not None:link(n,1,bv)
        return n.outputs[0]
    def sample(field,d,index,x,y):
        return node('SampleIndex',x,y,{'Geometry':data,'Value':field,'Index':index},data_type=d,domain='POINT',clamp=False)
    def store(geo,name,d,value,x):
        return node('StoreNamedAttribute',x,0,{'Geometry':geo,'Name':name,'Value':value},data_type=d,domain='POINT')
    idx=new('GeometryNodeInputIndex',-6,3).outputs[0]
    last=node('SampleIndex',-7,-2,{'Geometry':data,'Value':attr('tri','FLOAT_VECTOR',-8,-2),'Index':1000000},data_type='FLOAT_VECTOR',domain='POINT',clamp=True)
    split=new('ShaderNodeSeparateXYZ',-6,-2)
    link(split,'Vector',last)
    count=split.outputs[0]
    circle=node('MeshCircle',-5,-1,{'Vertices':3},fill_type='NGON')
    geo=node('DuplicateElements',-4,0,{'Geometry':circle,'Amount':count},domain='FACE')
    face=math1(math1(idx,'DIVIDE',3,-5,2),'FLOOR',None,-4,2)
    corner=math1(idx,'MODULO',3,-4,4)
    indices=sample(attr('tri','FLOAT_VECTOR',-4,1),'FLOAT_VECTOR',face,-3,1)
    xyz=new('ShaderNodeSeparateXYZ',-2,1)
    link(xyz,'Vector',indices)
    one=math1(corner,'GREATER_THAN',.5,-2,3)
    two=math1(corner,'GREATER_THAN',1.5,-2,4)
    vid=node('Switch',-1,2,{'Switch':one,'False':xyz.outputs[0],'True':xyz.outputs[1]},input_type='FLOAT')
    vid=node('Switch',0,2,{'Switch':two,'False':vid,'True':xyz.outputs[2]},input_type='FLOAT')
    # Indices are exact in float32. Weld on an integer lattice, never in physical space.
    lattice=new('ShaderNodeCombineXYZ',4,2)
    link(lattice,0,math1(vid,'MODULO',64,3,1))
    link(lattice,1,math1(math1(math1(vid,'DIVIDE',64,1,3),'FLOOR',None,2,3),'MODULO',64,3,3))
    link(lattice,2,math1(math1(vid,'DIVIDE',4096,2,4),'FLOOR',None,3,4))
    geo=store(geo,'r3_index','INT',vid,3)
    geo=node('SetPosition',5,0,{'Geometry':geo,'Position':lattice.outputs[0]})
    geo=node('MergeByDistance',6,0,{'Geometry':geo,'Distance':.01})
    orig=attr('r3_index','INT',6,4)
    for j,(a,d) in enumerate([('r1_opacity','FLOAT'),('r1_event','INT'),('r3_part','INT')]):
        x=8+j
        geo=store(geo,a,d,sample(attr(a,d,x,3),d,orig,x,1),x)
    pos=new('GeometryNodeInputPosition',11,3).outputs[0]
    geo=node('SetPosition',11,0,{'Geometry':geo,'Position':sample(pos,'FLOAT_VECTOR',orig,11,1)})
    part=attr('r3_part','INT',12,2)
    for i,key in enumerate(SETS):
        select=math1(part,'COMPARE',i,13+i,1)
        select.node.inputs[2].default_value=.1
        geo=node('SetMaterial',13+i,0,{'Geometry':geo,'Selection':select,'Material':db.materials[PREFIX+key]})
        if key=='bead':wet=select
    geo=node('SetShadeSmooth',18,0,{0:geo,2:wet},domain='FACE')
    link(go,'Geometry',geo)
    return tree,None
def arrays(f):
    with np.load(D/f'data/{f:04}.npz',allow_pickle=False) as z:
        tab={k:z[k] for k in z.files}
    pos=np.concatenate([tab[k+'_v'] for k in SETS])
    face=[];parts=[];base=0
    for i,k in enumerate(SETS):
        face.append(tab[k+'_t']+base)
        cnt=len(tab[k+'_v'])
        parts.append(np.full(cnt,i,dtype='i4'))
        base+=cnt
    face=np.concatenate(face)
    need(len(face)<len(pos)<2**23,'packet size')
    return pos,face,np.concatenate([tab[k+'_a'] for k in SETS]),np.concatenate([tab[k+'_e'] for k in SETS]),np.concatenate(parts)
def new_packet(f,col,rig,tree,prop):
    v,t,a,e,part=arrays(f)
    name=PREFIX+str(f).zfill(4)
    me=db.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set('co',v.ravel())
    pad=np.zeros_like(v)
    pad[:len(t)]=t
    pad[-1,0]=len(t)
    for k,d,field,values in [('tri','FLOAT_VECTOR','vector',pad),('r1_opacity','FLOAT','value',a),('r1_event','INT','value',e),('r3_part','INT','value',part)]:
        me.attributes.new(k,d,'POINT').data.foreach_set(field,values.ravel())
    me.update()
    ob=db.objects.new(name,me)
    ob.parent=rig
    ob.matrix_parent_inverse=Matrix.Identity(4)
    ob.matrix_basis=Matrix.Identity(4)
    ob['r3_frame']=f
    for o in (ob,ob.cycles):
        if hasattr(o,'use_motion_blur'):o.use_motion_blur=False
    mod=ob.modifiers.new('R1 / 机身局部三角网','NODES')
    mod.node_group=tree

    for k in ['hide_render','hide_viewport']:
        setattr(ob,k,True)
        light.drive(ob,k,f'0.0 if {f} <= frame < {f+1} else 1.0')
    col.objects.link(ob)
    return ob
def materials():
    cp.LABEL=PREFIX
    for key,finish in api().FINISH.items():
        mat=cp.shade(dict(kind=key,finish=finish))
        need(mat.name==PREFIX+key,'material conflict')
def attrvals(me,k,field='value',d='i4'):
    a=me.attributes[k].data
    out=np.empty((len(a),3) if field=='vector' else len(a),dtype=d)
    a.foreach_get(field,out.ravel())
    return out
def compare_mesh(o,f):
    orig,tri,alpha,events,part=arrays(f)
    ev=o.evaluated_get(b.context.evaluated_depsgraph_get())
    me=ev.data
    nv,nf=len(me.vertices),len(me.polygons)
    stage('mesh',f,nv,nf,len(orig),len(tri),len(me.materials))
    need((nv,nf)==(len(orig),len(tri)),'dynamic topology')
    idx=attrvals(me,'r3_index')
    need(np.array_equal(np.sort(idx),np.arange(nv)),'index mapping')
    xyz,faces=flow.mesh_arrays(me,False)
    np.testing.assert_array_equal(xyz,orig[idx])
    np.testing.assert_array_equal(attrvals(me,'r1_opacity',d='f'),alpha[idx])
    np.testing.assert_array_equal(attrvals(me,'r1_event'),events[idx])
    np.testing.assert_array_equal(attrvals(me,'r3_part'),part[idx])
    recover=idx[faces.reshape(-1,3)]
    def canonical(t):
        u=np.take_along_axis(t,(np.argmin(t,axis=1)[:,None]+np.arange(3))%3,axis=1)
        return u[np.lexsort(u.T[::-1])]
    need(np.array_equal(canonical(recover),canonical(tri)),'triangle winding')
    mats=np.empty(nf,'i4');smooth=np.empty(nf,bool)
    me.polygons.foreach_get('material_index',mats);me.polygons.foreach_get('use_smooth',smooth)
    codes=np.asarray([SETS.index(m.name[len(PREFIX):]) if m else -1 for m in me.materials])
    need(np.array_equal(codes[mats],part[recover[:,0]]),'materials')
    need(np.array_equal(smooth,part[recover[:,0]]==3),'bead smoothing')
    return dict(frame=f,vertices=nv,triangles=nf,groups=np.bincount(codes[mats]).tolist(),exact=True)
def optics(s,shot,col):
    f={'03':313,'13':1858}[shot]
    s.frame_set(f)
    lens.NAME=LENS+shot
    o=lens.mount(s,shot,col)
    need(len(np.unique(attrvals(o.data,'r2_bead_id')))==106,'lens count')
    return o
def factory(s):
    materials()
    tree,pr=group()
    col=db.collections.new(ROOT)
    s.collection.children.link(col)
    for sh in lens.CUTS:optics(s,sh,col)
    return col,tree,pr




