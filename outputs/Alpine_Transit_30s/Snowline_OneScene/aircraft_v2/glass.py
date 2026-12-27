import bpy,math,json
from pathlib import Path

def apply(scene):
    pane=bpy.data.objects['MX  /  Single piece smoke canopy']
    mat=pane.material_slots[0].material
    assert mat.name=='Optics  /  clear canopy' and mat.users==1
    if 'skyglass_v2' in mat:return json.loads(mat['skyglass_v2'])
    tree=mat.node_tree
    def one(kind):return next(n for n in tree.nodes if n.type==kind)
    mix=one('MIX_SHADER');clear=one('BSDF_TRANSPARENT');ramp=one('VALTORGB');base=one('BSDF_PRINCIPLED');fr=one('FRESNEL');fac=one('MATH')
    assert mix.inputs[0].links[0].from_node==fac and fr.outputs[0].is_linked and fac.operation=='MULTIPLY_ADD'
    old=[list(k.color) for k in ramp.color_ramp.elements];ior=fr.inputs[0].default_value
    assert old[-1][0]>old[-1][2] and abs(ior-1.46)<.001
    def node(kind,label,x,y):
        o=tree.nodes.new('ShaderNode'+kind);o.label=label;o.location=(x,y);return o
    def link(out,sock):
        for l in list(sock.links):tree.links.remove(l)
        tree.links.new(out,sock)
    # The eye is in air on the back of one infinitely thin surface. Use unsigned
    # incidence, so the back face cannot trigger glass-to-air total reflection.
    geo=node('NewGeometry','Air on both sides',-1100,650)
    dot=node('VectorMath','Incidence',-875,650);dot.operation='DOT_PRODUCT'
    link(geo.outputs['Normal'],dot.inputs[0]);link(geo.outputs['Incoming'],dot.inputs[1])
    mu=node('Math','Two-sided cosine',-680,650);mu.operation='ABSOLUTE';mu.use_clamp=True;link(dot.outputs['Value'],mu.inputs[0])
    om=node('Math','Grazing angle',-490,650);om.operation='SUBTRACT';om.inputs[0].default_value=1;link(mu.outputs[0],om.inputs[1]);om.use_clamp=True
    power=node('Math','Smooth clear film',-300,650);power.operation='POWER';power.inputs[1].default_value=5.;link(om.outputs[0],power.inputs[0])
    fac.location=(-120,650);fac.label='Two surfaces / capped glazing response';link(power.outputs[0],fac.inputs[0]);fac.inputs[1].default_value=.36;fac.inputs[2].default_value=.073;fac.use_clamp=True
    tree.nodes.remove(fr)
    for o in list(tree.nodes):
        if o.type=='LAYER_WEIGHT':tree.nodes.remove(o)
    ramp.location=(-450,250);ramp.label='Sky reflection / cool at every angle';ramp.color_ramp.interpolation='EASE';link(om.outputs[0],ramp.inputs[0]);e=ramp.color_ramp.elements;e[0].color=(.54,.755,.96,1);e[-1].color=(.32,.605,.94,1)
    refl=node('BsdfAnisotropic','Thin optical coating',-105,220);link(ramp.outputs[0],refl.inputs['Color']);refl.inputs['Roughness'].default_value=.118
    link(refl.outputs[0],mix.inputs[2]);tree.nodes.remove(base)
    clear.location=(-110,420);clear.label='Cool blue transmission';clear.inputs[0].default_value=(.795,.924,.998,1.)
    mix.location=(165,380);mix.label='Continuous transmission and reflection';one('OUTPUT_MATERIAL').location=(420,380)
    mat.diffuse_color=(.255,.475,.745,1)
    for f in pane.data.polygons:
        if f.material_index==0:f.use_smooth=True
    pane.data.update()
    data=dict(material=mat.name,old_ramp=old,original_ior=ior,old_critical_angle_deg=math.degrees(math.asin(1/ior)),new_reflection='0.073 + 0.36 * (1 - abs(dot(N,V)))^5',transmission=list(clear.inputs[0].default_value),reflection=[list(k.color) for k in e],structural_material=pane.material_slots[1].material.name,frame_faces=sum(p.material_index==1 for p in pane.data.polygons))
    mat['skyglass_v2']=json.dumps(data);return data

