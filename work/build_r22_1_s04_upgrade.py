"""Build R22.1 from immutable R22 and verify in fresh CPU-only Blender processes.

    python -B work/build_r22_1_s04_upgrade.py [build|verify|all]

All measurements are geometry or shader readbacks. No device enumeration, rendering,
frame decoding or process enumeration. The .blend retains the legacy camera markers.
"""
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import r22_pipeline as p

SPEC = p.SHOTS['S04']
DECK = 'R22 / S04 Deck Dressing'
JET = 'R22 / Kestrel Upgrade'
SNOW = 'R22 / Pelting S04'
SATIN = 'R22 / S04 / PylonPlinth Satin'
METAL = 'R22 / Kestrel / Burnished Nozzle'
SEAMS = (-640, -588, -536, -484)
PROBE = p.OUT/'r22_1_probe.json'
STRANDS = p.BASE/'angles_r19_step3/r19_step3_build_audit.json'
RAD = math.radians
DEG = math.degrees
TAU = math.tau
SIDES = (-1, 1)

if 'bpy' in sys.modules:
    import bpy
    import numpy as np
    from mathutils import Vector as V, Matrix, Quaternion
    from mathutils.bvhtree import BVHTree
    import build_r22_master as base
    import render_trailer_r22 as trailer
    original_args = sys.argv
    try:
        sys.argv = sys.argv[:1]  # suppress the legacy builders' own CLI startup hooks
        import build_r20_blizzard as storm
        import build_r19_step4_lights as signatures
    finally:
        sys.argv = original_args
    D, C, S, O = base.D, base.C, base.S, base.O
    M = D.materials
    signatures.bpy = storm.bpy = bpy
    storm.D, storm.O, storm.S, storm.Vector = D, O, S, V
    X, Y, Z = (V(v) for v in Matrix.Identity(3))
    probe = p.read(PROBE)
    baseline = p.read(p.R22_AUDIT)
    roots = tuple(baseline['inventory']['scene']['aircraft'])
    assert Path(probe['source']) == p.R22 and len(roots) == 8


def note(*args):
    print(*args, flush=True)


def extent(points):
    q = np.asarray(points, dtype=float)
    return np.array([q.min(axis=0), q.max(axis=0)])


def corners(box):
    return np.array(list(itertools.product(*np.asarray(box).T)))


def transform(m, points):
    a = np.asarray(m, dtype=float)
    return np.asarray(points) @ a[:3, :3].T + a[:3, 3]


def local_bounds(obj):
    return extent([list(v) for v in obj.bound_box])


def world_bounds(obj):
    return extent(transform(obj.matrix_world, obj.bound_box))


def group(name):
    c = D.collections.new(name)
    S.collection.children.link(c)
    assert c.name == name
    return c


def from_sock(node, i=0):
    link, = node.inputs[i].links
    return link.from_socket


def upstream(node, i=0):
    return from_sock(node, i).node


def shader_sig(m):
    return signatures.graph(m.node_tree)


def bsdf(m):
    node, = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
    return node


def shader_source():
    # The R16 profile was iron. The R22 PBR pass has reassigned this one slot.
    # Match the actual probed surface so colour, ice, metal, normal and bump survive.
    src, = probe['special']['Pylon plinth']['materials']
    return src


def original_signatures():
    names = ['iron', shader_source(), 'skin', 'ash', storm.NEAR, storm.MID]
    return dict(materials={n: shader_sig(M[n]) for n in names},
                view=[S.view_settings.view_transform, S.view_settings.look, S.view_settings.exposure,
                      S.view_settings.gamma], world=shader_sig(S.world),
                lights=signatures.digest(sorted((o.name, o.data.name, o.data.type, list(o.data.color),
                           o.data.energy, list(o.location), list(o.rotation_euler))
                           for o in S.objects if o.type == 'LIGHT')),
                aircraft={n: base.pbr.action(O[n]) if O[n].animation_data and O[n].animation_data.action
                          else base.matrix(O[n].matrix_basis) for n in roots})


def bind(o, i, mat):
    slot = o.material_slots[i]
    slot.link = 'OBJECT'
    slot.material = mat


def satin():
    o = O['Pylon plinth']
    assert len(o.material_slots) == 1 and o.active_material.name == shader_source()
    mat = o.active_material.copy()
    mat.name = SATIN
    bs = bsdf(mat)
    g = storm.Nodes(mat.node_tree)
    old = from_sock(bs, 'Roughness')
    add = g.op('ADD', 'Satin allowance', 0, 0, old, .16)
    clamp = g.new('ShaderNodeClamp', 'Glare limit', 0, 0, {'Value': add, 'Min': .62, 'Max': .78})
    for i, n in enumerate((add.node, clamp)):
        n.name = n.label = ('R22 Roughness +0.16', 'R22 Roughness Clamp 0.62-0.78')[i]
        n.location = bs.location + V((-455 + i*223, -630))
    mat.node_tree.links.new(clamp.outputs['Result'], bs.inputs['Roughness'])
    bind(o, 0, mat)


def emission_only(obj, atmosphere=False):
    obj.visible_shadow = False
    obj.visible_diffuse = False
    if atmosphere:
        obj['r22_atmosphere'] = True
        obj.visible_glossy = obj.visible_transmission = obj.visible_volume_scatter = False
    return obj


def animate(socket, expr):
    fc = socket.driver_add('default_value')
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = expr
    assert fc.driver.is_simple_expression


def paint(name, color, metal=.55, rough=.42, glow=0, grain=False):
    m = M.new(name)
    m.use_nodes = True
    b = bsdf(m)
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if glow:
        b.inputs['Emission Color'].default_value = (*color, 1)
        s = b.inputs['Emission Strength']
        if isinstance(glow, str):
            animate(s, glow)
        else:
            s.default_value = glow
        m.cycles.emission_sampling = 'NONE'
    if grain:
        g = storm.Nodes(m.node_tree)
        pos = g.new('ShaderNodeTexCoord', 'Mill space', -7, 0).outputs['Object']
        grain = g.new('ShaderNodeTexNoise', 'Oxidation', -6, 0, {0:pos, 'Scale':5., 'Detail':4.})
        g.plug(b.inputs['Roughness'], g.fade('Burnished variation', -4, 0, grain.outputs[0],
                                          .2, .78, rough-.105, rough+.16))
        bump = g.new('ShaderNodeBump', 'Rolled grain', -3, -2,
                     {'Height':grain.outputs[0], 'Strength':.21, 'Distance':.018})
        g.plug(b.inputs['Normal'], bump.outputs[0])
    return m


def polar(base_name):
    m = M[base_name].copy()
    m.name = 'R22 / Kestrel / Polar ' + base_name
    b = bsdf(m)
    g = storm.Nodes(m.node_tree)
    before = set(g.t.nodes)
    def mix(label,x,y,a,c,w):
        return g.new('ShaderNodeMixRGB',label,x,y,{0:w,1:a,2:(*c,1)}).outputs[0]
    pos = g.new('ShaderNodeTexCoord','Airframe space',-12,0).outputs['Object']
    geo = g.new('ShaderNodeNewGeometry','Panel geometry',-12,-3)
    normal = g.new('ShaderNodeVectorTransform','Local normal',-11,-3,{0:geo.outputs['Normal']},
                   vector_type='NORMAL', convert_from='WORLD', convert_to='OBJECT').outputs[0]
    face = g.vec('DOT_PRODUCT','Leading edge',-10,-3,normal,(.84,.0,.54))
    facing = g.fade('Windward exposure',-9,-3,face,.08,.92,0.,.44)
    flow = g.vec('MULTIPLY','Slipstream',-11,0,pos,(.44,6.2,7.4))
    wear = g.new('ShaderNodeTexNoise','Wind scour',-10,0,
                 {0:flow,'Scale':2.2,'Detail':5.,'Roughness':.72}).outputs[0]
    frost = g.op('MULTIPLY','Wind frost',-7,-3,facing,g.fade('Ice flecks',-8,-1,wear,.42,.72))
    edges = g.new('ShaderNodeTexVoronoi','Panel borders',-10,3,
                  {0:pos,'Scale':.69,'Randomness':.15},feature='DISTANCE_TO_EDGE').outputs['Distance']
    seams = g.op('MULTIPLY','Seam stain',-7,3,g.fade('Capillary',-8,3,edges,.001,.028,.74,0.),wear)
    point = g.fade('Exposed edges',-9,-6,geo.outputs['Pointiness'],.50,.57,0.,.48)
    chips = g.op('MULTIPLY','Boundary wear',-6,-5,point,g.fade('Chips',-8,-5,wear,.36,.68))
    slate = (.096,.152,.202) if base_name=='skin' else (.051,.086,.125)
    color = mix('Polar slate',-6,1,from_sock(b,'Base Color'),slate,.33)
    color = mix('Seam patina',-5,1,color,(.013,.022,.033),seams)
    color = mix('Bare edges',-4,1,color,(.29,.33,.36),chips)
    color = mix('Rime streaks',-3,1,color,(.64,.76,.84),frost)
    g.plug(b.inputs['Base Color'],color)
    rough = g.op('ADD','Frost roughness',-3,-3,from_sock(b,'Roughness'),
                 g.op('MULTIPLY','Frost gain',-4,-3,frost,.29))
    rough.node.use_clamp = True
    g.plug(b.inputs['Roughness'],rough)
    for n in set(g.t.nodes)-before:
        n.label = n.name = n.name.replace('R20_','R22 ')
        n.location += b.location + V((0,-2300))
    return m


def mach(ring):
    m = M.new('R22 / Kestrel / ' + ('Mach ring' if ring else 'blue white Mach core'))
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = storm.Nodes(m.node_tree)
    uvw = g.new('ShaderNodeTexCoord','Burn coordinates',-7,2).outputs['Generated']
    x = g.new('ShaderNodeSeparateXYZ','Downstream',-6,2,{0:uvw}).outputs['X']
    fade = g.fade('Axial fade',-5,2,x,0.,.94,0.,.36 if ring else .51)
    facing = g.new('ShaderNodeLayerWeight','Plasma rim',-6,-1,{'Blend':.34}).outputs['Facing']
    edge = g.fade('Fresnel falloff',-5,-1,facing,0.,1.,1.,.13)
    alpha = g.op('MULTIPLY','Optical depth',-4,1,fade,edge)
    color = (.16,.5,1.,1.) if ring else (.52,.79,1.,1.)
    hot = g.new('ShaderNodeEmission','Shock light',-3,-2,{'Color':color})
    animate(hot.inputs['Strength'], '18+2.1*sin(frame*1.61+.42)' if ring else '10.8+1.25*sin(frame*1.61)')
    clear = g.new('ShaderNodeBsdfTransparent','Exhaust air',-3,0)
    mix = g.new('ShaderNodeMixShader','Optically thin flame',-1,1,{0:alpha,1:clear.outputs[0],2:hot.outputs[0]})
    g.new('ShaderNodeOutputMaterial','Flame',1,1,{'Surface':mix.outputs[0]})
    m.cycles.emission_sampling = 'NONE'
    return m


def mist():
    m = M.new('R22 / Kestrel / Ice vortex')
    m.use_nodes = True
    m.node_tree.nodes.clear()
    g = storm.Nodes(m.node_tree)
    # Generated X=1 at the wing. Undo taper before computing the radial distance.
    uvw = g.new('ShaderNodeTexCoord','Vortex domain',-10,2).outputs['Generated']
    x = g.new('ShaderNodeSeparateXYZ','Axial',-9,2,{0:uvw}).outputs[0]
    centered = g.vec('SUBTRACT','Centreline',-9,-1,uvw,(0,.5,.5))
    cross = g.vec('MULTIPLY','Cross section',-8,-1,centered,(0,1.16,1.16))
    radius = g.op('MULTIPLY_ADD','Cone radius',-7,-3,x,-.52,.58)
    r = g.op('DIVIDE','Fractional radius',-6,-1,g.vec('LENGTH','Radius',-7,-1,cross),radius)
    radial = g.fade('Radial extinction',-5,-1,r,.08,.99,1.,0.)
    axial = g.fade('Axial extinction',-6,2,x,0.,.93)
    envelope = g.op('MULTIPLY','Wake envelope',-4,1,axial,radial)
    v = g.new('ShaderNodeVolumePrincipled','Ice suspension',0,1,
              {'Color':(.69,.82,.97,1.), 'Anisotropy':.50,'Emission Color':(.59,.78,1.,1.),
               'Density':g.op('MULTIPLY','Peak density',-2,2,envelope,.018),
               'Emission Strength':g.op('MULTIPLY','Ice emission',-2,-1,envelope,.41)})
    if 'Density Attribute' in v.inputs:
        v.inputs['Density Attribute'].default_value = ''
    g.new('ShaderNodeOutputMaterial','Mist volume',2,1,{'Volume':v.outputs[0]})
    return m


