"""Snowline / terrain pass. Importing this module has no side effects.
Run apply(scene) once (safe to call again). All data stays inside the blend.
"""

_TAG = 'SL06_Terrain_v1'
_ATTR = 'SL06_snow_retention'
# Names, expected vertex counts, original row lengths and retention offsets.
# Only the first three grids receive elevation edits. All have one local user.
_TARGETS = (
    ('Snow range  /  42 km',          1014049, 1007, -.046),
    ('Traverse / wind cornice',        210320, 478, .123),
    ('Foreground nunatak · cornice',   438306, 687, .009),
    ('Gneiss · west avalanche roof',   106029, 297, .092),
    ('Gneiss · east avalanche roof',   106029, 297, .084),
    ('Shelf · protected approach',      53502, 222, .135),
    ('East cut',                       187580, 415, .055),
    ('Northern abutment',              187580, 415, .055),
)


def _smooth(np, x, lo, hi):
    a = np.clip((x-lo)/(hi-lo), 0., 1.)
    return a*a*(3.-2.*a)


def _field(np, tab, u, v):
    """Cubic-smoothed value noise, deterministic in world metres."""
    i, j = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
    a, b = u-i.astype(np.float32), v-j.astype(np.float32)
    a, b = a*a*(3.-2.*a), b*b*(3.-2.*b)
    i1, j1 = (i+1) & 511, (j+1) & 511
    i &= 511
    j &= 511
    return ((1.-a)*tab[j,i]+a*tab[j,i1])*(1.-b) + ((1.-a)*tab[j1,i]+a*tab[j1,i1])*b


def _relief(np, tab, idx, xyz, up, offset):
    """Return a vertical delta and a signed deposition bias. No XY changes."""
    x, y, z = xyz.T
    far = idx == 0
    scale = 3.35 if far else (1. if idx == 1 else .79)
    def s(a,lo,hi):
        return _smooth(np,a,lo,hi)
    def noise(a,b):
        return _field(np,tab,a,b)
    # Tilt the strata and warp the strike so ribs meet snowfields irregularly.
    u = (.813*x+.582*y+.158*z)/scale
    v = (-.582*x+.813*y-.076*z)/scale
    warp = noise(u/69.+11.,v/83.)
    a = u+14.*warp+4.5*noise(v/34.,u/42.)
    b = v+12.*noise((u-v)/102.,(u+v)/91.)
    spur = noise(a/23.,b/58.)
    bed = noise((.48*a-.87*b)/33.,(.87*a+.48*b+.33*z/scale)/15.)
    groove = noise((a+.22*b)/10.7,(b-.22*a)/25.)
    # Convex buttresses shed snow. Narrow concavities and lee pockets keep it.
    ribs = .35-np.abs(spur)
    cuts = .32-np.abs(groove)
    drift = noise((a-.47*b)/48.,(b+.47*a)/29.)
    bias = offset + .115*drift - .134*ribs + .079*cuts + .057*bed
    if idx == 1:
        # A wind-scoured shoulder is seen both from the cockpit and below.
        # Keep the flat traverse snowy, expose the rock on its high steep lip.
        scour = s(z,225.,382.)*(1.-s(up,.63,.94))
        bias -= scour*(.086+.105*s(bias,.06,.22))
    if idx > 2:
        return np.zeros_like(z), bias
    # Limit edits to exposed surfaces outside the structure and landing areas.
    # Protect both cockpit passes, the survey platform and all of its contacts.
    corridor = s(np.abs(y-.54*x+12.), 79., 153.)
    station = s(np.hypot(x+1235.,y+654.), 115., 195.)
    if far:
        r = np.hypot(x,y)
        safe = s(r,1210.,1580.) * (1.-s(r,6200.,8550.))
        safe *= s(z,-160.,60.) * station
        corridor_end = s(-x,3100.,3420.) + (1.-s(-x,660.,840.))
        safe *= corridor + (1.-corridor)*corridor_end
        # The source grid pitch changes near 2250 and 6350 metres. Above the
        # first transition attenuate short wavelengths before the spacing grows.
        fine = 1.-s(np.maximum(np.abs(x),np.abs(y)),1990.,2370.)
        limit = 19.
    elif idx == 1:
        safe = station * corridor * s(z,10.,150.)
        fine = 1.
        limit = 6.0
    else:
        safe = s(-y,340.,500.) * s(z,-95.,20.)
        fine = 1.
        limit = 2.5
    # Keep the large snow aprons intact. More relief on steep fractured faces.
    safe *= .30 + .70*(1.-s(up,.60,.96))
    d = (1.20*ribs+.48*bed+.33*warp-.59*cuts*fine+.18*groove*fine)
    return limit*safe*np.tanh(d), bias


def _mesh(np, tab, obj, idx):
    _, count, width, offset = _TARGETS[idx]
    mesh = obj.data
    co = np.empty((count,3),np.float32)
    mesh.vertices.foreach_get('co',co.ravel())
    normal = np.empty_like(co)
    mesh.vertices.foreach_get('normal',normal.ravel())
    out = np.empty(count,np.float32)
    delta = np.zeros(count,np.float32)
    origin = np.asarray(obj.matrix_world.translation,dtype=np.float32)
    # Bound working memory even on the million-point background.
    for start in range(0,count,65536):
        sl = slice(start,min(start+65536,count))
        delta[sl],out[sl] = _relief(np,tab,idx,co[sl]+origin,normal[sl,2],offset)
    if idx < 3:
        # Attenuate the last four rows of an open tile, including its seam.
        grid = delta.reshape(-1,width)
        for k,weight in enumerate((0.,.16,.50,.84)):
            grid[[k,-1-k],:] *= weight
            grid[:,[k,-1-k]] *= weight
        co[:,2] += delta
        mesh.vertices.foreach_set('co',co.ravel())
    field = mesh.attributes.new(_ATTR,'FLOAT','POINT')
    field.data.foreach_set('value',out)
    mesh.update()
    return {'name':obj.name,'vertices':count,'moved':int(np.count_nonzero(delta)),
            'dz_min_m':round(float(delta.min()),4),'dz_max_m':round(float(delta.max()),4)}


