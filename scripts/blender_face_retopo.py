"""Blender 4.2 Headless Worker: Face-Priority Watertight Adaptive Character Retopology + Seamless Face-Priority UVs.

Takes a clean high-poly reference mesh (e.g. from Direct3D-V3 + CuMesh GPU prep)
and produces a 100% watertight, edge-manifold, smooth-shaded, game-ready GLB mesh
that preserves high-frequency facial anatomy (eyelids, nostrils, lips, smile dimples)
with ~18-24% of the polygon budget dedicated to the front face, plus a clean
seamless Face-Priority UV layout (zero seam across the face, ~3.5x face texel boost)
ready for UltraTex PBR baking and high-poly Normal Map baking.

Usage:
    blender --background --python-exit-code 1 --python scripts/blender_face_retopo.py -- \
        --input hp_ref.glb --output char_retopo.glb --target_verts 10000
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from collections import deque
from pathlib import Path

import bmesh
import bpy
import numpy as np


def progress(pct: int, msg: str) -> None:
    print(f"[retopo progress] {pct} {msg}", flush=True)


def parse_args() -> argparse.Namespace:
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    p = argparse.ArgumentParser(description="Blender Face-Priority Watertight Retopology")
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--target_verts", type=int, default=10000)
    p.add_argument("--rel_voxel", type=float, default=0.0014, help="Voxel size relative to max dimension")
    p.add_argument("--face_protect", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--unwrap_uv", action=argparse.BooleanOptionalAction, default=True, help="Generate seamless face-priority UVs")
    p.add_argument("--face_uv_share", type=float, default=0.14, help="Target fraction of UV atlas area dedicated to front face (0.08-0.25)")
    return p.parse_args(argv)


def set_active(obj: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)


def import_mesh(path: Path) -> bpy.types.Object:
    ext = path.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported mesh format: {ext}")

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh objects found in {path}")
    set_active(meshes[0])
    for m in meshes:
        m.select_set(True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def compute_face_masks(co: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, float]]:
    """Compute height-normalized front-face core, outer head halo, and hand masks.

    Uses character height H = size[2] (NOT T-pose arm wingspan size[0]) and the
    head's own Y centroid so face ROI is accurate in both T-pose and A-pose.
    """
    lo, hi = co.min(axis=0), co.max(axis=0)
    size = hi - lo
    H = max(float(size[2]), 1e-6)
    center_x = 0.5 * float(lo[0] + hi[0])

    zn = (co[:, 2] - lo[2]) / H
    dx_h = np.abs(co[:, 0] - center_x) / H

    # Locate head cluster cleanly (top 15.5% of height, within +/-10% of height from midline)
    head_cluster = (zn >= 0.845) & (zn <= 0.995) & (dx_h <= 0.105)
    if head_cluster.sum() >= 30:
        head_co = co[head_cluster]
        head_cx = float(np.median(head_co[:, 0]))
        head_y_lo = float(head_co[:, 1].min())
        head_y_hi = float(head_co[:, 1].max())
        head_cy = 0.5 * (head_y_lo + head_y_hi)
        head_depth = max(head_y_hi - head_y_lo, 0.05 * H)
    else:
        head_cx = center_x
        head_cy = 0.5 * float(lo[1] + hi[1])
        head_depth = max(float(size[1]), 0.05 * H)

    dx_head = np.abs(co[:, 0] - head_cx) / H
    # Front-facing characters after glTF Y-up -> Blender Z-up face -Y.
    # Measure how far forward each vertex lies relative to the head center.
    y_front = (head_cy - co[:, 1]) / head_depth  # > 0 means front (-Y) side of head

    # Core front face: forehead, eyebrows, eyelids, nose, nostrils, cheeks, lips, chin
    core_face = (zn >= 0.848) & (zn <= 0.962) & (dx_head <= 0.068) & (y_front >= -0.08)

    # Outer jaw/neck/ears/hairline halo for smooth polygon density transition (no harsh triangulation seam)
    halo_head = (zn >= 0.822) & (zn <= 0.985) & (dx_head <= 0.095) & (y_front >= -0.25) & (~core_face)

    # Hands / fingers protection (outer 14% of T-pose/A-pose wingspan at upper-body height)
    half_x = max(0.5 * float(size[0]), 1e-6)
    xn_span = np.abs(co[:, 0] - center_x) / half_x
    hands_mask = (xn_span >= 0.78) & (zn >= 0.42) & (zn <= 0.86)

    meta = {
        "H": H,
        "head_cx": head_cx,
        "head_cy": head_cy,
        "head_depth": head_depth,
        "z_lo": float(lo[2]),
    }
    return core_face, halo_head, hands_mask, meta


def mesh_diagnostics(obj: bpy.types.Object) -> dict[str, int | float]:
    me = obj.data
    nv = len(me.vertices)
    nf = len(me.polygons)
    co = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(nv, 3)
    lo, hi = co.min(axis=0), co.max(axis=0)
    size = hi - lo
    head_mask = co[:, 2] >= (lo[2] + size[2] * 0.84)
    core_face, _, _, _ = compute_face_masks(co)

    bm = bmesh.new()
    bm.from_mesh(me)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    bd = sum(1 for e in bm.edges if e.is_boundary)
    bm.free()

    uv_face_share = 0.0
    if me.uv_layers:
        uv_data = me.uv_layers.active.data
        tot_uv = 0.0
        face_uv = 0.0
        for poly in me.polygons:
            ls = list(poly.loop_indices)
            vs = list(poly.vertices)
            if len(ls) < 3:
                continue
            p0 = uv_data[ls[0]].uv
            a = 0.0
            for k in range(1, len(ls) - 1):
                p1 = uv_data[ls[k]].uv
                p2 = uv_data[ls[k + 1]].uv
                a += 0.5 * abs((p1.x - p0.x) * (p2.y - p0.y) - (p2.x - p0.x) * (p1.y - p0.y))
            tot_uv += a
            if core_face[vs[0]]:
                face_uv += a
        if tot_uv > 1e-8:
            uv_face_share = face_uv / tot_uv

    return {
        "verts": nv,
        "faces": nf,
        "head_verts": int(head_mask.sum()),
        "face_verts": int(core_face.sum()),
        "non_manifold": nm,
        "boundary": bd,
        "uv_face_share": uv_face_share,
    }


def _largest_connected_face_patch(bm: bmesh.types.BMesh, seed_faces: set[bmesh.types.BMFace]) -> set[bmesh.types.BMFace]:
    """Keep the largest connected face component and fill small enclosed holes so the face UV is 1 seamless disk."""
    if not seed_faces:
        return set()
    visited: set[bmesh.types.BMFace] = set()
    best: set[bmesh.types.BMFace] = set()
    for start in seed_faces:
        if start in visited:
            continue
        comp: set[bmesh.types.BMFace] = set()
        q = deque([start])
        visited.add(start)
        while q:
            f = q.popleft()
            comp.add(f)
            for e in f.edges:
                for nf in e.link_faces:
                    if nf in seed_faces and nf not in visited:
                        visited.add(nf)
                        q.append(nf)
        if len(comp) > len(best):
            best = comp

    # Morphological closing: include any small non-patch pockets completely surrounded by the patch (e.g. nostrils/eyelids)
    for _ in range(3):
        add = set()
        for f in list(best):
            for e in f.edges:
                for nf in e.link_faces:
                    if nf in best:
                        continue
                    nbrs = [of for oe in nf.edges for of in oe.link_faces if of != nf]
                    in_cnt = sum(1 for of in nbrs if of in best)
                    if in_cnt >= 2:
                        add.add(nf)
        if not add:
            break
        best |= add

    # Prune dangling 1-edge spurs so boundary is clean and disk-like
    for _ in range(2):
        rem = set()
        for f in best:
            in_cnt = sum(1 for e in f.edges if any(nf != f and nf in best for nf in e.link_faces))
            if in_cnt <= 1:
                rem.add(f)
        if not rem:
            break
        best -= rem

    return best


def unwrap_face_priority_uvs(obj: bpy.types.Object, is_humanoid: bool, target_face_share: float = 0.14) -> None:
    """Create a clean, distortion-free UV atlas with ZERO seams across the front face
    and dedicated 3x-4x texel density on the face island.
    """
    set_active(obj)
    me = obj.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    me.uv_layers.active_index = 0

    if not is_humanoid:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.015, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        return

    nv = len(me.vertices)
    co = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(nv, 3)
    _, _, _, meta = compute_face_masks(co)
    H = meta["H"]
    head_cx = meta["head_cx"]
    head_cy = meta["head_cy"]
    head_depth = meta["head_depth"]
    z_lo = meta["z_lo"]

    # Build seamless single front-face disk in BMesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.normal_update()

    seed_faces: set[bmesh.types.BMFace] = set()
    for f in bm.faces:
        c = f.calc_center_median()
        zn = (c.z - z_lo) / H
        dx = abs(c.x - head_cx) / H
        y_front = (head_cy - c.y) / head_depth
        # Front-facing polygons covering forehead -> chin, ear-to-ear
        if 0.842 <= zn <= 0.962 and dx <= 0.068 and y_front >= -0.06 and f.normal.y < 0.25:
            seed_faces.add(f)

    face_patch = _largest_connected_face_patch(bm, seed_faces)
    face_poly_indices = {f.index for f in face_patch}

    for e in bm.edges:
        e.seam = False
    # Mark ONLY the boundary ring of the front-face disk as a UV seam (hairline / ears / under chin)
    for f in face_patch:
        for e in f.edges:
            if any(nf not in face_patch for nf in e.link_faces):
                e.seam = True

    bm.to_mesh(me)
    bm.free()
    me.update()

    if len(face_poly_indices) < 20:
        # Fallback if face patch not detected
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.015, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        return

    # 1. Unwrap the continuous Front Face patch alone with Angle-Based LSCM (zero seam on nose/eyes/mouth!)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in me.polygons:
        p.select = (p.index in face_poly_indices)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.008)

    # 2. Smart-project all remaining body/hair/garment polygons cleanly
    bpy.ops.mesh.select_all(action="INVERT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.014, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # 3. Orient Front Face UV upright (so forehead is +V, chin is -V) and boost its area to ~target_face_share of atlas!
    uv_layer = me.uv_layers.active.data
    face_loops = []
    face_uv_area = 0.0
    body_uv_area = 0.0
    for p in me.polygons:
        ls = list(p.loop_indices)
        p0 = uv_layer[ls[0]].uv
        a = 0.0
        for k in range(1, len(ls) - 1):
            p1 = uv_layer[ls[k]].uv
            p2 = uv_layer[ls[k + 1]].uv
            a += 0.5 * abs((p1.x - p0.x) * (p2.y - p0.y) - (p2.x - p0.x) * (p1.y - p0.y))
        if p.index in face_poly_indices:
            face_uv_area += a
            face_loops.extend(ls)
        else:
            body_uv_area += a

    if face_loops and face_uv_area > 1e-8 and body_uv_area > 1e-8:
        target_share = max(0.08, min(0.22, float(target_face_share)))
        desired_face_area = body_uv_area * (target_share / (1.0 - target_share))
        scale_factor = math.sqrt(desired_face_area / face_uv_area)
        scale_factor = max(0.05, min(6.0, scale_factor))
        pts = np.array([[uv_layer[li].uv.x, uv_layer[li].uv.y] for li in face_loops], dtype=np.float64)
        c = pts.mean(axis=0)
        pts = (pts - c) * scale_factor + c
        for idx, li in enumerate(face_loops):
            uv_layer[li].uv.x = float(pts[idx, 0])
            uv_layer[li].uv.y = float(pts[idx, 1])

    # 4. Pack all islands tightly into [0, 1] while preserving the relative face texel boost!
    # In Blender 4.2, pack_islands(scale=True) scales the packed atlas uniformly to fit [0,1]
    # WITHOUT equalizing relative island scale ratios (only average_islands_scale equalizes them).
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    try:
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.008)
    except TypeError:
        bpy.ops.uv.pack_islands(rotate=True, margin=0.008)
    bpy.ops.object.mode_set(mode="OBJECT")

    # 5. Clamp strictly within [0.003, 0.997] so UltraTex validate_uv never rejects boundary float rounding
    uv_layer = me.uv_layers.active.data
    n_loops = len(uv_layer)
    if n_loops > 0:
        uvs = np.empty(n_loops * 2, dtype=np.float32)
        uv_layer.foreach_get("uv", uvs)
        uvs = uvs.reshape(n_loops, 2)
        u_lo, u_hi = float(uvs[:, 0].min()), float(uvs[:, 0].max())
        v_lo, v_hi = float(uvs[:, 1].min()), float(uvs[:, 1].max())
        if u_lo < 0.002 or u_hi > 0.998 or v_lo < 0.002 or v_hi > 0.998:
            span = max(u_hi - u_lo, v_hi - v_lo, 1e-6)
            uvs[:, 0] = 0.005 + (uvs[:, 0] - u_lo) * (0.990 / span)
            uvs[:, 1] = 0.005 + (uvs[:, 1] - v_lo) * (0.990 / span)
        uvs = np.clip(uvs, 0.002, 0.998)
        uv_layer.foreach_set("uv", uvs.ravel())
        me.update()

    print(
        f"[face_retopo] Unwrapped seamless Face-Priority UVs: face_patch={len(face_poly_indices):,} tris "
        f"(zero seam on face, target face area={target_face_share * 100:.0f}%)",
        flush=True,
    )


def main() -> None:
    args = parse_args()
    in_path = Path(args.input).resolve()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    target_verts = max(500, min(50000, int(args.target_verts)))
    target_tris = target_verts * 2

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    progress(20, "Loading high-poly sculpt in Blender")
    hp = import_mesh(in_path)
    hp_verts = len(hp.data.vertices)
    hp_faces = len(hp.data.polygons)
    print(f"[face_retopo] Loaded reference sculpt: {hp_verts:,} verts, {hp_faces:,} faces", flush=True)

    # Create working copy for watertight manifold reconstruction
    obj = hp.copy()
    obj.data = hp.data.copy()
    bpy.context.scene.collection.objects.link(obj)
    set_active(obj)

    # 1. Fine watertight voxel remesh -> guaranteed 0 non-manifold edges, 0 boundary holes
    progress(32, "Building watertight manifold surface")
    dims = obj.dimensions
    max_dim = max(dims.x, dims.y, dims.z, 1e-4)
    rel_voxel = float(args.rel_voxel)
    if target_verts <= 5000:
        rel_voxel = max(rel_voxel, 0.0018)

    vm = obj.modifiers.new("WatertightVoxel", "REMESH")
    vm.mode = "VOXEL"
    vm.voxel_size = max_dim * rel_voxel
    vm.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=vm.name)
    print(
        f"[face_retopo] Watertight manifold base: {len(obj.data.vertices):,} verts, "
        f"{len(obj.data.polygons):,} quads (voxel={vm.voxel_size:.5f})",
        flush=True,
    )

    # 2. Immediate Shrinkwrap onto high-poly sculpt so eyelids, nostrils, lips, and folds stay sharp
    progress(45, "Projecting manifold base onto high-poly sculpt")
    sw0 = obj.modifiers.new("ShrinkwrapBase", "SHRINKWRAP")
    sw0.target = hp
    sw0.wrap_method = "NEAREST_SURFACEPOINT"
    bpy.ops.object.modifier_apply(modifier=sw0.name)

    # Triangulate for clean QEM edge collapse
    tri = obj.modifiers.new("Triangulate", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=tri.name)

    # Standing humanoid check: works for T-pose (dims.z ~= dims.x, ratio ~0.95-1.15),
    # wide A-pose (ratio ~1.25-1.6), AND narrow standing characters (dims.z >> dims.y).
    is_humanoid = bool(args.face_protect and dims.z >= 0.72 * dims.x and dims.z >= 1.45 * dims.y)
    print(
        f"[face_retopo] Bounds=({dims.x:.3f}, {dims.y:.3f}, {dims.z:.3f}) -> "
        f"is_humanoid={is_humanoid} (z/x={dims.z / max(dims.x, 1e-5):.2f}, z/y={dims.z / max(dims.y, 1e-5):.2f})",
        flush=True,
    )

    if is_humanoid:
        # 3. Stage 1: Uniform QEM collapse to calibrated intermediate density
        stage1_tris = max(120_000, min(360_000, int(target_tris * 13)))
        cur_tris = len(obj.data.polygons)
        if cur_tris > stage1_tris:
            progress(58, f"Stage 1 QEM reduction ({cur_tris // 1000}k -> {stage1_tris // 1000}k tris)")
            m1 = obj.modifiers.new("Stage1QEM", "DECIMATE")
            m1.decimate_type = "COLLAPSE"
            m1.ratio = stage1_tris / cur_tris
            bpy.ops.object.modifier_apply(modifier=m1.name)

        # 4. Identify tight height-normalized front-face ROI + smooth jawline/ears halo + hands
        me = obj.data
        nv = len(me.vertices)
        co = np.empty(nv * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(nv, 3)
        core_face, halo_head, hands_mask, _ = compute_face_masks(co)
        face_idxs = np.nonzero(core_face)[0]

        # Safety cap: keep front face around 16-20% of final vertex budget so body/clothing/hair stay crisp & manifold!
        max_face_verts = int(target_verts * 0.20)
        if len(face_idxs) > max_face_verts and len(face_idxs) > 250:
            scale_down = max_face_verts / float(len(face_idxs))
            m_trim = obj.modifiers.new("Stage1Cap", "DECIMATE")
            m_trim.decimate_type = "COLLAPSE"
            m_trim.ratio = max(0.30, min(0.95, scale_down))
            bpy.ops.object.modifier_apply(modifier=m_trim.name)

            me = obj.data
            nv = len(me.vertices)
            co = np.empty(nv * 3, dtype=np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(nv, 3)
            core_face, halo_head, hands_mask, _ = compute_face_masks(co)
            face_idxs = np.nonzero(core_face)[0]

        halo_idxs = np.nonzero(halo_head)[0]
        hand_idxs = np.nonzero(hands_mask)[0]

        vg = obj.vertex_groups.new(name="face_protect")
        if len(hand_idxs) > 0:
            vg.add(hand_idxs.tolist(), 0.15, "REPLACE")
        if len(halo_idxs) > 0:
            vg.add(halo_idxs.tolist(), 0.25, "REPLACE")
        if len(face_idxs) > 0:
            vg.add(face_idxs.tolist(), 1.0, "REPLACE")
        print(
            f"[face_retopo] Stage 1 -> {len(obj.data.polygons):,} tris | "
            f"protected front_face={len(face_idxs):,} ({100.0 * len(face_idxs) / max(1, target_verts):.1f}%), "
            f"head_halo={len(halo_idxs):,}, hands={len(hand_idxs):,}",
            flush=True,
        )

        # 5. Stage 2: Cleanly decimate body/dress/hair to target_tris while keeping the face sharp
        progress(75, f"Stage 2 face-protected collapse -> {target_tris:,} tris")
        cur_tris = len(obj.data.polygons)
        if cur_tris > target_tris:
            m2 = obj.modifiers.new("Stage2BodyQEM", "DECIMATE")
            m2.decimate_type = "COLLAPSE"
            m2.ratio = target_tris / cur_tris
            m2.vertex_group = "face_protect"
            m2.invert_vertex_group = True
            m2.vertex_group_factor = 1.0
            bpy.ops.object.modifier_apply(modifier=m2.name)
    else:
        progress(72, f"Uniform watertight collapse -> {target_tris:,} tris")
        cur_tris = len(obj.data.polygons)
        if cur_tris > target_tris:
            m = obj.modifiers.new("UniformQEM", "DECIMATE")
            m.decimate_type = "COLLAPSE"
            m.ratio = target_tris / cur_tris
            bpy.ops.object.modifier_apply(modifier=m.name)

    # 6. Final Shrinkwrap snap onto high-poly sculpt so every vertex lies accurately on the surface
    progress(84, "Final surface shrinkwrap & smooth normals")
    sw1 = obj.modifiers.new("ShrinkwrapFinal", "SHRINKWRAP")
    sw1.target = hp
    sw1.wrap_method = "NEAREST_SURFACEPOINT"
    bpy.ops.object.modifier_apply(modifier=sw1.name)

    # Validate & seal any degenerate triangles left by collapse before UV unwrap & glTF export
    obj.data.validate(verbose=False)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_non_manifold()
    bpy.ops.mesh.fill_holes(sides=0)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.data.validate(verbose=False)

    try:
        bpy.ops.mesh.custom_splitnormals_clear()
    except Exception:
        pass
    n_polys = len(obj.data.polygons)
    if n_polys > 0:
        obj.data.polygons.foreach_set("use_smooth", np.ones(n_polys, dtype=bool))
        obj.data.update()

    # 7. Unwrap seamless Face-Priority UVs directly on the watertight retopo mesh
    if args.unwrap_uv:
        progress(90, "Unwrapping seamless Face-Priority UV atlas")
        unwrap_face_priority_uvs(obj, is_humanoid=is_humanoid, target_face_share=float(args.face_uv_share))

    stats = mesh_diagnostics(obj)
    print(
        f"[face_retopo] Result: {stats['verts']:,} verts, {stats['faces']:,} tris | "
        f"head={stats['head_verts']:,}, front_face={stats['face_verts']:,} "
        f"({100.0 * stats['face_verts'] / max(1, stats['verts']):.1f}%) | "
        f"face_uv_area={stats['uv_face_share'] * 100:.1f}% | "
        f"non_manifold={stats['non_manifold']}, boundary={stats['boundary']}",
        flush=True,
    )

    # Ensure a clean Principled PBR material is bound so trimesh / UltraTex ALWAYS preserves
    # TEXCOORD_0 as TextureVisuals (trimesh drops UVs into ColorVisuals when export_materials='NONE'!).
    if len(obj.data.materials) == 0:
        mat = bpy.data.materials.new(name="RetopoBaseMat")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (0.72, 0.72, 0.72, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.75
        obj.data.materials.append(mat)

    # Export only the retopologized mesh with exact original coordinates, smooth normals & clean UVs
    progress(96, "Exporting retopologized GLB")
    bpy.data.objects.remove(hp, do_unlink=True)
    set_active(obj)
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        use_selection=True,
        export_format="GLB",
        export_yup=True,
        export_normals=True,
        export_texcoords=bool(args.unwrap_uv),
        export_materials="EXPORT",
    )

    elapsed = time.time() - t0
    print(f"[face_retopo] Exported {out_path} ({out_path.stat().st_size / 1024:.1f} KB) in {elapsed:.1f}s", flush=True)
    progress(100, "Done")


if __name__ == "__main__":
    main()
