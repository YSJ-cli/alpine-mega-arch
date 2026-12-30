import bpy,numpy as np
def material():
    m=bpy.data.materials.new('R1 | 冰晶 · 柔边蓝白散射')
    m.use_nodes=True
    if hasattr(m.cycles,'emission_sampling'): m.cycles.emission_sampling='NONE'
    t=m.node_tree;t.nodes.clear()
    def add(name,x,y):
        n=t.nodes.new('ShaderNode'+name);n.location=(x,y);return n
    def wire(x,y,k):t.links.new(x,y.inputs[k])
    uv=add('Attribute',-1200,130);uv.attribute_name='sl_uv'
    op=add('Attribute',-995,-65);op.attribute_name='sl_alpha'
    dist=add('VectorMath',-985,225);dist.operation='DOT_PRODUCT'
    for j in [0,1]:wire(uv.outputs['Vector'],dist,j)
    soft=add('Math',-800,220);soft.operation='SUBTRACT';soft.use_clamp=True;soft.inputs[0].default_value=1.
    wire(dist.outputs['Value'],soft,1)
    fac=add('Math',-605,180);fac.operation='MULTIPLY';wire(op.outputs['Fac'],fac,0);wire(soft.outputs[0],fac,1)
    bright=add('Math',-425,190);bright.operation='MULTIPLY';bright.inputs[1].default_value=1.85;wire(fac.outputs[0],bright,0)
    trans=add('Math',-425,-20);trans.operation='MULTIPLY_ADD'
    trans.inputs[1].default_value=-.68;trans.inputs[2].default_value=1.;wire(fac.outputs[0],trans,0)
    clear=add('BsdfTransparent',-225,-30);wire(trans.outputs[0],clear,0)
    emit=add('Emission',-225,190);emit.inputs[0].default_value=(.69,.84,1.,1.);wire(bright.outputs[0],emit,1)
    combine=add('AddShader',0,170);wire(clear.outputs[0],combine,0);wire(emit.outputs[0],combine,1)
    wire(combine.outputs[0],add('OutputMaterial',220,170),0)
    return m
def attach(s,f):
    # Mesh corners hold an identical centre per ID. The modifier only supplies offsets.
    m=bpy.data.meshes.new('R1 | 世界雪粒 0752')
    n=len(f['p'])
    m.vertices.add(n*4);m.loops.add(n*4);m.polygons.add(n)
    m.vertices.foreach_set('co',np.repeat(f['p'].astype('f'),4,0).ravel())
    m.loops.foreach_set('vertex_index',np.arange(n*4,dtype='i'))
    m.polygons.foreach_set('loop_start',np.arange(n,dtype='i')*4)
    m.update()
    def attr(key,data,dtype):
        a=m.attributes.new(key,dtype,'POINT')
        a.data.foreach_set('vector' if dtype=='FLOAT_VECTOR' else 'value',np.ascontiguousarray(data,dtype='i' if dtype=='INT' else 'f').ravel())
    for name,field,typ in [('sl_id','id','INT'),('sl_velocity','vel','FLOAT_VECTOR'),('sl_alpha','alpha','FLOAT'),('sl_radius','width','FLOAT'),('sl_exposure','expo','FLOAT')]:
        attr(name,np.repeat(f[field],4,0),typ)
    attr('sl_uv',np.tile([[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0]],(n,1)),'FLOAT_VECTOR')
    m.materials.append(material());m.update()
    ob=bpy.data.objects.new('R1 | 世界雪场 · 752 · 共用 ID',m);s.collection.objects.link(ob)
    for key in ['visible_shadow','visible_diffuse','visible_glossy','visible_volume_scatter','visible_transmission']:
        if hasattr(ob,key):setattr(ob,key,False)
    ob['frame']=752;ob['wind_deg']=-75.;ob['unique_particles']=n
    ob['note']='0752 snapshot. Shared world centres, velocities and physical radii. Only tangent geometry uses the active eye.'
    tree=bpy.data.node_groups.new('R1 | 视线正交分解 · 瞬时投影','GeometryNodeTree')
    tree.is_modifier=True
    for io in ('INPUT','OUTPUT'):tree.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    def node(key,**props):
        v=tree.nodes.new(key)
        for k,val in props.items():setattr(v,k,val)
        return v
    def setin(v,k,x):
        if isinstance(x,bpy.types.NodeSocket):tree.links.new(x,v.inputs[k])
        else:v.inputs[k].default_value=x
    def read(key,typ='FLOAT'):
        v=node('GeometryNodeInputNamedAttribute',data_type=typ);setin(v,0,key);return v.outputs['Attribute']
    def vec(op,a,b=None):
        v=node('ShaderNodeVectorMath',operation=op);setin(v,0,a)
        if b is not None:setin(v,3 if op=='SCALE' else 1,b)
        return v.outputs['Value' if op=='LENGTH' else 'Vector']
    def calc(op,a,b):
        v=node('ShaderNodeMath',operation=op);setin(v,0,a);setin(v,1,b);return v.outputs[0]
    def mul(a,b):return calc('MULTIPLY',a,b)
    def mn(a,b):return calc('MINIMUM',a,b)
    def norm(a):return vec('NORMALIZE',a)
    cam=node('GeometryNodeInputActiveCamera')
    info=node('GeometryNodeObjectInfo',transform_space='ORIGINAL');setin(info,'Object',cam.outputs[0])
    xyz=node('GeometryNodeInputPosition').outputs[0]
    ray=vec('SUBTRACT',xyz,info.outputs['Location'])
    view=norm(ray);cross=vec('CROSS_PRODUCT',view,read('sl_velocity','FLOAT_VECTOR'))
    side=norm(cross);along=vec('CROSS_PRODUCT',side,view)
    pixel=mul(vec('LENGTH',ray),36/(1280*42))
    width=mn(read('sl_radius'),mul(pixel,5.8))
    sweep=mul(mul(.5,vec('LENGTH',cross)),read('sl_exposure'))
    half=calc('MAXIMUM',mul(width,1.14),mn(sweep,mn(mul(width,10.),mul(pixel,14.))))
    sep=node('ShaderNodeSeparateXYZ');setin(sep,0,read('sl_uv','FLOAT_VECTOR'))
    dx=vec('SCALE',along,mul(half,sep.outputs[0]));dy=vec('SCALE',side,mul(width,sep.outputs[1]))
    pos=node('GeometryNodeSetPosition');setin(pos,'Geometry',node('NodeGroupInput').outputs[0])
    setin(pos,'Offset',vec('ADD',dx,dy));setin(node('NodeGroupOutput'),0,pos.outputs[0])
    rows={};levels={}
    def level(k):
        if k not in levels:levels[k]=1+max((level(e.from_node) for i in k.inputs for e in i.links),default=-1)
        return levels[k]
    for v in tree.nodes:
        j=level(v);v.location=(j*225,-rows.get(j,0)*330);rows[j]=rows.get(j,0)+1
    ob.modifiers.new('视线 × 相对速度','NODES').node_group=tree
    return ob
