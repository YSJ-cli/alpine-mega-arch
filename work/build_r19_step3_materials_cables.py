"""Reproducible R19 S3 build, reload checks and display-space verification.
Run Blender 5.3.1 -b --factory-startup <R18.3.blend> -P this_script -- build
Use -- probe on the source, -- verify on the saved copy. Run Python -B this_script report after render_angles_r17.py.
Before Blender, redirect TEMP, TMP, user resources and GPU caches to D:/alpine-mega-arch/.tmp.
The saved UTC manifests baseline_before.json and baseline_after.json must correspond to the input revision.
The optional diagnostics probe, forecast, fit test display transfer with synthetic grayscale data only.
"""

import sys, os, json, math, time, collections
from pathlib import Path
import numpy as np

ROOT = Path("D:/alpine-mega-arch")
BASE = ROOT / "outputs/Alpine_Transit_30s"
SRC = BASE / "MX_assets_r18_3_clouds_scale.blend"
DST = BASE / "MX_assets_r19_step3_mats_cables.blend"
OUT = BASE / "angles_r19_step3"
AUDIT = OUT / "r19_step3_build_audit.json"
PREFIX = "R19_S3_"
CONCRETE = [
    "MX / PBR Concrete049 / RC / " + s
    for s in ("dark foundation", "glacial pier lifts", "salt stained caissons")
] + ["T237 / Cast in lifts / mineral aggregate"]
STEEL = [
    "Steel / " + s
    for s in ("Exposed satin edges", "Gunmetal saddles", "Weathering plate", "Zinc and blasted steel")
] + ["iron", "steel", "F440 / gun", "F440 / plate"]
ATLAS = "MX / PBR Metal064 / Atlas shell"
CABLE = "T237 / Spiral wrap / locked coil"
NAMES = CONCRETE + STEEL + [ATLAS, CABLE]
PLANES = ("Atlas", "Atlas_Freight", "Kestrel.0", "Kestrel.1", "Kestrel.2", "Pika", "Pika_Service", "Tern")


def save(p, d):
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


if "bpy" in sys.modules or "--" in sys.argv:
    import bpy
    from mathutils import Vector

    D = bpy.data
    S = bpy.context.scene
    O = D.objects
    strands = [
        o
        for o in D.collections["04   /   Twin pin suspension"].all_objects
        if o.name.startswith("Locked coil strand")
    ]
    detail = next(c for c in D.collections if "Cable contact detail" in c.name)
    hardware = [
        o
        for o in detail.all_objects
        if o.name.startswith(("Cable compression collar", "Cable collar top plate", "Cable collar bolt"))
    ]
    anchors = [o for o in detail.all_objects if o.name.startswith(("Tower cable anchor", "Tower anchor"))]


def check():
    assert bpy.app.version == (5, 3, 1) and S.frame_current == 666
    assert (len(strands), len(hardware), len(anchors)) == (32, 480, 40)
    grids = {v.name: [g.name for g in v.grids] if v.grids.load() else [] for v in D.volumes}
    assert len(grids) == 17 and all("density" in v for v in grids.values())
    planes = {n: list(O[n].scale) for n in PLANES}
    assert np.allclose(list(planes.values()), 0.7, rtol=0, atol=1e-6)
    return dict(
        version=bpy.app.version_string,
        frame=S.frame_current,
        VDB=grids,
        planes=planes,
        view=[S.view_settings.view_transform, S.view_settings.look, S.view_settings.exposure],
        temp=bpy.app.tempdir,
    )


def luma(rgb):
    return rgb @ [0.2126, 0.7152, 0.0722]


def stats(y):
    lo, hi = np.percentile(y, [10, 95])
    return dict(
        mean=float(y.mean()),
        std=float(y.std()),
        P10=float(lo),
        P95=float(hi),
        P95_minus_P10=float(hi - lo),
        pct_below_10=float((y < 10).mean() * 100),
        pct_over_245=float((y > 245).mean() * 100),
    )


def load_rgb(f):
    from PIL import Image

    with Image.open(f) as im:
        im.load()
        assert im.size == (960, 540)
        return np.array(im.convert("RGB"), dtype=float)


def forecast():
    from PIL import Image

    w = {
        k: np.asarray(Image.open(OUT / ("wedge_" + k + ".png")), float).ravel() / 257
        for k in ["med", "hi", "dark", "light"]
    }
    result = {}
    for code in ["04", "06"]:
        a = load_rgb(next((BASE / "angles_r18_3").glob("angle" + code + "*.png")))
        result[code] = {}
        for k in w:
            y = luma(np.interp(a, w["med"], w[k]))
            s = stats(y)
            result[code][k] = s
            print(code, k, s, "std change", s["std"] / stats(luma(a))["std"] - 1)
    save(OUT / "agx_forecast.json", result)


# Piecewise gain in scene linear Y. Toe compensation and shoulder return keep extremes legible.
KNOTS = [
    (0.008, 1.58),
    (0.016, 1.24),
    (0.025, 0.885),
    (0.047, 0.786),
    (0.075, 0.824),
    (0.115, 0.96),
    (0.18, 1.0),
    (0.32, 1.02),
    (0.65, 1.16),
    (1.0, 1.53),
    (1.25, 1.80),
    (1.75, 1.48),
    (2.4, 1.22),
    (3.2, 0.975),
    (5.0, 0.90),
]


def fit():
    from PIL import Image

    w = {
        k: np.asarray(Image.open(OUT / ("wedge_" + k + ".png")), float).ravel() / 257
        for k in ["med", "hi"]
    }
    logs = np.linspace(-14, 8, 4096)
    for code in ["04", "06"]:
        a = load_rgb(next((BASE / "angles_r18_3").glob("angle" + code + "*.png")))
        y = luma(a)
        ev = np.interp(y, w["med"], logs)
        Y = 2**ev
        b = np.interp(ev + np.log2(np.interp(Y, *zip(*KNOTS))), logs, w["hi"])
        print(code, stats(b), {k: stats(b)[k] / stats(y)[k] - 1 for k in ["std", "P95_minus_P10"]})


# All graphs use upstream sockets or snapshots of unlinked constants. No original normal rewiring.
COLOR = "Base Color"
ROUGH = "Roughness"
METAL = "Metallic"
COAT = "Coat Weight"
CR = "Coat Roughness"
WIND = np.array([0.74, -0.669, 0])
WIND = WIND / np.linalg.norm(WIND)
SHELL = "Atlas / main pressure shell"
SPINE = "Atlas / dorsal spine"


def original(socket):
    if socket.is_linked:
        return socket.links[0].from_socket
    v = socket.default_value
    return tuple(v) if hasattr(v, "__len__") else v


