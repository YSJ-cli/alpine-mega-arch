"""10A 设计落点。只读静态数据，默认比对落点.json。--write 仅重建同目录的落点表。"""
from pathlib import Path
import json
import sys

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "Snowline-Receipt" / "received-99b4618" / "checkpoint-1229" / "巨构"
DATA = ROOT / "雪山实景制作" / "data"
OUT = HERE / "落点.json"
WH = np.array([1280, 720])
# 像素为探针中心。后四项为沿哪一维做截线、偏移下限、上限及预期类别。
MARKS = [
    ("A", "下方主岩肋", (360, 616), 0, -3, 7, "岩"),
    ("B", "左下次岩阶 · 雪唇", (168, 552), 0, -3, 2, "雪"),
    ("C", "右侧窄裂缝", (600, 472), 1, -7, 5, "岩"),
]


def check(valid, reason):
    if not valid:
        raise ValueError(reason)


def num(a, places=5):
    return np.around(np.asarray(a, dtype=float), places).tolist()


def sm(x, a, b):
    u = np.clip((x-a)/(b-a), 0, 1)
    return u*u*(3-2*u)


def protections(g, route):
    """独立按 terrain.py 中 protections 的原阈值、精度及运算次序计算。"""
    x, y, z = g.transpose(2, 0, 1)
    base = np.array([-1233.16235, -652.89471])
    v = g[0, -1, :2] - g[0, 0, :2]
    v /= np.linalg.norm(v)
    n = np.array([-v[1], v[0]])
    u = (g[0, :, :2]-base) @ v
    t = (g[:, 0, :2]-base) @ n
    fx, fy = (route[:, :2]-base) @ v, (route[:, :2]-base) @ n
    order = np.argsort(fy)
    cx = np.interp(t, fy[order], fx[order])
    cz = np.interp(t, fy[order], route[order, 2])
    u, t = u[None, :].astype("f"), t[:, None].astype("f")
    rim = np.minimum(np.minimum(u-u.min(), u.max()-u), np.minimum(t-t.min(), t.max()-t))
    X, Y = x+1235.31372, y+654.32281
    clear = np.maximum(np.maximum(-18.538-X, X-23.549), np.maximum(-20.248-Y, Y-23.549))
    sep = np.hypot(u-cx[:, None], z-cz[:, None])
    r = np.hypot(x-base[0], y-base[1])
    deck = sm(abs(z-406), 0.38, 4.9)
    deck = deck + (1-deck)*sm(r, 66, 92)
    band = sm(clear, 1.81, 16)*sm(r, 23.05, 56)*sm(sep, 23.08, 53)*sm(rim, 12.03, 52)*deck
    line = abs(u-np.maximum(0, -t)*0.105)
    vis = np.minimum(1, sm(line, 9, 36)+sm(t, 0, 28))
    band *= 1-sm(z, 401.0, 405.7)*(1-vis)
    nearest = cKDTree(route).query(g.reshape(-1, 3), workers=1)[0].reshape(z.shape)
    band *= sm(nearest, 24, 57)
    protected = (clear <= 1.8) | (r <= 23) | (sep <= 23) | (rim <= 12) | (nearest <= 24)
    return protected, band.astype("f"), dict(clear=clear, r=r, sep=sep, rim=rim, nearest=nearest)


def project(view, xyz):
    # 输入行依次为世界相机中心、左上射线、横向增量和纵向增量。
    co = (xyz-view[0]) @ np.linalg.inv(view[1:])
    return co[..., 0], WH*co[..., 1:]/co[..., :1]


