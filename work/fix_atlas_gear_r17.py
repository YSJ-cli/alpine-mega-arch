"""R17 P0 Fix: remove broken R14/R15 Atlas outrigger landing gear and detail the 4 real sponson gears.

Run headless in Blender 5.3.1:
  blender -b --factory-startup --python-exit-code 9 \
    outputs/Alpine_Transit_30s/MX_assets_r16.blend \
    -P work/fix_atlas_gear_r17.py
"""
import json
import math
import os
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT_BLEND = Path(r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s\MX_assets_r17_p0fix.blend")
OUT_DIR = Path(r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s\angles_r17")
OUT_PNG = OUT_DIR / "angle05_b07_dock_r17.png"
OUT_JPG = OUT_DIR / "angle05_b07_dock_r17.jpg"
OUT_JSON = OUT_DIR / "angle05_b07_dock_r17.json"

REMOVE_PREFIXES = (
    # Item 1: Broken R14/R15 outrigger landing gear & orphaned floor pads
    "Atlas R15 ",
    "Atlas landing gear strut",
    "Atlas landing hub",
    "Atlas landing wheel",
    "Atlas machined wheel rim",
    "Atlas wheel lug",
    "Atlas parked contact pad",
    "Atlas compressed frost mark",
    # Item 2: Wrong-axis floating & fan-rotor-slicing hardware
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

CORE_ATLAS_KEEP = (
    "Atlas / main pressure shell",
    "Atlas / wraparound cockpit",
    "Atlas / dorsal spine",
    "Atlas / side sponson",
    "Atlas / side sponson.001",
    "Airfoil",
    "Airfoil.003",
    "Duct / bellmouth",
    "Duct / bellmouth.001",
    "Atlas • turbine -1",
    "Atlas • turbine 1",
)

BEVEL_PROTOTYPES = (
    "MX / Steel / Zinc and blasted steel / Profile / ('box', 'ash'.022",
    "Profile / ('box', 'bright', (2, 2, 0.5), 0.1)",
    "MX / Steel / Weathering plate / Profile / ('box', 'stee.015",
    "Profile / ('box', 'rust', (2, 1, 1), 0.123)",
)

def is_under_freight(obj):
    cur = obj
    while cur is not None:
        if cur.name == "Atlas_Freight" or cur.name.startswith("Atlas_Freight"):
            return True
        cur = cur.parent
    return False

def should_remove(obj):
    if is_under_freight(obj):
        return False
    return obj.name.startswith(REMOVE_PREFIXES)

def set_smooth(mesh, smooth=True):
    for p in mesh.polygons:
        p.use_smooth = smooth

def create_mesh_obj(name, bm, material, parent, collections, smooth=True):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh, smooth)
    if material is not None:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    for col in collections:
        col.objects.link(obj)
    obj.parent = parent
    obj.matrix_parent_inverse = Matrix.Identity(4)
    return obj

def cylinder_between(name, p0, p1, radius, segments, material, parent, collections, cap_ends=True):
    vec = p1 - p0
    length = vec.length
    if length < 1e-6:
        raise ValueError(f"Zero-length cylinder {name}")
    mid = (p0 + p1) * 0.5
    rot = Vector((0.0, 0.0, 1.0)).rotation_difference(vec.normalized()).to_matrix().to_4x4()
    xform = Matrix.Translation(mid) @ rot
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=length,
        matrix=xform,
    )
    return create_mesh_obj(name, bm, material, parent, collections, smooth=True)

def beveled_box(name, center, size, bevel_width, material, parent, collections):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    scale_m = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ scale_m, verts=bm.verts)
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges),
        offset=bevel_width,
        segments=2,
        affect="EDGES",
        clamp_overlap=True,
    )
    return create_mesh_obj(name, bm, material, parent, collections, smooth=True)

def hollow_ring(name, center, axis_vec, r_outer, r_inner, depth, segments, material, parent, collections):
    bm = bmesh.new()
    half = depth * 0.5
    rings = []
    for z, r in ((-half, r_outer), (half, r_outer), (half, r_inner), (-half, r_inner)):
        verts = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            verts.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(verts)
    bm.verts.ensure_lookup_table()
    n_rings = len(rings)
    for ri in range(n_rings):
        r0 = rings[ri]
        r1 = rings[(ri + 1) % n_rings]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    rot = Vector((0.0, 0.0, 1.0)).rotation_difference(axis_vec.normalized()).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_obj(name, bm, material, parent, collections, smooth=True)