def _material(source):
    # Preserve the source's packed SL10 B04 triplanar image group, normal chain,
    # snow shader and atmospheric colour. Never edit shared source datablocks.
    m = source.copy()
    m.name = 'SL06 / 雪槽与风蚀片麻岩'
    tree = m.node_tree
    nodes, links = tree.nodes, tree.links
    def maths(i):
        return nodes['Math.%03d'%i]
    def setval(i,k,v):
        socket = maths(i).inputs[k]
        if socket.is_linked:
            links.remove(socket.links[0])
        socket.default_value = v
    def noise(i):
        return nodes['Noise Texture.%03d'%i if i else 'Noise Texture']
    # Replace the 385-1850 m snow bonus with fixed terrain data. Near and far
    # cameras now use one continuous coverage map on the very same ridge.
    a = nodes.new('ShaderNodeAttribute')
    a.attribute_name = _ATTR
    a.label = 'SL06 / 风蚀脊与积雪槽'
    a.location = maths(33).location.copy()
    a.location.x -= 225
    a.location.y -= 220
    links.new(a.outputs['Fac'],maths(33).inputs[1])
    snow = nodes['Mix (Legacy)']
    links.new(maths(35).outputs[0],snow.inputs[2])
    links.remove(snow.inputs[0].links[0])
    snow.inputs[0].default_value = 0.
    snow.label = 'SL06 / 坡度、背风面、海拔、沉积'
    for i,v in ((2,.067),(6,.133),(9,.210),(12,.242),(15,.46),(18,.605),
                (21,.064),(25,.087)):
        setval(i,0,v)
    setval(34,1,.565)
    setval(35,1,1./.167)
    # Reuse existing noises. Vary the scale of wind scour vs. exposed beds,
    # and prevent the two orthogonal fracture layers looking like a grid.
    for i,scale,detail in ((0,.106,3.4),(1,.074,3.6),(2,.021,4.),(3,.056,3.3),
                           (4,.017,3.5),(5,1.58,2.7),(6,8.3,2.)):
        n = noise(i)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
    nodes['Vector Math.003'].inputs[1].default_value = (.254,.431,1.33)
    nodes['Vector Math.004'].inputs[1].default_value = (1.24,.628,.335)
    nodes['Vector Math.007'].inputs[1].default_value = (.42,1.25,.56)
    # Clean snow suppresses the rock bump at all distances, including telephoto.
    setval(59,0,.95)
    setval(52,0,2.50)
    setval(61,0,.794)
    nodes['Bump'].inputs['Distance'].default_value = 1.28
    # Wind streaks vary in value at two scales, even on the unbroken snowfields.
    tint = nodes.new('ShaderNodeMixRGB')
    tint.label = 'SL06 / 风纹与积雪明度'
    tint.location = maths(45).location.copy()
    tint.location.x -= 230
    tint.inputs[0].default_value = .35
    links.new(noise(3).outputs[0],tint.inputs[1])
    links.new(noise(4).outputs[0],tint.inputs[2])
    links.new(tint.outputs[0],maths(45).inputs[0])
    setval(45,1,.363)
    setval(46,1,3.80)
    nodes['Mix (Legacy).003'].inputs[1].default_value = (.466,.581,.705,1.)
    nodes['Mix (Legacy).003'].inputs[2].default_value = (.919,.945,.976,1.)
    # Local material-only aerial perspective. Keep the mountain behind the
    # bridge legible at 2-4 km; preserve the atmospheric fade at the horizon.
    setval(78,1,1./3450.)
    setval(79,0,.000295)
    setval(80,0,.000280)
    m[_TAG] = True
    return m


def apply(scene):
    """Modify only the specified local terrain meshes, never change time or save."""
    import numpy as np
    objects = [scene.objects.get(t[0]) for t in _TARGETS]
    if any(o is None for o in objects):
        raise ValueError('SL06 missing terrain: '+str([t[0] for t,o in zip(_TARGETS,objects) if o is None]))
    if all(o.data.get(_TAG) and o.active_material and o.active_material.get(_TAG) for o in objects):
        return {'status':'already_applied','targets':len(objects)}
    src = objects[0].active_material
    for o,(name,n,width,_) in zip(objects,_TARGETS):
        d = o.data
        if (o.type!='MESH' or d.users!=1 or d.library or d.shape_keys or len(d.vertices)!=n
            or len(d.polygons)!=(n//width-1)*(width-1) or d.attributes.get(_ATTR) is not None
            or len(o.material_slots)!=1 or o.active_material != src or not o.matrix_world.to_3x3().is_identity):
            raise ValueError('SL06 unexpected terrain topology, transform or material: '+name)
    if not src or src.name != 'rock' or not src.node_tree:
        raise ValueError('SL06 requires source rock shader')
    mat = _material(src)
    tab = np.random.default_rng(610319).uniform(-1.,1.,(512,512)).astype(np.float32)
    results=[]
    for i,obj in enumerate(objects):
        results.append(_mesh(np,tab,obj,i))
        obj.material_slots[0].material = mat
        obj.data[_TAG] = True
    return {'status':'applied','material':mat.name,'objects':results,
            'point_attribute_bytes':4*sum(t[1] for t in _TARGETS),
            'added_vertices':0,'added_faces':0,'added_images':0}
