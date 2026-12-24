"""R18 Builder: relink 17 VDBs, 3-layer atmosphere + aerial perspective + cloud shadows,
particle speckle cleanup, and animated aircraft turbine/jet air-disturbance turbulence.

Run headless in Blender 5.3.1:
  blender -b --factory-startup --python-exit-code 9 \
    outputs/Alpine_Transit_30s/MX_assets_r17_p0fix.blend \
    -P work/build_r18_atmo_turbulence.py
"""
import json
import math
import os
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

OUT_BLEND = Path(r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s\MX_assets_r18_atmo_turb.blend")
OUT_AUDIT = Path(r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s\angles_r18\r18_build_audit.json")

VDB_TUNING = [
    # (mat_name, base_density, anisotropy, noise_scale, map_lo, map_hi, color_or_None)
    ("Droplets · Updraft", 0.036, 0.45, 0.0026, 0.22, 1.25, (0.86, 0.93, 1.0, 1.0)),
    ("Droplets · Inversion", 0.020, 0.42, 0.0028, 0.24, 1.25, None),
    ("Droplets · Spindles", 0.0075, 0.50, 0.0045, 0.25, 1.30, None),
    ("Blowing snow / plumes", 0.010, 0.46, 0.0055, 0.25, 1.30, None),
    ("Blowing snow / ashdust", 0.014, 0.44, 0.0080, 0.30, 1.20, (0.76, 0.84, 0.94, 1.0)),
    ("Ice / SnowBanner", 0.018, 0.50, 0.0120, 0.35, 1.25, None),
    ("Ice / Entrained ice", 0.026, 0.50, 0.0350, 0.35, 1.30, None),
    ("R8 / Stormlight / Cloudbreak", 0.0090, 0.50, 0.0014, 0.00, 1.65, None),
    ("R8 / Stormlight / Foehn", 0.0055, 0.52, 0.0025, 0.25, 1.30, None),
    ("R8 / Stormlight / Front", 0.0020, 0.54, 0.0020, 0.25, 1.30, None),
]

PARTICLE_OBJS = (
    "R8 / lee-side grit and brine",
    "R8 / mid-depth snow crystals",
    "R8 / near snow grain · crosswind",
    "Snow flurries · B07 approach",
    "Snow streak field · bridge and tower",
    "Rock dust · lee side",
)

REMOVE_PREFIXES_CHECK = (
    "Atlas R15 ",
    "Atlas landing gear strut",
    "Atlas landing hub",
    "Atlas landing wheel",
    "Atlas machined wheel rim",
    "Atlas wheel lug",
    "Atlas parked contact pad",
    "Atlas compressed frost mark",
    "Atlas dorsal service hatch",
    "Atlas hatch fastener",
    "Atlas hatch seal",
    "Atlas rime edge",
    "Atlas side fastener rail",
    "Atlas side panel seam",
    "Atlas cockpit gasket",
    "Atlas cockpit glass cap",
    "Atlas nacelle inlet ring",
    "Atlas nacelle rubber seal",
    "Atlas nacelle spinner",
    "Atlas fan stator",
    "Atlas exhaust panel",
    "Atlas flat heat stain",
    "Atlas nacelle upper brace",
    "Atlas nacelle lower brace",
    "Atlas nacelle load pylon",
    "Atlas nacelle clamp",
)


def get_or_create_mat(name, clear=True):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    if clear:
        mat.node_tree.nodes.clear()
    return mat


def get_or_create_collection(name, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def add_frame_node(nodes, loc=(-1200, 0)):
    v = nodes.new("ShaderNodeValue")
    v.name = "Frame"
    v.location = loc
    drv = v.outputs[0].driver_add("default_value").driver
    drv.expression = "frame"
    return v


def map_range(nodes, links, sock, fmin, fmax, tmin, tmax, loc=(0, 0), clamp=True):
    n = nodes.new("ShaderNodeMapRange")
    n.clamp = clamp
    n.location = loc
    n.inputs["From Min"].default_value = fmin
    n.inputs["From Max"].default_value = fmax
    n.inputs["To Min"].default_value = tmin
    n.inputs["To Max"].default_value = tmax
    links.new(sock, n.inputs["Value"])
    return n.outputs["Result"]


def math_node(nodes, links, op, a, b=None, c=None, loc=(0, 0)):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    n.location = loc
    if isinstance(a, (int, float)):
        n.inputs[0].default_value = a
    else:
        links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)):
            n.inputs[1].default_value = b
        else:
            links.new(b, n.inputs[1])
    if c is not None:
        if isinstance(c, (int, float)):
            n.inputs[2].default_value = c
        else:
            links.new(c, n.inputs[2])
    return n.outputs["Value"]


def set_smooth(mesh, smooth=True):
    for p in mesh.polygons:
        p.use_smooth = smooth


def make_box_obj(name, center, size, mat, col, parent=None):
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((size[0], size[1], size[2], 1.0)), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = Matrix.Identity(4)
    return obj


def make_tapered_cone_obj(name, axis, length, r0, r1, segs_rad, segs_ax, mat, col, parent=None, loc=(0, 0, 0), rot_quat=None, closed=True):
    """Builds watertight tapered cone starting at origin (t=0, r0) and extending along `axis` (`-X` or `-Z`) to `length` (t=1, r1), with UV (u=t, v=angle/2pi)."""
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rings = []
    for ai in range(segs_ax + 1):
        t = ai / segs_ax
        r = r0 + (r1 - r0) * t
        d = t * length
        ring = []
        for ri in range(segs_rad):
            ang = 2.0 * math.pi * ri / segs_rad
            ca, sa = math.cos(ang), math.sin(ang)
            if axis == "-X":
                co = (-d, r * ca, r * sa)
            elif axis == "-Z":
                co = (r * ca, r * sa, -d)
            else:
                raise ValueError(axis)
            ring.append(bm.verts.new(co))
        rings.append((t, ring))
    for ai in range(segs_ax):
        t0, r_a = rings[ai]
        t1, r_b = rings[ai + 1]
        for ri in range(segs_rad):
            nri = (ri + 1) % segs_rad
            v0 = ri / segs_rad
            v1 = (ri + 1) / segs_rad
            f = bm.faces.new((r_a[ri], r_b[ri], r_b[nri], r_a[nri]))
            f.smooth = True
            uvs = ((t0, v0), (t1, v0), (t1, v1), (t0, v1))
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
    if closed:
        # Cap ends with clean manifold faces
        f0 = bm.faces.new(rings[0][1][::-1])
        f0.smooth = False
        for loop in f0.loops:
            loop[uv_layer].uv = (0.0, 0.5)
        f1 = bm.faces.new(rings[-1][1])
        f1.smooth = False
        for loop in f1.loops:
            loop[uv_layer].uv = (1.0, 0.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.location = Vector(loc)
    if rot_quat is not None:
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = rot_quat
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = Matrix.Identity(4)
    return obj


def set_ray_visibility(obj, camera=True, diffuse=False, glossy=False, transmission=False, volume_scatter=False, shadow=False):
    obj.visible_camera = camera
    obj.visible_diffuse = diffuse
    obj.visible_glossy = glossy
    obj.visible_transmission = transmission
    obj.visible_volume_scatter = volume_scatter
    obj.visible_shadow = shadow


# ---------------------------------------------------------------------------
# 1. Relink all 17 VDBs to //volumes/<basename>
# ---------------------------------------------------------------------------
def relink_vdbs():
    report = []
    for v in bpy.data.volumes:
        base = os.path.basename(v.filepath.replace("\\", "/"))
        new_fp = f"//volumes/{base}"
        v.filepath = new_fp
        ok = v.grids.load()
        gnames = [g.name for g in v.grids]
        assert ok and "density" in gnames, f"VDB failed load: {v.name} -> {new_fp} (ok={ok}, grids={gnames})"
        report.append({"name": v.name, "filepath": new_fp, "grids": gnames, "packed": v.packed_file is not None})
    print(f"[R18] Relinked & verified {len(report)} VDB volume datablocks.")
    return report


# ---------------------------------------------------------------------------
# 2. Particle speckle cleanup
# ---------------------------------------------------------------------------
def cleanup_particles():
    touched = []
    for name in PARTICLE_OBJS:
        obj = bpy.data.objects.get(name)
        if obj is not None:
            obj.visible_shadow = False
            touched.append(name)

    m_snow = bpy.data.materials.get("MX / wind snow particles")
    if m_snow and m_snow.node_tree:
        bsdf = next((n for n in m_snow.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.76, 0.84, 0.94, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.40
            bsdf.inputs["Alpha"].default_value = 0.14
            bsdf.inputs["Emission Strength"].default_value = 0.0

    m_grit = bpy.data.materials.get("MX / wind grit particles")
    if m_grit and m_grit.node_tree:
        bsdf = next((n for n in m_grit.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.24, 0.27, 0.30, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.72
            bsdf.inputs["Alpha"].default_value = 0.10
            bsdf.inputs["Emission Strength"].default_value = 0.0

    print(f"[R18] Cleaned particle shadows & shaders on {len(touched)} meshes.")
    return touched


# ---------------------------------------------------------------------------
# 3. 3-Layer atmosphere, aerial perspective, contact mist & cloud shadows
# ---------------------------------------------------------------------------
def modulate_vdb_materials():
    tuned = []
    for mat_name, base_dens, aniso, nscale, mlo, mhi, col in VDB_TUNING:
        mat = bpy.data.materials.get(mat_name)
        if mat is None or not mat.node_tree:
            continue
        nt = mat.node_tree
        nodes, links = nt.nodes, nt.links
        pv = next((n for n in nodes if n.bl_idname == "ShaderNodeVolumePrincipled"), None)
        if pv is None:
            continue
        # Remove old R18 mod nodes if re-running
        for n in [x for x in nodes if x.name.startswith("R18_")]:
            nodes.remove(n)

        pv.inputs["Anisotropy"].default_value = aniso
        if col is not None:
            pv.inputs["Color"].default_value = col
        # CRITICAL: Keep Density Attribute='density' so Cycles retains NanoVDB sparse empty-space skipping
        pv.inputs["Density Attribute"].default_value = "density"

        # Multiply low-freq world breakup noise * base_density directly into Density socket
        # (Cycles natively multiplies Density socket by the NanoVDB 'density' grid)
        geo = nodes.new("ShaderNodeNewGeometry")
        geo.name = "R18_Geo"
        geo.location = (-900, -40)

        noise = nodes.new("ShaderNodeTexNoise")
        noise.name = "R18_BreakupNoise"
        noise.inputs["Scale"].default_value = nscale
        noise.inputs["Detail"].default_value = 4.0
        noise.inputs["Roughness"].default_value = 0.58
        noise.location = (-700, -40)
        links.new(geo.outputs["Position"], noise.inputs["Vector"])

        mr = nodes.new("ShaderNodeMapRange")
        mr.name = "R18_NoiseRange"
        mr.clamp = True
        mr.inputs["From Min"].default_value = 0.28
        mr.inputs["From Max"].default_value = 0.76
        mr.inputs["To Min"].default_value = mlo
        mr.inputs["To Max"].default_value = mhi
        mr.location = (-500, -40)
        links.new(noise.outputs["Fac"], mr.inputs["Value"])

        mul_base = nodes.new("ShaderNodeMath")
        mul_base.name = "R18_MulBase"
        mul_base.operation = "MULTIPLY"
        mul_base.inputs[1].default_value = base_dens
        mul_base.location = (-220, 40)
        links.new(mr.outputs["Result"], mul_base.inputs[0])

        links.new(mul_base.outputs["Value"], pv.inputs["Density"])
        assert pv.inputs["Density Attribute"].default_value == "density"
        tuned.append(mat_name)

    assert len(tuned) == len(VDB_TUNING), f"Only modulated {len(tuned)}/{len(VDB_TUNING)} VDB materials: {tuned}"
    print(f"[R18] Modulated {len(tuned)}/{len(VDB_TUNING)} VDB volume materials (Density Attribute='density' preserved).")
    return tuned


def upgrade_world_sky():
    world = bpy.data.worlds.get("Oxygen") or bpy.context.scene.world
    assert world is not None and world.node_tree is not None, "World 'Oxygen' with node tree not found."
    nodes = world.node_tree.nodes

    def _sock(node, name, idx):
        s = node.inputs.get(name)
        return s if s is not None else node.inputs[idx]

    def _fmt(v):
        if hasattr(v, "__len__") and not isinstance(v, str):
            return tuple(round(float(x), 3) for x in v)
        return round(float(v), 4)

    changes = {}

    n_sky = nodes.get("Mix (Legacy).017")
    assert n_sky is not None, "Missing World node 'Mix (Legacy).017'"
    c1, c2 = _sock(n_sky, "Color1", 1), _sock(n_sky, "Color2", 2)
    changes["Mix (Legacy).017.Color1"] = [_fmt(c1.default_value), (0.68, 0.84, 1.05, 1.0)]
    changes["Mix (Legacy).017.Color2"] = [_fmt(c2.default_value), (0.16, 0.30, 0.56, 1.0)]
    c1.default_value = (0.68, 0.84, 1.05, 1.0)
    c2.default_value = (0.16, 0.30, 0.56, 1.0)

    n_cld = nodes.get("Mix (Legacy).018")
    assert n_cld is not None, "Missing World node 'Mix (Legacy).018'"
    c1, c2 = _sock(n_cld, "Color1", 1), _sock(n_cld, "Color2", 2)
    changes["Mix (Legacy).018.Color1"] = [_fmt(c1.default_value), (0.56, 0.66, 0.80, 1.0)]
    changes["Mix (Legacy).018.Color2"] = [_fmt(c2.default_value), (0.22, 0.29, 0.40, 1.0)]
    c1.default_value = (0.56, 0.66, 0.80, 1.0)
    c2.default_value = (0.22, 0.29, 0.40, 1.0)

    n_cov = nodes.get("Math.095")
    assert n_cov is not None, "Missing World node 'Math.095'"
    cov_idx = 0 if not n_cov.inputs[0].is_linked else 1
    assert not n_cov.inputs[cov_idx].is_linked, "Both Math.095 inputs are linked!"
    changes[f"Math.095.Value[{cov_idx}]"] = [_fmt(n_cov.inputs[cov_idx].default_value), 0.68]
    n_cov.inputs[cov_idx].default_value = 0.68

    n_cir = nodes.get("Mix (Legacy).022")
    assert n_cir is not None, "Missing World node 'Mix (Legacy).022'"
    s_fac = _sock(n_cir, "Fac", 0)
    changes["Mix (Legacy).022.Fac"] = [_fmt(s_fac.default_value), 0.22]
    s_fac.default_value = 0.22

    n_bg_cam = nodes.get("Background.001")
    assert n_bg_cam is not None, "Missing World node 'Background.001'"
    changes["Background.001.Strength"] = [_fmt(n_bg_cam.inputs["Strength"].default_value), 1.28]
    n_bg_cam.inputs["Strength"].default_value = 1.28

    n_bg_env = nodes.get("Background")
    assert n_bg_env is not None, "Missing World node 'Background'"
    changes["Background.Strength"] = [_fmt(n_bg_env.inputs["Strength"].default_value), 0.085]
    n_bg_env.inputs["Strength"].default_value = 0.085

    print(f"[R18] Upgraded World '{world.name}' alpine sky:")
    for k, (old_v, new_v) in changes.items():
        print(f"      {k}: {old_v} -> {new_v}")
    return {"world": world.name, "changes": changes}


def upgrade_rock_aerial_perspective():
    mat = bpy.data.materials.get("rock")
    assert mat is not None and mat.node_tree is not None, "Material 'rock' with node tree not found."
    nodes = mat.node_tree.nodes

    def _fmt(v):
        if hasattr(v, "__len__") and not isinstance(v, str):
            return tuple(round(float(x), 6) for x in v)
        return round(float(v), 6)

    changes = {}

    n_hi = nodes.get("Math.080")
    assert n_hi is not None and not n_hi.inputs[0].is_linked, "Missing/linked MAT rock 'Math.080'.inputs[0]"
    changes["Math.080.inputs[0]"] = [_fmt(n_hi.inputs[0].default_value), 0.000155]
    n_hi.inputs[0].default_value = 0.000155

    n_lo = nodes.get("Math.079")
    assert n_lo is not None and not n_lo.inputs[0].is_linked, "Missing/linked MAT rock 'Math.079'.inputs[0]"
    changes["Math.079.inputs[0]"] = [_fmt(n_lo.inputs[0].default_value), 0.00034]
    n_lo.inputs[0].default_value = 0.00034

    n_col = nodes.get("Mix (Legacy).007")
    assert n_col is not None, "Missing MAT rock 'Mix (Legacy).007'"
    assert not n_col.inputs[1].is_linked and not n_col.inputs[2].is_linked, "MAT rock 'Mix (Legacy).007' colors linked!"
    changes["Mix (Legacy).007.Color1"] = [_fmt(n_col.inputs[1].default_value), (0.11, 0.20, 0.34, 1.0)]
    changes["Mix (Legacy).007.Color2"] = [_fmt(n_col.inputs[2].default_value), (0.32, 0.46, 0.64, 1.0)]
    n_col.inputs[1].default_value = (0.11, 0.20, 0.34, 1.0)
    n_col.inputs[2].default_value = (0.32, 0.46, 0.64, 1.0)

    n_em = nodes.get("Emission.001")
    assert n_em is not None and not n_em.inputs["Strength"].is_linked, "Missing/linked MAT rock 'Emission.001'.Strength"
    changes["Emission.001.Strength"] = [_fmt(n_em.inputs["Strength"].default_value), 1.08]
    n_em.inputs["Strength"].default_value = 1.08

    print("[R18] Upgraded MAT 'rock' native per-ray aerial perspective:")
    for k, (old_v, new_v) in changes.items():
        print(f"      {k}: {old_v} -> {new_v}")
    return {"material": mat.name, "changes": changes}


def build_aerial_perspective_and_mist(atmo_col):
    # A. Remove legacy 13 km volume box AND compositor Mist Pass step-function hack;
    #    aerial perspective is now driven continuously per-ray in MAT 'rock'.
    old_ap = bpy.data.objects.get("R18 / Alpine aerial perspective")
    if old_ap is not None:
        bpy.data.objects.remove(old_ap, do_unlink=True)
    old_ap_mat = bpy.data.materials.get("MX / R18 Aerial Perspective")
    if old_ap_mat is not None and old_ap_mat.users == 0:
        bpy.data.materials.remove(old_ap_mat)

    scene = bpy.context.scene
    bpy.context.view_layer.use_pass_mist = False

    nt_c = scene.compositing_node_group
    assert nt_c is not None, "Expected existing scene.compositing_node_group."
    cnodes, clinks = nt_c.nodes, nt_c.links
    removed_comp = [x.name for x in cnodes if x.name.startswith("R18_")]
    for n in [x for x in cnodes if x.name.startswith("R18_")]:
        cnodes.remove(n)
    rl = next((n for n in cnodes if n.bl_idname == "CompositorNodeRLayers"), None)
    glare = next((n for n in cnodes if n.bl_idname == "CompositorNodeGlare"), None)
    assert rl is not None and glare is not None, f"Missing RL/Glare compositor nodes: {[n.bl_idname for n in cnodes]}"
    if not any(l.from_node == rl and l.from_socket.name == "Image" for l in glare.inputs["Image"].links):
        for l in list(glare.inputs["Image"].links):
            clinks.remove(l)
        clinks.new(rl.outputs["Image"], glare.inputs["Image"])
    assert any(l.from_node == rl and l.from_socket.name == "Image" for l in glare.inputs["Image"].links), "RL.Image -> Glare.Image link missing!"
    assert not any(n.name.startswith("R18_") for n in cnodes), "Stale R18_* compositor nodes remain!"

    # B. Local contact mist boxes (ellipsoidal fade strictly to 0 before faces)
    def build_mist_box(name, mat_name, center, size, density, color, aniso, nscale_vec):
        mat = get_or_create_mat(mat_name)
        nt = mat.node_tree
        nodes, links = nt.nodes, nt.links
        out = nodes.new("ShaderNodeOutputMaterial"); out.location = (820, 0)
        pv = nodes.new("ShaderNodeVolumePrincipled"); pv.location = (540, 0)
        pv.inputs["Color"].default_value = color
        pv.inputs["Anisotropy"].default_value = aniso
        pv.inputs["Density Attribute"].default_value = ""
        links.new(pv.outputs["Volume"], out.inputs["Volume"])

        tc = nodes.new("ShaderNodeTexCoord"); tc.location = (-980, 60)
        # Centered normalized ellipsoid radius from Generated (0..1 -> -1..1)
        sub = nodes.new("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"; sub.inputs[1].default_value = (0.5, 0.5, 0.5)
        links.new(tc.outputs["Generated"], sub.inputs[0])
        sc = nodes.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs["Scale"].default_value = 2.0
        links.new(sub.outputs["Vector"], sc.inputs[0])
        ln = nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
        links.new(sc.outputs["Vector"], ln.inputs[0])
        rad_fade = map_range(nodes, links, ln.outputs["Value"], 0.45, 0.92, 1.0, 0.0, (-340, 180))
        rad_sm = math_node(nodes, links, "SMOOTH_MIN", rad_fade, 1.0)
        rad_sq = math_node(nodes, links, "POWER", rad_sm, 1.6, loc=(-140, 180))

        # Stretched crosswind 3D noise
        mp = nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = nscale_vec
        links.new(tc.outputs["Object"], mp.inputs["Vector"])
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.0
        noise.inputs["Detail"].default_value = 5.0
        noise.inputs["Roughness"].default_value = 0.62
        noise.inputs["Distortion"].default_value = 0.6
        links.new(mp.outputs["Vector"], noise.inputs["Vector"])
        n_val = map_range(nodes, links, noise.outputs["Fac"], 0.34, 0.78, 0.0, 1.0, (-340, -100))

        d = math_node(nodes, links, "MULTIPLY", math_node(nodes, links, "MULTIPLY", rad_sq, n_val), density, loc=(240, 20))
        links.new(d, pv.inputs["Density"])

        obj = make_box_obj(name, center, size, mat, atmo_col)
        set_ray_visibility(obj, camera=True, diffuse=True, glossy=True, transmission=True, volume_scatter=True, shadow=False)
        return obj

    b07_mist = build_mist_box(
        "R18 / B07 lip contact mist",
        "MX / R18 B07 Contact Mist",
        (-75.0, -384.0, 71.5),
        (44.0, 56.0, 11.0),
        0.011,
        (0.76, 0.86, 0.98, 1.0),
        0.50,
        (0.06, 0.14, 0.22),
    )
    tower_mist = build_mist_box(
        "R18 / Tower base mist",
        "MX / R18 Tower Base Mist",
        (0.0, 0.0, 96.0),
        (160.0, 160.0, 38.0),
        0.0042,
        (0.74, 0.85, 0.98, 1.0),
        0.48,
        (0.018, 0.032, 0.055),
    )

    # C. Remove redundant flat Cloud Shadow Gobo; rely on native 3D VDB 'Stormlight / Cloudbreak'
    gobo_name = "R18 / High cloud shadow gobo"
    old_gobo = bpy.data.objects.get(gobo_name)
    if old_gobo is not None:
        bpy.data.objects.remove(old_gobo, do_unlink=True)
    old_gobo_mat = bpy.data.materials.get("MX / R18 Cloud Shadow Gobo")
    if old_gobo_mat is not None and old_gobo_mat.users == 0:
        bpy.data.materials.remove(old_gobo_mat)

    print(f"[R18] Removed compositor Mist hack ({removed_comp}), restored RL.Image -> Glare.Image, and built B07/Tower contact mist boxes.")
    return ["MAT:rock_aerial_perspective", b07_mist.name, tower_mist.name]


# ---------------------------------------------------------------------------
# 4. Aircraft turbine & jet exhaust air-disturbance turbulence
# ---------------------------------------------------------------------------
def build_refract_turbulence_mat(name, ior, roughness, scale_vec, speed_axis, speed, detail, distortion, bump_strength, bump_dist, mix_gain):
    mat = get_or_create_mat(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    out = nodes.new("ShaderNodeOutputMaterial"); out.location = (980, 0)
    mix = nodes.new("ShaderNodeMixShader"); mix.location = (740, 0)
    trans = nodes.new("ShaderNodeBsdfTransparent"); trans.location = (460, 140)
    refr = nodes.new("ShaderNodeBsdfRefraction"); refr.location = (460, -120)
    refr.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    refr.inputs["Roughness"].default_value = roughness
    refr.inputs["IOR"].default_value = ior
    links.new(trans.outputs["BSDF"], mix.inputs[1])
    links.new(refr.outputs["BSDF"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])

    # Animated stretched noise -> Bump -> Refraction.Normal
    tc = nodes.new("ShaderNodeTexCoord"); tc.location = (-1040, -160)
    fr = add_frame_node(nodes, (-1040, -380))
    shift = math_node(nodes, links, "MULTIPLY", fr.outputs[0], speed, loc=(-840, -380))
    comb_off = nodes.new("ShaderNodeCombineXYZ"); comb_off.location = (-660, -380)
    if speed_axis == "X":
        links.new(shift, comb_off.inputs["X"])
    else:
        links.new(shift, comb_off.inputs["Z"])

    mp = nodes.new("ShaderNodeMapping"); mp.location = (-780, -160)
    mp.inputs["Scale"].default_value = scale_vec
    links.new(tc.outputs["Object"], mp.inputs["Vector"])

    vadd = nodes.new("ShaderNodeVectorMath"); vadd.operation = "ADD"; vadd.location = (-500, -200)
    links.new(mp.outputs["Vector"], vadd.inputs[0])
    links.new(comb_off.outputs["Vector"], vadd.inputs[1])

    # 2-stage domain-warped turbulence
    n1 = nodes.new("ShaderNodeTexNoise"); n1.location = (-300, -120)
    n1.inputs["Scale"].default_value = 0.85
    n1.inputs["Detail"].default_value = detail
    n1.inputs["Roughness"].default_value = 0.62
    n1.inputs["Distortion"].default_value = distortion
    links.new(vadd.outputs["Vector"], n1.inputs["Vector"])

    warp_scale = nodes.new("ShaderNodeVectorMath"); warp_scale.operation = "SCALE"; warp_scale.inputs["Scale"].default_value = 0.45
    warp_scale.location = (-120, -280)
    links.new(n1.outputs["Color"], warp_scale.inputs[0])
    vadd2 = nodes.new("ShaderNodeVectorMath"); vadd2.operation = "ADD"; vadd2.location = (60, -180)
    links.new(vadd.outputs["Vector"], vadd2.inputs[0])
    links.new(warp_scale.outputs["Vector"], vadd2.inputs[1])

    n2 = nodes.new("ShaderNodeTexNoise"); n2.location = (220, -200)
    n2.inputs["Scale"].default_value = 1.65
    n2.inputs["Detail"].default_value = 5.0
    n2.inputs["Roughness"].default_value = 0.65
    n2.inputs["Distortion"].default_value = distortion * 0.75
    links.new(vadd2.outputs["Vector"], n2.inputs["Vector"])

    bump = nodes.new("ShaderNodeBump"); bump.location = (280, -390)
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = bump_dist
    links.new(n2.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], refr.inputs["Normal"])

    # Soft front-face * axial * facing mask
    geo = nodes.new("ShaderNodeNewGeometry"); geo.location = (-780, 260)
    front_only = math_node(nodes, links, "SUBTRACT", 1.0, geo.outputs["Backfacing"], loc=(-520, 300))

    sep_uv = nodes.new("ShaderNodeSeparateXYZ"); sep_uv.location = (-780, 100)
    links.new(tc.outputs["UV"], sep_uv.inputs["Vector"])
    ax_in = map_range(nodes, links, sep_uv.outputs["X"], 0.0, 0.06, 0.0, 1.0, (-540, 140))
    ax_out = map_range(nodes, links, sep_uv.outputs["X"], 0.20, 0.96, 1.0, 0.0, (-540, 0))
    ax_env = math_node(nodes, links, "MULTIPLY", ax_in, ax_out, loc=(-320, 100))

    lw = nodes.new("ShaderNodeLayerWeight"); lw.location = (-540, 380)
    lw.inputs["Blend"].default_value = 0.5
    inv_f = math_node(nodes, links, "SUBTRACT", 1.0, lw.outputs["Facing"], loc=(-320, 380))
    edge_soft = math_node(nodes, links, "POWER", inv_f, 1.7, loc=(-140, 380))

    m1 = math_node(nodes, links, "MULTIPLY", front_only, ax_env, loc=(40, 220))
    m2 = math_node(nodes, links, "MULTIPLY", m1, edge_soft, loc=(240, 240))
    m3 = math_node(nodes, links, "MULTIPLY", m2, mix_gain, loc=(460, 280))
    links.new(m3, mix.inputs["Fac"])
    return mat


def build_jet_wake_volume_mat(name, length, r0, r1, density_peak, emission_peak):
    mat = get_or_create_mat(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    out = nodes.new("ShaderNodeOutputMaterial"); out.location = (1020, 0)
    pv = nodes.new("ShaderNodeVolumePrincipled"); pv.location = (740, 0)
    pv.inputs["Color"].default_value = (0.86, 0.93, 1.0, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.56
    pv.inputs["Density Attribute"].default_value = ""
    pv.inputs["Emission Color"].default_value = (0.55, 0.80, 1.0, 1.0)
    links.new(pv.outputs["Volume"], out.inputs["Surface" if False else "Volume"])

    tc = nodes.new("ShaderNodeTexCoord"); tc.location = (-1100, 80)
    sep = nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-900, 160)
    links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # t = clamp(-x / length, 0, 1)
    neg_x = math_node(nodes, links, "MULTIPLY", sep.outputs["X"], -1.0, loc=(-720, 280))
    t = map_range(nodes, links, neg_x, 0.0, length, 0.0, 1.0, (-540, 280))
    # r = sqrt(y^2 + z^2), r_max = r0 + (r1 - r0) * t
    yy = math_node(nodes, links, "MULTIPLY", sep.outputs["Y"], sep.outputs["Y"], loc=(-720, 120))
    zz = math_node(nodes, links, "MULTIPLY", sep.outputs["Z"], sep.outputs["Z"], loc=(-720, 0))
    rr = math_node(nodes, links, "SQRT", math_node(nodes, links, "ADD", yy, zz), loc=(-540, 60))
    r_max = math_node(nodes, links, "MULTIPLY_ADD", t, r1 - r0, r0, loc=(-360, 180))
    r_norm = math_node(nodes, links, "DIVIDE", rr, r_max, loc=(-180, 120))

    rad_lin = map_range(nodes, links, r_norm, 0.15, 0.92, 1.0, 0.0, (20, 160))
    rad_fade = math_node(nodes, links, "POWER", rad_lin, 2.0, loc=(140, 160))
    ax_in = map_range(nodes, links, t, 0.0, 0.04, 0.0, 1.0, (-180, 320))
    ax_out = map_range(nodes, links, t, 0.15, 0.96, 1.0, 0.0, (-180, 460))
    env = math_node(nodes, links, "MULTIPLY", rad_fade, math_node(nodes, links, "MULTIPLY", ax_in, ax_out), loc=(280, 240))

    # Animated distorted 3D turbulence
    fr = add_frame_node(nodes, (-1100, -240))
    shift = math_node(nodes, links, "MULTIPLY", fr.outputs[0], 2.4, loc=(-900, -240))
    comb = nodes.new("ShaderNodeCombineXYZ"); comb.location = (-720, -240)
    links.new(shift, comb.inputs["X"])
    vadd = nodes.new("ShaderNodeVectorMath"); vadd.operation = "ADD"; vadd.location = (-540, -180)
    links.new(tc.outputs["Object"], vadd.inputs[0])
    links.new(comb.outputs["Vector"], vadd.inputs[1])

    noise = nodes.new("ShaderNodeTexNoise"); noise.location = (-340, -180)
    noise.inputs["Scale"].default_value = 0.65
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.64
    noise.inputs["Distortion"].default_value = 2.0
    links.new(vadd.outputs["Vector"], noise.inputs["Vector"])
    n_val = map_range(nodes, links, noise.outputs["Fac"], 0.32, 0.75, 0.0, 1.0, (-100, -180))

    dens = math_node(nodes, links, "MULTIPLY", math_node(nodes, links, "MULTIPLY", env, n_val), density_peak, loc=(460, 140))
    links.new(dens, pv.inputs["Density"])

    # Mach shock-diamond emission core near nozzle (t < 0.28, r_norm < 0.58)
    em_ax = map_range(nodes, links, t, 0.0, 0.28, 1.0, 0.0, (20, -340))
    em_rad = map_range(nodes, links, r_norm, 0.0, 0.58, 1.0, 0.0, (20, -480))
    cos_arg = math_node(nodes, links, "MULTIPLY", sep.outputs["X"], 3.4, loc=(-340, -440))
    cos_v = math_node(nodes, links, "COSINE", cos_arg, loc=(-160, -440))
    diamonds = math_node(nodes, links, "POWER", math_node(nodes, links, "ABSOLUTE", cos_v), 4.0, loc=(20, -600))
    em_1 = math_node(nodes, links, "MULTIPLY", em_ax, em_rad, loc=(240, -380))
    em_2 = math_node(nodes, links, "MULTIPLY", em_1, math_node(nodes, links, "MULTIPLY_ADD", diamonds, 0.7, 0.3), loc=(420, -420))
    em_3 = math_node(nodes, links, "MULTIPLY", em_2, math_node(nodes, links, "MULTIPLY", math_node(nodes, links, "MULTIPLY_ADD", n_val, 0.6, 0.4), emission_peak), loc=(560, -340))
    links.new(em_3, pv.inputs["Emission Strength"])
    return mat


def build_shear_eddy_volume_mat(name, length, r0, r1, density_peak):
    mat = get_or_create_mat(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    out = nodes.new("ShaderNodeOutputMaterial"); out.location = (1080, 0)
    pv = nodes.new("ShaderNodeVolumePrincipled"); pv.location = (800, 0)
    pv.inputs["Color"].default_value = (0.84, 0.92, 1.0, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.66
    pv.inputs["Density Attribute"].default_value = ""
    pv.inputs["Emission Strength"].default_value = 0.0
    links.new(pv.outputs["Volume"], out.inputs["Volume"])

    tc = nodes.new("ShaderNodeTexCoord"); tc.location = (-1220, 80)
    sep = nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-1020, 160)
    links.new(tc.outputs["Object"], sep.inputs["Vector"])

    neg_x = math_node(nodes, links, "MULTIPLY", sep.outputs["X"], -1.0, loc=(-820, 280))
    t = map_range(nodes, links, neg_x, 0.0, length, 0.0, 1.0, (-640, 280))
    yy = math_node(nodes, links, "MULTIPLY", sep.outputs["Y"], sep.outputs["Y"], loc=(-820, 120))
    zz = math_node(nodes, links, "MULTIPLY", sep.outputs["Z"], sep.outputs["Z"], loc=(-820, 0))
    rr = math_node(nodes, links, "SQRT", math_node(nodes, links, "ADD", yy, zz), loc=(-640, 60))
    r_max = math_node(nodes, links, "MULTIPLY_ADD", t, r1 - r0, r0, loc=(-460, 180))
    r_norm = math_node(nodes, links, "DIVIDE", rr, r_max, loc=(-280, 120))

    rad_lin = map_range(nodes, links, r_norm, 0.10, 0.90, 1.0, 0.0, (-80, 160))
    rad_fade = math_node(nodes, links, "POWER", rad_lin, 2.2, loc=(80, 160))
    ax_in = map_range(nodes, links, t, 0.04, 0.14, 0.0, 1.0, (-280, 320))
    ax_out = map_range(nodes, links, t, 0.22, 0.94, 1.0, 0.0, (-280, 460))
    env = math_node(nodes, links, "MULTIPLY", rad_fade, math_node(nodes, links, "MULTIPLY", ax_in, ax_out), loc=(280, 240))

    # Animated 2-stage curl-distorted vortex eddies
    fr = add_frame_node(nodes, (-1220, -240))
    shift = math_node(nodes, links, "MULTIPLY", fr.outputs[0], 2.8, loc=(-1020, -240))
    comb = nodes.new("ShaderNodeCombineXYZ"); comb.location = (-840, -240)
    links.new(shift, comb.inputs["X"])
    vadd = nodes.new("ShaderNodeVectorMath"); vadd.operation = "ADD"; vadd.location = (-660, -180)
    links.new(tc.outputs["Object"], vadd.inputs[0])
    links.new(comb.outputs["Vector"], vadd.inputs[1])

    n1 = nodes.new("ShaderNodeTexNoise"); n1.location = (-460, -180)
    n1.inputs["Scale"].default_value = 0.36
    n1.inputs["Detail"].default_value = 5.0
    n1.inputs["Roughness"].default_value = 0.62
    n1.inputs["Distortion"].default_value = 2.6
    links.new(vadd.outputs["Vector"], n1.inputs["Vector"])

    warp_sc = nodes.new("ShaderNodeVectorMath"); warp_sc.operation = "SCALE"; warp_sc.inputs["Scale"].default_value = 0.55
    warp_sc.location = (-260, -320)
    links.new(n1.outputs["Color"], warp_sc.inputs[0])
    vadd2 = nodes.new("ShaderNodeVectorMath"); vadd2.operation = "ADD"; vadd2.location = (-100, -220)
    links.new(vadd.outputs["Vector"], vadd2.inputs[0])
    links.new(warp_sc.outputs["Vector"], vadd2.inputs[1])

    n2 = nodes.new("ShaderNodeTexNoise"); n2.location = (80, -220)
    n2.inputs["Scale"].default_value = 0.72
    n2.inputs["Detail"].default_value = 6.0
    n2.inputs["Roughness"].default_value = 0.65
    n2.inputs["Distortion"].default_value = 2.6
    links.new(vadd2.outputs["Vector"], n2.inputs["Vector"])

    n_val = map_range(nodes, links, n2.outputs["Fac"], 0.34, 0.78, 0.0, 1.0, (280, -180))
    dens = math_node(nodes, links, "MULTIPLY", math_node(nodes, links, "MULTIPLY", env, n_val), density_peak, loc=(540, 100))
    links.new(dens, pv.inputs["Density"])
    return mat


def build_rotor_vortex_volume_mat(name, length, r0, r1, density_peak):
    mat = get_or_create_mat(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    out = nodes.new("ShaderNodeOutputMaterial"); out.location = (1020, 0)
    pv = nodes.new("ShaderNodeVolumePrincipled"); pv.location = (740, 0)
    pv.inputs["Color"].default_value = (0.82, 0.91, 1.0, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.56
    pv.inputs["Density Attribute"].default_value = ""
    links.new(pv.outputs["Volume"], out.inputs["Volume"])

    tc = nodes.new("ShaderNodeTexCoord"); tc.location = (-1100, 80)
    sep = nodes.new("ShaderNodeSeparateXYZ"); sep.location = (-900, 160)
    links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # t = clamp(-z / length, 0, 1)
    neg_z = math_node(nodes, links, "MULTIPLY", sep.outputs["Z"], -1.0, loc=(-720, 280))
    t = map_range(nodes, links, neg_z, 0.0, length, 0.0, 1.0, (-540, 280))
    xx = math_node(nodes, links, "MULTIPLY", sep.outputs["X"], sep.outputs["X"], loc=(-720, 120))
    yy = math_node(nodes, links, "MULTIPLY", sep.outputs["Y"], sep.outputs["Y"], loc=(-720, 0))
    rr = math_node(nodes, links, "SQRT", math_node(nodes, links, "ADD", xx, yy), loc=(-540, 60))
    r_max = math_node(nodes, links, "MULTIPLY_ADD", t, r1 - r0, r0, loc=(-360, 180))
    r_norm = math_node(nodes, links, "DIVIDE", rr, r_max, loc=(-180, 120))

    # Annular blade-tip shear perimeter strongest in r_norm 0.45..0.94 with smooth squared outer fade
    outer_lin = map_range(nodes, links, r_norm, 0.55, 0.94, 1.0, 0.0, (20, 160))
    outer_fade = math_node(nodes, links, "POWER", outer_lin, 2.0, loc=(130, 160))
    inner_boost = map_range(nodes, links, r_norm, 0.05, 0.52, 0.35, 1.0, (20, 20))
    rad_env = math_node(nodes, links, "MULTIPLY", outer_fade, inner_boost, loc=(240, 100))

    ax_in = map_range(nodes, links, t, 0.0, 0.08, 0.0, 1.0, (-180, 320))
    ax_out = map_range(nodes, links, t, 0.25, 0.96, 1.0, 0.0, (-180, 460))
    env = math_node(nodes, links, "MULTIPLY", rad_env, math_node(nodes, links, "MULTIPLY", ax_in, ax_out), loc=(380, 200))

    # Animated helical swirling 3D noise
    fr = add_frame_node(nodes, (-1100, -240))
    shift = math_node(nodes, links, "MULTIPLY", fr.outputs[0], 2.5, loc=(-900, -240))
    comb = nodes.new("ShaderNodeCombineXYZ"); comb.location = (-720, -240)
    links.new(shift, comb.inputs["Z"])
    vadd = nodes.new("ShaderNodeVectorMath"); vadd.operation = "ADD"; vadd.location = (-540, -180)
    links.new(tc.outputs["Object"], vadd.inputs[0])
    links.new(comb.outputs["Vector"], vadd.inputs[1])

    noise = nodes.new("ShaderNodeTexNoise"); noise.location = (-340, -180)
    noise.inputs["Scale"].default_value = 0.42
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.65
    noise.inputs["Distortion"].default_value = 2.2
    links.new(vadd.outputs["Vector"], noise.inputs["Vector"])
    n_val = map_range(nodes, links, noise.outputs["Fac"], 0.30, 0.74, 0.0, 1.0, (-100, -180))

    dens = math_node(nodes, links, "MULTIPLY", math_node(nodes, links, "MULTIPLY", env, n_val), density_peak, loc=(540, 80))
    links.new(dens, pv.inputs["Density"])
    return mat


def build_ground_wash_ring_mat(name, density_peak):
    mat = get_or_create_mat(name)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    out = nodes.new("ShaderNodeOutputMaterial"); out.location = (960, 0)
    pv = nodes.new("ShaderNodeVolumePrincipled"); pv.location = (680, 0)
    pv.inputs["Color"].default_value = (0.82, 0.90, 0.99, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.52
    pv.inputs["Density Attribute"].default_value = ""
    links.new(pv.outputs["Volume"], out.inputs["Volume"])

    tc = nodes.new("ShaderNodeTexCoord"); tc.location = (-1040, 80)
    sub = nodes.new("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"; sub.inputs[1].default_value = (0.5, 0.5, 0.5)
    links.new(tc.outputs["Generated"], sub.inputs[0])
    sc = nodes.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs["Scale"].default_value = 2.0
    links.new(sub.outputs["Vector"], sc.inputs[0])
    ln = nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    links.new(sc.outputs["Vector"], ln.inputs[0])

    # Ellipsoidal annular blowout ring with smooth squared outer fade
    outer_lin = map_range(nodes, links, ln.outputs["Value"], 0.42, 0.90, 1.0, 0.0, (-340, 200))
    outer = math_node(nodes, links, "POWER", outer_lin, 2.0, loc=(-220, 200))
    hollow = map_range(nodes, links, ln.outputs["Value"], 0.08, 0.42, 0.35, 1.0, (-340, 40))
    env = math_node(nodes, links, "MULTIPLY", outer, hollow, loc=(-100, 120))

    fr = add_frame_node(nodes, (-1040, -240))
    shift = math_node(nodes, links, "MULTIPLY", fr.outputs[0], 1.8, loc=(-840, -240))
    comb = nodes.new("ShaderNodeCombineXYZ"); comb.location = (-660, -240)
    links.new(shift, comb.inputs["X"])
    mp = nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.14, 0.09, 0.45)
    links.new(tc.outputs["Object"], mp.inputs["Vector"])
    vadd = nodes.new("ShaderNodeVectorMath"); vadd.operation = "ADD"; vadd.location = (-480, -200)
    links.new(mp.outputs["Vector"], vadd.inputs[0])
    links.new(comb.outputs["Vector"], vadd.inputs[1])

    noise = nodes.new("ShaderNodeTexNoise"); noise.location = (-280, -200)
    noise.inputs["Scale"].default_value = 1.15
    noise.inputs["Detail"].default_value = 5.5
    noise.inputs["Roughness"].default_value = 0.64
    noise.inputs["Distortion"].default_value = 2.0
    links.new(vadd.outputs["Vector"], noise.inputs["Vector"])
    n_val = map_range(nodes, links, noise.outputs["Fac"], 0.32, 0.76, 0.0, 1.0, (-40, -200))

    d = math_node(nodes, links, "MULTIPLY", math_node(nodes, links, "MULTIPLY", env, n_val), density_peak, loc=(380, 40))
    links.new(d, pv.inputs["Density"])
    return mat


def upgrade_aircraft_ice_crystals():
    mat = bpy.data.materials.get("Aircraft ice crystals")
    if mat is None or not mat.node_tree:
        return False
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    noise = next((n for n in nodes if n.type == "TEX_NOISE"), None)
    em = next((n for n in nodes if n.type == "EMISSION"), None)
    if noise:
        noise.inputs["Scale"].default_value = 0.26
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Distortion"].default_value = 1.8
        # Wire animated frame shift into noise vector if not already done
        if not any(n.name == "R18_TrailFrame" for n in nodes):
            fr = add_frame_node(nodes, (-780, -220))
            fr.name = "R18_TrailFrame"
            shift = math_node(nodes, links, "MULTIPLY", fr.outputs[0], 1.4, loc=(-600, -220))
            comb = nodes.new("ShaderNodeCombineXYZ"); comb.name = "R18_TrailShift"; comb.location = (-420, -220)
            links.new(shift, comb.inputs["X"])
            src_sock = noise.inputs["Vector"].links[0].from_socket if noise.inputs["Vector"].is_linked else None
            if src_sock is not None:
                vadd = nodes.new("ShaderNodeVectorMath"); vadd.name = "R18_TrailAdd"; vadd.operation = "ADD"; vadd.location = (-220, -120)
                links.new(src_sock, vadd.inputs[0])
                links.new(comb.outputs["Vector"], vadd.inputs[1])
                links.new(vadd.outputs["Vector"], noise.inputs["Vector"])
    feather_updated = []
    target_pow = nodes.get("Math.003")
    if target_pow is not None and target_pow.type == "MATH" and target_pow.operation == "POWER":
        pow_nodes = [target_pow]
    else:
        pow_nodes = [n for n in nodes if n.type == "MATH" and n.operation == "POWER"]
    for pn in pow_nodes:
        old_exp = float(pn.inputs[1].default_value)
        pn.inputs[1].default_value = 2.8
        feather_updated.append(f"{pn.name}:{old_exp:.3f}->2.8")
    if em:
        em.inputs["Strength"].default_value = 0.24
    print(f"[R18] Upgraded 'Aircraft ice crystals' with curl distortion, animation, softer emission (0.24), edge feather {feather_updated}.")
    return True


def build_aircraft_turbulence(turb_col):
    # Explicitly remove stale Refraction BSDF cones & unused materials so zero surface refraction cuts Mist/volume stack
    removed_refract = []
    for o in list(bpy.data.objects):
        if o.name.startswith(("Kestrel_R18_HeatDistort_", "Atlas_R18_DownwashRefract_")) or o.name == "Tern_R18_JetHeat":
            removed_refract.append(o.name)
            bpy.data.objects.remove(o, do_unlink=True)
    for m_name in ("MX / R18 Jet Heat Turbulence", "MX / R18 Turbine Downwash Turbulence"):
        m_old = bpy.data.materials.get(m_name)
        if m_old is not None and m_old.users == 0:
            bpy.data.materials.remove(m_old)
    if removed_refract:
        print(f"[R18] Removed {len(removed_refract)} legacy Refraction BSDF cones: {removed_refract}")

    created = []
    # Shared pure-volumetric materials (zero Refraction BSDF)
    m_kestrel_wake = build_jet_wake_volume_mat("MX / R18 Jet Turbulent Wake", 22.4, 1.25, 3.20, 0.078, 1.25)
    m_kestrel_eddy = build_shear_eddy_volume_mat("MX / R18 Jet Shear Eddy", 26.0, 1.45, 4.20, 0.038)
    m_tern_wake = build_jet_wake_volume_mat("MX / R18 Tern Jet Wake", 16.0, 0.60, 1.80, 0.052, 0.95)
    m_tern_eddy = build_shear_eddy_volume_mat("MX / R18 Tern Shear Eddy", 18.5, 0.75, 2.30, 0.022)
    m_atlas_vortex = build_rotor_vortex_volume_mat("MX / R18 Turbine Vortex Mist", 10.2, 3.60, 5.60, 0.056)
    m_ground_ring = build_ground_wash_ring_mat("MX / R18 Ground Wash Ring", 0.036)

    # A. Kestrel 0, 1, 2
    for k in (0, 1, 2):
        root = bpy.data.objects.get(f"Kestrel.{k}")
        if root is None:
            continue
        for s in (-1, 1):
            wp = make_tapered_cone_obj(
                f"Kestrel_R18_JetPlume_{k}_{s}",
                "-X", 22.4, 1.25, 3.20, 28, 12, m_kestrel_wake, turb_col,
                parent=root, loc=(-11.60, s * 6.16, -0.35), closed=True,
            )
            set_ray_visibility(wp, camera=True, diffuse=True, glossy=True, transmission=True, volume_scatter=True, shadow=False)
            created.append(wp.name)

            se = make_tapered_cone_obj(
                f"Kestrel_R18_ShearEddy_{k}_{s}",
                "-X", 26.0, 1.45, 4.20, 28, 14, m_kestrel_eddy, turb_col,
                parent=root, loc=(-11.55, s * 6.16, -0.35), closed=True,
            )
            set_ray_visibility(se, camera=True, diffuse=True, glossy=True, transmission=True, volume_scatter=True, shadow=False)
            created.append(se.name)

    # B. Atlas twin tilt-ducted fans (34 deg around Y -> thrust along local -Z of Quaternion(Y, 34 deg))
    atlas = bpy.data.objects.get("Atlas")
    if atlas is not None:
        q_tilt = Quaternion((0.0, 1.0, 0.0), math.radians(34.0))
        thrust_dir = (q_tilt @ Vector((0.0, 0.0, -1.0))).normalized()
        for s in (-1, 1):
            exit_pos = Vector((-1.60, s * 11.53, 2.21)) + thrust_dir * 0.65
            vc = make_tapered_cone_obj(
                f"Atlas_R18_DownwashVortex_{s}",
                "-Z", 10.2, 3.60, 5.60, 32, 12, m_atlas_vortex, turb_col,
                parent=atlas, loc=exit_pos + thrust_dir * 0.30, rot_quat=q_tilt, closed=True,
            )
            set_ray_visibility(vc, camera=True, diffuse=True, glossy=True, transmission=True, volume_scatter=True, shadow=False)
            created.append(vc.name)

        gw = make_box_obj("Atlas_R18_GroundWashRing", (-5.2, 0.0, -7.25), (16.0, 34.0, 2.6), m_ground_ring, turb_col, parent=atlas)
        set_ray_visibility(gw, camera=True, diffuse=True, glossy=True, transmission=True, volume_scatter=True, shadow=False)
        created.append(gw.name)

    # C. Tern survey jet
    tern = bpy.data.objects.get("Tern")
    if tern is not None:
        tp = make_tapered_cone_obj(
            "Tern_R18_JetPlume",
            "-X", 16.0, 0.60, 1.80, 24, 10, m_tern_wake, turb_col,
            parent=tern, loc=(-7.65, 0.0, 0.35), closed=True,
        )
        set_ray_visibility(tp, camera=True, diffuse=True, glossy=True, transmission=True, volume_scatter=True, shadow=False)
        created.append(tp.name)

        te = make_tapered_cone_obj(
            "Tern_R18_ShearEddy",
            "-X", 18.5, 0.75, 2.30, 24, 12, m_tern_eddy, turb_col,
            parent=tern, loc=(-7.65, 0.0, 0.35), closed=True,
        )
        set_ray_visibility(te, camera=True, diffuse=True, glossy=True, transmission=True, volume_scatter=True, shadow=False)
        created.append(te.name)

    upgrade_aircraft_ice_crystals()
    print(f"[R18] Built {len(created)} pure-volumetric turbine/jet turbulence & wake objects (0 refraction cones).")
    return created


def main():
    scene = bpy.context.scene
    atmo_col = get_or_create_collection("R18 / Atmosphere")
    turb_col = get_or_create_collection("R18 / Aircraft Turbulence")

    vdb_report = relink_vdbs()
    part_report = cleanup_particles()
    mod_report = modulate_vdb_materials()
    sky_report = upgrade_world_sky()
    rock_report = upgrade_rock_aerial_perspective()
    atmo_objs = build_aerial_perspective_and_mist(atmo_col)
    turb_objs = build_aircraft_turbulence(turb_col)

    # Restore Cycles volume integrator fidelity (matches R16 step rate/max steps, 4 bounces for luminous clouds)
    cyc = scene.cycles
    cyc.volume_bounces = 4
    cyc.volume_step_rate = 1.25
    cyc.volume_max_steps = 1536
    cyc.transmission_bounces = 10
    cyc.max_bounces = 14

    # Assert zero R15/R16 broken Atlas objects present
    def is_freight(o):
        c = o
        while c is not None:
            if c.name.startswith("Atlas_Freight"):
                return True
            c = c.parent
        return False

    rem_bad = [o.name for o in bpy.data.objects if not is_freight(o) and o.name.startswith(REMOVE_PREFIXES_CHECK)]
    assert len(rem_bad) == 0, f"Unexpected broken Atlas objects: {rem_bad}"

    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    OUT_AUDIT.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND), compress=True)
    print(f"[R18] Saved: {OUT_BLEND} ({OUT_BLEND.stat().st_size} bytes)")

    audit = {
        "round": "18.1",
        "blender_version": bpy.app.version_string,
        "source_blend": r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s\MX_assets_r17_p0fix.blend",
        "output_blend": str(OUT_BLEND),
        "output_blend_bytes": OUT_BLEND.stat().st_size,
        "volumes_total": len(vdb_report),
        "volumes_loaded": sum(1 for v in vdb_report if "density" in v["grids"]),
        "volumes": vdb_report,
        "particles_cleaned": part_report,
        "vdb_materials_modulated": mod_report,
        "world_sky": sky_report,
        "rock_aerial_perspective": rock_report,
        "atmosphere_objects": atmo_objs,
        "turbulence_objects": turb_objs,
        "remaining_bad_atlas_objects": rem_bad,
        "cycles": {
            "volume_bounces": cyc.volume_bounces,
            "volume_step_rate": round(float(cyc.volume_step_rate), 3),
            "volume_max_steps": cyc.volume_max_steps,
            "transmission_bounces": cyc.transmission_bounces,
            "max_bounces": cyc.max_bounces,
        },
    }
    OUT_AUDIT.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[R18] Audit written: {OUT_AUDIT}")


if __name__ == "__main__":
    main()