def first_hits(g, origin, vector):
    """整张 near 上只检验一条线。两种对角拆分各取一次正向最近交点。"""
    ray = vector / np.linalg.norm(vector)
    # 射线上两独立线性式恒为零。角点全在某一侧的四边形不可能被穿过。
    axis = int(np.argmax(abs(ray)))
    candidate = np.ones((g.shape[0]-1, g.shape[1]-1), dtype=bool)
    for j in range(3):
        if j == axis:
            continue
        side = (g[..., j]-origin[j])*ray[axis] - (g[..., axis]-origin[axis])*ray[j]
        four = [side[:-1, :-1], side[:-1, 1:], side[1:, :-1], side[1:, 1:]]
        candidate &= (np.minimum.reduce(four) <= 1e-8) & (np.maximum.reduce(four) >= -1e-8)
    r, c = np.nonzero(candidate)
    rc = np.stack((r, c), axis=1)
    offsets = np.array([[0, 0], [0, 1], [1, 0], [1, 1]])
    results = []
    for halves in (((0, 1, 3), (0, 3, 2)), ((0, 1, 2), (1, 3, 2))):
        tri = (rc[:, None, None, :] + offsets[np.array(halves)]).reshape(-1, 3, 2)
        a, b, h = g[tri[..., 0], tri[..., 1]].transpose(1, 0, 2)
        e, f = b-a, h-a
        cross = np.cross(ray, f)
        dot = lambda x, y: (x*y).sum(axis=-1)
        det = dot(e, cross)
        valid = np.abs(det) > 1e-12
        det = np.where(valid, det, 1.)
        t = origin-a
        q = np.cross(t, e)
        u, v = dot(t, cross)/det, dot(q, ray)/det
        depth = dot(q, f)/det
        valid &= (u >= -1e-8) & (v >= -1e-8) & (u+v <= 1+1e-8) & (depth > 0)
        if not valid.any():
            results.append(None)
            continue
        k = np.argmin(np.where(valid, depth, np.inf))
        results.append((depth[k], tri[k], np.array([1-u[k]-v[k], u[k], v[k]])))
    return results


def section(g, cov, pack, lock, band, view, ij, axis, lo, hi):
    """取离散网格截面。测量穿越 0.5 处的线性插值及沿折线距离。"""
    rc = np.tile(ij, (hi-lo+1, 1))
    rc[:, axis] += np.arange(lo, hi+1)
    ix = tuple(rc.T)
    pts, values = g[ix], cov[ix].astype(float)
    dist = np.r_[0., np.linalg.norm(np.diff(pts, axis=0), axis=1).cumsum()]
    dist -= dist[-lo]
    edges = []
    for k in np.flatnonzero(np.diff(values > .5)):
        t = (.5-values[k])/(values[k+1]-values[k])
        pos = pts[k]+t*(pts[k+1]-pts[k])
        d = dist[k]+t*(dist[k+1]-dist[k])
        edges.append(dict(between_rc=rc[k:k+2].tolist(), signed_arc_bu=num(d, 4),
                          projection_420_px=num(project(view, pos)[1], 3)))
    check(len(edges) > 0, "截线未穿越岩雪边界")
    return dict(axis=["row", "col"][axis], start_rc=rc[0].tolist(), end_rc=rc[-1].tolist(),
                arc_bu=num(dist, 4),
                step=1, cover=num(values, 4), delta_bu=num(pack["delta"][ix], 4),
                ice_max=num(pack["ice"][ix].max()), protected_any=bool(lock[ix].any()),
                band_min=num(band[ix].min()), crossings=edges)


def examine(g, views, probes, xyz, pixel, frame):
    view = views[frame]
    front, xy = project(view, xyz)
    if front <= 0:
        return {"status": "在机后，不采用投影"}, None
    if not ((xy >= 0) & (xy < WH)).all():
        return {"status": "画外"}, None
    # 420 回投用原始探针方向。其他帧只沿同一世界坐标的连线查询。
    vector = xyz-view[0] if frame != 420 else np.array([1., *(pixel/WH)]) @ view[1:]
    hit = first_hits(g, view[0], vector)
    diff = [None if item is None else num(item[0]-np.linalg.norm(xyz-view[0]), 5) for item in hit]
    rec = min(probes[str(frame)]["rays"], key=lambda a: np.linalg.norm(WH*a[:2]-xy))
    # 取最近的有记录探针，保留其真实偏差，禁止将邻近射线当作同点命中。
    match = dict(kind=rec[3], pixel=np.rint(WH*rec[:2]).astype(int).tolist(),
                 gap_px=num(np.linalg.norm(WH*rec[:2]-xy), 4),
                 gap_bu=num(np.linalg.norm(xyz-rec[4:7]), 4))
    bounded = all(k is not None and abs(k) < .05 for k in diff)
    status = "两拆分均近似同深度" if bounded else "近坡深度有分歧或未交，不判可见"
    if any(k is not None and k < -.05 for k in diff):
        status = "至少一种近坡拆分有前遮挡风险"
    if frame == 420:
        status = "原探针首交 near"
        check(match["kind"] == "near" and match["gap_px"] < .01 and match["gap_bu"] == 0,
              "420 探针回投异常")
    return dict(pixel=num(xy, 4), status=status, near_first_minus_target_bu=diff,
                closest_record=match), hit