class Mesh:
    """Small indexed fabrication batches. Positions are metres in a parent's rigid frame."""
    def __init__(self):
        self.vertices, self.faces, self.slots, self.materials = [], [], [], []

    def add(self, pts, faces, mat):
        start = len(self.vertices)
        if mat not in self.materials:
            self.materials.append(mat)
        i = self.materials.index(mat)
        self.vertices.extend(tuple(v) for v in pts)
        for face in faces:
            self.faces.append(tuple(start+j for j in face))
            self.slots.append(i)

    def box(self, pos, sizes, mat, rot=None):
        a,b,c = V(sizes)*.5
        assert min(a,b,c) > 0
        xyz = [V((x,y,z)) for z in (-c,c) for x,y in ((-a,-b),(a,-b),(a,b),(-a,b))]
        self.add([V(pos)+(rot@v if rot else v) for v in xyz],
                 [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)

    def beam(self, a, b, size, mat):
        a,b = V(a),V(b)
        self.box((a+b)*.5,(*size,(b-a).length),mat,Z.rotation_difference(b-a))

    def lathe(self, yz, profile, mat, seg=32, closed=False, caps=True):
        # +X to -X. Closed profiles form annuli with a real bore.
        pts = [(x,yz[0]+r*math.cos(i*TAU/seg),yz[1]+r*math.sin(i*TAU/seg))
               for x,r in profile for i in range(seg)]
        faces = []
        for j in range(len(profile) if closed else len(profile)-1):
            a,b = j*seg,((j+1)%len(profile))*seg
            for i in range(seg):
                k = (i+1)%seg
                faces.append((a+i,b+i,b+k,a+k))
        if caps and not closed:
            faces.extend((tuple(range(seg)),tuple(range(len(pts)-1,len(pts)-seg-1,-1))))
        self.add(pts,faces,mat)

    def rod(self, a, b, r, mat, seg=10, end=None):
        a,b = V(a),V(b)
        q = Z.rotation_difference(b-a)
        points = [v+q@V((w*math.cos(i*TAU/seg),w*math.sin(i*TAU/seg),0))
                  for v,w in ((a,r),(b,r if end is None else end)) for i in range(seg)]
        faces = [(i,(i+1)%seg,seg+(i+1)%seg,seg+i) for i in range(seg)]
        self.add(points,faces+[tuple(reversed(range(seg))),tuple(range(seg,2*seg))],mat)

    def obj(self, c, label, parent=None, matrix=None, bevel=0., smooth=False):
        data = D.meshes.new(label)
        data.from_pydata(self.vertices,[],self.faces)
        for m in self.materials:
            data.materials.append(m)
        data.polygons.foreach_set('material_index',np.asarray(self.slots,dtype='i'))
        if smooth:
            data.polygons.foreach_set('use_smooth',np.ones(len(self.faces),bool))
        data.update()
        ob = O.new(label,data)
        c.objects.link(ob)
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse = Matrix.Identity(4)
        if matrix is not None:
            ob.matrix_basis = matrix
        if bevel:
            mod = ob.modifiers.new('Rolled edges','BEVEL')
            mod.width,mod.segments,mod.limit_method = bevel,2,'ANGLE'
            mod.harden_normals = True
        return ob


def instance_cache(names):
    """Source mesh bounds are emission points. Use the evaluated profile, including bevels."""
    result = {name:[] for name in names}
    for inst in C.evaluated_depsgraph_get().object_instances:
        if not inst.is_instance or not inst.parent or inst.parent.name not in result:
            continue
        src = inst.instance_object
        if src is None or src.type != 'MESH' or not inst.show_self:
            continue
        owner = inst.parent.original
        local = owner.matrix_world.inverted_safe() @ inst.matrix_world
        # Retain only rigid axes, baking nonuniform prototype scale into its actual box.
        frame = local.to_quaternion().to_matrix().to_4x4()
        frame.translation = local.translation
        bb = extent(transform(frame.inverted()@local, src.bound_box))
        result[owner.name].append((frame,bb,src.name))
    return result


def decal(mesh, parent, mat, tail):
    """Clip original triangles to a stripe in aircraft space, then offset along face normals."""
    tr = parent.matrix_world.inverted() @ mesh.matrix_world
    batch = Mesh()
    mesh.data.calc_loop_triangles()
    for t in mesh.data.loop_triangles:
        pts = [tr @ mesh.data.vertices[i].co for i in t.vertices]
        normal = (pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
        if not tail and normal.z < .45:
            continue
        sign = math.copysign(1,pts[0].y)
        axis = (lambda v:v.z+.09*(v.x+7)) if tail else (lambda v:v.x-.17*sign*v.y)
        planes = [(axis,2.72,3.06)] if tail else [(axis,-4.55,-3.98),(lambda v:sign*v.y,8.3,10.65)]
        for fn,lo,hi in planes:
            for edge,side in ((lo,1),(hi,-1)):
                buf = []
                for a,b in zip(pts,pts[1:]+pts[:1]):
                    x,y = (fn(a)-edge)*side,(fn(b)-edge)*side
                    if x >= 0:
                        buf.append(a)
                    if x*y < 0:
                        buf.append(a.lerp(b,x/(x-y)))
                pts = buf
        if len(pts) >= 3:
            batch.add([q+normal*.012 for q in pts],[range(len(pts))],mat)
    assert batch.faces,mesh.name
    return batch


def jets(cache):
    c = group(JET)
    coat = {n:polar(n) for n in ('skin','ash')}
    titanium = paint(METAL,(.072,.09,.107),.92,.32,grain=True)
    hot = paint('R22 / Kestrel / Sintered liner',(.315,.022,.01),.73,.39,2.2)
    cold = paint('R22 / Kestrel / Temper blue',(.075,.205,.319),.88,.265,grain=True)
    stripe = paint('R22 / Kestrel / Rescue orange',(.91,.156,.024),.3,.49,grain=True)
    navy = {-1:paint('R22 / Kestrel / Starboard',(.02,.55,.10),.18,.23,13.),
             1:paint('R22 / Kestrel / Port',(1.,.02,.01),.18,.23,12.)}
    white = paint('R22 / Kestrel / Dorsal',(.87,.94,1.),.15,.2,
                  '.25+13.25*max(0,4*cos(frame*1.571)-3)')
    core,shock,ice = mach(False),mach(True),mist()
    for name,parts in probe['jets'].items():
        root = O[name]
        tag = 'R22 / ' + name + ' / '
        bulbs = {}
        for n,row in parts.items():
            o = O[n]
            for i,m in enumerate(row['materials']):
                if m in coat:
                    assert o.material_slots[i].material == M[m]
                    bind(o,i,coat[m])
            if n.startswith(('Yaw vane','Blended delta')):
                decal(o,root,stripe,n.startswith('Yaw vane')).obj(c,tag+'Rescue ID '+n,root)
            if n.startswith(('blue · orb','red · orb')):
                for mat,bb,proto in cache[n]:
                    world = root.matrix_world.inverted() @ o.matrix_world @ mat
                    center = world @ V(bb.mean(axis=0))
                    if abs(center.y) < 14:
                        continue
                    side = 1 if center.y > 0 else -1
                    assert (center-V((-5.8,side*15.11,-.31))).length < .002
                    assert n.startswith('red' if side == -1 else 'blue')
                    # Enclose the actual orb, not the diagonal of its bounding cube.
                    ext = np.linalg.norm(np.asarray(world.to_3x3())*(bb[1]-bb[0]),axis=0)*.5
                    bulbs[side] = (center,float(max(ext)),n)
        assert set(bulbs)==set(SIDES),bulbs
        note(name,'original navigation emitters',bulbs)
        for s in SIDES:
            y,z = s*6.16,-.35
            label = tag+('R / ' if s < 0 else 'L / ')
            for j in range(10):
                # Each petal has two curved skins and a folded trailing edge. Both
                # circumferential width and radius decrease toward the throat.
                a = j*TAU/10
                pts,faces = [],[]
                for x,r,w in ((-10.55,1.58,.309),(-11.36,1.406,.303),(-12.28,1.16,.28)):
                    for rad in (r,r-.077):
                        for k in range(5):
                            angle = a+w*(k/2-1)
                            pts.append((x,y+rad*math.cos(angle),z+rad*math.sin(angle)))
                for ix in (0,10):
                    for k in range(4):
                        v = ix+k
                        faces.extend([(v,v+10,v+11,v+1),(v+5,v+6,v+16,v+15)])
                    faces.extend([(ix,ix+5,ix+15,ix+10),(ix+4,ix+14,ix+19,ix+9)])
                for k in range(4):
                    faces.extend([(k,k+1,k+6,k+5),(k+20,k+25,k+26,k+21)])
                petal = Mesh()
                petal.add(pts,faces,titanium)
                petal.obj(c,label+f'nozzle petal {j:02d}',root,bevel=.013)
            rings = Mesh()
            rings.lathe((y,z),[(-10.28,1.615),(-10.5,1.67),(-10.68,1.63),(-10.68,1.51),
                                (-10.28,1.48)],cold,48,True)
            rings.lathe((y,z),[(-11.85,1.135),(-12.24,1.074),(-12.24,.97),(-11.85,1.0)],hot,48,True)
            for j in range(10):
                a = j*TAU/10
                q = V((-10.52,y+1.64*math.cos(a),z+1.64*math.sin(a)))
                dy = V((0,-math.sin(a),math.cos(a)))*.19
                rings.rod(q-dy,q+dy,.073,titanium,12)
            rings.obj(c,label+'hinge collar and ember liner',root,bevel=.009)
            flame = Mesh()
            flame.lathe((y,z),[(-11.89,.85),(-12.43,.818),(-13.42,.535),(-14.67,.612),
                                (-16.08,.31),(-17.15,.36),(-19.74,.017)],core,48)
            emission_only(flame.obj(c,label+'blue white Mach core',root,smooth=True),True)
            for j,(x,r) in enumerate(((-12.92,.84),(-14.69,.659),(-16.84,.454))):
                ring = Mesh()
                ring.lathe((y,z),[(x+.22,r*.9),(x+.085,r),(x-.1,r*.997),(x-.22,r*.86),
                                    (x-.05,r*.84),(x+.10,r*.82)],shock,48,True)
                emission_only(ring.obj(c,label+f'Mach ring {j+1}',root,smooth=True),True)
            wake = Mesh()
            wake.lathe((s*14.95,-.34),[(-8.05,.06),(-32.05,.58)],ice,32)
            emission_only(wake.obj(c,label+'wingtip vortex',root),True)
            pos,r,n = bulbs[s]
            lens = Mesh()
            lens.lathe((pos.y,pos.z),[(pos.x+(r+.048)*math.cos(k*math.pi/12),
                                        (r+.026)*math.sin(k*math.pi/12)) for k in range(1,12)],navy[s],24)
            light = emission_only(lens.obj(c,label+'wingtip nav shell',root,smooth=True))
            light['covers'] = n
        hull = next(O[n] for n in parts if n.startswith('Pressure hull'))
        hit,at,_,_ = hull.ray_cast(V((-4.94,0,5)),-Z)
        assert hit and at.z > .5
        baseplate,beacon = Mesh(),Mesh()
        baseplate.rod(at-.08*Z,at+.12*Z,.199,titanium,20,.155)
        baseplate.obj(c,tag+'Anti-collision shoe',root)
        beacon.rod(at+.12*Z,at+.238*Z,.149,white,24,.117)
        emission_only(beacon.obj(c,tag+'dorsal beacon',root,bevel=.024))
    assert len(D.lights)==212


def ease(t):
    t = max(0.,min(1.,t))
    return t*t*(3.-2.*t)


def aim_base(t):
    def beats(a,b,c):
        return a+(b-a)*ease(t/.49)+(c-b)*ease((t-.49)/.51)
    offset = V((beats(24.5,28.7,31.2), -beats(70,43.3,58), -beats(8.6,10.35,11.16)))
    yaw = RAD(beats(-5.8,-18.7,-21.7))
    pitch = RAD(beats(2.1,7.65,7.76))
    roll = RAD(-5.25*math.cos(TAU*(.765*t+.04)))
    direction = V((math.sin(yaw)*math.cos(pitch),math.cos(yaw)*math.cos(pitch),math.sin(pitch)))
    return offset,direction.to_track_quat('-Z','Y') @ Quaternion(Z,roll)


def jetwash_shake(t):
    peak = 32/67
    if t<=.28:
        envelope = .08
    elif t<.47:
        envelope = .08+.92*ease((t-.28)/(.47-.28))
    elif t<.56:
        envelope = math.exp(-(t-.47)/.075)
    elif t<.88:
        envelope = .30*math.exp(-(t-.56)/.082)
    else:
        envelope = .30*math.exp(-(.88-.56)/.082)*math.exp(-(t-.88)/.028)
    seconds = t*(SPEC.count/p.FPS)
    freqs = (10.7,16.3,22.9)
    weights = (.52,.31,.17)
    def wave(phase):
        return sum(w*math.sin(TAU*f*seconds+math.pi/2-TAU*f*peak*(SPEC.count/p.FPS)+phase)
                   for w,f in zip(weights,freqs))
    position = V((.22*envelope*wave(-.24),.22*envelope*wave(.30),0))
    pitch = RAD(.85*envelope*wave(.06))
    yaw = RAD(.58*envelope*wave(-.10))
    roll = RAD(1.35*envelope*wave(.14))
    rotation = Quaternion(X,pitch) @ Quaternion(Y,yaw) @ Quaternion(Z,roll)
    return position,rotation


def action_curves(block):
    ad = block.animation_data
    return [curve for layer in ad.action.layers for strip in layer.strips
            for bag in strip.channelbags if bag.slot_handle==ad.action_slot_handle for curve in bag.fcurves]


def camera_samples():
    centers = [SPEC.source(i) for i in range(SPEC.count)]
    endpoints = [f+side*SPEC.shutter(i)/2 for i,f in enumerate(centers) for side in SIDES]
    required = centers+endpoints
    # Blender merges keys within 0.01 source frame, even on FCurve.update(). Always
    # keep the actual frame centres and shutter endpoints in preference to the grid.
    grid = [i/4 for i in range((SPEC.first-1)*4,(SPEC.last+1)*4+1)
            if all(abs(i/4-f)>.0101 for f in required)]
    times = sorted(required+grid)
    assert all(.0101<b-a<.261 for a,b in zip(times,times[1:]))
    return centers,endpoints,grid,times


def make_camera():
    data = D.cameras.new(SPEC.camera)
    cam = O.new(SPEC.camera,data)
    S.collection.objects.link(cam)
    data.sensor_fit,data.sensor_width = 'HORIZONTAL',36.
    data.shift_x = data.shift_y = 0.
    data.clip_start,data.clip_end = .12,68000.
    data.dof.use_dof,data.dof.aperture_blades = True,9
    cam.rotation_mode = 'QUATERNION'
    keyframes = camera_samples()[-1]
    last = None
    for f in keyframes:
        t = (f-SPEC.first)/(SPEC.last-SPEC.first)
        offset,q = aim_base(t)
        shake,delta = jetwash_shake(t)
        if last is not None and last.dot(q)<0:
            q.negate()
        base_q = q.copy()
        q = base_q @ delta
        if last is not None and last.dot(q)<0:
            q.negate()
        last = q
        frame_int = math.floor(f)
        S.frame_set(frame_int,subframe=f-frame_int)
        target = O['Kestrel.0'].matrix_world.translation.copy()
        cam.location,cam.rotation_quaternion = target+offset+base_q@shake,q
        data.lens = 24.+2.5*ease(t)
        data.dof.aperture_fstop = 2.8+.8*ease(t)
        rack = ease((t-.65)/.35)
        tower = (V((0,0,308))-cam.location).length
        data.dof.focus_distance = 1/((1-rack)/offset.length+rack/tower)
        for block,fields in ((cam,('location','rotation_quaternion')),(data,('lens',)),
                             (data.dof,('focus_distance','aperture_fstop'))):
            for prop in fields:
                block.keyframe_insert(prop,frame=f)
    for block in (cam,data):
        base.r21.bezier(block)
    for curve in action_curves(cam):
        if curve.data_path in ('location','rotation_quaternion'):
            for point in curve.keyframe_points:
                point.interpolation = 'LINEAR'
            curve.update()
    camera_keys(cam)
    return cam


def flow_keys():
    # Wind follows the low-frequency camera rail. High-frequency camera shake is
    # excluded from this derivative so it cannot whip the snow direction.
    frames = range(SPEC.first-1,SPEC.last+2)
    samples = {}
    for f in frames:
        S.frame_set(f)
        t = (f-SPEC.first)/(SPEC.last-SPEC.first)
        offset,q = aim_base(t)
        samples[f] = (O['Kestrel.0'].matrix_world.translation.copy()+offset,q,24.+2.5*ease(t))
    result = {}
    for f in range(SPEC.first,SPEC.last+1):
        position,q,lens = samples[f]
        velocity = (samples[f+1][0]-samples[f-1][0])*12
        airflow = q.to_matrix().transposed() @ (V(storm.W)-velocity)
        direction = airflow.normalized()
        assert direction.z>.7
        t = (f-SPEC.first)/(SPEC.last-SPEC.first)
        shutter = SPEC.shutter0+(SPEC.shutter1-SPEC.shutter0)*t
        result[f] = (np.array(direction),lens,shutter,velocity.length)
    return result


def storm_path(keys,near,span):
    # Use the projected speed of an ensemble over the visible depth bands. The
    # centre-biased eddy correction maps x/z to x/(z+pivot) in R20_Flight.
    rng = np.random.default_rng(445)
    x,y = rng.uniform(-1.,1.,(2,15000))
    z = np.cbrt(rng.uniform(2.55**3,7.65**3,len(x))) if near else np.cbrt(rng.uniform(7.**3,32.**3,len(x)))
    pivot = storm.REG_PIVOT[2] if near else 0.
    if near:
        band = (np.arange(len(x))%5)<2
        z[band] = rng.uniform(2.32,4.3,int(band.sum()))+storm.CLUMP_PIVOT[2]-pivot
    else:
        band = np.arange(len(x))%5<2
        z[band] = np.cbrt(rng.uniform(7.**3,19.**3,int(band.sum())))
    steps = []
    for f in range(span[0],span[1]+1):
        unit,lens,shutter,_ = keys[max(SPEC.first,min(f,SPEC.last))]
        a = 18/lens
        px = np.hypot(unit[0]+unit[2]*x*a,unit[1]+unit[2]*y*a*9/16)*3840*lens/36*shutter/24/(z+pivot)
        steps.append(unit*(42./np.median(px)))
    v = np.array(steps)
    disp = np.vstack((np.zeros(3),np.cumsum((v[1:]+v[:-1])/48,axis=0)))
    ref = (SPEC.first+SPEC.last)//2
    return v,disp-disp[ref-span[0]]


def snow_tracks(near, span, disp, vref, half):
    """Uniform steady-state flux in the union of moving R20 frusta, with gust speeds."""
    rng = np.random.default_rng(22556+int(near))
    a,b = half
    layers = [(2.30,8.,storm.REGULAR_FLUX,storm.REG_PIVOT[2]),
              (1.95,4.6,storm.BOKEH_FLUX,storm.CLUMP_PIVOT[2])] if near else [
              (6.,35.,1770,0.),(6.,20.,1086,0.)]
    stacks = []
    for low,high,count,pivot in layers:
        vol = 4*a*b*((high+pivot)**3-(low+pivot)**3)/3
        ext = np.array([(high+pivot)*a+.35,(high+pivot)*b+.35,0.])
        lo = -ext-[0,0,high]-disp.max(0)*1.24
        hi = ext-[0,0,low]-disp.min(0)*1.24
        n = round(count*np.prod(hi-lo)/vol)
        centers = rng.uniform(lo,hi,(n,3))
        gust = (rng.random(n)<storm.GUST_RATE) & (high>5)
        factor = rng.uniform(.90,1.08,n)+.14*gust
        keep = np.zeros(n,dtype=bool)
        for dx,dy,dz in disp:
            depth = -centers[:,2]-dz*factor
            keep |= ((depth>=low-.5)&(depth<=high+.5)&
                     (np.abs(centers[:,0]+dx*factor)<a*(depth+pivot)+.62)&
                     (np.abs(centers[:,1]+dy*factor)<b*(depth+pivot)+.62))
        stacks.append(np.column_stack((centers[keep],factor[keep,None]*vref,
                                       np.full(keep.sum(),high),gust[keep])))
    return rng,*span,storm.CLUMP_PIVOT[2],np.vstack(stacks)


def build_snow(cam):
    c = group(SNOW)
    keys = flow_keys()
    ref = (SPEC.first+SPEC.last)//2
    span = [SPEC.first-23,SPEC.last+23]
    half = np.array([1.,9/16])*18/24
    wind,_,shutter,_ = keys[ref]
    storm.SHUTTER_TABLE = {'03':shutter}
    def set_hidden(obj,prop,expression):
        # R22 selects by shot and layer. A frame-only driver is ambiguous with S03.
        setattr(obj,prop,True)
    storm.drive = set_hidden
    tracks = storm.tracks
    for near,name in zip((True,False),SPEC.snow):
        velocity,delta = storm_path(keys,near,span)
        v0 = velocity[ref-span[0]]
        mat = M[storm.NEAR if near else storm.MID].copy()
        mat.name = 'MX / '+name
        # Supply camera-dependent flux to the original builder. Retain its exact
        # face topology, attributes, crystal offsets, tumble, selection and blur.
        try:
            storm.tracks = lambda code,w,h,f,n:snow_tracks(n,span,delta,v0,h)
            row = storm.build_layer(c,cam,'03',wind,half,ref,near,mat)
        finally:
            storm.tracks = tracks
        ob, = [o for o in c.objects if o.name.startswith('R20 /')]
        tree = ob.modifiers['R20_Flight'].node_group
        ob.name = ob.data.name = tree.name = name
        ob['span'],ob['speed_ref'] = span,float(np.linalg.norm(v0))
        g = storm.Nodes(tree)
        # R20 velocity carries a per-flake gust factor. Integrate the difference
        # from the reference ballistic vector and key it continuously at shutter time.
        speed = g.vec('LENGTH','Velocity magnitude',-7,-14,tree.nodes['R20_Velocity'].outputs['Attribute'])
        mult = g.op('DIVIDE','Track speed ratio',-6,-14,speed,float(np.linalg.norm(v0)))
        bend = g.vec('SCALE','Integrated slip',-5,-14,(0.,0.,0.),mult)
        key = bend.node.inputs[0]
        for f,d in enumerate(delta,span[0]):
            key.default_value = d-v0*((f-ref)/24)
            key.keyframe_insert('default_value',frame=f)
        base.r21.bezier(tree)
        total = g.vec('ADD','Relative travel',-6,9,tree.nodes['R20_Travel'].outputs[0],bend)
        g.plug(tree.nodes['R20_Ballistic center'].inputs[1],total)
        note('R20_Flight',name,row['vertices'],row['tracks'],velocity.min(0),velocity.max(0))


def palette():
    return (paint('R22 / S04 / Manganese steel',(.065,.103,.133),.77,.4,grain=True),
            paint('R22 / S04 / Galvanized',(.282,.34,.367),.72,.46,grain=True),
            paint('R22 / S04 / Signal vermilion',(.78,.116,.027),.32,.46,grain=True),
            paint('R22 / S04 / Reflective ice',(.72,.79,.78),.24,.31,.19),
            paint('R22 / S04 / Sodium glass',(1.,.44,.095),.12,.235,6.5),
            paint('R22 / S04 / Stop glass',(1.,.045,.012),.2,.27,5.5),
            paint('R22 / S04 / Cold glass',(.64,.85,1.),.09,.24,5.8))


def module_selection(cache):
    # Work on the individual profile occurrences, never the box enclosing a
    # distributor's point cloud. Cab and load IDs correspond to the original stencils.
    pick = {'61':{'oxide · box × 1':'header'},
            '62':{'scarlet · box × 1.001':'cargo','plate · box × 1':'cab'},
            '63':{'brine · box × 1.002':'cargo','scarlet · box × 1.002':'cargo',
                  'bone · box × 1.001':'cab','gun · box × 1.003':'chassis'}}
    for group_name,group_rows in probe['groups'].items():
        nr = group_name[:2]
        for name,row in group_rows.items():
            if name not in cache or 'box' not in name:
                continue
            assert len(cache[name]) == row['vertices'], (name,len(cache[name]),row['vertices'])
            for mat,bb,proto in cache[name]:
                lo,hi = bb
                size = hi-lo
                point = O[name].matrix_world @ mat @ V((lo+hi)/2)
                if not (-682<point.y<-308 and abs(point.x)<140 and 81<point.z<116):
                    continue
                dims = sorted(size[:2])
                if nr == '51':
                    if dims[0] < 2.15 or dims[1]<3.55 or size[2]<1.45:
                        continue
                    if name.startswith(('Grille','Aviation','steel','Gasket','iron','Bushing')):
                        continue
                    kind = 'cargo' if point.z>106.5 and dims[1]>7.5 else 'vehicle'
                else:
                    kind = pick[nr].get(name)
                if kind:
                    yield nr,kind,name,mat,bb,proto


def mount_accessories(c,cache,materials):
    dark,zinc,orange,ivory,amber,red,cool = materials
    selections = list(module_selection(cache))
    for nr,role,n,frame,bb,proto in selections:
        note('Selected',nr,role,n,frame.translation[:],(bb[1]-bb[0]).round(3))
    assert {row[0] for row in selections}=={'51','61','62','63'}
    for ix,(nr,role,name,frame,bb,proto) in enumerate(selections):
        obj = O[name]
        center = bb.mean(0)
        size = bb[1]-bb[0]
        # Orthogonal parent-local frame. The T04 cab faces -X. The two south
        # lanes point north on the west track and south on the east track.
        frame = frame @ Matrix.Translation(V(center))
        along = int(size[1] > size[0])
        if nr=='51' and role=='vehicle':
            world_axes = (obj.matrix_world @ frame).to_3x3()
            along = int(abs(world_axes[1][1])>abs(world_axes[1][0]))
        yaw = math.pi/2*along
        world = obj.matrix_world @ frame
        if nr=='51':
            goal = Y if world.translation.x<0 else -Y
        else:
            goal = -X
        if (world.to_3x3() @ (Y if along else X)).dot(goal)<0:
            yaw += math.pi
        frame = frame @ Matrix.Rotation(yaw,4,'Z')
        l,w,h = size[along]*.5,size[1-along]*.5,size[2]*.5
        label = f'R22 / {nr} / {ix:02d} / {role} '
        assert min(l,w,h)>.025,(label,size)
        trim,glass = Mesh(),Mesh()
        u = min(.145,.11*w,.30*h)
        if role=='cargo':
            # Return lips on all three exterior faces at every actual corner.
            for i,j,k in itertools.product(SIDES,repeat=3):
                for axis in range(3):
                    dim = [u*2.25,u*2.25,u*2.65]
                    dim[axis] = .46*u
                    point = np.array([l,w,h])-np.array(dim)*.5
                    point[axis] += dim[axis]
                    trim.box(point*[i,j,k],dim,orange if k>0 else zinc)
            for j in SIDES:
                for i in np.linspace(-l+3.6*u,l-3.6*u,7):
                    trim.box((i,j*(w+.16*u),0),(.55*u,.32*u,1.83*h),dark)
                trim.box((0,j*(w+.2*u),h-1.1*u),(2*l-5*u,.4*u,.52*u),ivory)
        elif role=='header':
            for i in np.linspace(-.94*l,.94*l,15):
                trim.box((i,w+u*.2,0),(u,.4*u,h*1.82),zinc)
            for i in (-.8*l,0,.8*l):
                trim.box((i,0,h+u),(u*5,w,2*u),dark)
                glass.box((i,0,h+2.38*u),(4.8*u,w*.95,.76*u),amber)
        else:
            # Roll cage uprights end on the roof and carry two longitudinal rails.
            r = min(.079,.055*w,.067*l)
            for j in SIDES:
                for i in SIDES:
                    x,y = i*.76*l,j*.78*w
                    trim.rod((x,y,h),(x,y,h+3.8*r),r,dark)
                    if j==1:
                        trim.rod((x,-.78*w,h+3.8*r),(x,.78*w,h+3.8*r),r,zinc)
                trim.rod((-.76*l,j*.78*w,h+3.8*r),(.76*l,j*.78*w,h+3.8*r),r,dark)
                if role in ('vehicle','chassis'):
                    for x in np.linspace(-.77*l,.77*l,5):
                        trim.box((x,j*(w+r*.42),0),(r*1.26,r*.84,h*1.78),zinc)
                    trim.box((-l-r*.52,j*.68*w,-.21*h),(1.04*r,.28*w,2.76*r),dark)
                    glass.box((-l-1.47*r,j*.68*w,-.21*h),(.86*r,.235*w,1.86*r),red)
                    trim.beam((l,j*.68*w,-.44*h),(l+2.5*r,j*.64*w,-.54*h),(2*r,2*r),dark)
            if role in ('vehicle','chassis'):
                for j in SIDES:
                    trim.beam((l+2.3*r,j*.94*w,-.56*h),(l+4.5*r,0,-.56*h),
                              (2.5*r,min(.69*h,.52)),zinc)
                trim.box((l+2.32*r,0,-.56*h),(4.64*r,2*r,.36*h),dark)
            trim.box((0,0,h+1.22*r),(4*r,1.4*w,2.44*r),dark)
            for j,mat in ((-1,amber),(0,cool),(1,amber)):
                glass.box((0,j*.443*w,h+3.45*r),(3.65*r,.424*w,2.02*r),mat)
        for batch,kind in ((trim,'armour'),(glass,'lamp shells')):
            if not batch.faces:
                continue
            ob = batch.obj(c,label+kind,obj,frame,bevel=.012)
            if batch is glass:
                emission_only(ob)
            ob['module_role'],ob['module_source'] = role,proto
            ob['module_center'] = frame.translation
            ob['module_size'] = (2*l,2*w,2*h)


def support_rays():
    # Ignore our own installations and atmospheric domains when looking down at
    # the source surface. Preserve evaluated parent and instance transforms.
    rays = base.SolidRays(C.evaluated_depsgraph_get(),{})
    subset = np.flatnonzero((rays.lo[:,1]<-300)&(rays.hi[:,1]>-700)&(rays.lo[:,0]<50)&
                           (rays.hi[:,0]>-50)&(rays.lo[:,2]<120)&(rays.hi[:,2]>98))
    subset = [i for i in subset if not rays.items[i][0].name.startswith(('R22 /','R21 /','Kestrel_R18_'))]
    rays.items = [rays.items[i] for i in subset]
    rays.lo,rays.hi = rays.lo[subset],rays.hi[subset]
    return rays


def deck_at(rays,x,y):
    hit, = rays.cast(V((x,y,119.)),[-Z],22.)
    assert hit,(x,y,'no deck')
    return 119.-hit['distance_m'],hit['object']


def make_deck(cache):
    c = group(DECK)
    palette_set = dark,zinc,orange,ivory,amber,red,cool = palette()
    mount_accessories(c,cache,palette_set)
    rays = support_rays()
    bases = []
    def foot(b,x,y,w=.68,d=.66):
        z,n = deck_at(rays,x,y)
        assert 100.8<z<105.4,(x,y,z,n)
        b.box((x,y,z+.08),(w,d,.16),dark)
        for i,j in itertools.product(SIDES,repeat=2):
            a,h = x+i*.36*w,y+j*.35*d
            b.rod((a,h,z+.16),(a,h,z+.218),.043,zinc,6)
        bases.append([x,y,z,w,d,n])
        return z+.16
    def assembly(b,l,name):
        ob = b.obj(c,'R22 / '+name,bevel=.017)
        if l.faces:
            emission_only(l.obj(c,'R22 / '+name+' / worklight shells',bevel=.012))
        return ob
    span = 24.22
    for j,y in enumerate(SEAMS):
        b,l = Mesh(),Mesh()
        for s in SIDES:
            x = s*span
            for dy in (-.62,.62):
                z = foot(b,x,y+dy,.96,.81)
                b.beam((x,y+dy,z),(x,y+dy,112.22),(.39,.41),dark)
                b.beam((x,y+dy,z),(x,y+dy,z+1.06),(.58,.59),zinc)
                for h in (.98,1.34,1.70):
                    b.box((x,y+dy,z+h),(.61,.62,.155),orange)
                b.beam((x,y+dy,107.45),(.90*x,y+dy,110.55),(.31,.29),dark)
            for k in range(5):
                sign = (-1)**k
                b.beam((x,y+sign*.62,103.23+k*1.43),(x,y-sign*.62,104.66+k*1.43),(.16,.16),zinc)
            b.rod((x,y,111.95),(x,y,114.24),.083,dark,12,.045)
            b.beam((x,y-.62,112.09),(x,y+.62,112.09),(.17,.23),zinc)
            for h in (112.76,113.29,113.82):
                b.rod((x-.6,y,h),(x+.6,y,h),.034,zinc)
            l.rod((x,y,114.24),(x,y,114.45),.099,red,12)
        for side in SIDES:
            d = y+side*.62
            for z in (110.5,112.14):
                b.box((0,d,z),(2*span,.27,.32),dark)
                b.box((0,d,z+.164),(2*span,.36,.077),zinc)
            for i in range(20):
                left,right = -span+i*span/10,-span+(i+1)*span/10
                z1,z2 = (110.5,112.14) if i%2 else (112.14,110.5)
                b.beam((left,d,z1),(right,d,z2),(.173,.159),zinc)
                b.box((left,d,z1),(.406,.319,.451),orange if i%5==0 else dark)
            for i in range(21):
                x = -span+i*span/10
                b.rod((x,d,112.26),(x,d,113.36),.051,zinc)
            for z in (112.85,113.36):
                b.rod((-span,d,z),(span,d,z),.05,orange if z>113 else zinc)
        b.box((0,y,112.36),(span*2,1.47,.15),dark)
        for x in np.linspace(-span,span,21):
            b.box((x,y,110.5),(.18,1.29,.24),zinc)
        for x in (-21.,-7.,7.,21.):
            b.box((x,y-.86,111.24),(1.11,.54,1.62),dark)
            b.box((x,y-1.17,112.06),(1.36,.78,.114),zinc)
            for i,mat in enumerate((red,amber,cool)):
                z=110.79+i*.451
                b.rod((x,y-1.12,z),(x,y-1.246,z),.202,zinc,16)
                l.rod((x,y-1.246,z),(x,y-1.27,z),.16,mat if i==(j+int(x>0))%3 else dark,16)
        b.box((0,y-.858,111.32),(6.18,.27,1.43),orange)
        for k in range(-4,5):
            x=k*.631
            b.beam((x-.282,y-1.01,110.70),(x+.282,y-1.01,111.94),(.261,.066),dark)
        for s in SIDES:
            b.box((s*13.1,y-.85,110.49),(2.28,.45,.33),dark)
            l.box((s*13.1,y-1.09,110.46),(2.07,.061,.193),cool)
        assembly(b,l,'S04 Gantry '+str(y))
    for s in SIDES:
        for i,y in enumerate(SEAMS):
            b,l = Mesh(),Mesh()
            # Setback from the rails, outboard equipment and main cable anchors.
            x = s*26.72
            yy = [y+6.1+4*k for k in range(5)]
            floor = [foot(b,x,a,.61,.53) for a in yy]
            z0 = max(floor)+.22
            for a,z in zip(yy,floor):
                b.beam((x,a,z),(x,a,z0+2.38),(.198,.19),dark)
                b.box((x,a,z0+2.16),(.223,.22,.32),orange)
            for a,d in zip(yy,yy[1:]):
                b.box((x,(a+d)/2,z0+.41),(.143,d-a,.82),zinc)
                for k in range(5):
                    b.box((x,(a+d)/2,z0+.963+.283*k),(.098,d-a,.241),
                          dark if k%2 else zinc,Quaternion(Y,s*.46))
            b.rod((x,yy[0],z0+2.38),(x,yy[-1],z0+2.38),.067,ivory)
            assembly(b,l,f'S04 baffle and louvers {s} {i}')
            b,l = Mesh(),Mesh()
            x = s*24.22
            # Leave a service gap at the western board's two stanchions.
            start,end = y+1.43,y+(39.5 if s<0 and i==len(SEAMS)-1 else 49.8)
            ys = np.linspace(start+.31,end-.31,10).tolist()
            floor = [foot(b,x,a,.61,.48) for a in ys]
            z0 = max(floor)+.54
            for a,z in zip(ys,floor):
                b.beam((x,a,z),(x,a,z0),(.16,.18),dark)
                b.box((x,a,z0),(.786,.17,.107),zinc)
            for d in SIDES:
                b.box((x+d*.357,(start+end)*.5,z0+.197),(.074,end-start,.31),zinc)
            for k in range(-1,2):
                b.rod((x+k*.201,start,z0+.143),(x+k*.201,end,z0+.143),.089,orange if k==1 else dark,10)
            for a in np.arange(start,end,1.82):
                b.box((x,a,z0+.314),(.741,.093,.052),dark)
            assembly(b,l,f'S04 cable tray {s} {i}')
    b,l = Mesh(),Mesh()
    x,y = -24.22,-437.4
    for a in (y-3.05,y+3.05):
        z = foot(b,x,a,.81,.8)
        b.beam((x,a,z),(x,a,109.06),(.32,.31),zinc)
    b.box((x-.32,y,107.08),(.42,9.86,3.97),dark)
    for z in (105.34,108.82):
        b.box((x-.55,y,z),(.094,9.58,.173),orange)
    l.box((x-.56,y,108.57),(.087,8.8,.063),cool)
    assembly(b,l,'S04 western lane board')
    font = D.curves.new('S-04 / W','FONT')
    font.body,font.align_x,font.align_y = 'S-04 / W','CENTER','CENTER'
    font.size,font.extrude,font.bevel_depth = 2.065,.025,.005
    sign = O.new('R22 / S-04 / W',font)
    c.objects.link(sign)
    font.materials.append(ivory)
    sign.location = (x-.55,y,107.)
    sign.rotation_euler = Matrix((-Y,Z,-X)).transposed().to_euler()
    b,l = Mesh(),Mesh()
    x,y = -24.22,-422.0
    z = foot(b,x,y,1.04,1.13)
    b.rod((x,y,z),(x,y,112.23),.289,dark,16,.122)
    for h in np.arange(z+.5,111.,.88):
        b.rod((x,y,h),(x,y,h+.21),.315,orange,16)
    b.rod((x,y,111.72),(x-1.1,y,111.72),.166,zinc)
    b.lathe((y,111.72),[(x-.94,.18),(x-1.18,.75),(x-1.6,1.33),(x-1.69,1.33),
                           (x-1.26,.73),(x-1.02,.18)],ivory,32,True)
    for a in (0,TAU/3,2*TAU/3):
        b.rod((x-1.64,y+1.3*math.cos(a),111.72+1.3*math.sin(a)),(x-2.35,y,111.72),.031,zinc)
    b.rod((x-2.32,y,111.72),(x-2.57,y,111.72),.126,orange)
    b.rod((x,y,112.16),(x,y,114.16),.075,zinc)
    for i in range(3):
        a = TAU*i/3
        hub = V((x,y,113.68))
        arm = V((math.cos(a),math.sin(a),0))
        b.rod(hub,hub+arm*.87,.034,zinc)
        q = hub+arm*.87
        b.rod(q,q+Z.cross(arm)*.24,.08,orange,12,.162)
    l.rod((x,y,114.16),(x,y,114.38),.116,red,12)
    assembly(b,l,'S04 terminal wind radar')
    S['r22_footings'] = json.dumps(bases,ensure_ascii=False)
    note('Deck contact heights',len(bases),sorted(set(round(a[2],3) for a in bases)))


def cache_names():
    return {n for table in probe['groups'].values() for n,row in table.items()
            if row['type']=='MESH' and 'box' in n and row['modifiers']==['NODES']} | {
            n for table in probe['jets'].values() for n in table if n.startswith(('blue · orb','red · orb'))}


def build():
    assert len(D.lights)==212 and len(p.pelting(S))==18
    S.frame_set(290)
    S['r22_source_snapshot'] = json.dumps(original_signatures(),ensure_ascii=False)
    cache = instance_cache(cache_names())
    note('Evaluated source profiles',len(cache),sum(map(len,cache.values())))
    satin()
    make_deck(cache)
    C.view_layer.update()
    check_deck(cache)
    jets(cache)
    cam = make_camera()
    build_snow(cam)
    S['r22_edit'] = json.dumps(p.edit(),ensure_ascii=False)
    S.frame_set(592)
    S.camera = O[p.SHOTS['S05'].camera]
    C.view_layer.update()
    assert len(D.lights)==212 and len(p.pelting(S))==20
    dest = p.safe(p.MASTER)
    assert dest != p.R22 and (not dest.exists() or dest.stat().st_nlink==1)
    # Keep Blender's intermediate .blend@ and any interrupted saves in the isolated workspace.
    staged = p.safe(p.TMP/dest.name)
    saved = bpy.ops.wm.save_as_mainfile(filepath=str(staged),compress=True,relative_remap=False,
                                      copy=True,check_existing=False)
    assert 'FINISHED' in saved and Path(D.filepath)==p.R22
    os.replace(staged,dest)
    note('Saved',dest,dest.stat().st_size)


def prepared(shot,layer):
    rigs = trailer.prepare(S,shot,layer)
    tested = []
    active = None
    a,b = p.layers(shot)[layer]
    for i in sorted({a,(a+b)//2,b}):
        p.set_time(S,shot,i)
        p.check_visibility(S,shot,layer,rigs)
        assert len(D.lights)==212
        current = sorted(o.name for o in rigs if not o.hide_render)
        if active is not None:
            assert current==active
        active = current
        tested.append(i)
    note('prepare',shot,layer,len(D.lights),len(rigs),active)
    return dict(layer=layer,source=D.filepath,shot=shot,tested_indices=tested,lights=len(D.lights),
                present=len(rigs),enabled=active,hidden=len(rigs)-len(active),
                material_override=all(bool(v.material_override) for v in S.view_layers))


def hide_snow():
    for ob in p.pelting(S):
        for prop in ('hide_render','hide_viewport'):
            ob.driver_remove(prop)
            setattr(ob,prop,True)
    C.view_layer.update()


def m06_arrays():
    spec = p.SHOTS['S06']
    cam = O[spec.camera]
    S.camera = cam
    rows = []
    for i in range(spec.count):
        p.set_time(S,'S06',i)
        rows.append(base.projection(cam,C.evaluated_depsgraph_get()))
    assert len(rows)==150
    return rows


def check_layer(stage):
    level = {'reference':p.L3,'pbr':p.L2,'clay':p.L1}[stage]
    if stage=='reference':
        assert Path(D.filepath)==p.R19 and p.RIDGE_MESH not in S.objects
    item = prepared('S06',level)
    if stage=='reference':
        assert not p.pelting(S) and Path(D.filepath)==p.R19
        ridge = S.objects[p.RIDGE_MESH]
        assert not ridge.library and not ridge.data.library and not ridge.hide_render
        item.update(ridge_in_memory=ridge.name,ridge_source=str(p.MASTER),saved=False)
        assert len(D.volumes)==17
        p.write(p.TMP/'m06.json',m06_arrays())
    else:
        assert len(p.pelting(S))==20 and not item['enabled']
        assert item['material_override']==(level==p.L1)
        assert all(o.hide_render for o in S.objects if o.type=='VOLUME' or o.get('r22_atmosphere'))
    p.write(p.TMP/(stage+'.json'),item)


def check_r22():
    inventory = json.loads(json.dumps(base.pbr.invariants()))
    expected = baseline['inventory']['scene']
    assert inventory==expected,[k for k in inventory if inventory[k]!=expected[k]]
    actions = inventory['m_camera_actions']
    keys = sum(a['keys'] for a in actions.values())
    channels = sum(a['channels'] for a in actions.values())
    assert (len(actions),keys,channels)==(6,5124,42)
    assert len(D.lights)==212 and len(S.compositing_node_group.nodes)==31
    assert len(inventory['aircraft'])==8 and len(D.volumes)==len(inventory['vdb'])==17
    detached = sorted(k for k in ('Front','Foehn') if not M['R8 / Stormlight / '+k].node_tree.nodes[
                      'Material Output'].inputs['Volume'].is_linked)
    assert len(detached)==2
    assert len(p.pelting(S))==20
    assert S.render.fps==30 and S.render.fps_base==1 and S['r22_output_frames']==563
    assert json.loads(S['r22_edit'])==json.loads(json.dumps(p.edit()))
    geo = p.read(STRANDS)['geometry']
    sets = {'cables':[O[x['name']] for x in geo['strands']],
            'clamps':[O[x['name']] for x in geo['hardware']['parts']]}
    assert len(set(sets['cables']))==32 and len(set(sets['clamps']))==480
    note('Original action and hardware hashes match',keys,channels)
    return dict(lights=len(D.lights),compositor_nodes=len(S.compositing_node_group.nodes),
                aircraft=len(roots),scales=inventory['aircraft'],volumes=len(D.volumes),vdb=inventory['vdb'],
                disconnected=detached,cables=len(sets['cables']),clamps=len(sets['clamps']),
                action_keys=keys,action_curves=channels,m_camera_actions=actions,
                light_digest=inventory['light_digest'],hardware=inventory['hardware']),sets


def check_legacy():
    results = {}
    for shot in ('S01','S05'):
        spec = p.SHOTS[shot]
        cam = O[spec.camera]
        S.camera = cam
        rows = []
        if shot=='S01':
            # The sealed R22 audit contains all 75 donor-equal samples. Never access the S01 render tree.
            s01 = baseline['shots']['S01']
            reference = s01['frames']
            assert len(reference)==75 and max(s01['max_error'].values())==0
            assert all(max(r['errors'].values())==0 for r in reference)
        else:
            c = cam.constraints[base.JOIN]
            assert c.type=='COPY_ROTATION' and c.target==O[base.JOIN] and not c.mute
            signature = base.pbr.action(c.target)
            assert signature==baseline['shots']['S05']['rotation_bridge']['guide_action']
            assert [base.pbr.action(ob) for ob in (cam,cam.data)]==baseline['inventory']['s05_actions']
        for i in range(spec.count):
            src = p.set_time(S,shot,i)
            row = dict(frame_idx=i,src_frame=src,camera_location=list(cam.matrix_world.translation),
                       rotation_wxyz=list(cam.matrix_world.to_quaternion()))
            if shot=='S01':
                base.compare_ots(row,reference[i],cam)
            else:
                ref = baseline['shots'][shot]['frames'][i]
                row['weight_error'] = abs(c.influence-max(0,min(1,src-461,485-src)))
                row['weight_delta'] = abs(c.influence-ref['rotation_bridge_weight'])
                row['position_error'] = math.dist(ref['camera_location'],row['camera_location'])
                row['rotation_error'] = math.dist(ref['rotation_wxyz'],row['rotation_wxyz'])
                assert row['weight_delta']==row['position_error']==row['rotation_error']==0
                assert row['weight_error']<1e-4 and row['rotation_error']<1e-5
            rows.append(row)
        if shot=='S01':
            err = {n:max(r['errors'][n] for r in rows) for n in rows[0]['errors']}
            assert max(err.values())==0
            results[shot] = dict(count=len(rows),max_errors=err,reference=str(p.R22_AUDIT))
        else:
            stats = base.continuity(rows)
            assert stats['continuous'] and stats['max_rotation_deg']<2
            results[shot] = dict(count=len(rows),guide=signature,continuity=stats,
                                 max_position_error=max(r['position_error'] for r in rows),
                                 max_weight_delta_vs_r22=max(r['weight_delta'] for r in rows),
                                 max_rotation_error=max(r['rotation_error'] for r in rows),
                                 max_weight_error=max(r['weight_error'] for r in rows))
        note(shot,results[shot])
    old = p.read(p.TMP/'m06.json')
    new = m06_arrays()
    assert len(new)==len(old)
    errors = {k:float(np.max(np.abs(np.asarray([r[k] for r in old])-np.asarray([r[k] for r in new]))))
              for k in old[0]}
    assert max(errors.values())==0,errors
    results['S06'] = dict(count=len(new),reference=str(p.R19),max_errors=errors)
    note('M06 alignment',errors)
    return results


def check_satin():
    S.frame_set(290)
    actual = original_signatures()
    old = json.loads(S['r22_source_snapshot'])
    assert actual==old,[(k,actual[k],old[k]) for k in old if actual[k]!=old[k]]
    o,m,src = O['Pylon plinth'],M[SATIN],M[shader_source()]
    assert o.active_material==m and o.material_slots[0].link=='OBJECT' and o.data.materials[0]==src
    assert [ob.name for ob in S.objects if ob.active_material==m]==[o.name]
    for name in (src.name,'iron'):
        # Independently compare shader types, every socket, default and link to the read-only probe.
        for row in probe['materials'][name]:
            n = M[name].node_tree.nodes[row['name']]
            assert (n.bl_idname,getattr(n,'operation',None))==(row['type'],row['operation'])
            assert len(row['inputs'])==len(n.inputs)
            for ref,s in zip(row['inputs'],n.inputs):
                val = getattr(s,'default_value',None)
                if s.is_linked:
                    val = {'from':s.links[0].from_node.name,'socket':s.links[0].from_socket.name}
                elif val is not None and not isinstance(val,(float,str,int,bool)):
                    try:
                        val = list(val)
                    except TypeError:
                        val = str(val)
                assert s.name==ref['name'] and val==ref['value'],(name,n.name,s.name,val,ref)
    cl = upstream(bsdf(m),'Roughness')
    plus = upstream(cl,'Value')
    assert cl.type=='CLAMP' and plus.operation=='ADD'
    values = [plus.inputs[1].default_value,cl.inputs['Min'].default_value,cl.inputs['Max'].default_value]
    assert np.allclose(values,[.16,.62,.78])
    assert upstream(plus).name==upstream(bsdf(src),'Roughness').name
    # Remove just the two controls on a transient copy and compare the ENTIRE original graph.
    test = m.copy()
    b = bsdf(test)
    stop = upstream(b,'Roughness')
    offset = upstream(stop)
    test.node_tree.links.new(from_sock(offset),b.inputs['Roughness'])
    test.node_tree.nodes.remove(stop)
    test.node_tree.nodes.remove(offset)
    assert shader_sig(test)==shader_sig(src)
    M.remove(test)
    return dict(material=m.name,source=src.name,roughness_add=values[0],clamp=values[1:],
                upstream=upstream(plus).name,nodes=len(m.node_tree.nodes),unchanged=actual,
                original_iron_unchanged=actual['materials']['iron']==old['materials']['iron'])


def connected(node):
    seen = set()
    todo = [node]
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        todo.extend(l.from_node for s in n.inputs for l in s.links)
    return seen


def shader_output(mat):
    return next(n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)


def mesh_positions(me):
    values = np.empty(3*len(me.vertices),dtype=np.float32)
    me.vertices.foreach_get('co',values)
    return values.reshape(-1,3).astype(float)


def check_jets(cache):
    all_parts = list(D.collections[JET].objects)
    assert len(all_parts)==120 and len(probe['jets'])==3
    assert all(o.parent.name in probe['jets'] and o.type=='MESH' and
               np.allclose(o.scale,[1]*3,atol=1e-7) for o in all_parts)
    density = {}
    results = {}
    drivers = {}
    coats = {}
    for name,table in probe['jets'].items():
        root = O[name]
        parts = [o for o in all_parts if o.parent==root]
        for n,row in table.items():
            for i,src in enumerate(row['materials']):
                if src not in ('skin','ash'):
                    continue
                mat = O[n].material_slots[i].material
                assert mat.name=='R22 / Kestrel / Polar '+src and mat!=M[src]
                nodes = connected(upstream(bsdf(mat),'Base Color'))
                wanted = {'R22 Wind frost','R22 Boundary wear','R22 Seam stain','R22 Polar slate','R22 Rime streaks'}
                assert wanted<={v.name for v in nodes}
                assert upstream(bsdf(mat),'Roughness').name=='R22 Frost roughness'
                coats[mat.name]=dict(nodes=len(mat.node_tree.nodes),connected=sorted(wanted),sha256=shader_sig(mat))
        def by(token):
            return [o for o in parts if token in o.name]
        checks = {}
        for s,label in ((-1,'R'),(1,'L')):
            engine = [o for o in parts if f' / {label} / ' in o.name]
            petals = [o for o in engine if 'petal' in o.name]
            assert len(petals)==10
            angles = []
            for petal in petals:
                assert petal.active_material==M[METAL] and upstream(bsdf(M[METAL]),'Roughness').type=='MAP_RANGE'
                pts = mesh_positions(petal.data)
                pts[:,1:] -= [s*6.16,-.35]
                for x,r in [(-10.55,1.58),(-12.28,1.16)]:
                    edge = pts[np.isclose(pts[:,0],x),1:]
                    assert len(edge)==10 and abs(np.linalg.norm(edge,axis=1).max()-r)<1e-5
                angles.append(math.atan2(pts[2,2],pts[2,1])%TAU)
            a = sorted(angles)
            assert np.allclose(np.diff(a+[a[0]+TAU]),TAU/10,atol=1e-5)
            wake, = [o for o in engine if 'vortex' in o.name]
            from collections import Counter
            incidence = Counter(k for face in wake.data.polygons for k in face.edge_keys)
            assert set(incidence.values())=={2} and not wake.visible_shadow
            vs = mesh_positions(wake.data)
            for x,r in [(-8.05,.06),(-32.05,.58)]:
                edge = vs[np.isclose(vs[:,0],x),1:]
                assert len(edge)==32 and np.allclose(np.linalg.norm(edge-[s*14.95,-.34],axis=1),r,atol=2e-6)
            length = (wake.matrix_world.to_3x3() @ (X*float(np.ptp(vs[:,0])))).length
            assert abs(length-16.8)<.001
            out = shader_output(wake.active_material)
            assert not out.inputs['Surface'].is_linked
            vol = upstream(out,'Volume')
            assert vol.type=='PRINCIPLED_VOLUME' and vol.inputs['Anisotropy'].default_value==.5
            for field,(lo,hi) in {'Density':(.014,.022),'Emission Strength':(.35,.50)}.items():
                factor = upstream(vol,field)
                assert factor.operation=='MULTIPLY' and lo<=factor.inputs[1].default_value<=hi
                assert {'R20_Axial extinction','R20_Radial extinction'}<={n.name for n in connected(factor)}
                density[field] = factor.inputs[1].default_value
            nav, = [o for o in engine if 'nav shell' in o.name]
            nb = bsdf(nav.active_material)
            rgb = list(nb.inputs['Emission Color'].default_value)[:3]
            assert np.allclose(rgb,[.02,.55,.1] if s<0 else [1,.02,.01])
            assert 10<=nb.inputs['Emission Strength'].default_value<=16 and not nav.visible_shadow
            origin = O[nav['covers']]
            points = [root.matrix_world.inverted() @ origin.matrix_world @ mat @ V(bb.mean(0))
                      for mat,bb,_ in cache[origin.name]]
            centre=V(local_bounds(nav).mean(0))
            error = min((pnt-centre).length for pnt in points)
            assert error<.002
            checks[label] = dict(petals=len(petals),hinges_rad=a,nav_rgb=rgb,covered_source=origin.name,
                                 shell_error_m=error,closed_vortex_length_m=length,volume=vol.bl_idname)
        for token,count in (('Mach ring',6),('blue white Mach core',2),('dorsal beacon',1),('Rescue ID',4)):
            group_parts = by(token)
            assert len(group_parts)==count,(name,token,len(group_parts))
            for ob in group_parts:
                if token=='Rescue ID':
                    assert len(ob.data.polygons)>0
                    continue
                assert not ob.visible_shadow
                mat = ob.active_material
                if token!='dorsal beacon':
                    out = shader_output(mat)
                    mix = upstream(out,'Surface')
                    assert not ob.visible_diffuse and mix.type=='MIX_SHADER'
                    assert upstream(mix,1).type=='BSDF_TRANSPARENT' and upstream(mix,2).type=='EMISSION'
                    assert {'TEX_COORD','LAYER_WEIGHT','MAP_RANGE','SEPXYZ'}<={n.type for n in connected(upstream(mix))}
                    field = upstream(mix,2).inputs['Strength']
                else:
                    field = bsdf(mat).inputs['Emission Strength']
                fc, = mat.node_tree.animation_data.drivers
                assert fc.driver.is_simple_expression and fc.driver.is_valid and 'frame' in fc.driver.expression
                drivers[token] = (field,fc.driver.expression)
        results[name] = dict(children=len(parts),scale=list(root.scale),engines=checks,
                             cores=len(by('Mach core')),rings=len(by('Mach ring')),decals=len(by('Rescue ID')))
    ranges = {k:[] for k in drivers}
    for f in range(285,294):
        S.frame_set(f)
        for k,(field,expr) in drivers.items():
            ranges[k].append(field.default_value)
    for k,values in ranges.items():
        lo,hi = {'Mach ring':(14,22),'blue white Mach core':(8,14),'dorsal beacon':(0,16)}[k]
        assert lo<=min(values)<max(values)<=hi,(k,values)
    engines = [engine for row in results.values() for engine in row['engines'].values()]
    counts = dict(petals=sum(e['petals'] for e in engines),transparent_cores=sum(r['cores'] for r in results.values()),
                  mach_rings=sum(r['rings'] for r in results.values()),volumetric_vortices=len(engines))
    assert tuple(counts.values())==(60,6,18,6) and len(coats)==2
    return dict(airframes=results,objects=len(all_parts),shaders=coats,volume=density,counts=counts,
                navigation=dict(left='red',right='green'),
                pulses={k:dict(min=min(v),max=max(v),expression=drivers[k][1]) for k,v in ranges.items()})


def snow_readback(cam):
    keys = flow_keys()
    data = {}
    ever_visible = {}
    for near,name in zip((True,False),SPEC.snow):
        obj = O[name]
        assert obj.parent==cam and not obj.hide_viewport and not obj.hide_render
        assert obj.cycles.use_motion_blur and obj.cycles.use_deform_motion and obj.cycles.motion_steps==2
        mod, = obj.modifiers
        assert mod.type=='NODES' and mod.name=='R20_Flight' and mod.show_render and mod.show_viewport
        tree = mod.node_group
        op = tree.nodes
        assert op['R20_Seconds'].inputs[1].default_value==24
        assert upstream(op['R20_Ballistic center'],1)==op['R20_Relative travel']
        assert upstream(op['R20_Relative travel'],0)==op['R20_Travel']
        assert upstream(op['R20_Relative travel'],1)==op['R20_Integrated slip']
        source = M[storm.NEAR if near else storm.MID]
        mat = obj.active_material
        assert mat!=source and shader_sig(source)==shader_sig(mat)
        vpf,fpf = (12,20) if near else (8,12)
        mesh = obj.data
        tracks = len(mesh.vertices)//vpf
        assert tracks>1000 and len(mesh.polygons)==tracks*fpf and len(mesh.vertices)==tracks*vpf
        assert len(mesh.attributes['R20_Center'].data)==tracks*vpf
        span = list(map(round,tree.animation_data.action.frame_range))
        margin = [SPEC.first-span[0],span[1]-SPEC.last]
        assert min(margin)>=20 and span==list(obj['span'])
        buf = np.empty(3*len(mesh.vertices),dtype=np.float32)
        mesh.attributes['R20_Velocity'].data.foreach_get('vector',buf)
        vel = buf.reshape(-1,3)[::vpf].astype(float)
        speed = np.linalg.norm(vel,axis=1)
        ref = int(op['R20_Reference'].inputs[1].default_value)
        unit = keys[ref][0]
        assert np.max(np.linalg.norm(vel/speed[:,None]-unit,axis=1))<2e-5
        mesh.attributes['R20_Center'].data.foreach_get('vector',buf)
        centers = buf.reshape(-1,3)[::vpf].astype(float)
        # Verify there are real moving tracks at both margins, not just padded keyframes.
        stream = []
        correction = op['R20_Integrated slip'].inputs[0]
        data[name] = dict(vertices=len(mesh.vertices),faces=len(mesh.polygons),tracks=tracks,vpf=vpf,
                          parent=obj.parent.name,modifier=mod.name,span=span,margin=margin,
                          node_group=tree.name,material=mat.name,copied_from=source.name,
                          motion_steps=obj.cycles.motion_steps,blur=obj.cycles.use_motion_blur,
                          motion_deformation=obj.cycles.use_deform_motion,reference=ref,
                          reference_speed_mps=[float(speed.min()),float(speed.max())],
                          reference_unit=unit.tolist(),median_streaks_px=[],visible_tracks=[],
                          direction_errors_deg=[],coverage=stream)
        ever_visible[name] = np.zeros(tracks,dtype=bool)
        for f in span:
            S.frame_set(f)
            cloud = centers+vel*((f-ref)/24)+speed[:,None]*np.array(correction.default_value)/obj['speed_ref']
            depth = -cloud[:,2]
            ok = (depth>2.6)&(depth<4.5) if near else (depth>8)&(depth<18)
            within = ok & (np.abs(cloud[:,0])<.64*depth)&(np.abs(cloud[:,1])<.355*depth)
            stream.append(int(within.sum()))
        assert min(stream)>20,stream
    def measure(time):
        S.frame_set(math.floor(time),subframe=time-math.floor(time))
        graph = C.evaluated_depsgraph_get()
        out = {}
        for name,row in data.items():
            ob = O[name]
            evaluated = ob.evaluated_get(graph).data
            assert len(evaluated.polygons)==row['faces'] and len(evaluated.vertices)==row['vertices']
            xyz = np.empty(3*row['vertices'],np.float32)
            evaluated.vertices.foreach_get('co',xyz)
            pts = xyz.reshape(-1,row['vpf'],3)
            # Inactive R20 particles collapse to zero area. Reject these and both off-screen ends.
            live = np.abs(pts[:,0]-pts[:,1]).max(1)>.0005
            q = pts.mean(1,dtype=float)
            z = -q[:,2]
            u = q[:,:2]*cam.data.lens/36/np.maximum(.001,z[:,None])*3840
            live &= (np.abs(u[:,0])<1920)&(np.abs(u[:,1])<1080)&(z>0)
            live &= np.linalg.norm(q,axis=1)<(8 if row['vpf']==12 else 35)
            tree = ob.modifiers[0].node_group
            correction = tree.nodes['R20_Integrated slip'].inputs[0].default_value
            displacement = np.asarray(row['reference_unit'])*ob['speed_ref']*((time-row['reference'])/24)
            out[name] = (live,u,displacement+np.asarray(correction))
        return out
    for i in range(SPEC.count):
        f,step = SPEC.source(i),SPEC.shutter(i)
        a,b = measure(f-step/2),measure(f+step/2)
        for name,row in data.items():
            mask = a[name][0]&b[name][0]
            length = np.linalg.norm(b[name][1][mask]-a[name][1][mask],axis=1)
            assert len(length)>100,(i,name,len(length))
            row['visible_tracks'].append(int(len(length)))
            row['median_streaks_px'].append(float(np.median(length)))
            ever_visible[name] |= a[name][0] | b[name][0]
            measured = b[name][2]-a[name][2]
            before,after = keys[math.floor(f)][0],keys[math.ceil(f)][0]
            target = before+(after-before)*(f-math.floor(f))
            cosine = np.dot(measured,target)/np.linalg.norm(measured)/np.linalg.norm(target)
            row['direction_errors_deg'].append(DEG(math.acos(np.clip(cosine,-1,1))))
        if i%16==0:
            note('GN shutter readback',i,[round(v['median_streaks_px'][-1],2) for v in data.values()])
    for name,row in data.items():
        lengths = row['median_streaks_px']
        row.update(drag_px=[min(lengths),max(lengths)],min_visible=min(row['visible_tracks']),
                   mean_median_px=float(np.mean(lengths)),max_direction_error_deg=max(row['direction_errors_deg']),
                   endpoint_visible_union=int(ever_visible[name].sum()),
                   endpoint_visible_ratio=float(ever_visible[name].mean()))
        note(name,row['drag_px'],row['min_visible'],row['max_direction_error_deg'])
    assert 'aim_base' in flow_keys.__code__.co_names and 'jetwash_shake' not in flow_keys.__code__.co_names
    return dict(layers=data,wind_world=storm.W,source_fps=24,resolution=[3840,2160],
                flow_source='Kestrel.0 + aim_base',jetwash_decoupled=True,flow_samples=len(keys),
                method='Median projected motion of live R20 mesh centres between both shutter endpoints',
                camera_speed_mps=extent([v[3] for v in keys.values()]).tolist(),
                relative_flow={f:v[0].tolist() for f,v in keys.items()})


def render_cost_audit(snow):
    geometry = {}
    for name in (*SPEC.snow,'R20 / Pelting M03 / Near','R20 / Pelting M03 / MidNear'):
        ob = O[name]
        near = name.endswith('/ Near')
        vpf,fpf = (12,20) if near else (8,12)
        mesh = ob.data
        assert len(mesh.vertices)%vpf==0 and len(mesh.polygons)%fpf==0
        tracks = len(mesh.vertices)//vpf
        assert len(mesh.polygons)==tracks*fpf
        bounds = local_bounds(ob)
        world = world_bounds(ob)
        geometry[name] = dict(vertices=len(mesh.vertices),faces=len(mesh.polygons),tracks=tracks,
                              vertices_per_track=vpf,faces_per_track=fpf,parent=ob.parent.name,
                              bounds_local=bounds.tolist(),dimensions_local=(bounds[1]-bounds[0]).tolist(),
                              dimensions_world=(world[1]-world[0]).tolist())
        if name in snow['layers']:
            geometry[name].update(endpoint_visible_union=snow['layers'][name]['endpoint_visible_union'],
                                  endpoint_visible_ratio=snow['layers'][name]['endpoint_visible_ratio'],
                                  drag_px=snow['layers'][name]['drag_px'])
    vortices = []
    for ob in D.collections[JET].objects:
        if 'vortex' not in ob.name:
            continue
        points = mesh_positions(ob.data)
        bounds = extent(points)
        world = world_bounds(ob)
        vortices.append(dict(object=ob.name,parent=ob.parent.name,material=ob.active_material.name,
                             vertices=len(ob.data.vertices),faces=len(ob.data.polygons),
                             bounds_local=bounds.tolist(),dimensions_local=(bounds[1]-bounds[0]).tolist(),
                             dimensions_world=(world[1]-world[0]).tolist()))
    assert len(vortices)==6
    step = getattr(S.cycles,'volume_step_rate',None)
    return dict(snow_geometry=geometry,ice_vortices=vortices,
                volume_sampling=dict(cycles_scene_volume_step_rate=step,
                                     material_has_volume_step_rate=False,
                                     optimization_applied=False,
                                     decision='No particle or volume sampling edits without render-equivalence evidence'),
                historical_frame_seconds={'r21':69,'r22_s04_1k_16spp':220,'new_render_measured':False})


def installation_checks(objs,rays):
    # Test rigid clearances above the bearing surface, excluding only the source
    # deck that touches the soles and the intentional attachments to each carrier.
    assemblies = [o for o in objs if not o.parent and 'shells' not in o.name and o.type=='MESH']
    g = C.evaluated_depsgraph_get()
    boxes = {o:world_bounds(o.evaluated_get(g)) for o in assemblies}
    # Outlying terrain meshes have kilometre-wide bounds and millions of faces.
    # Reject triangles lying wholly beyond one of the six limits before building
    # a world-space BVH. A triangle may span the region with NO vertex inside.
    limits = extent(np.vstack(list(boxes.values())))
    def regional_tree(obj,m):
        if obj.type!='MESH' or len(obj.data.vertices)<20000:
            return world_tree(obj,m)
        mesh = obj.data
        pts = transform(m,mesh_positions(mesh))
        code = np.zeros(len(pts),np.uint8)
        for i in range(3):
            code |= (pts[:,i]<limits[0,i]-.01).astype(np.uint8)<<(2*i)
            code |= (pts[:,i]>limits[1,i]+.01).astype(np.uint8)<<(2*i+1)
        tris = np.empty(3*len(mesh.loop_triangles),np.int32)
        mesh.loop_triangles.foreach_get('vertices',tris)
        tris = tris.reshape(-1,3)
        keep = (code[tris[:,0]] & code[tris[:,1]] & code[tris[:,2]])==0
        if not np.any(keep):
            return None
        ids,faces = np.unique(tris[keep].ravel(),return_inverse=True)
        return BVHTree.FromPolygons(pts[ids].tolist(),faces.reshape(-1,3).tolist(),all_triangles=True)
    source_trees = {}
    cache = {}
    def tree(o):
        if o not in cache:
            cache[o] = world_tree(o.evaluated_get(g),o.matrix_world)
        return cache[o]
    collisions = []
    pairs = 0
    for i,o in enumerate(assemblies):
        lo,hi = boxes[o]
        for other in assemblies[:i]:
            bottom,top = boxes[other]
            if (lo>top).any() or (bottom>hi).any():
                continue
            pairs += 1
            if tree(o).overlap(tree(other)):
                collisions.append([o.name,other.name])
        mask = (rays.hi>=lo).all(1)&(rays.lo<=hi).all(1)&(rays.hi[:,2]>lo[2]+.008)
        for idx in np.flatnonzero(mask):
            source,matrix = rays.items[idx]
            instance = source.evaluated_get(g)
            if instance.type=='MESH' and not len(instance.data.polygons):
                continue
            pairs += 1
            if idx not in source_trees:
                source_trees[idx] = regional_tree(instance,matrix)
            if source_trees[idx] is not None and tree(o).overlap(source_trees[idx]):
                collisions.append([o.name,source.name,list(matrix.translation)])
    note('Structural overlap BVH',pairs,collisions[:12])
    assert not collisions,collisions[:12]
    return dict(assemblies=[o.name for o in assemblies],narrow_phase=pairs,collisions=collisions)


def check_deck(cache):
    objs = list(D.collections[DECK].objects)
    assert len(objs)==45
    gantries = [o for o in objs if 'Gantry' in o.name and 'shells' not in o.name]
    assert len(gantries)==4 and len([o for o in objs if 'baffle' in o.name])==8
    assert len([o for o in objs if 'tray' in o.name])==8
    assert O['R22 / S-04 / W'].data.body=='S-04 / W'
    assert 'R22 / S04 terminal wind radar' in O
    for ob in objs:
        if 'shells' in ob.name:
            assert not ob.visible_shadow
    def measured(ob):
        return transform(ob.matrix_world,mesh_positions(ob.data))
    specs = []
    for ob in gantries:
        pts = measured(ob)
        bb = extent(pts)
        assert np.max(np.abs(bb[:,0]))<=29 and bb[0,2]<102.2 and bb[1,2]>112.2
        beam = pts[np.abs(pts[:,0])<1]
        assert np.any((beam[:,2]>108)&(beam[:,2]<112.5))
        specs.append(dict(name=ob.name,bounds=bb.tolist(),faces=len(ob.data.polygons)))
    # For every pedestal find actual bottom corners in the fabricated meshes, and
    # cast independent vertical rays against evaluated original surfaces at five points.
    rays = support_rays()
    clearance = installation_checks(objs,rays)
    ground = []
    all_points = np.vstack([measured(o) for o in objs if o.type=='MESH' and not o.parent and 'shells' not in o.name])
    for x,y,z,w,d,src in json.loads(S['r22_footings']):
        errors = []
        for u,v in [(0,0),*itertools.product(SIDES,repeat=2)]:
            height,surface = deck_at(rays,x+u*w*.48,y+v*d*.48)
            errors.append(abs(height-z))
            if u:
                point = (x+u*w*.5,y+v*d*.5,z)
                assert np.min(np.max(np.abs(all_points-point),axis=1))<.0002,point
        ground.append(dict(center=[x,y,z],source=src,contact_error_m=max(errors)))
    max_error = max(g['contact_error_m'] for g in ground)
    note('Contact error',max_error,sorted(ground,key=lambda r:-r['contact_error_m'])[:2])
    assert max_error<.035,max_error
    mounts = []
    for ob in objs:
        role = ob.get('module_role')
        if not role or 'shells' in ob.name:
            continue
        par = ob.parent
        m = ob.matrix_basis
        matches = [(frame,bb) for frame,bb,src in cache[par.name] if src==ob['module_source'] and
                   (frame@V(bb.mean(0))-m.translation).length<.002]
        (frame,bb), = matches
        real = extent(transform(m.inverted()@frame,corners(bb)))
        assert np.max(np.abs(real.mean(axis=0)))<.001
        l,w,h = real[1]
        assert np.allclose([2*l,2*w,2*h],ob['module_size'],atol=.001)
        xyz = mesh_positions(ob.data)
        if role=='cargo':
            pts = corners(real)
            dist = [np.min(np.linalg.norm(xyz-pt,axis=1)) for pt in pts]
            assert max(dist)<.002,(ob.name,dist)
        else:
            assert np.min(np.abs(xyz[:,2]-h))<.001,(ob.name,h)
            if role in ('vehicle','chassis'):
                for k,limit in enumerate((l,w)):
                    for s in SIDES:
                        assert np.min(abs(xyz[:,k]-limit*s))<.001
            lens = O[ob.name.replace('armour','lamp shells')]
            assert lens.parent==ob.parent and lens.matrix_basis==ob.matrix_basis
            light = mesh_positions(lens.data)
            assert np.any(light[:,2]>h)
            if role in ('vehicle','chassis'):
                assert np.any(light[:,0]<-l)
        mounts.append(dict(object=ob.name,parent=par.name,profile=ob['module_source'],role=role,
                           local_bbox=bb.tolist(),aligned_bbox=real.tolist(),mount=base.matrix(m)))
    assert {s['object'].split(' / ')[1] for s in mounts}=={'51','61','62','63'}
    return dict(objects=len(objs),gantries=specs,installation=clearance,footings=ground,contact_rays=len(ground)*5,
                max_contact_error_m=max_error,mounts=mounts)


def solid(o):
    return (o.type in ('MESH','CURVE','FONT','SURFACE') and not o.hide_render and
            not o.get('r22_atmosphere') and not o.name.startswith(('Vapour trail','Crystalline wake',
            'Kestrel_R18_', 'Atlas_R18_', 'trail')) and not (o.active_material and
            o.active_material.name.startswith(('Ice / Entrained','Aircraft ice','MX / R18','Blowing snow'))))


def aircraft_geometry(graph):
    # Keep rigid GN instances as separate solids. Their source profile is shared by
    # hundreds of distributors, so resolve ancestry via inst.parent, never the profile ID.
    owner = {o.name:n for n in roots for o in (O[n],*O[n].children_recursive) if solid(o)}
    parts = {n:[] for n in roots}
    for name,n in owner.items():
        o = O[name]
        if o.type=='MESH' and not len(o.data.polygons):
            continue
        parts[n].append((o,None,None))
    for inst in graph.object_instances:
        if not inst.is_instance or not inst.parent or inst.parent.name not in owner or not inst.show_self:
            continue
        src = inst.instance_object
        if not src or src.type!='MESH':
            continue
        parent = inst.parent.original
        local = parent.matrix_world.inverted() @ inst.matrix_world
        parts[owner[parent.name]].append((parent,local,src.original))
    assert all(parts.values())
    return parts


def evaluated_part(part,graph):
    ob,local,profile = part
    m = ob.matrix_world
    if local is not None:
        m = m @ local
    return (profile or ob).evaluated_get(graph),m


def world_tree(obj,m):
    me = obj.to_mesh()
    try:
        points = transform(m,mesh_positions(me))
        faces = [poly.vertices[:] for poly in me.polygons]
        assert len(faces),obj.name
        return BVHTree.FromPolygons(points.tolist(),faces)
    finally:
        obj.to_mesh_clear()


def rigid_bbox(obj,m):
    a,b = V(obj.bound_box[0]),V(obj.bound_box[6])
    center = m@((a+b)*.5)
    w = (b-a)*.5
    radii = V([abs(row[0]*w.x)+abs(row[1]*w.y)+abs(row[2]*w.z)+.002 for row in m.row[:3]])
    return tuple(center-radii),tuple(center+radii)


class Clearance:
    """Evaluated broad phase and polygon BVH for each pair whose boxes overlap."""
    def __init__(self,sets,planes):
        self.objs = list(D.collections[DECK].objects)
        self.parts = {'aircraft':[(n,part) for n,group in planes.items() for part in group]}
        self.parts.update({k:[(o.name,(o,None,None)) for o in members] for k,members in sets.items()})
        self.runs = {k:dict(checks=0,narrow_pairs=0,collisions=[]) for k in (*self.parts,'camera')}
        self.deck_cache = {}
        self.frames = []
        self.graph = None
        self.cameras = [SPEC.camera,baseline['edit']['shots']['S04']['camera']]
        self.camera_samples = {n:0 for n in self.cameras}
        self.closest = {n:math.inf for n in self.cameras}

    def update(self,graph):
        self.graph = graph
        objs = [o.evaluated_get(graph) for o in self.objs]
        self.box = np.array([rigid_bbox(ob,ob.matrix_world) for ob in objs])
        if not hasattr(self,'original'):
            self.original = self.box.copy()
        else:
            # Deck structures are static, including each original GN distributor.
            assert np.allclose(self.original,self.box,rtol=0.,atol=1e-4)

    def deck(self,j):
        if j not in self.deck_cache:
            ob = self.objs[j].evaluated_get(self.graph)
            self.deck_cache[j] = world_tree(ob,ob.matrix_world)
        return self.deck_cache[j]

    def camera(self,n):
        pos = O[n].matrix_world.translation
        record = self.runs['camera']
        self.camera_samples[n] += 1
        record['checks'] += len(self.objs)
        distances = np.linalg.norm(np.maximum(0,np.maximum(self.box[:,0]-np.asarray(pos),np.asarray(pos)-self.box[:,1])),axis=1)
        for j in np.argsort(distances):
            if distances[j]>max(.45,self.closest[n]):
                break
            record['narrow_pairs'] += 1
            d = self.deck(j).find_nearest(pos)[3]
            self.closest[n] = min(d,self.closest[n])
            if d<=.45:
                record['collisions'].append([S.frame_current_final,n,self.objs[j].name,d])

    def check(self,f):
        S.frame_set(f)
        self.frames.append(f)
        self.update(C.evaluated_depsgraph_get())
        for n in roots:
            assert all(abs(x-.70)<1e-5 for x in O[n].matrix_world.to_scale()),n
        for n in self.cameras:
            self.camera(n)
        for label,parts in self.parts.items():
            stats = self.runs[label]
            targets = [evaluated_part(pair,self.graph) for _,pair in parts]
            boxes = np.asarray([rigid_bbox(ob,m) for ob,m in targets])
            stats['checks'] += len(self.objs)*len(parts)
            # AABB separation proves a negative. An overlap always requires a triangle check.
            overlap = np.all(self.box[:,None,0]<=boxes[None,:,1],axis=2)&np.all(self.box[:,None,1]>=boxes[None,:,0],axis=2)
            for j,k in zip(*np.nonzero(overlap)):
                stats['narrow_pairs'] += 1
                obj,m = targets[k]
                if self.deck(j).overlap(world_tree(obj,m)):
                    stats['collisions'].append([f,self.objs[j].name,parts[k][0],obj.name])
            assert not stats['collisions'],(label,stats['collisions'][:4])

    def result(self):
        assert self.frames==list(range(256,326)) and min(self.camera_samples.values())>=70+68
        assert all(not r['collisions'] for r in self.runs.values()),self.runs
        return dict(source_frames=self.frames,method='Evaluated instance AABB exclusion, triangle BVH overlap and camera closest point',
                    objects=len(self.objs),aircraft=sorted(roots),solid_parts={k:len(v) for k,v in self.parts.items()},
                    tests=self.runs,counts={k:len(v['collisions']) for k,v in self.runs.items()},
                    camera_clearance_m=self.closest,camera_samples=self.camera_samples)


def screen(cam,points):
    local = transform(cam.matrix_world.inverted(),points)
    depth = -local[:,2]
    return np.column_stack((.5+local[:,:2]/np.maximum(.0001,depth[:,None])*cam.data.lens/[36.,20.25],depth))


def slip_boom(cache):
    group_name, = [n for n in probe['groups'] if n.startswith('62 ')]
    result = []
    for n in probe['groups'][group_name]:
        if not n.startswith(('saffron · box','scarlet · box')):
            continue
        ob = O[n]
        for frame,bb,_ in cache.get(n,[]):
            pts = transform(ob.matrix_world@frame,corners(bb))
            if pts[:,2].max()>97.5:
                result.append((n,pts))
    assert len(result)>=20 and min(pts[:,0].min() for _,pts in result)<-116
    return result


def separate(a,b):
    return bool((a[0,:2]>b[1,:2]).any() or (b[0,:2]>a[1,:2]).any())


def camera_keys(cam):
    curves = {(fc.data_path,fc.array_index):fc for fc in action_curves(cam)}
    expected = {(path,i) for path,n in (('location',3),('rotation_quaternion',4)) for i in range(n)}
    assert set(curves)==expected and len(action_curves(cam))==7,sorted(curves)
    centers,endpoints,quarters,times = camera_samples()
    assert (len(centers),len(endpoints),len(quarters))==(68,136,168)
    for name,fc in curves.items():
        actual = [pt.co.x for pt in fc.keyframe_points]
        assert len(actual)==len(times) and np.allclose(actual,times,rtol=0,atol=2e-5),(name,len(actual),len(times))
        assert all(pt.interpolation=='LINEAR' for pt in fc.keyframe_points)
    return dict(curves=len(curves),centers_per_curve=len(centers),center_keys_total=len(centers)*len(curves),
                shutter_endpoints_per_curve=len(endpoints),quarter_grid_per_curve=len(quarters),
                unique_per_curve=len(times),keys_total=len(times)*len(curves),interpolation='LINEAR')


def compare_shake(rows,base_rows):
    # Preserve the last accepted pre-jetwash camera samples when replacing its audit, including on re-verification.
    def metrics(rotations):
        q = np.array(rotations,dtype=float)
        q /= np.linalg.norm(q,axis=1,keepdims=True)
        def angles(a,b):
            signed = np.where(np.sum(a*b,axis=1,keepdims=True)<0,-b,b)
            return np.degrees(4*np.arcsin(np.linalg.norm(a-signed,axis=1)/2))
        ref = np.array([r['rotation_wxyz'] for r in base_rows],dtype=float)
        ref /= np.linalg.norm(ref,axis=1,keepdims=True)
        residual = angles(q,ref)
        steps = angles(q[:-1],q[1:])
        changes = np.diff(steps)
        def roll(v):
            w,x,y,z = v.T
            return np.degrees(np.arctan2(x*z-w*y,y*z+w*x))
        delta_roll = roll(q)-roll(ref)
        impact = [v for i,v in enumerate(delta_roll) if .35<=i/(SPEC.count-1)<=.62]
        return dict(peak_from_base_deg=float(residual.max()),peak_frame_idx=int(residual.argmax()),
                    max_abs_roll_from_base_deg=float(np.max(np.abs(delta_roll))),
                    impact_rms_roll_from_base_deg=float(np.sqrt(np.mean(np.square(impact)))),
                    max_frame_angle_deg=float(steps.max()),max_step_change_deg=float(np.abs(changes).max()),
                    rms_step_change_deg=float(np.sqrt(np.mean(changes**2))))
    current = metrics([r['rotation_wxyz'] for r in rows])
    result = dict(current=current,method='Normalized quaternion distance to aim_base; step change = difference of consecutive rotation step magnitudes')
    if p.AUDIT.exists():
        previous = p.read(p.AUDIT)
        camera = previous['camera']
        if 'jetwash' not in camera:
            assert previous['reopened'] and camera['name']==SPEC.camera and camera['count']==len(rows)
            assert all(a['src_frame']==b['src_frame'] for a,b in zip(camera['frames'],rows,strict=True))
            old = dict(utc=previous['utc'],master=previous['master_fingerprint'],audit_sha256=p.fingerprint(p.AUDIT)['sha256'],
                       rotations_wxyz=[r['rotation_wxyz'] for r in camera['frames']])
            old.update(metrics(old['rotations_wxyz']))
            assert abs(old['max_step_change_deg']-camera['continuity']['max_rotation_change_deg'])<1e-8
        else:
            old = camera['jetwash'].get('comparison',{}).get('prior')
        if old:
            result['prior'] = old
    return result


def chase(cache,sets):
    cam = O[SPEC.camera]
    keys = camera_keys(cam)
    note('Reopened transform keys',keys)
    d = cam.data
    assert d.sensor_fit=='HORIZONTAL' and d.sensor_width==36 and d.shift_x==d.shift_y==0
    assert abs(d.clip_start-.12)<1e-6 and d.clip_end==68000 and d.dof.use_dof and not d.dof.focus_object
    assert S.render.resolution_x==3840 and S.render.resolution_y==2160 and S.render.pixel_aspect_x==S.render.pixel_aspect_y
    base.physical_scene()
    for ob in S.objects:
        if ob.get('r22_atmosphere') or ob.name.startswith(('Kestrel_R18_', 'Atlas_R18_', 'Vapour trail')):
            ob.hide_viewport = True
    C.view_layer.update()
    S.camera = cam
    S.frame_set(SPEC.first)
    graph = C.evaluated_depsgraph_get()
    planes = aircraft_geometry(graph)
    root = O['Kestrel.0']
    # Include the new nozzle tips, wing lenses, all GN profiles, fins, canopy and keel.
    # Air and particle domains are not solid aircraft extents.
    boxes = []
    for part in planes[root.name]:
        shape,m = evaluated_part(part,graph)
        boxes.extend(transform(root.matrix_world.inverted()@m,shape.bound_box))
    local = extent(boxes)
    note('Physical local envelope',local.tolist(),'airframes',{k:len(v) for k,v in planes.items()})
    assert -14<local[0,0]<-12.2 and local[1,0]>13.8 and local[0,1]<-15 and local[1,1]>15
    assert local[1,2]>3.6 and local[0,2]<-2.3
    obstacles = Clearance(sets,planes)
    for f in range(256,326):
        obstacles.check(f)
        if str(f) in probe['flight']:
            assert np.allclose(np.array(root.matrix_world),probe['flight'][str(f)]['matrix'],atol=2e-5,rtol=0)
    old = baseline['shots']['S04']['frames']
    for row in old:
        f = row['src_frame']
        S.frame_set(int(f),subframe=f-int(f))
        obstacles.update(C.evaluated_depsgraph_get())
        obstacles.camera(obstacles.cameras[1])
    note('Deck frames passed',obstacles.closest)
    boom = slip_boom(cache)
    trusses = {o.name:transform(o.matrix_world,mesh_positions(o.data)) for o in D.collections[DECK].objects
               if 'Gantry' in o.name}
    directions = list(base.sphere())
    assert len(directions)==64
    rows,base_rows,frustum,slips,readable = [],[],[],[],{}
    frozen = {}
    for i in range(SPEC.count):
        f = p.set_time(S,'S04',i)
        t = i/(SPEC.count-1)
        graph = C.evaluated_depsgraph_get()
        obstacles.update(graph)
        obstacles.camera(cam.name)
        matrix = cam.matrix_world
        pos = matrix.translation
        q = matrix.to_quaternion()
        base_offset,base_q = aim_base(t)
        base_pos = root.matrix_world.translation+base_offset
        relative = base_q.inverted() @ q
        shake_euler = relative.to_euler('XYZ')
        shake_angle = DEG(2*math.atan2(math.hypot(relative.x,relative.y,relative.z),abs(relative.w)))
        local_shift = base_q.inverted() @ (pos-base_pos)
        intended_shift,intended_q = jetwash_shake(t)
        assert (local_shift-intended_shift).length<.0002,(i,local_shift,intended_shift)
        assert min(math.dist(relative,intended_q),math.dist(relative,[-v for v in intended_q]))<1e-5,i
        base_rows.append(dict(frame_idx=i,src_frame=f,camera_location=list(base_pos),
                              rotation_wxyz=list(base_q)))
        offset = root.matrix_world.translation-pos
        axis = root.matrix_world.to_quaternion().inverted() @ offset.normalized()
        el = DEG(math.asin(offset.normalized().z))
        side = DEG(math.atan2(abs(axis.y),axis.x))
        roll = DEG(math.atan2((q@X).z,(q@Y).z))
        base_roll = DEG(math.atan2((base_q@X).z,(base_q@Y).z))
        pts = transform(root.matrix_world,corners(local))
        ndc = screen(cam,pts)
        box = extent(ndc)
        frustum.append(box)
        assert box[0,2]>d.clip_start and box[0,0]>=.05 and box[1,0]<=.95 and box[0,1]>=.08 and box[1,1]<=.92,(i,box)
        row = dict(frame_idx=i,src_frame=f,camera_location=list(pos),rotation_wxyz=list(q),
                   shutter=S.render.motion_blur_shutter,roll_deg=roll,lens_mm=d.lens,fstop=d.dof.aperture_fstop,
                   t=t,base_roll_deg=base_roll,shake_angle_deg=shake_angle,
                   shake_position_m=local_shift.length,local_shift_m=list(local_shift),
                   shake_pitch_deg=DEG(shake_euler.x),shake_yaw_deg=DEG(shake_euler.y),
                   shake_roll_deg=DEG(shake_euler.z),
                   focus_m=d.dof.focus_distance,distance_m=offset.length,focus_error_m=abs(d.dof.focus_distance-offset.length),
                   tail_deg=side,elevation_deg=el,body_elevation_deg=DEG(math.asin(axis.z)),ndc=box.tolist(),
                   tower_ndc=screen(cam,[[0,0,308]])[0].tolist(),gantries={})
        sections = [extent(screen(cam,v)) for _,v in boom]
        assert all(part[0,2]>box[1,2] or separate(part,box) for part in sections),(i,box)
        if i>=SPEC.count-25:
            limits = extent(np.vstack(sections))
            slips.append(limits)
            row['slip07_ndc'] = limits.tolist()
            assert limits[0,2]>box[1,2] and all(separate(part,box) for part in sections),(i,limits,box)
            assert all(part[0,0]>1/3 or part[0,1]>.25 for part in sections),(i,limits)
        for name,vertices in trusses.items():
            a = screen(cam,vertices)
            front = a[a[:,2]>d.clip_start]
            if not len(front):
                continue
            bounds = extent(front)
            assert separate(bounds,box),(i,name,bounds,box)
            on = front[((front[:,:2]>=0)&(front[:,:2]<=1)).all(1)]
            if len(on):
                limits = extent(on)
                width,height = (limits[1,:2]-limits[0,:2])*[3840,2160]
                row['gantries'][name]=limits.tolist()
                if width>115 and height>20 and limits[0,1]<.6:
                    readable.setdefault(name,[]).append(i)
        rows.append(row)
    continuity = base.continuity(base_rows)
    final_continuity = base.continuity(rows)
    end = rows[-1]
    assert continuity['continuous'] and continuity['max_rotation_deg']<2.5,continuity
    assert final_continuity['continuous'],final_continuity
    assert 24<=end['tail_deg']<=32 and all(6<=end[k]<=10 for k in ('elevation_deg','body_elevation_deg')),end
    assert .56<end['tower_ndc'][0]<.97 and .5<end['tower_ndc'][1]<.985,end['tower_ndc']
    focus_error = max(r['focus_error_m'] for r in rows if r['frame_idx']/(len(rows)-1)<=.65)
    rolls = [r['base_roll_deg'] for r in rows]
    assert -6<min(rolls)<-4.5 and 4.5<max(rolls)<6
    assert focus_error<.5 and end['focus_m']>400
    assert np.allclose([[r['lens_mm'],r['fstop']] for r in (rows[0],end)],[[24,2.8],[26.5,3.6]])
    assert len([k for k in readable if 'shells' not in k])==4,readable
    note('Composition',extent(np.vstack(frustum)),end['tail_deg'],end['elevation_deg'],focus_error,readable.keys())
    impact = [r for r in rows if .35<=r['t']<=.62]
    settled = [r for r in rows if r['t']<=.28 or r['t']>=.88]
    axis_peak = {axis:max(abs(r['shake_'+axis+'_deg']) for r in impact)
                 for axis in ('pitch','yaw','roll')}
    peak_angle = max(r['shake_angle_deg'] for r in impact)
    peak_position = max(r['shake_position_m'] for r in impact)
    settled_angle = max(r['shake_angle_deg'] for r in settled)
    frame_angles = [r['rotation_step_deg'] for r in impact]
    max_frame_angle = max(frame_angles)
    peak = max(rows,key=lambda r:r['shake_angle_deg'])
    assert peak['frame_idx']==32 and peak_angle==peak['shake_angle_deg']
    assert max(r['shake_position_m'] for r in rows)==peak_position
    assert all(axis_peak[a]==max(abs(r['shake_'+a+'_deg']) for r in rows) for a in axis_peak)
    assert .75<=peak_angle<2.2 and .18<=peak_position<=.32,(peak_angle,peak_position)
    assert .65<=axis_peak['pitch']<=.85 and .42<=axis_peak['yaw']<=.58
    assert 1.05<=axis_peak['roll']<=1.35 and settled_angle<.25
    assert max_frame_angle>=1.,max_frame_angle
    jetwash = dict(peak_t=peak['t'],peak_frame_idx=peak['frame_idx'],peak_src_frame=peak['src_frame'],
                   peak_seconds=peak['frame_idx']/p.FPS,envelope_apex_t=.47,
                   local_abs_max_m=np.abs([r['local_shift_m'] for r in rows]).max(axis=0).tolist(),
                   peak_window=[.35,.62],frequencies_hz=[10.7,16.3,22.9],seconds_mapping='t * (68/30)',
                   peak_angle_deg=peak_angle,peak_position_m=peak_position,axis_peak_deg=axis_peak,
                   max_frame_angle_deg=max_frame_angle,max_frame_angular_velocity_deg_s=max_frame_angle*30,
                   settled_max_angle_deg=settled_angle,settled_windows=[[0,.28],[.88,1]],
                   base_continuity=continuity,final_continuity=final_continuity,
                   keyframes_per_curve=keys['unique_per_curve'],transform_keys=keys,
                   quarter_source_frame_support=True,interpolation='LINEAR')
    note('Jetwash',jetwash)
    jetwash['comparison'] = compare_shake(rows,base_rows)
    # Independent scene ray checks include every solid instance, even outside the 0.45 m shell.
    for i,row in enumerate(rows):
        p.set_time(S,'S04',i)
        rays = base.SolidRays(C.evaluated_depsgraph_get(),frozen)
        pos = cam.matrix_world.translation
        hits = rays.cast(pos,directions,160.)
        if not any(hits):
            hits = rays.cast(pos,directions,68000.)
        valid = [dict(**h,index=k) for k,h in enumerate(hits) if h]
        row.update(ray_count=len(hits),nearest=min(valid,key=lambda h:h['distance_m']),
                   collisions=[v for v in valid if v['distance_m']<=.45])
        assert not row['collisions'],row
        if i%16==0:
            note('64 solid rays',i,row['nearest'])
        del rays
    count = sum(r['ray_count'] for r in rows)
    assert count==4352 and len(rows)==68
    nearest = min([dict(frame=r['frame_idx'],**r['nearest']) for r in rows],key=lambda x:x['distance_m'])
    return dict(name=cam.name,source_window=[rows[0]['src_frame'],end['src_frame']],count=len(rows),
                continuity=continuity,final_continuity=final_continuity,jetwash=jetwash,
                local_bbox=local.tolist(),ndc=extent(np.vstack(frustum)).tolist(),
                bbox_corners_checked=len(frustum)*8,clipped_corners=0,
                tail_deg=end['tail_deg'],elevation_deg=end['elevation_deg'],body_elevation_deg=end['body_elevation_deg'],
                roll_deg=[min(rolls),max(rolls)],focus_error_m=focus_error,rays=count,radius_m=.45,nearest=nearest,
                collisions=sum(len(r['collisions']) for r in rows),slip07=dict(samples=len(slips),profile_count=len(boom),
                occlusion_checks=len(rows)*len(boom),frames_checked=len(rows),occluded_frames=0,
                ndc=extent(np.vstack(slips)).tolist(),excluded_lower_left=[1/3,.25]),
                readable_frames=readable,frames=rows),obstacles.result()


def verify():
    assert Path(D.filepath)==p.MASTER and p.MASTER!=p.R22
    inv,sets = check_r22()
    pylon = check_satin()
    cache = instance_cache(cache_names())
    deck = check_deck(cache)
    kestrel = check_jets(cache)
    note('Shaders, grounding and mounts passed')
    layers = {p.L3:p.read(p.TMP/'reference.json')}
    switches = {}
    for key in ('S01','S02','S03','S05','S06','S04'):
        switches[key] = prepared(key,p.L4)
    layers[p.L4] = switches['S06']
    snow = snow_readback(O[SPEC.camera])
    snow['objects'] = sorted(o.name for o in p.pelting(S))
    assert len(snow['objects'])==20
    render_cost = render_cost_audit(snow)
    hide_snow()
    camera,deck['clearance'] = chase(cache,sets)
    for name,row in snow['layers'].items():
        assert 35<=min(row['drag_px'])<=max(row['drag_px'])<=52,(name,row['drag_px'])
        assert row['max_direction_error_deg']<2,(name,row['max_direction_error_deg'])
    legacy = check_legacy()
    audit = dict(schema='r22-1-s04-v1',utc=p.utc(),master=str(p.MASTER),source=str(p.R22),
                 reopened=Path(D.filepath)==p.MASTER,blender=bpy.app.version_string,
                 zero_gpu=os.environ['CUDA_VISIBLE_DEVICES']=='-1',zero_render=not bpy.app.is_job_running('RENDER'),
                 rendered_frames=0,probe=p.fingerprint(PROBE),edit=p.edit(),invariants=inv,pylon=pylon,
                 deck=deck,kestrel=kestrel,camera=camera,snow=snow,render_cost=render_cost,
                 legacy=legacy,prepare=layers,visibility=switches)
    p.write(p.TMP/'verified.json',audit)
    note('Reopen passed',camera['rays'],camera['nearest'])


def worker(stage):
    src = {'build':p.R22,'reference':p.R19}.get(stage,p.MASTER)
    assert all(os.environ[k]=='-1' for k in ('CUDA_VISIBLE_DEVICES','HIP_VISIBLE_DEVICES','ROCR_VISIBLE_DEVICES'))
    assert '--threads' in sys.argv
    assert sys.argv[sys.argv.index('--threads')+1]=='2'
    p.check_blender(src)
    base.r21.init_scene(src)
    assert not bpy.app.is_job_running('RENDER')
    if stage=='build':
        build()
    elif stage=='verify':
        verify()
    else:
        check_layer(stage)
    assert not bpy.app.is_job_running('RENDER')


def dry_checks():
    import py_compile
    files = [Path(__file__).resolve(),p.WORK/'render_trailer_r22.py',p.WORK/'watch_trailer_r22.py',
             p.WORK/'r22_pipeline.py']
    for f in files:
        py_compile.compile(str(f),cfile=str(p.safe(p.TMP/(f.name+'c'))),doraise=True)
    plans = {}
    cases = [('S04',['preview_1k']),('ALL',['full30fps','--width','3840','--samples','24']),
             ('S06',['preview_1k']),('S04',['preview_480p']),
             ('S04',['preview_480p','--pack-shot','S04'])]
    for case_index,(key,mode) in enumerate(cases):
        args = [sys.executable,'-B','work/render_trailer_r22.py','--shot',key,'--mode',*mode,'--dry-run']
        plan = json.loads(subprocess.check_output(args,cwd=p.ROOT,creationflags=subprocess.CREATE_NO_WINDOW))
        assert plan['status']=='DRY_RUN' and plan['selected_render_frames']==len(
            [j for s in (p.PRODUCTION if key=='ALL' else (key,)) for j in p.jobs(s)])
        assert (plan['trailer_output_frames'],plan['trailer_render_frames'])==(563,608)
        assert (plan['backend'],plan['tile'],plan['batch_size'],plan['fps'])==('OPTIX',512,1,30)
        if key=='ALL':
            assert (plan['width'],plan['height'],plan['samples'],plan['selected_output_frames'])==(3840,2160,24,488)
        if key=='S06':
            assert (plan['width'],plan['height'],plan['samples'],plan['selected_output_frames'])==(1024,576,16,150)
        for g in plan['groups']:
            assert g['pelting']==(list(p.SHOTS[g['shot']].snow) if g['layer']==p.L4 else [])
        if 'preview_480p' in mode:
            assert (plan['width'],plan['height'],plan['samples'],plan['adaptive_threshold'])==(864,486,10,.04)
            assert plan['out']==str(p.OUT/'preview_480p'/'864x486_10spp')
            if '--pack-shot' in mode:
                assert plan['packed_output']==str(p.OUT/'preview_480p'/'864x486_10spp'/'S04_preview_480p_30fps.mp4')
                assert plan['packed_format']==dict(codec='h264',crf=18,pix_fmt='yuv420p',color='bt709',faststart=True)
        plans[str(case_index)+'_'+key+'_'+'_'.join(mode)]=plan
        note('dry-run',key,mode,plan['selected_render_frames'],plan['selected_output_frames'])
    watch = json.loads(subprocess.check_output(
        [sys.executable,'-B','work/watch_trailer_r22.py','--shot','S04','--mode','preview_480p'],
        cwd=p.ROOT,creationflags=subprocess.CREATE_NO_WINDOW))
    assert watch['health']=='PENDING' and watch['size']==[864,486] and watch['samples']==10,watch
    plans['watch_preview_480p']=watch
    return {'py_compile':[str(f) for f in files],'dry_runs':plans}


def main():
    if 'bpy' in sys.modules:
        worker(sys.argv[sys.argv.index('--')+1])
        return
    mode = sys.argv[1:] or ['all']
    assert mode in (['build'],['verify'],['all'])
    with p.isolated('s04_upgrade'):
        host = dry_checks()
        workers = []
        def run(stage,src):
            workers.append(dict(stage=stage,**p.launch(src,__file__,stage)))
        if mode!=['verify']:
            run('build',p.R22)
        if mode!=['build']:
            run('reference',p.R19)
            run('verify',p.MASTER)
            for layer in ('clay','pbr'):
                run(layer,p.MASTER)
            audit = p.read(p.TMP/'verified.json')
            for stage in ('clay','pbr'):
                item = p.read(p.TMP/(stage+'.json'))
                audit['prepare'][item['layer']] = item
            assert set(audit['prepare'])==set(p.LAYERS)
            assert all(r['exit_code']==0 for r in workers)
            audit.update(host,workers=workers,master_fingerprint=p.fingerprint(p.MASTER))
            p.protect('independent_reopen')
            state = p.read(p.GUARD)
            assert state['unchanged'] and state['before']==state['after'] and len(state['after'])==17
            audit['protection'] = dict(file=str(p.GUARD),equal=len(state['after']),changed=state['changed'])
            p.write(p.AUDIT,audit)
            import render_trailer_r22 as render_cli
            render_cli.check_master()
    assert not p.TMP.exists()
    note('CPU workers joined, scratch absent',mode)


if __name__=='__main__':
    main()