def fingerprint(m):
    t = m.node_tree
    old = [n for n in t.nodes if not n.name.startswith(PREFIX)]

    def legacy(l):
        return l.from_node in old and l.to_node in old

    def traced(l):
        start = l.from_socket
        if (
            m.name == CABLE
            and l.to_node.type == "BSDF_PRINCIPLED"
            and l.to_socket.name == "Normal"
            and l.from_node.name.startswith(PREFIX)
        ):
            start = l.from_node.inputs["Normal"].links[0].from_socket
            assert start.node.name == "Bump"
        return [start.node.name, start.identifier, l.to_node.name, l.to_socket.identifier]

    return dict(
        original_nodes=len(old),
        images={n.name: n.image.name if n.image else None for n in old if n.type == "TEX_IMAGE"},
        bumps=[n.name for n in old if n.type == "BUMP"],
        mix_shaders=[n.name for n in old if n.type == "MIX_SHADER"],
        links=sorted(
            [
                traced(l)
                for l in t.links
                if (
                    legacy(l)
                    or (
                        m.name == CABLE
                        and l.to_node.type == "BSDF_PRINCIPLED"
                        and l.to_socket.name == "Normal"
                    )
                )
                and not (
                    l.to_node.type == "BSDF_PRINCIPLED"
                    and l.to_socket.name in (COLOR, ROUGH, METAL, COAT, CR)
                )
                and l.to_node.name != "Atlas reflection control"
            ]
        ),
    )