def configure_cycles_gpu(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences
    cprefs = prefs.addons["cycles"].preferences
    selected_backend = None
    enabled_devices = []
    for backend in ("OPTIX", "CUDA"):
        try:
            cprefs.compute_device_type = backend
            cprefs.get_devices()
            gpus = [d for d in cprefs.devices if d.type == backend]
            if not gpus:
                gpus = [d for d in cprefs.devices if d.type not in ("CPU",)]
            if gpus:
                for d in cprefs.devices:
                    d.use = (d in gpus)
                selected_backend = backend
                enabled_devices = [f"{d.name} ({d.type})" for d in gpus]
                break
        except Exception as exc:
            print(f"[GPU] Backend {backend} failed: {exc}")
    if not selected_backend:
        raise RuntimeError("No NVIDIA GPU backend (OPTIX/CUDA) available for Cycles.")
    scene.cycles.device = "GPU"
    return selected_backend, enabled_devices


def _mix_rgba(nodes, links, fac_socket, col_a, col_b, loc=(0, 0)):
    n = nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.clamp_factor = True
    n.location = loc
    rgba_ins = [s for s in n.inputs if s.type == "RGBA"]
    rgba_outs = [s for s in n.outputs if s.type == "RGBA"]
    fac_in = next(s for s in n.inputs if s.type == "VALUE")
    if isinstance(col_a, tuple):
        rgba_ins[0].default_value = col_a
    else:
        links.new(col_a, rgba_ins[0])
    if isinstance(col_b, tuple):
        rgba_ins[1].default_value = col_b
    else:
        links.new(col_b, rgba_ins[1])
    if isinstance(fac_socket, (int, float)):
        fac_in.default_value = fac_socket
    else:
        links.new(fac_socket, fac_in)
    return rgba_outs[0]


def _map_range(nodes, links, val_socket, fmin, fmax, tmin, tmax, loc=(0, 0)):
    n = nodes.new("ShaderNodeMapRange")
    n.clamp = True
    n.location = loc
    n.inputs["From Min"].default_value = fmin
    n.inputs["From Max"].default_value = fmax
    n.inputs["To Min"].default_value = tmin
    n.inputs["To Max"].default_value = tmax
    links.new(val_socket, n.inputs["Value"])
    return n.outputs["Result"]


def build_b07_hangar_deck_material():
    name = "MX / B07 hangar deck"
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (950, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (620, 0)
    bsdf.inputs["Specular IOR Level"].default_value = 0.5
    bsdf.inputs["Coat Roughness"].default_value = 0.14
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    geo = nodes.new("ShaderNodeNewGeometry")
    geo.location = (-1000, 120)
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-800, 260)
    links.new(geo.outputs["Position"], sep.inputs["Vector"])

    # 4.0 m x 4.0 m modular slab expansion-joint grid using PINGPONG (period 4.0)
    pp_x = nodes.new("ShaderNodeMath")
    pp_x.operation = "PINGPONG"
    pp_x.inputs[1].default_value = 2.0
    pp_x.location = (-600, 380)
    links.new(sep.outputs["X"], pp_x.inputs[0])

    pp_y = nodes.new("ShaderNodeMath")
    pp_y.operation = "PINGPONG"
    pp_y.inputs[1].default_value = 2.0
    pp_y.location = (-600, 220)
    links.new(sep.outputs["Y"], pp_y.inputs[0])

    gx = _map_range(nodes, links, pp_x.outputs["Value"], 0.0, 0.065, 1.0, 0.0, (-420, 380))
    gy = _map_range(nodes, links, pp_y.outputs["Value"], 0.0, 0.065, 1.0, 0.0, (-420, 220))
    joint_mask = nodes.new("ShaderNodeMath")
    joint_mask.operation = "MAXIMUM"
    joint_mask.location = (-230, 300)
    links.new(gx, joint_mask.inputs[0])
    links.new(gy, joint_mask.inputs[1])

    # Subtle oil/wear darkening band along center landing axis (y = -384)
    y_shift = nodes.new("ShaderNodeMath")
    y_shift.operation = "ADD"
    y_shift.inputs[1].default_value = 384.0
    y_shift.location = (-600, 60)
    links.new(sep.outputs["Y"], y_shift.inputs[0])
    y_abs = nodes.new("ShaderNodeMath")
    y_abs.operation = "ABSOLUTE"
    y_abs.location = (-420, 60)
    links.new(y_shift.outputs["Value"], y_abs.inputs[0])
    track_mask = _map_range(nodes, links, y_abs.outputs["Value"], 2.0, 10.5, 1.0, 0.0, (-230, 60))

    # Multi-scale world-space noise
    n_macro = nodes.new("ShaderNodeTexNoise")
    n_macro.location = (-600, -140)
    n_macro.inputs["Scale"].default_value = 0.16
    n_macro.inputs["Detail"].default_value = 8.0
    n_macro.inputs["Roughness"].default_value = 0.64
    links.new(geo.outputs["Position"], n_macro.inputs["Vector"])

    n_med = nodes.new("ShaderNodeTexNoise")
    n_med.location = (-600, -360)
    n_med.inputs["Scale"].default_value = 1.45
    n_med.inputs["Detail"].default_value = 6.0
    n_med.inputs["Roughness"].default_value = 0.60
    links.new(geo.outputs["Position"], n_med.inputs["Vector"])

    n_micro = nodes.new("ShaderNodeTexNoise")
    n_micro.location = (-600, -580)
    n_micro.inputs["Scale"].default_value = 12.0
    n_micro.inputs["Detail"].default_value = 6.0
    n_micro.inputs["Roughness"].default_value = 0.68
    links.new(geo.outputs["Position"], n_micro.inputs["Vector"])

    # Combine macro + med noise for surface breakup
    n_mix = nodes.new("ShaderNodeMath")
    n_mix.operation = "MULTIPLY_ADD"
    n_mix.inputs[1].default_value = 0.65
    n_mix.location = (-360, -240)
    links.new(n_macro.outputs["Fac"], n_mix.inputs[0])
    n_med_scaled = nodes.new("ShaderNodeMath")
    n_med_scaled.operation = "MULTIPLY"
    n_med_scaled.inputs[1].default_value = 0.35
    n_med_scaled.location = (-430, -360)
    links.new(n_med.outputs["Fac"], n_med_scaled.inputs[0])
    links.new(n_med_scaled.outputs["Value"], n_mix.inputs[2])

    # Base Color: weathered dark-slate concrete/steel (#1d2127..#2b3038 linear)
    c_base = _mix_rgba(nodes, links, n_mix.outputs["Value"], (0.012, 0.015, 0.020, 1.0), (0.024, 0.029, 0.038, 1.0), (-120, -40))
    # Subtle warm oil/grime along central track
    track_grime_fac = nodes.new("ShaderNodeMath")
    track_grime_fac.operation = "MULTIPLY"
    track_grime_fac.location = (-40, 80)
    links.new(track_mask, track_grime_fac.inputs[0])
    links.new(_map_range(nodes, links, n_med.outputs["Fac"], 0.32, 0.72, 0.0, 0.45, (-230, -100)), track_grime_fac.inputs[1])
    c_track = _mix_rgba(nodes, links, track_grime_fac.outputs["Value"], c_base, (0.011, 0.010, 0.009, 1.0), (140, 20))
    # Darken inside slab expansion joints
    c_final = _mix_rgba(nodes, links, joint_mask.outputs["Value"], c_track, (0.006, 0.007, 0.009, 1.0), (340, 60))
    links.new(c_final, bsdf.inputs["Base Color"])

    # Metallic: 0.22..0.38 on slabs, 0.08 in joints
    met_slab = _map_range(nodes, links, n_mix.outputs["Value"], 0.25, 0.75, 0.22, 0.38, (100, -160))
    met_mix = nodes.new("ShaderNodeMapRange")
    met_mix.clamp = True
    met_mix.location = (340, -160)
    met_mix.inputs["From Min"].default_value = 0.0
    met_mix.inputs["From Max"].default_value = 1.0
    links.new(joint_mask.outputs["Value"], met_mix.inputs["Value"])
    links.new(met_slab, met_mix.inputs["To Min"])
    met_mix.inputs["To Max"].default_value = 0.08
    links.new(met_mix.outputs["Result"], bsdf.inputs["Metallic"])

    # Roughness: 0.26..0.72 damp-to-matte, 0.85 in joints
    rgh_raw = nodes.new("ShaderNodeMath")
    rgh_raw.operation = "MULTIPLY_ADD"
    rgh_raw.inputs[1].default_value = 0.78
    rgh_raw.location = (-120, -290)
    links.new(n_mix.outputs["Value"], rgh_raw.inputs[0])
    micro_rgh = nodes.new("ShaderNodeMath")
    micro_rgh.operation = "MULTIPLY"
    micro_rgh.inputs[1].default_value = 0.22
    micro_rgh.location = (-360, -520)
    links.new(n_micro.outputs["Fac"], micro_rgh.inputs[0])
    links.new(micro_rgh.outputs["Value"], rgh_raw.inputs[2])
    rgh_slab = _map_range(nodes, links, rgh_raw.outputs["Value"], 0.24, 0.76, 0.26, 0.72, (100, -320))
    rgh_mix = nodes.new("ShaderNodeMapRange")
    rgh_mix.clamp = True
    rgh_mix.location = (340, -320)
    links.new(joint_mask.outputs["Value"], rgh_mix.inputs["Value"])
    links.new(rgh_slab, rgh_mix.inputs["To Min"])
    rgh_mix.inputs["To Max"].default_value = 0.85
    links.new(rgh_mix.outputs["Result"], bsdf.inputs["Roughness"])

    # Scattered damp clearcoat patches (0.0..0.22)
    coat = _map_range(nodes, links, n_macro.outputs["Fac"], 0.56, 0.74, 0.0, 0.22, (340, -480))
    links.new(coat, bsdf.inputs["Coat Weight"])

    # Bump: expansion-joint grooves + subtle micro-grit
    h_joint = nodes.new("ShaderNodeMath")
    h_joint.operation = "MULTIPLY"
    h_joint.inputs[1].default_value = -0.65
    h_joint.location = (60, -540)
    links.new(joint_mask.outputs["Value"], h_joint.inputs[0])
    h_grit = nodes.new("ShaderNodeMath")
    h_grit.operation = "MULTIPLY"
    h_grit.inputs[1].default_value = 0.35
    h_grit.location = (60, -670)
    links.new(n_micro.outputs["Fac"], h_grit.inputs[0])
    h_sum = nodes.new("ShaderNodeMath")
    h_sum.operation = "ADD"
    h_sum.location = (230, -600)
    links.new(h_joint.outputs["Value"], h_sum.inputs[0])
    links.new(h_grit.outputs["Value"], h_sum.inputs[1])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (420, -600)
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.03
    links.new(h_sum.outputs["Value"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def refine_thawed_wet_deck_material():
    mat = bpy.data.materials.get("MX / thawed wet deck")
    if mat is None:
        return False
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (550, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (240, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    bsdf.inputs["Coat Weight"].default_value = 0.65
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    geo = nodes.new("ShaderNodeNewGeometry")
    geo.location = (-550, 0)
    n1 = nodes.new("ShaderNodeTexNoise")
    n1.location = (-340, 120)
    n1.inputs["Scale"].default_value = 1.8
    n1.inputs["Detail"].default_value = 6.0
    n1.inputs["Roughness"].default_value = 0.58
    links.new(geo.outputs["Position"], n1.inputs["Vector"])

    n2 = nodes.new("ShaderNodeTexNoise")
    n2.location = (-340, -140)
    n2.inputs["Scale"].default_value = 9.0
    n2.inputs["Detail"].default_value = 5.0
    links.new(geo.outputs["Position"], n2.inputs["Vector"])

    col = _mix_rgba(nodes, links, n1.outputs["Fac"], (0.008, 0.010, 0.014, 1.0), (0.017, 0.021, 0.027, 1.0), (-60, 160))
    links.new(col, bsdf.inputs["Base Color"])
    rgh = _map_range(nodes, links, n1.outputs["Fac"], 0.25, 0.78, 0.10, 0.22, (-60, -20))
    links.new(rgh, bsdf.inputs["Roughness"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (-20, -200)
    bump.inputs["Strength"].default_value = 0.05
    bump.inputs["Distance"].default_value = 0.015
    links.new(n2.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return True

def main():
    scene = bpy.context.scene
    atlas = bpy.data.objects.get("Atlas")
    if atlas is None:
        raise RuntimeError("Atlas root object not found.")
    shell = bpy.data.objects.get("Atlas / main pressure shell")
    if shell is None:
        raise RuntimeError("Atlas / main pressure shell not found.")
    target_cols = list(shell.users_collection) or [scene.collection]

    mat_carbon = bpy.data.materials.get("MX / aircraft carbon inserts")
    mat_rim = bpy.data.materials.get("MX / machined wheel rims")
    if mat_carbon is None or mat_rim is None:
        raise RuntimeError(f"Missing expected materials: carbon={mat_carbon}, rim={mat_rim}")

    # 1. Remove broken outrigger / orphaned objects
    to_remove = sorted([o for o in bpy.data.objects if should_remove(o)], key=lambda o: o.name)
    removed_names = [o.name for o in to_remove]
    candidate_meshes = set()
    for obj in to_remove:
        if obj.type == "MESH" and obj.data is not None:
            candidate_meshes.add(obj.data)
        bpy.data.objects.remove(obj, do_unlink=True)

    purged_meshes = 0
    for mesh in list(candidate_meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
            purged_meshes += 1

    print(f"[R17] Removed {len(removed_names)} broken objects, purged {purged_meshes} orphan meshes.")

    # 2. Build clean mechanical detail on Atlas's 4 real sponson landing gears
    created_objs = []
    idx = 0
    for xx in (-7.04, 2.42):
        for s in (-1, 1):
            A = Vector((xx - 0.48, s * 2.76, -2.00))
            B = Vector((xx, s * 3.12, -3.38))
            strut_dir = (B - A).normalized()

            # Upper oleo outer cylinder
            created_objs.append(
                cylinder_between(
                    f"Atlas_Gear_R17_oleo_upper_{idx}",
                    A.lerp(B, 0.08),
                    A.lerp(B, 0.56),
                    0.21,
                    24,
                    mat_carbon,
                    atlas,
                    target_cols,
                )
            )
            # Seal collar ring at t=0.56
            collar_c = A.lerp(B, 0.56)
            created_objs.append(
                cylinder_between(
                    f"Atlas_Gear_R17_seal_collar_{idx}",
                    collar_c - strut_dir * 0.05,
                    collar_c + strut_dir * 0.05,
                    0.25,
                    24,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            # Lower chrome oleo inner piston
            created_objs.append(
                cylinder_between(
                    f"Atlas_Gear_R17_chrome_piston_{idx}",
                    A.lerp(B, 0.52),
                    A.lerp(B, 0.96),
                    0.13,
                    24,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            # Diagonal drag brace + sponson clevis mount block
            cx = -5.55 if xx < 0 else 0.95
            C = Vector((cx, s * 2.68, -2.30))
            created_objs.append(
                cylinder_between(
                    f"Atlas_Gear_R17_drag_brace_{idx}",
                    C,
                    A.lerp(B, 0.68),
                    0.085,
                    16,
                    mat_carbon,
                    atlas,
                    target_cols,
                )
            )
            created_objs.append(
                beveled_box(
                    f"Atlas_Gear_R17_sponson_clevis_{idx}",
                    Vector((C.x, C.y, -2.35)),
                    (0.38, 0.30, 0.24),
                    0.025,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            # Torque scissor link + pivot pin
            knee_offset_x = -0.32 if xx < 0 else 0.32
            knee = A.lerp(B, 0.70) + Vector((knee_offset_x, 0.0, 0.0))
            created_objs.append(
                cylinder_between(
                    f"Atlas_Gear_R17_torque_upper_{idx}",
                    A.lerp(B, 0.48),
                    knee,
                    0.045,
                    12,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            created_objs.append(
                cylinder_between(
                    f"Atlas_Gear_R17_torque_lower_{idx}",
                    knee,
                    A.lerp(B, 0.90),
                    0.045,
                    12,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            created_objs.append(
                cylinder_between(
                    f"Atlas_Gear_R17_torque_pivot_{idx}",
                    knee + Vector((0.0, -0.07, 0.0)),
                    knee + Vector((0.0, 0.07, 0.0)),
                    0.07,
                    16,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            # Machined wheel hub & rim assembly
            axis_y = Vector((0.0, 1.0, 0.0))
            created_objs.append(
                hollow_ring(
                    f"Atlas_Gear_R17_rim_outer_{idx}",
                    Vector((xx, s * 3.55, -3.38)),
                    axis_y,
                    0.43,
                    0.29,
                    0.09,
                    32,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            created_objs.append(
                hollow_ring(
                    f"Atlas_Gear_R17_rim_inner_{idx}",
                    Vector((xx, s * 2.75, -3.38)),
                    axis_y,
                    0.43,
                    0.29,
                    0.09,
                    32,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            created_objs.append(
                cylinder_between(
                    f"Atlas_Gear_R17_axle_{idx}",
                    Vector((xx, s * 2.62, -3.38)),
                    Vector((xx, s * 3.63, -3.38)),
                    0.15,
                    20,
                    mat_rim,
                    atlas,
                    target_cols,
                )
            )
            # 6 lug nuts on outer face at y = s * 3.60
            for k in range(6):
                ang = k * math.pi / 3.0
                lx = xx + 0.27 * math.cos(ang)
                lz = -3.38 + 0.27 * math.sin(ang)
                y_in = s * 3.57
                y_out = s * 3.63
                created_objs.append(
                    cylinder_between(
                        f"Atlas_Gear_R17_lug_{idx}_{k}",
                        Vector((lx, y_in, lz)),
                        Vector((lx, y_out, lz)),
                        0.035,
                        6,
                        mat_rim,
                        atlas,
                        target_cols,
                    )
                )
            idx += 1

    print(f"[R17] Created {len(created_objs)} landing gear detail objects.")

    # 2b. Fix B07 glare light & buried belly reflection light
    light_fixes = {}
    fan_lip = bpy.data.objects.get("Atlas / fan lip")
    if fan_lip is not None and fan_lip.type == "LIGHT":
        fan_lip.location = Vector((-2.0, 0.0, 6.6))
        fan_lip.data.size = 6.0
        fan_lip.data.energy = 1100.0
        fan_lip.visible_camera = False
        fan_lip.visible_glossy = False
        light_fixes["Atlas / fan lip"] = {
            "location": [round(v, 3) for v in fan_lip.location],
            "size": float(fan_lip.data.size),
            "energy": float(fan_lip.data.energy),
            "visible_camera": bool(fan_lip.visible_camera),
            "visible_glossy": bool(fan_lip.visible_glossy),
        }
    else:
        raise RuntimeError("Light 'Atlas / fan lip' not found.")

    belly_light = bpy.data.objects.get("Guide / belly reflection")
    if belly_light is not None and belly_light.type == "LIGHT":
        belly_light.location = Vector((5.0, -5.0, -7.50))
        belly_light.visible_camera = False
        light_fixes["Guide / belly reflection"] = {
            "location": [round(v, 3) for v in belly_light.location],
            "visible_camera": bool(belly_light.visible_camera),
        }
    else:
        raise RuntimeError("Light 'Guide / belly reflection' not found.")
    print(f"[R17] Fixed Atlas lights: {light_fixes}")

    # 2c. Dedicated B07 hangar floor material (unique instance only; do NOT modify global 'steel')
    floor_obj_name = "Profile / ('box', 'steel', (64, 64, 2), 0.115)"
    floor_obj = bpy.data.objects.get(floor_obj_name)
    if floor_obj is None or floor_obj.type != "MESH":
        raise RuntimeError(f"B07 hangar floor object not found: {floor_obj_name}")
    if floor_obj.data.users > 1:
        floor_obj.data = floor_obj.data.copy()
    deck_mat = build_b07_hangar_deck_material()
    if len(floor_obj.data.materials) == 0:
        floor_obj.data.materials.append(deck_mat)
    else:
        floor_obj.data.materials[0] = deck_mat
    # Confirm whether its GN holder overrides material via Set Material
    gn_set_mat_nodes = []
    gn_holder = bpy.data.objects.get("steel · box × 1.019")
    if gn_holder:
        for mod in gn_holder.modifiers:
            if mod.type == "NODES" and mod.node_group:
                for n in mod.node_group.nodes:
                    if n.type == "SET_MATERIAL":
                        if mod.node_group.users > 1:
                            mod.node_group = mod.node_group.copy()
                            n = next(x for x in mod.node_group.nodes if x.name == n.name)
                        mat_inp = n.inputs.get("Material")
                        old_m = mat_inp.default_value.name if (mat_inp and mat_inp.default_value) else None
                        if mat_inp:
                            mat_inp.default_value = deck_mat
                        gn_set_mat_nodes.append({"node": n.name, "old": old_m, "new": deck_mat.name})
                        break
    thaw_refined = refine_thawed_wet_deck_material()
    print(f"[R17] Assigned '{deck_mat.name}' to '{floor_obj_name}' (GN overrides={gn_set_mat_nodes}, thaw_refined={thaw_refined})")

    # 2d. Close-up hard-edge bevel & weighted normal polish on verified single-user prototypes
    bevel_report = []
    for pname in BEVEL_PROTOTYPES:
        pobj = bpy.data.objects.get(pname)
        if pobj is None or pobj.type != "MESH" or len(pobj.data.vertices) == 0:
            raise RuntimeError(f"Bevel prototype missing or empty: {pname}")
        assert pobj.data.users == 1, f"Prototype mesh unexpectedly shared ({pobj.data.users}): {pname}"
        xs = [v.co.x for v in pobj.data.vertices]
        ys = [v.co.y for v in pobj.data.vertices]
        zs = [v.co.z for v in pobj.data.vertices]
        sx, sy, sz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
        min_dim = min(d for d in (sx, sy, sz) if d > 1e-6)
        b_width = max(1e-4, min_dim * 0.035)
        set_smooth(pobj.data, True)
        if "R17_Bevel" not in pobj.modifiers:
            bm_mod = pobj.modifiers.new("R17_Bevel", "BEVEL")
            bm_mod.width = b_width
            bm_mod.segments = 2
            bm_mod.limit_method = "ANGLE"
            bm_mod.angle_limit = math.radians(30.0)
            bm_mod.use_clamp_overlap = True
        if "R17_WeightedNormal" not in pobj.modifiers:
            wn_mod = pobj.modifiers.new("R17_WeightedNormal", "WEIGHTED_NORMAL")
            wn_mod.keep_sharp = True
        bevel_report.append({
            "name": pname,
            "extents": [round(sx, 4), round(sy, 4), round(sz, 4)],
            "bevel_width": round(b_width, 5),
        })
    print(f"[R17] Added proportional Bevel + Weighted Normal to {len(bevel_report)} prototypes.")

    # Verify Atlas core geometry remains intact
    missing_core = [name for name in CORE_ATLAS_KEEP if bpy.data.objects.get(name) is None]
    assert len(missing_core) == 0, f"Missing Atlas core objects: {missing_core}"

    # 3. Save clean MX_assets_r17_p0fix.blend BEFORE overriding render settings/camera/frame
    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND), compress=True)
    print(f"[R17] Saved fixed blend: {OUT_BLEND} ({OUT_BLEND.stat().st_size} bytes)")

    # 4. Strict geometric self-verification at frames 422 and 548
    remaining_bad = [o.name for o in bpy.data.objects if should_remove(o)]
    assert len(remaining_bad) == 0, f"Remaining broken objects: {remaining_bad}"

    vol_missing = []
    vol_packed = 0
    for v in bpy.data.volumes:
        if v.packed_file is not None:
            vol_packed += 1
        else:
            ap = bpy.path.abspath(v.filepath) if v.filepath else ""
            if not ap or not os.path.exists(ap):
                vol_missing.append(v.name)
    assert len(vol_missing) == 0 and len(bpy.data.volumes) == 17 and vol_packed == 17, (
        f"Volume check failed: total={len(bpy.data.volumes)}, packed={vol_packed}, missing={vol_missing}"
    )

    bounds_report = {}
    for frame in (422, 548):
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        atlas_inv = atlas.evaluated_get(dg).matrix_world.inverted()
        fmin = [1e9, 1e9, 1e9]
        fmax = [-1e9, -1e9, -1e9]
        for obj in created_objs:
            ev = obj.evaluated_get(dg)
            m_rel = atlas_inv @ ev.matrix_world
            pts = [m_rel @ Vector(c) for c in ev.bound_box]
            mn = [min(p[i] for p in pts) for i in range(3)]
            mx = [max(p[i] for p in pts) for i in range(3)]
            assert -8.5 <= mn[0] and mx[0] <= 4.0, f"f{frame} {obj.name} X out of bounds: {mn[0]}..{mx[0]}"
            assert -4.2 <= mn[1] and mx[1] <= 4.2, f"f{frame} {obj.name} Y out of bounds: {mn[1]}..{mx[1]}"
            assert -4.15 <= mn[2] and mx[2] <= -1.85, f"f{frame} {obj.name} Z out of bounds: {mn[2]}..{mx[2]}"
            for i in range(3):
                fmin[i] = min(fmin[i], mn[i])
                fmax[i] = max(fmax[i], mx[i])
        bounds_report[str(frame)] = {
            "min": [round(v, 4) for v in fmin],
            "max": [round(v, 4) for v in fmax],
        }
    print(f"[R17] Verification PASSED at f422 and f548: {bounds_report}")

    # 5. Configure OptiX GPU and render ONE crisp verification frame (M05 / Apron 07, f548)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    backend, gpus = configure_cycles_gpu(scene)
    cam = bpy.data.objects.get("M05  /  Apron 07")
    if cam is None:
        raise RuntimeError("Camera 'M05  /  Apron 07' not found.")
    scene.camera = cam
    scene.frame_set(548)
    r = scene.render
    cyc = scene.cycles
    r.resolution_x = 1920
    r.resolution_y = 1080
    r.resolution_percentage = 100
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.28
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    cyc.samples = 96
    cyc.use_adaptive_sampling = True
    cyc.adaptive_threshold = 0.015
    cyc.use_denoising = True
    cyc.denoiser = "OPTIX"
    r.filepath = str(OUT_PNG)

    print(f"[R17] Rendering f548 ({cam.name}) 1920x1080 96spp adaptive=0.015 OPTIX on {backend} {gpus}...")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    elapsed = time.time() - t0
    print(f"[R17] Rendered {OUT_PNG} in {elapsed:.2f}s ({OUT_PNG.stat().st_size} bytes)")

    # Save Q95 JPEG copy directly from the rendered sRGB PNG with no double view transform
    img = bpy.data.images.load(str(OUT_PNG))
    scene.display_settings.display_device = "sRGB"
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    r.image_settings.file_format = "JPEG"
    r.image_settings.quality = 95
    img.save_render(str(OUT_JPG), scene=scene)
    bpy.data.images.remove(img)
    print(f"[R17] Saved JPEG Q95: {OUT_JPG} ({OUT_JPG.stat().st_size} bytes)")

    report = {
        "round": 17,
        "blender_version": bpy.app.version_string,
        "source_blend": r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s\MX_assets_r16.blend",
        "output_blend": str(OUT_BLEND),
        "output_blend_bytes": OUT_BLEND.stat().st_size,
        "removed_count": len(removed_names),
        "removed_names": removed_names,
        "purged_orphan_meshes": purged_meshes,
        "created_count": len(created_objs),
        "core_atlas_intact": list(CORE_ATLAS_KEEP),
        "light_fixes": light_fixes,
        "b07_floor_material": deck_mat.name,
        "b07_floor_gn_overrides": gn_set_mat_nodes,
        "thaw_wet_deck_refined": thaw_refined,
        "bevel_prototypes": bevel_report,
        "remaining_bad_objects": remaining_bad,
        "volumes_total": len(bpy.data.volumes),
        "volumes_packed": vol_packed,
        "volumes_missing": vol_missing,
        "gear_bounds_atlas_local": bounds_report,
        "frame": 548,
        "camera": cam.name,
        "resolution": [1920, 1080],
        "samples": 96,
        "adaptive_threshold": 0.015,
        "denoiser": "OPTIX",
        "motion_blur": True,
        "shutter": 0.28,
        "gpu_backend": backend,
        "gpu_devices": gpus,
        "render_seconds": round(elapsed, 2),
        "png_path": str(OUT_PNG),
        "png_bytes": OUT_PNG.stat().st_size,
        "jpg_path": str(OUT_JPG),
        "jpg_bytes": OUT_JPG.stat().st_size,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[R17] Report written: {OUT_JSON}")

if __name__ == "__main__":
    main()