def build():
    probes = json.loads((DATA/"probe.json").read_text(encoding="utf-8-sig"))
    views = {f: np.load(DATA/f"view{f}.npy", allow_pickle=False) for f in (313, 418, 420, 422, 474)}
    with np.load(ROOT/"山体08"/"near_data.npz", allow_pickle=False) as src:
        raw = src["xyz"]
    route = np.load(ROOT/"山体07"/"flight.npy", allow_pickle=False)
    cov = np.load(DATA/"near_cover.npy", allow_pickle=False)
    with np.load(DATA/"near_pack.npz", allow_pickle=False) as src:
        pack = {key: src[key] for key in ("delta", "depth", "pack", "scree", "ice")}
    check(raw.shape == (902, 1034, 3) and route.shape == (360, 3), "原始网格或路线尺寸变化")
    for ar in [cov, *pack.values()]:
        check(ar.shape == raw.shape[:2] and np.isfinite(ar).all(), "属性尺寸或有效性异常")
    check(np.isfinite(raw).all() and np.isfinite(route).all() and cov.min() >= 0
          and cov.max() <= 1, "坐标或 cover 越界")
    lock, band, tests = protections(raw, route)
    check(lock.sum() == 58707 and np.all(pack["delta"][lock] == 0), "硬保护与原记录不符")
    g = raw.astype(float)
    tree = cKDTree(g[..., :2].reshape(-1, 2))
    context = {}
    for f, view in views.items():
        rays = probes[str(f)]["rays"]
        near = np.array([a[:3]+a[4:7] for a in rays if a[3] == "near"])
        xy = near[:, 3:5]
        ix = tree.query(xy)[1]
        z, reproj = project(view, near[:, 3:])
        error = np.linalg.norm(reproj-near[:, :2]*WH, axis=1)
        check((z > 0).all() and error.max() < .1, "方向或分辨率不符")
        context[str(f)] = dict(near_hits=len(near), near_locked_nearest_xy=int(lock.ravel()[ix].sum()),
                               near_band_zero_nearest_xy=int((band.ravel()[ix] == 0).sum()),
                               near_band_full_nearest_xy=int((band.ravel()[ix] == 1).sum()),
                               max_near_reprojection_px=num(error.max(), 6),
                               lower_counts=probes[str(f)]["lower"])
        if f == 313:
            windows = []
            for box in ((400, 250, 640, 360), (470, 450, 630, 640)):
                x0, y0, x1, y1 = box
                x, y = np.rint(near[:, :2]*WH).T
                ids = ix[(x >= x0) & (x < x1) & (y >= y0) & (y < y1)]
                windows.append(dict(box_xyxy=list(box), near_count=len(ids),
                                    snow_nearest_xy=int((cov.ravel()[ids] > .5).sum())))
            context[str(f)]["windows_half_open"] = windows
    points = []
    for name, label, pixel, axis, lo, hi, expected in MARKS:
        rec, = [a for a in probes["420"]["rays"] if a[3] == "near"
                and np.linalg.norm(WH*a[:2]-pixel) < .001]
        xyz = np.array(rec[4:7])
        xy_error, flat = tree.query(xyz[:2])
        ij = np.unravel_index(flat, cov.shape)
        track = {}
        for frame in views:
            tr, hits = examine(g, views, probes, xyz, pixel, frame)
            track[str(frame)] = tr
            if frame == 420:
                orig = hits
        check(all(h is not None for h in orig), "近坡第一交点不可复核")
        evidence = []
        for depth, tri, bary in orig:
            where = tuple(tri.T)
            coverage = bary @ cov[where]
            check(("雪" if coverage > .5 else "岩") == expected, "拆分改变岩雪判断")
            evidence.append(dict(triangle_rc=tri.tolist(), weights=num(bary, 7),
                                 cover=num(coverage), delta_bu=num(bary @ pack["delta"][where]),
                                 any_locked=bool(lock[where].any()), band_min=num(band[where].min())))
        check(min(abs(v) for v in track["420"]["near_first_minus_target_bu"]) < .005,
              "无拆分与历史测点相合")
        transect = section(g, cov, pack, lock, band, views[420], ij, axis, lo, hi)
        if name == "B":
            lip = section(g, cov, pack, lock, band, views[420], ij, 1, -12, 13)
            check(not lip["protected_any"] and len(lip["crossings"]) == 4, "雪唇截线变化")
            transect["along_lip"] = lip
        check(not lock[ij] and not any(e["any_locked"] for e in evidence)
              and not transect["protected_any"], "样点或邻域触及硬保护")
        patch = np.s_[ij[0]-12:ij[0]+13, ij[1]-12:ij[1]+13]
        points.append(dict(id=name, name=label, pixel_420=list(pixel), world_xyz=xyz.tolist(),
                           distance_420_bu=rec[2], material=expected, grid_rc=list(map(int, ij)),
                           flat_index=int(flat), grid_world_xyz=num(g[ij], 6),
                           snap_xy_bu=num(xy_error), snap_xyz_bu=num(np.linalg.norm(g[ij]-xyz)),
                           protected=bool(lock[ij]), band=num(band[ij]),
                           protection_bu={key: num(val[ij], 4) for key, val in tests.items()},
                           grid_cache={"cover": num(cov[ij]), **{k: num(v[ij]) for k,v in pack.items()}},
                           ice_max_25x25=num(pack["ice"][patch].max()), triangle_checks=evidence,
                           section=transect, views=track))
    return {
        "frame": 420, "size_px": WH.tolist(), "origin": "左上边界 (0,0)，右为 +x，下为 +y。连续像素，探针中心 8+16n。",
        "units": "世界 XYZ、距离和 delta 用工程单位 BU。假定 1 BU 约 1 m 仅供设计。cover、ice、pack、scree、band 无量纲。",
        "basis": "静态 probe.json 中 near 首交的原始 XYZ，未叠加 near_pack.delta。near_data.xyz 为世界基准，非最终工程实测。",
        "source": ["雪山实景制作/data/probe.json", "雪山实景制作/data/view{313,418,420,422,474}.npy",
                   "雪山实景制作/data/near_cover.npy", "雪山实景制作/data/near_pack.npz",
                   "山体08/near_data.npz", "山体07/flight.npy", "雪山实景制作/scripts/terrain.py · protections 规则"],
        "uncertainty": "探针 XYZ 每轴取整至 0.001 BU，量化半步约 0.0005 BU，不含源射线误差。16 px 间距，非逐像素。snap 为取最近 XY 顶点产生的偏差。",
        "index": "grid_rc 为零基 [行,列]，按 XY 最近。flat_index=行×1034+列。点、顶点、截线穿越各自独立。",
        "protection": {"shape": list(cov.shape), "locked": int(lock.sum()), "max_abs_locked_delta": num(np.abs(pack["delta"][lock]).max()),
                       "locked_if_any_le_bu": dict(clear=1.8, r=23, sep=23, rim=12, nearest=24),
                       "interpretation": "band 为原保护衰减，0 也保持不动。排除硬锁不表示可施工。nearest 是至 360 个飞行采样点的最短距离。"},
        "triangles": "按格点左上至右下、右上至左下两种拆分依次检验。cover>0.5 为雪。截线从 start_rc 到 end_rc，弧长相对最近网格顶点计。截线和窗口为数据统计，未检查每个顶点的遮挡。",
        "reliability": "420 仅为 near/low/cloud/camp 四组中的首交。其他帧为同一 XYZ 投影。near_first_minus_target_bu 为两种近坡拆分首交距离减目标距离，负值在前，±0.05 BU 是分析容差。closest_record 为邻近已有射线，非同点证明。所有帧均未检验完整场景可见性。",
        "frame_checks": context, "points": points,
    }


def main():
    check(sys.argv[1:] in ([], ["--write"]), "仅支持无参数复核或 --write")
    obj = build()
    if sys.argv[1:]:
        check(not OUT.is_symlink() and OUT.resolve().parent == HERE, "输出超出授权目录")
        OUT.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    check(json.loads(OUT.read_text(encoding="utf-8-sig")) == obj, "落点表与当前数据不一致")
    print("静态复核通过，样点", len(obj["points"]), "硬锁", obj["protection"]["locked"])
    for item in obj["points"]:
        print(item["id"], item["pixel_420"], item["grid_rc"], item["protected"], item["band"],
              [item["views"][str(f)]["status"] for f in (418, 422)])


if __name__ == "__main__":
    main()