class Graph:
    def __init__(self, m=None, tree=None):
        self.t = m.node_tree if m else tree
        self.nodes = []
        self.depth = {}
        if m:
            (self.bs,) = [v for v in self.t.nodes if v.type == "BSDF_PRINCIPLED"]
            self.orig = {k: original(self.bs.inputs[k]) for k in (COLOR, ROUGH, METAL, COAT, CR)}

    def new(self, typ, label):
        n = self.t.nodes.new(typ if typ.startswith("Compositor") else "ShaderNode" + typ)
        n.name = PREFIX + label
        n.label = n.name
        self.nodes.append(n)
        return n

    def put(self, s, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, s)
        else:
            s.default_value = v

    def set(self, slot, v):
        self.put(self.bs.inputs[slot], v)

    def math(self, op, x, y=None, nm=""):
        n = self.new("Math", nm or op)
        n.operation = op
        self.put(n.inputs[0], x)
        if y is not None:
            self.put(n.inputs[1], y)
        return n.outputs[0]

    def mul(self, x, y, nm=""):
        return self.math("MULTIPLY", x, y, nm)

    def add(self, x, y, nm=""):
        return self.math("ADD", x, y, nm)

    def sub(self, x, y, nm=""):
        return self.math("SUBTRACT", x, y, nm)

    def maximum(self, x, y, nm=""):
        return self.math("MAXIMUM", x, y, nm)

    def minimum(self, x, y, nm=""):
        return self.math("MINIMUM", x, y, nm)

    def abs(self, x):
        return self.math("ABSOLUTE", x)

    def clamp(self, x, lo, hi, nm):
        return self.minimum(hi, self.maximum(lo, x), nm)

    def remap(self, x, a, b, c=0, d=1, nm="Mask", smooth=True):
        n = self.new("MapRange", nm)
        n.clamp = True
        n.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
        for i, v in enumerate((x, a, b, c, d)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def vector(self, x, y, op="MULTIPLY", nm="Scale"):
        n = self.new("VectorMath", nm)
        n.operation = op
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        return n.outputs["Value" if op in ("DOT_PRODUCT", "DISTANCE") else "Vector"]

    def split(self, x):
        n = self.new("SeparateXYZ", "Axes")
        self.put(n.inputs[0], x)
        return n.outputs[:3]

    def noise(self, x, scale=1, detail=5, rough=0.62, nm="Strata"):
        n = self.new("TexNoise", nm)
        n.noise_dimensions = "3D"
        for k, v in [("Vector", x), ("Scale", scale), ("Detail", detail), ("Roughness", rough)]:
            self.put(n.inputs[k], v)
        return n.outputs["Fac"]

    def rgb(self, f, a, b, nm, op="MIX"):
        n = self.new("Mix", nm)
        n.data_type = "RGBA"
        n.blend_type = op
        n.clamp_factor = True
        for i, v in [(0, f), (6, a), (7, b)]:
            self.put(n.inputs[i], v)
        return n.outputs[2]

    def mix(self, f, a, b, nm):
        n = self.new("Mix", nm)
        n.data_type = "FLOAT"
        n.clamp_factor = True
        for i, v in [(0, f), (2, a), (3, b)]:
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def layout(self, offset=None):
        # Assign a non-overlapping band beneath the source graph, aligned to shader flow.
        cols = collections.defaultdict(list)
        for n in self.nodes:
            dep = [self.depth.get(l.from_node.name, -1) for i in n.inputs for l in i.links]
            depth = 1 + max(dep, default=-1)
            self.depth[n.name] = depth
            cols[depth].append(n)
        x0, y0 = (
            offset
            if offset
            else (
                self.bs.location.x - 245 * (max(cols) + 1),
                min([n.location.y for n in self.t.nodes if n not in self.nodes] + [0]) - 720,
            )
        )
        for d, ns in cols.items():
            for j, n in enumerate(ns):
                n.location = (max(-99000, x0 + 245 * d), max(-99000, y0 - 470 * j))
                n.width = 200
                if n.type in ("MATH", "VECT_MATH", "SEPXYZ"):
                    n.hide = True

    def direction(self):
        geom = self.new("NewGeometry", "World geometry")
        pos = geom.outputs["Position"]
        normal = geom.outputs["Normal"]
        z = self.split(normal)[2]
        windward = self.vector(normal, tuple(-WIND), "DOT_PRODUCT", "Windward -W")
        lee = self.vector(normal, tuple(WIND), "DOT_PRODUCT", "Lee +W")
        side = self.add(windward, self.mul(z, 0.35), "Rime orientation")
        patch = self.noise(pos, 0.72, 3, 0.63, "Rime crystals")
        rime = self.remap(
            self.add(side, self.mul(self.sub(patch, 0.5), 1.8)), 0.22, 1.02, nm="Windward rime"
        )
        return pos, z, lee, patch, rime


def weather(m, concrete):
    g = Graph(m)
    q = g.orig
    pos, z, lee, patch, rime = g.direction()
    runs = g.noise(g.vector(pos, (0.14, 0.14, 0.025), nm="Vertical catchment"), nm="Runoff 5 octaves")
    ao = g.new("AmbientOcclusion", "Joint AO 1.8m")
    ao.samples = 4
    ao.inputs["Distance"].default_value = 1.8
    occ = g.sub(1, ao.outputs["AO"], "Crevice retention")
    scale = g.add(0.38, g.mul(occ, 0.62))
    flow = g.mul(
        g.remap(g.add(runs, g.mul(occ, 0.115)), 0.495, 0.662, nm="Vertical runoff"), scale, "Joint streaks"
    )
    if concrete:
        salt = g.mul(g.remap(runs, 0.476, 0.35, nm="Salt edge"), g.add(0.105, g.mul(occ, 0.125)))
        c = g.rgb(flow, q[COLOR], (0.48, 0.535, 0.57, 1), "Wet concrete", "MULTIPLY")
        c = g.rgb(salt, c, (0.64, 0.712, 0.76, 1), "Efflorescence")
        r = g.sub(q[ROUGH], g.mul(flow, 0.094))
        m0 = q[METAL]
    else:
        c = g.rgb(g.mul(flow, 0.64), q[COLOR], (0.099, 0.032, 0.012, 1), "Ferrous oxide")
        c = g.rgb(flow, c, (0.62, 0.53, 0.47, 1), "Dark drain line", "MULTIPLY")
        r = g.add(q[ROUGH], g.mul(flow, 0.098))
        m0 = g.mul(q[METAL], g.sub(1, g.mul(flow, 0.21)))
    density = g.mul(rime, g.remap(patch, 0.32, 0.68, 0.036, 0.23 if concrete else 0.18, "Powder coverage"))
    c = g.rgb(density, c, (0.672, 0.774, 0.855, 1), "Ice blue frost")
    r = g.mix(
        g.mul(rime, 0.73), r, g.remap(patch, 0.3, 0.7, 0.72, 0.88, "Rime finish"), "Dry crystal surface"
    )
    metal = g.mul(m0, g.sub(1, g.mul(rime, 0.35)), "Ice metal restraint")
    lower = g.mul(g.math("LESS_THAN", z, 0.2), g.remap(z, 0.2, -0.42, 0.26, 1, "Lower arris"))
    clear = g.mul(
        g.remap(lee, 0.15, 0.84, nm="Leeward"),
        g.mul(lower, g.remap(g.add(runs, g.mul(patch, 0.25)), 0.596, 0.752, nm="Frozen trickles")),
        "Glaze",
    )
    g.set(COAT, g.mix(clear, q[COAT], 0.45, "Glaze coat"))
    g.set(CR, g.mix(clear, q[CR], 0.14, "Ice smoothness"))
    rand = g.new("ObjectInfo", "Fabrication lot").outputs["Random"]
    bright = g.remap(rand, 0, 1, 0.88, 1.12, "Batch value", False)
    dr = g.remap(rand, 0, 1, -0.10, 0.10, "Batch roughness", False)
    g.set(COLOR, g.rgb(1, c, bright, "Part brightness", "MULTIPLY"))
    g.set(METAL, metal)
    g.set(ROUGH, g.clamp(g.add(r, dr), 0.08, 0.96, "Protected roughness"))
    g.layout()


def wrap(m):
    g = Graph(m)
    q = g.orig
    pos, z, lee, patch, rime = g.direction()
    bump = m.node_tree.nodes["Bump"]
    assert abs(bump.inputs["Strength"].default_value - 0.63) < 1e-5
    bump.inputs["Strength"].default_value = 0.82
    # Rotational symmetry: active ground axis is max(|X|,|Y|); the two levels have different Z starts.
    x, y, h = g.split(pos)
    ax = g.abs(x)
    ay = g.abs(y)
    s = g.maximum(ax, ay)
    east = g.math("GREATER_THAN", ax, ay)
    near = g.mix(east, 68.076, 68.556, "Inner anchor station")
    far = g.mix(east, 733, 773, "Outer anchor station")

    def dist(dx, dh):
        return g.math("SQRT", g.add(g.mul(dx, dx), g.mul(dh, dh)))

    d = g.minimum(
        dist(g.sub(s, near), g.minimum(g.abs(g.sub(h, 285.97385)), g.abs(g.sub(h, 300.82379)))),
        dist(g.sub(s, far), g.sub(h, 106.7)),
        "End fitting distance",
    )
    oil = g.mul(
        g.remap(d, 35, 12, nm="35m grease falloff"),
        g.remap(patch, 0.31, 0.72, 0.74, 1, "Lubricant breakup"),
    )
    frost = g.mul(rime, g.remap(patch, 0.30, 0.695, 0.009, 0.16, "Wire rime thickness"))
    c = g.rgb(frost, q[COLOR], (0.61, 0.728, 0.864, 1), "Strand hoarfrost")
    r = g.mix(g.mul(rime, 0.38), q[ROUGH], 0.76, "Rime scattering")
    # A second, larger lay remains legible across the 0.28-frame motion blur.
    # Original Geometry -> 0.28m coil -> Bump remains intact. Each new ridge also catches thin frost.
    n = g.t.nodes[PREFIX + "World geometry"].outputs["Normal"]
    nx, ny, nz = g.split(n)
    radial = g.mix(east, nx, ny, "Transverse normal")
    theta = g.math("ARCTAN2", nz, radial, "Strand azimuth")
    phase = g.add(g.mul(theta, 12), g.mul(s, 3.72), "12-start helical lay")
    relief = g.math("COSINE", phase, nm="Coil shoulder")
    edge = g.remap(relief, -0.88, 0.58, 0.0, 1.0, "Rolled strand crown")
    close = g.remap(
        g.new("CameraData", "Detail range").outputs["View Distance"], 115, 40, nm="Near wire LOD"
    )
    seam = g.mul(close, g.sub(1, edge))
    sheen = g.mul(close, g.mul(edge, g.remap(patch, 0.28, 0.68, 0.46, 1)))
    c = g.rgb(seam, c, (0.27, 0.31, 0.35, 1), "Deep wire channels", "MULTIPLY")
    c = g.rgb(g.mul(sheen, 0.14), c, (0.38, 0.44, 0.50, 1), "Rolled steel edges")
    r = g.mix(sheen, r, 0.31, "Strand satin")
    r = g.mix(seam, r, 0.64, "Groove oxide")
    # A chained, fine relief layer preserves the original bump height, distance and normal.
    lay = g.new("Bump", "Coil bundles")
    g.put(lay.inputs["Normal"], bump.outputs["Normal"])
    g.put(lay.inputs["Height"], relief)
    g.put(lay.inputs["Strength"], g.mul(close, 0.67))
    lay.inputs["Distance"].default_value = 0.042
    g.set("Normal", lay.outputs["Normal"])
    g.set(COLOR, g.rgb(oil, c, (0.36, 0.32, 0.28, 1), "End grease", "MULTIPLY"))
    g.set(ROUGH, g.mix(oil, r, g.remap(patch, 0.3, 0.7, 0.28, 0.35, "Lubricant finish"), "Oily fittings"))
    g.layout()


def atlas_finish(m, main):
    g = Graph(m)
    q = g.orig
    tc = g.new("TexCoord", "Atlas pressure frame")
    tc.object = O[SHELL]
    coord = tc.outputs["Object"]
    if main:
        spine = g.new("TexCoord", "Dorsal frame")
        spine.object = O[SPINE]
        coord = g.vector(
            g.vector(coord, spine.outputs["Object"], "ADD"),
            (0.5, 0.5, 0.5),
            nm="Co-moving shell coordinates",
        )
        old = m.node_tree.nodes["Atlas reflection control"]
        raw = original(old.inputs[0])
        assert abs(old.inputs[1].default_value - 1.18) < 1e-4
    else:
        raw = q[ROUGH]
    geom = g.new("NewGeometry", "Aircraft normal")
    norm = g.new("VectorTransform", "Flight axes")
    norm.vector_type = "NORMAL"
    norm.convert_from = "WORLD"
    norm.convert_to = "OBJECT"
    g.put(norm.inputs[0], geom.outputs["Normal"])
    nx, ny, nz = g.split(norm.outputs[0])
    x, _, _ = g.split(coord)
    flow = g.noise(g.vector(coord, (0.26, 3.2, 4.4), nm="X slipstream"), 1, 4, 0.61, "Scour filaments")
    belly = g.remap(nz, -0.12, -0.91, nm="Belly")
    lip = g.remap(g.abs(nx), 0.24, 0.88, nm="Leading lip")
    seam = g.remap(g.abs(g.math("SINE", g.mul(x, 2.06))), 0.22, 0.018, nm="Skin lap joints")
    scuff = g.remap(flow, 0.34, 0.66, 0.12, 1.0, "Streamline wear")
    wear = g.maximum(g.mul(lip, 0.96), g.maximum(g.mul(belly, 0.83), g.mul(seam, 0.71)), "Scour zones")
    w = g.mul(wear, scuff)
    base = g.clamp(g.add(g.mul(raw, 0.80), 0.156), 0.435, 0.62, "Satin flats")
    rug = g.mix(w, base, g.remap(flow, 0.38, 0.65, 0.395, 0.24, "Burnished alloy"), "Variable sheen")
    g.set(ROUGH, g.clamp(rug, 0.24, 0.62, "Atlas roughness"))
    if main:
        g.set(
            COLOR,
            g.rgb(
                g.mul(belly, g.remap(flow, 0.405, 0.675, 0, 0.36, "Vent residue")),
                q[COLOR],
                (0.515, 0.455, 0.403, 1),
                "Belly soot",
                "MULTIPLY",
            ),
        )
        m.node_tree.nodes.remove(old)
    g.layout()


def wind_sample():
    start = {}
    r = O["M06  /  The crossing"].matrix_world.to_3x3().col[0].copy()
    for f in [439, 441]:
        S.frame_set(f)
        start[f] = np.array([O["Crosswind %02d" % i].matrix_world.translation[:2] for i in range(30)])
    S.frame_set(666)
    v = start[441] - start[439]
    v = v / np.linalg.norm(v, axis=1)[:, None]
    cosine = float(WIND @ np.array(r))
    assert cosine > 0.98 and np.min(v @ WIND[:2]) > 0.999
    return dict(
        unit=WIND.tolist(),
        M06_right=list(r),
        screen_right_dot=cosine,
        observed_mean_xy=v.mean(0).tolist(),
        basis="work/whitewind.py:66 d=(.74,-.669,variable vertical), gust.py:59 (.743,-.669,...). Remove vertical, normalize. Cross-check world deltas of 30 animated Crosswind roots f439 to f441, positive M06 local +X projection at f666.",
    )


def counts(m):
    c = collections.Counter(n.type for n in m.node_tree.nodes if n.name.startswith(PREFIX))
    return dict(total=sum(c.values()), by_type=dict(c))


def all_materials():
    mats = [D.materials[n] for n in NAMES]
    source = {m.name: fingerprint(m) for m in mats}
    record = {m.name: dict(users=m.users, before=source[m.name]) for m in mats}
    clones = {}
    targets = {}
    for m in mats:
        if m.name in CONCRETE + STEEL:
            weather(m, m.name in CONCRETE)
        elif m.name == ATLAS:
            atlas_finish(m, True)
        else:
            wrap(m)
        post = fingerprint(m)
        pre = source[m.name].copy()
        if m.name == ATLAS:
            pre["original_nodes"] -= 1
        assert post == pre, (m.name, post["original_nodes"], pre["original_nodes"])
        if m.name in ("iron", "steel"):
            assert post["mix_shaders"]
        record[m.name].update(nodes=counts(m), unchanged_image_bump_mix_and_internal_links=True)
    for o in O["Atlas"].children_recursive:
        if not o.name.startswith(("Airfoil", "Duct / bellmouth")):
            continue
        assert len(o.material_slots) == 1 and o.data.users == 1
        slot = o.material_slots[0]
        old = slot.material
        if old.name not in clones:
            sub = old.copy()
            sub.name = PREFIX + ("Atlas airfoil" if o.name.startswith("Airfoil") else "Atlas bellmouth")
            atlas_finish(sub, False)
            clones[old.name] = sub
        slot.material = clones[old.name]
        targets[o.name] = slot.material.name
    assert len(targets) == 8
    assert {o.name for o in O if any(s.name == ATLAS for s in o.material_slots)} == {SHELL, SPINE}
    return dict(
        materials=record,
        Atlas_target_slots=targets,
        Atlas_local_variants={m.name: counts(m) for m in clones.values()},
        atlas_notes="Two object-bound Texture Coordinates in the common flight frame, X-stretched noise, local normals and lap seams. The old 1.18 multiply is removed. The actual 6 airfoils and 2 bellmouths use local copies of F440 / plate and MX / aircraft carbon inserts so no other objects inherit Atlas polishing.",
        Random="Object Info.Random follows the renderer instance ID. Some Geometry Nodes batches can share IDs; independent values for every instanced rivet are not assumed. Original GN graphs and instancing unchanged.",
    )


def finish():
    vs = S.view_settings
    assert vs.view_transform == "AgX" and vs.look == "AgX - Medium High Contrast"
    vs.look = "AgX - High Contrast"
    assert vs.look == "AgX - High Contrast"
    vs.exposure = -0.21
    # A bounded post-glare luminance gain preserves hue and HDR roll-off; it may be bypassed by connecting Glare directly to Group Output.
    tree = S.compositing_node_group
    g = Graph(tree=tree)
    dst = tree.nodes["Group Output"].inputs["Image"]
    src = original(dst)
    assert src.node.type == "GLARE"
    y = g.new("CompositorNodeRGBToBW", "Meter luminance")
    g.put(y.inputs[0], src)
    lum = y.outputs[0]
    # Uniformly map sqrt(Y/5) onto a color ramp for extra precision in the shadows.
    norm = g.math("SQRT", g.maximum(g.mul(lum, 0.2), 0), nm="Linear light domain")
    ramp = g.new(
        "ValToRGB"
        if hasattr(bpy.types, "ShaderNodeValToRGB") and not hasattr(bpy.types, "CompositorNodeValToRGB")
        else "CompositorNodeValToRGB",
        "Shoulder and toe",
    )
    g.put(ramp.inputs[0], norm)
    e = ramp.color_ramp.elements
    ramp.color_ramp.interpolation = "LINEAR"
    e.remove(e[1])
    for j, (pos, gain) in enumerate(KNOTS):
        at = math.sqrt(pos / 5)
        el = e.new(at) if j else e[0]
        el.position = at
        el.color = (gain * 0.5,) * 3 + (1,)
    gain = g.mul(2.0, ramp.outputs[0], "Neutral gain")
    rgb = g.vector(src, gain, "MULTIPLY", "Luminance only")
    g.put(dst, rgb)
    x = src.node.location.x + 300
    y = src.node.location.y
    g.layout((x, y))
    dst.node.location = (x + 245 * (max(g.depth.values()) + 1), y)
    return dict(
        look=vs.look,
        exposure=vs.exposure,
        compositor_nodes=len(g.nodes),
        knots=KNOTS,
        rationale="Native AgX high contrast alone estimated only +9.6% / +10.8% std on 04 / 06 from Blender OCIO gray wedges; -0.24 to -0.14 EV could not reach +18..22%. Retain -0.21 EV. Apply a reversible neutral gain versus scene-linear Y after original Glare, with toe protection and soft shoulder. Same grade for all cameras. No PNG post-processing.",
        transfer_forecast=read(OUT / "agx_forecast.json")
        if (OUT / "agx_forecast.json").exists()
        else None,
    )


def center(o):
    return np.array([o.matrix_world @ Vector(v) for v in o.bound_box], dtype=float).mean(0)


def points(o):
    return np.array([p.co[:3] for p in o.data.splines[0].points], dtype=float)


def inst(o):
    return np.array([o.matrix_world @ v.co for v in o.data.vertices], dtype=float)


def fixture_set():
    c = D.collections["04   /   Twin pin suspension"]
    objs = [
        next(o for o in c.all_objects if o.name.startswith(n))
        for n in ["steel · box × 112", "pipe · rod10 × 112"]
    ]
    seats, rods = map(inst, objs)
    heights = np.array([p.vector.z for p in objs[1].data.attributes["module_Scale"].data])
    rods[:, 2] += heights / 2
    assert len(seats) == len(rods) == 112
    return seats, rods, objs


def strand_map(o, seats, rods):
    assert (
        o.type == "CURVE"
        and o.data.users == 1
        and o.data.splines[0].type == "POLY"
        and len(o.data.splines) == 1
    )
    assert (
        o.data.materials[0].name == CABLE
        and not o.modifiers
        and np.array_equal(np.array(o.matrix_world), np.eye(4))
    )
    p = points(o)
    assert len(p) == 111 and all(v.radius == 1 and v.tilt == 0 for v in o.data.splines[0].points)
    axis = int(abs(p[-1, 1]) > abs(p[-1, 0]))
    sgn = np.sign(p[-1, axis])
    L = 673 if axis else 713
    # bearing.py emits np.linspace(.012,1,111). Box centers are at the original j/8 stations.
    t = np.linspace(0.012, 1, 111)
    z0 = 183.5 if o.data.bevel_depth > 0.9 else 198.7

    def h(x):
        return 106.7 + z0 * (1 - x) ** 1.93

    assert (
        np.max(np.abs((p[:, axis] * sgn - 60) / L - t)) < 5e-7 and np.max(np.abs(p[:, 2] - h(t))) < 0.0002
    )
    support = [0.012]
    seat_ids = []
    rod_ids = []
    reg = []
    for j in range(1, 8):
        q = p[0].copy()
        q[axis] = sgn * (60 + L * j / 8)
        q[1 - axis] = np.sign(q[1 - axis]) * 32.1
        q[2] = h(j / 8)
        i = int(np.argmin(np.linalg.norm(seats - q, axis=1)))
        assert np.linalg.norm(seats[i] - q) < 0.0003
        if z0 == 183.5:
            two = np.argsort(np.linalg.norm(rods - q, axis=1))[:2]
            assert np.linalg.norm(rods[two].mean(0) - q) < 0.0003
            rod_ids.extend(two.tolist())
        # Remove only the shared float32 rotation round-off, to retain analytic support parameters.
        station = float(np.interp(seats[i, axis] * sgn, p[:, axis] * sgn, t))
        assert abs(station - j / 8) < 5e-7
        support.append(j / 8)
        seat_ids.append(i)
        reg.append([station, float(np.interp(j / 8, t, p[:, 2]) - seats[i, 2])])
    support = np.array(support + [1.0])
    mid = (support[1:] + support[:-1]) / 2
    ts = np.unique(np.r_[t, support, mid])
    P = np.column_stack([np.interp(ts, t, a) for a in p.T])
    pins = np.searchsorted(ts, support)
    arclen = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    lens = np.diff(arclen[pins])
    sag = np.clip(0.0048 * lens, 0.38, 0.52)
    interval = np.clip(np.searchsorted(support, ts, side="right") - 1, 0, 7)
    u = (ts - support[interval]) / np.diff(support)[interval]
    dz = -4 * sag[interval] * u * (1 - u)
    modal = (interval + u) / 8
    amp = 0.015 * np.sin(8 * np.pi * modal)
    amp[pins] = dz[pins] = 0
    assert np.max(abs(dz[pins])) == 0 and np.max(abs(amp[pins])) == 0
    # Interpolating on the original POLY keeps all original stations including both end fittings.
    base = P.astype("f")
    sagged = base.copy()
    sagged[:, 2] += dz
    wind = sagged.copy()
    wind[:, 2] += amp
    assert np.array_equal(wind[pins], base[pins]) and np.array_equal(sagged[pins], base[pins])
    phase = (len(strands) - 1 - list(strands).index(o)) * 0.7392
    expression = f"sin(frame*1.5707963267948966+{phase:.8f})"
    meta = dict(
        name=o.name,
        bevel=o.data.bevel_depth,
        bevel_resolution=o.data.bevel_resolution,
        chord_m=float(np.linalg.norm(p[-1] - p[0])),
        arc_length_m=float(arclen[-1]),
        sublengths_m=lens.tolist(),
        sag_m=sag.tolist(),
        sag_min=float(min(sag)),
        sag_max=float(max(sag)),
        pins=pins.tolist(),
        pin_xyz_m=base[pins].tolist(),
        box_indices=seat_ids,
        rod_indices=rod_ids,
        hanger_profile_t_and_original_poly_z_residual_m=reg,
        points_before=len(p),
        points_after=len(ts),
        expression=expression,
        max_pin_sag_m=0.0,
        max_pin_wind_m=0.0,
        peak_displacement_m=float(np.max(abs(wind[:, 2] - sagged[:, 2]))),
    )
    return dict(
        o=o,
        t=ts,
        before=base.astype(float),
        after=sagged.astype(float),
        delta=dz,
        amplitude=(wind[:, 2] - sagged[:, 2]).astype(float),
        wind=wind,
        meta=meta,
    )


def nearest(p, polys):
    v = polys[:, 1:] - polys[:, :-1]
    r = p - polys[:, :-1]
    u = np.clip(np.sum(r * v, axis=2) / np.sum(v * v, axis=2), 0, 1)
    d = r - u[:, :, None] * v
    d2 = np.sum(d * d, axis=2)
    k, i = np.unravel_index(np.argmin(d2), d2.shape)
    return int(k), int(i), float(u[k, i]), float(np.sqrt(d2[k, i]))


def summary(xs):
    a = np.array(xs)
    return dict(count=len(a), max=float(a.max()), mean=float(a.mean()), min=float(a.min()))


def driver(fc, expr):
    fc.driver.type = "SCRIPTED"
    fc.driver.expression = expr
    assert fc.driver.is_simple_expression, expr


def anchors_now():
    return {o.name: [list(row) for row in o.matrix_world] for o in anchors}


def world_delta(a, b):
    assert a.keys() == b.keys()
    return max(float(np.max(abs(np.array(v) - np.array(b[k])))) for k, v in a.items())


def cables():
    seats, rods, objs = fixture_set()
    anchor0 = anchors_now()
    data = [strand_map(o, seats, rods) for o in strands]
    before = np.array([b["before"] for b in data])
    assert set(i for b in data for i in b["meta"]["box_indices"]) == set(range(112))
    assert set(i for b in data for i in b["meta"]["rod_indices"]) == set(range(112))
    info = []
    centers = {o.name: center(o) for o in hardware}
    for o in hardware:
        k, i, u, d = nearest(centers[o.name], before)
        b = data[k]
        t = float((1 - u) * b["t"][i] + u * b["t"][i + 1])
        j = int(np.argmin(abs(b["t"] - t)))
        assert o.parent is None and o.animation_data is None
        # Each collar station is already an original strand vertex. Sub-mm projection noise is ignored.
        dz = float(np.interp(t, b["t"], b["delta"]))
        amp = float(np.interp(t, b["t"], b["amplitude"]))
        if abs(b["t"][j] - t) < 1e-6:
            dz = float(b["delta"][j])
            amp = float(b["amplitude"][j])
            t = float(b["t"][j])
        info.append(
            dict(
                name=o.name,
                strand=b["o"].name,
                profile_t=t,
                distance_before_m=d,
                base_Z=float(o.location.z),
                dz_m=dz,
                amplitude_m=amp,
                phase=b["meta"]["expression"],
                source_center=centers[o.name].tolist(),
            )
        )
    print("hardware", collections.Counter(x["strand"] for x in info), flush=True)
    print(
        "offsets",
        [(r["name"], r["profile_t"], r["distance_before_m"], r["dz_m"]) for r in info[::29]],
        flush=True,
    )
    for b in data:
        o = b["o"]
        sp = o.data.splines[0]
        P = b["after"]
        sp.points.add(len(P) - len(sp.points))
        for p, v in zip(sp.points, P):
            p.co = (*v, 1)
            p.radius = 1.0
            p.tilt = 0.0
        o.shape_key_add(name="Basis", from_mix=False)
        key = o.shape_key_add(name=PREFIX + "Standing wave 15mm", from_mix=False)
        key.slider_min = -1
        key.slider_max = 1
        for p, v in zip(key.data, b["wind"]):
            p.co = v
        driver(key.driver_add("value"), b["meta"]["expression"])
    for x in info:
        o = O[x["name"]]
        o.location.z = x["base_Z"] + x["dz_m"]
    bpy.context.view_layer.update()
    after = np.array([points(o) for o in strands])
    assert np.array_equal(after, np.array([b["after"] for b in data]))
    for x in info:
        o = O[x["name"]]
        c = center(o)
        k, i, u, d = nearest(c, after)
        assert data[k]["o"].name == x["strand"]
        x.update(
            distance_after_m=d,
            radial_error_m=abs(d - x["distance_before_m"]),
            translation_residual_m=abs(c[2] - x["source_center"][2] - x["dz_m"]),
        )
        driver(o.driver_add("location", 2), f"{o.location.z:.12f}+({x['amplitude_m']:.12f})*{x['phase']}")

    def metrics(li):
        return {
            v: summary([r[v] for r in li])
            for v in ["distance_before_m", "distance_after_m", "radial_error_m", "translation_residual_m"]
        }

    report = dict(
        method="Distance to nearest 3D POLY segment from world bounding-box center. Absolute radial change separates design standoff (plate / bolt) from drift. Static sag before wind.",
        all_480=metrics(info),
        by_part={
            part: metrics([x for x in info if x["name"].startswith(part)])
            for part in ("Cable compression", "Cable collar top", "Cable collar bolt")
        },
        parts=info,
    )
    print("geometry", report["all_480"], report["by_part"], flush=True)
    assert report["all_480"]["radial_error_m"]["max"] < 0.005
    assert world_delta(anchor0, anchors_now()) == 0 and np.array_equal(inst(objs[0]), seats)
    return dict(
        strands=[b["meta"] for b in data],
        hardware=report,
        anchors_baseline=anchor0,
        anchors_count=len(anchor0),
        anchor_shift_m=0.0,
        fixed_hanger_rods=112,
        fixed_saddles=112,
        paired_saddles=56,
        profile_supports=[0.012] + [j / 8 for j in range(1, 9)],
        methodology="111 original POLY positions sampled at profile t=.012+.988*i/110. Add exact POLY interpolants at 7 saddle planes and 8 subspan centers. Arc lengths measured in 3D. deltaZ=-4*clamp(.0048*L,.38,.52)*u*(1-u). Modal t=(spanIndex+u)/8 compensates first short span. Shape key 0.015*sin(8*pi*t)*sin(pi*frame/2+phase). All 9 support deltas forced exactly zero; world displaced only in Z.",
    )


def node_stats():
    by_mat = {
        m.name: counts(m)["total"]
        for m in D.materials
        if m.node_tree and any(n.name.startswith(PREFIX) for n in m.node_tree.nodes)
    }
    cm = sum(1 for n in S.compositing_node_group.nodes if n.name.startswith(PREFIX))
    return dict(
        by_material=by_mat,
        twelve=sum(by_mat[n] for n in CONCRETE + STEEL),
        shader_nodes=sum(by_mat.values()),
        compositor=cm,
        total=sum(by_mat.values()) + cm,
    )


def baselines():
    b = read(OUT / "baseline_before.json")
    assert len(b) == 5
    for d in b:
        f = BASE / d["Name"]
        st = f.stat()
        import datetime

        stamp = (
            datetime.datetime.fromtimestamp(st.st_mtime_ns // 10**9, datetime.timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%S"
            )
            + f".{(st.st_mtime_ns % 10**9) // 100:07d}Z"
        )
        assert st.st_size == d["Length"] and stamp == d["UTC"] and f.resolve() == f
        assert not DST.exists() or not f.samefile(DST)
    return b


def build():
    start = time.perf_counter()
    assert Path(D.filepath).resolve() == SRC and Path(bpy.app.tempdir).resolve().is_relative_to(
        ROOT / ".tmp"
    )
    assert OUT.resolve() == OUT and DST.resolve() == DST
    audit = dict(
        baseline_before=baselines(),
        source=str(SRC),
        output=str(DST),
        input=check(),
        wind=wind_sample(),
        source_objects=len(O),
    )
    audit["geometry"] = cables()
    audit["shading"] = all_materials()
    audit["tone"] = finish()
    audit["prefix"] = node_stats()
    S.frame_set(666)
    bpy.context.view_layer.update()
    audit["final"] = check()
    assert len(O) == audit["source_objects"] and audit["input"]["planes"] == audit["final"]["planes"]
    assert world_delta(audit["geometry"]["anchors_baseline"], anchors_now()) == 0
    bpy.context.preferences.filepaths.save_version = 0
    result = bpy.ops.wm.save_as_mainfile(filepath=str(DST), compress=True, relative_remap=False, copy=True)
    assert "FINISHED" in result and Path(D.filepath).resolve() == SRC and not Path(str(DST) + "1").exists()
    audit.update(
        output_bytes=DST.stat().st_size,
        baseline_after_build=baselines(),
        build_seconds=time.perf_counter() - start,
        script=str(Path(__file__).resolve()),
    )
    save(AUDIT, audit)
    print("SAVED", DST, audit["output_bytes"], audit["prefix"], flush=True)


def verify():
    assert Path(D.filepath).resolve() == DST
    a = read(AUDIT)
    geo = a["geometry"]
    fresh = check()
    assert fresh["planes"] == a["input"]["planes"] and fresh["VDB"] == a["input"]["VDB"]
    assert node_stats() == a["prefix"] and a["source_objects"] == len(O)
    for name, entry in a["shading"]["materials"].items():
        before = entry["before"].copy()
        if name == ATLAS:
            before["original_nodes"] -= 1
        assert fingerprint(D.materials[name]) == before, name
    assert abs(D.materials[CABLE].node_tree.nodes["Bump"].inputs["Strength"].default_value - 0.82) < 1e-6
    assert a["output_bytes"] == DST.stat().st_size and a["baseline_before"] == baselines()
    meta = {x["name"]: x for x in geo["strands"]}
    rows = geo["hardware"]["parts"]
    dyn = {}
    frame_list = [182, 183, 184, 185, 422, 666]
    for f in frame_list:
        S.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        polys = []
        pinerrs = []
        raderrs = []
        keyerr = []
        windvals = []
        assert world_delta(geo["anchors_baseline"], anchors_now()) == 0
        for o in strands:
            m = meta[o.name]
            key = o.data.shape_keys
            basis = points(o)
            assert (
                o.type == "CURVE"
                and o.data.bevel_depth == m["bevel"]
                and o.data.materials[0].name == CABLE
                and o.data.bevel_resolution == m["bevel_resolution"]
            )
            if f == 182 and o == strands[0]:
                print("bevel resolution", o.data.bevel_resolution)
            assert (
                key.animation_data.drivers[0].is_valid
                and key.animation_data.drivers[0].driver.is_simple_expression
            )
            block = key.key_blocks[1]
            phase = float(m["expression"].split("+")[1].rstrip(")"))
            phi = math.sin(f * math.pi / 2 + phase)
            assert abs(phi - block.value) < 1e-4, (f, o.name, phi, block.value)
            wave = np.array([v.co[:3] for v in block.data])
            pin = m["pins"]
            assert np.array_equal(basis[pin], m["pin_xyz_m"]) and np.array_equal(wave[pin], basis[pin])
            predicted = basis + (wave - basis) * phi
            ev = o.evaluated_get(dg)
            mesh = ev.to_mesh()
            xyz = np.empty((len(mesh.vertices), 3), "f")
            mesh.vertices.foreach_get("co", xyz.ravel())
            if f == 182 and o == strands[0]:
                print(
                    "mesh",
                    len(xyz),
                    len(basis),
                    [q.name for q in mesh.materials],
                    xyz[:3],
                    xyz[-3:],
                    len(mesh.polygons),
                    flush=True,
                )
            ring_size = 4 + 2 * o.data.bevel_resolution
            assert len(xyz) == ring_size * (len(basis) + 2) and mesh.materials[0].name == CABLE
            # Blender duplicates two cap rims ahead of the longitudinal sweep.
            xyz = xyz[ring_size * 2 :]
            rings = xyz.astype(float).reshape(len(basis), -1, 3)
            line = rings.mean(1)
            polys.append(line)
            # Read the actual deformed bevel rings, not the original CURVE data.
            pinerrs.extend(np.linalg.norm(line[pin] - basis[pin], axis=1))
            raderrs.extend(abs(np.linalg.norm(rings - line[:, None, :], axis=2) - m["bevel"]).ravel())
            keyerr.extend(np.linalg.norm(line - predicted, axis=1))
            windvals.append(np.max(abs(line[:, 2] - basis[:, 2])))
            ev.to_mesh_clear()
        polys = np.array(polys)
        changes = []
        amp_err = []
        for x in rows:
            o = O[x["name"]]
            assert o.animation_data.drivers[0].is_valid
            ctr = center(o.evaluated_get(dg))
            k, i, u, d = nearest(ctr, polys)
            assert strands[k].name == x["strand"]
            changes.append(abs(d - x["distance_before_m"]))
            amp_err.append(
                abs(
                    ctr[2]
                    - x["source_center"][2]
                    - x["dz_m"]
                    - x["amplitude_m"] * strands[k].data.shape_keys.key_blocks[1].value
                )
            )
        dyn[f] = dict(
            centerline_error_m=summary(keyerr),
            bevel_radius_error_m=summary(raderrs),
            fixed_pin_mesh_reconstruction_m=summary(pinerrs),
            collar_radial_change_m=summary(changes),
            collar_animation_error_m=summary(amp_err),
            peak_wind_m=max(windvals),
            fixed_controls=288,
            pin_delta_m=0.0,
            anchor_delta_m=0.0,
        )
        print(
            "f",
            f,
            "peak/errors",
            max(windvals),
            max(keyerr),
            max(raderrs),
            max(pinerrs),
            max(changes),
            max(amp_err),
            flush=True,
        )
        assert max(max(keyerr), max(raderrs), max(pinerrs), max(changes), max(amp_err)) < 0.00016
        assert 0.0148 < max(windvals) < 0.0151
    fresh.update(
        node_stats=a["prefix"],
        mesh_checks=dyn,
        shape_key_drivers=32,
        collar_drivers=480,
        preserved_inputs=True,
        notes="288 fixed controls including 224 hanger contacts and 64 ends are bitwise unchanged in Basis and wind. Mesh reconstruction residual includes float32 rounding of circumferential vertices. Checks at six frames including a complete four-frame oscillation.",
    )
    a["reopened"] = fresh
    save(AUDIT, a)
    print("REOPEN PASS", flush=True)


def contrast():
    result = {}
    for code in ["02", "04", "06"]:
        files = list(OUT.glob("angle" + code + "*.png"))
        if not files:
            continue
        cur = files[0]
        b = luma(load_rgb(cur))
        res = dict(R19=stats(b))
        if code != "02":
            src = next((BASE / "angles_r18_3").glob("angle" + code + "*.png"))
            a = luma(load_rgb(src))
            res.update(R18_3=stats(a), source=str(src))
            res["change_pct"] = {
                k: 100 * (res["R19"][k] / res["R18_3"][k] - 1) for k in ("std", "P95_minus_P10")
            }
            if code == "04":
                res["B07_underdeck_300_405_590_535"] = {
                    k: stats(v[405:535, 300:590]) for k, v in [("R18_3", a), ("R19", b)]
                }
        result[code] = res
        print(code, res)
    return result


def report():
    from PIL import Image

    a = read(AUDIT)
    a["baseline_after"] = baselines()
    assert a["baseline_after"] == read(OUT / "baseline_after.json") == a["baseline_before"]
    assert a["reopened"]["preserved_inputs"] and DST.stat().st_size == a["output_bytes"]
    render = {}
    a["contrast"] = contrast()
    for code in ("02", "04", "06"):
        (f,) = OUT.glob("angle" + code + "*.json")
        r = read(f)
        assert (
            r["resolution"] == [960, 540]
            and r["gpu_backend"] == "CUDA"
            and r["samples"] == 16
            and r["tile_size"] == 512
            and r["denoiser"] == "OPENIMAGEDENOISE"
        )
        assert (
            r["gpu_devices"] == ["NVIDIA GeForce RTX 2070 SUPER (CUDA)"]
            and r["vdb_loaded"] == 17
            and r["motion_blur"]
            and r["shutter"] == 0.28
        )
        assert (
            r["adaptive_threshold"] == 0.02
            and r["look"] == "AgX - High Contrast"
            and r["exposure"] == -0.21
            and Path(r["source_blend"]).resolve() == DST
        )
        for ext in ["png", "jpg"]:
            path = Path(r[ext + "_path"])
            assert path.stat().st_size == r[ext + "_bytes"] and path.parent == OUT
            with Image.open(path) as im:
                assert im.size == (960, 540)
                im.verify()
        render[code] = r
    a.update(
        render=render,
        script_bytes=Path(__file__).stat().st_size,
        luminance="8-bit display RGB dot (0.2126,0.7152,0.0722), whole image, population std, linear interpolated percentiles, rates in percent.",
        total_render_seconds=sum(r["render_seconds"] for r in render.values()),
    )
    review = OUT / "review_first" / "contrast.json"
    if review.exists():
        a["first_pass"] = dict(
            contrast=read(review),
            folder=str(review.parent),
            changes=[
                "M02 frame 182 camera translation ~2.6m/frame along Y. Retained 0.28m original surface detail and 0.82 bump. Added a distance-faded helix, shading and secondary relief to survive the 0.28 shutter.",
                "Small common luminance gain adjustment after M04 reached 17.94% std in pass one. Retain -0.21 EV. All three cameras rendered again.",
            ],
        )
    a["target_check"] = {
        code: all(18 <= v <= 22 for v in a["contrast"][code]["change_pct"].values())
        for code in ("04", "06")
    }
    a["disk"] = dict(
        project=str(ROOT),
        temporary=str(ROOT / ".tmp"),
        baseline_equal=True,
        path_control="Process TEMP, TMP, Blender user paths, CUDA, OptiX, GL cache, APPDATA and LOCALAPPDATA set to project-local .tmp. Blender temp directory checked in build and on reload. No machine-wide write trace.",
    )
    a["revision_notes"] = {
        "M02": "Original bevel and anchors retained; spiral relief legible in foreground after motion-aware revision. Nearest edge shows shutter blur. Micrometric checks of all collars use evaluated mesh rings.",
        "M04": "Satin highlights on Atlas and lip breakup; belly deposits subtle at 960 px. B07 shadow interval retained.",
        "M06": "R18.3 volume and aircraft datablocks maintained. Object counts and root scales verified independently of screen visibility.",
    }
    save(AUDIT, a)


def archive():
    import shutil

    review = OUT / "review_first"
    review.mkdir(exist_ok=True)
    save(review / "contrast.json", contrast())
    for f in list(OUT.glob("angle*.*")) + [AUDIT, OUT / "render.log", OUT / "build.log"]:
        shutil.copy2(f, review / f.name)


def investigate():
    S.frame_set(182)
    cam = O["M02  /  High wire"]
    print(
        "camera",
        cam.matrix_world,
        cam.data.lens,
        cam.data.dof.use_dof,
        cam.data.dof.aperture_fstop,
        cam.data.dof.focus_distance,
    )
    from bpy_extras.object_utils import world_to_camera_view

    for o in strands:
        p = points(o)
        idx = int(np.argmin(np.linalg.norm(p - np.array(cam.matrix_world.translation), axis=1)))
        if (cam.matrix_world.translation - Vector(p[idx])).length > 55:
            continue
        print(
            o.name,
            "nearest",
            p[idx],
            idx,
            "projection",
            [
                (i, tuple(round(c, 2) for c in world_to_camera_view(S, cam, Vector(p[i]))))
                for i in range(max(idx - 4, 0), min(len(p), idx + 4))
            ],
        )
    for n in D.materials[CABLE].node_tree.nodes:
        if n.type in ("MATH", "MIX_RGB", "BUMP"):
            print(
                n.name,
                getattr(n, "operation", None),
                [
                    (
                        v.name,
                        str(v.default_value)
                        if not v.is_linked
                        else (v.links[0].from_node.name, v.links[0].from_socket.name),
                    )
                    for v in n.inputs[:4]
                ],
            )
    for f in [181, 182, 183]:
        S.frame_set(f)
        print(f, cam.matrix_world.translation, cam.rotation_euler)


def probe():
    print(check())
    print(
        "compositor",
        getattr(S, "compositing_node_group", None),
        "curve",
        S.view_settings.use_curve_mapping,
        "gamma",
        S.view_settings.gamma,
    )
    for o in D.collections["04   /   Twin pin suspension"].all_objects:
        if "112" in o.name:
            print(
                o.name,
                len(o.data.vertices),
                o.matrix_world,
                tuple(o.data.vertices[0].co),
                list(o.data.attributes.keys()),
            )
    for o in strands[::4]:
        print(
            o.name,
            tuple(o.data.splines[0].points[0].co),
            tuple(o.data.splines[0].points[-1].co),
            o.data.splines[0].points[0].radius,
        )
    for o in hardware[::60]:
        print(o.name, np.array([o.matrix_world @ Vector(v) for v in o.bound_box]).mean(0))
    print(
        "flier",
        [
            (o.name, [s.name for s in o.material_slots])
            for o in O["Atlas"].children_recursive
            if any(k in o.name.lower() for k in ("fan", "wing", "duct", "lip", "foil", "nacelle"))
        ][:40],
    )
    print(
        "Wind",
        S.camera.name,
        tuple(S.camera.matrix_world.to_3x3().col[0]),
        len([o for o in O if o.name.startswith("Crosswind ")]),
    )
    # Inspect the actual OCIO display transfer on an independent linear wedge only.
    n = 4096
    im = D.images.new("R19 transfer wedge", width=n, height=1, float_buffer=True, alpha=True)
    a = np.ones((n, 4), dtype="f")
    a[:, :3] = np.exp2(np.linspace(-14, 8, n))[:, None]
    im.pixels.foreach_set(a.ravel())
    im.update()
    S.render.image_settings.file_format = "PNG"
    S.render.image_settings.color_depth = "16"
    S.render.image_settings.color_mode = "BW"
    S.render.dither_intensity = 0.0
    for name, look, ev in [
        ("med", "Medium High", -0.21),
        ("hi", "High", -0.21),
        ("dark", "High", -0.24),
        ("light", "High", -0.14),
    ]:
        S.view_settings.look = "AgX - " + look + " Contrast"
        S.view_settings.exposure = ev
        im.save_render(str(OUT / ("wedge_" + name + ".png")), scene=S)
    print("temp", bpy.app.tempdir)


def cleanup():
    import shutil

    tmp = ROOT / ".tmp"
    assert (
        "bpy" not in sys.modules
        and tmp.resolve() == Path(r"D:\alpine-mega-arch\.tmp")
        and tmp.is_dir()
        and not tmp.is_symlink()
        and not tmp.is_junction()
    )
    a = read(AUDIT)
    assert a["baseline_after"] == baselines() and all(a["target_check"].values())
    shutil.rmtree(r"D:\alpine-mega-arch\.tmp", ignore_errors=True)
    assert not tmp.exists()
    a["disk"]["tmp_cleaned"] = True
    a["disk"]["baseline_after_cleanup_equal"] = a["baseline_before"] == baselines()
    save(AUDIT, a)
    print("CLEAN", tmp, "removed. Five baseline stats unchanged.")


if __name__ == "__main__":
    action = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else sys.argv[1]
    if action in ("build", "verify", "probe", "investigate"):
        assert all(Path(os.environ[k]).resolve() == ROOT / ".tmp" for k in ("TEMP", "TMP"))
        assert Path(bpy.app.tempdir).resolve().is_relative_to(ROOT / ".tmp")
        assert Path(D.filepath).resolve() == (DST if action in ("verify", "investigate") else SRC)
    {
        "build": build,
        "verify": verify,
        "probe": probe,
        "report": report,
        "contrast": contrast,
        "forecast": forecast,
        "fit": fit,
        "investigate": investigate,
        "archive": archive,
        "cleanup": cleanup,
    }[action]()
